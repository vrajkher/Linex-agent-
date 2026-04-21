"""
Master Orchestrator — central brain that understands user intent,
decomposes tasks, dispatches sub-agents, and synthesises results.

Routing priority:
  1. Meta-commands (help, memory, agents, status, evolve, monitor)
  2. AI Engine (Claude API tool-use) — if ANTHROPIC_KEY is set
  3. Regex fast-path — instant routing for common patterns
  4. Raw shell fallback
"""

import json
import logging
import re
import time
from typing import Optional

from hermes.agent_factory import AgentFactory, AgentResult, factory
from hermes.communication import bus
from hermes.memory import ShortTermMemory, LongTermMemory
from hermes.skills import REGISTRY, executor, fs, process_ctrl, net, git, docker, py, pkg, cron
from hermes.safety import PermissionDenied, ApprovalRequired
from hermes.monitor import monitor
from hermes.self_evolution import analyzer

logger = logging.getLogger("hermes.orchestrator")


# ──────────────────────────────────────────────
# Regex fast-path routing table
# ──────────────────────────────────────────────
_INTENT_MAP = [
    (r"install\s+(\S+)",               "PACKAGE_MANAGEMENT",  "install"),
    (r"remove\s+(\S+)",                "PACKAGE_MANAGEMENT",  "remove"),
    (r"update\s+(?:system|packages?)", "PACKAGE_MANAGEMENT",  "update"),
    (r"run\s+(.+)",                    "SHELL_EXECUTION",      "run"),
    (r"exec(?:ute)?\s+(.+)",           "SHELL_EXECUTION",      "run"),
    (r"read\s+file\s+(\S+)",           "FILE_SYSTEM",          "read"),
    (r"write\s+file\s+(\S+)",          "FILE_SYSTEM",          "write"),
    (r"find\s+files?\s+(\S+)",         "FILE_SYSTEM",          "find"),
    (r"grep\s+(.+)",                   "FILE_SYSTEM",          "grep"),
    (r"(?:list|show)\s+processes?",    "PROCESS_CONTROL",      "list"),
    (r"kill\s+process\s+(\S+)",        "PROCESS_CONTROL",      "kill"),
    (r"system\s+(?:info|status)",      "PROCESS_CONTROL",      "summary"),
    (r"ping\s+(\S+)",                  "NETWORK",              "ping"),
    (r"curl\s+(\S+)",                  "NETWORK",              "curl"),
    (r"clone\s+(\S+)",                 "GIT_OPERATIONS",       "clone"),
    (r"git\s+(.+)",                    "GIT_OPERATIONS",       "passthrough"),
    (r"docker\s+(.+)",                 "DOCKER_CONTROL",       "passthrough"),
    (r"python\s+(.+)",                 "PYTHON_EXECUTION",     "run"),
    (r"cron\s+(.+)",                   "CRON_MANAGER",         "passthrough"),
    (r"schedule\s+(.+)",               "CRON_MANAGER",         "add"),
]


class Orchestrator:
    """
    The Hermes master orchestrator.

    Workflow:
      receive → meta-check → AI-engine (if available) → regex fast-path → shell fallback
      → record execution → publish event → return response
    """

    def __init__(self):
        self.short_mem = ShortTermMemory(max_entries=200)
        self.long_mem  = LongTermMemory("hermes")
        self.factory   = factory

        # AI engine (optional — requires ANTHROPIC_KEY)
        from hermes.ai import ToolExecutor, AIEngine
        self._tool_executor = ToolExecutor()
        self._tool_executor.set_memory(self.long_mem)
        self._ai = AIEngine(self._tool_executor)

        self._setup_bus()
        monitor.start()
        logger.info("Orchestrator ready (AI=%s)", self._ai.available)

    # ────────────────────────────── public API
    def handle(self, user_input: str, confirmed: bool = False) -> str:
        """Main entry point. Returns a human-readable response."""
        self.short_mem.store("user", user_input)
        self.long_mem.store("user", user_input)
        bus.publish("user.input", {"text": user_input}, sender="orchestrator")

        t0 = time.monotonic()
        skill_used = "unknown"
        success = True

        try:
            response, skill_used = self._process(user_input, confirmed)
        except PermissionDenied as e:
            response, success = f"[BLOCKED] {e}", False
            skill_used = "safety"
        except ApprovalRequired as e:
            response, success = (
                f"[APPROVAL REQUIRED]\n{e.reason}\n"
                f"Command: {e.command}\n"
                "Re-run with --confirmed to proceed."
            ), False
            skill_used = "safety"
        except Exception as e:
            logger.exception("Orchestrator error")
            response, success = f"[ERROR] {type(e).__name__}: {e}", False

        duration_ms = (time.monotonic() - t0) * 1000
        analyzer.record_execution(skill_used, user_input[:200], success, duration_ms,
                                   error="" if success else response[:200])

        self.short_mem.store("agent", response)
        self.long_mem.store("agent", response[:2000])
        bus.publish("agent.response", {"text": response[:500]}, sender="orchestrator")
        return response

    # ────────────────────────────── routing
    def _process(self, text: str, confirmed: bool) -> tuple[str, str]:
        """Returns (response_text, skill_name)."""
        t = text.strip()
        tl = t.lower()

        # ── 1. Meta-commands
        meta = self._meta(tl)
        if meta is not None:
            return meta, "meta"

        # ── 2. AI Engine (natural language understanding)
        if self._ai.available:
            ctx = self.short_mem.as_messages(n=10)
            response = self._ai.think(t, context=ctx[:-1])  # exclude current msg
            if response:
                return response, "ai_engine"

        # ── 3. Regex fast-path
        for pattern, skill_name, action in _INTENT_MAP:
            m = re.search(pattern, tl)
            if m:
                return self._dispatch(skill_name, action, m, t, confirmed), skill_name

        # ── 4. Shell fallback
        return self._run_shell(t, confirmed), "SHELL_EXECUTION"

    # ────────────────────────────── meta commands
    def _meta(self, tl: str) -> Optional[str]:
        if tl in ("help", "?", "/help"):
            return self._help()
        if tl.startswith("memory search "):
            return json.dumps(self.long_mem.search(tl[14:].strip()), indent=2)
        if tl.startswith("memory"):
            return self._memory_info()
        if tl.startswith("agents"):
            return self._agents_info()
        if tl in ("status", "system status", "system info"):
            return self._system_status()
        if tl.startswith("monitor"):
            return self._monitor_info(tl)
        if tl.startswith("evolve") or tl.startswith("self-evolve") or tl == "report":
            return analyzer.analyze()
        if tl == "leaderboard":
            return analyzer.skill_leaderboard()
        return None

    # ────────────────────────────── dispatch
    def _dispatch(self, skill_name: str, action: str, match: re.Match,
                  raw: str, confirmed: bool) -> str:
        arg = match.group(1).strip() if match.lastindex else raw

        if skill_name == "SHELL_EXECUTION":
            return self._run_shell(arg, confirmed)

        if skill_name == "FILE_SYSTEM":
            if action == "read":
                return fs.read(arg)
            if action == "find":
                parts = arg.split(); root = parts[0] if len(parts) >= 2 else "."; pat = parts[-1]
                return "\n".join(fs.find(root, pat))
            if action == "grep":
                parts = arg.split(); pat = parts[0]; root = parts[1] if len(parts) > 1 else "."
                hits = fs.grep(root, pat)
                return "\n".join(f"{h['file']}:{h['line']}: {h['text']}" for h in hits[:50])

        if skill_name == "PROCESS_CONTROL":
            if action == "list":
                procs = process_ctrl.list_processes()[:20]
                lines = [f"{p.pid:>7}  {p.cpu:>5.1f}%  {p.mem_mb:>7.1f}M  {p.name}" for p in procs]
                return "    PID    CPU      MEM  NAME\n" + "\n".join(lines)
            if action == "summary":
                return self._system_status()

        if skill_name == "NETWORK":
            if action == "ping":
                return (net.ping(arg, count=3).stdout or net.ping(arg, count=3).stderr)
            if action == "curl":
                r = net.curl(arg); return r.stdout[:2000] or r.stderr

        if skill_name == "PACKAGE_MANAGEMENT":
            if action == "update":
                r = pkg.update(confirmed=confirmed); return r.stdout or r.stderr
            if action == "install":
                r = pkg.install(arg, confirmed=confirmed); return r.stdout or r.stderr
            if action == "remove":
                r = pkg.remove(arg, confirmed=confirmed); return r.stdout or r.stderr

        if skill_name == "GIT_OPERATIONS":
            r = executor.run(f"git {arg}") if action == "passthrough" else git.clone(arg)
            return r.stdout or r.stderr

        if skill_name == "DOCKER_CONTROL":
            r = executor.run(f"docker {arg}"); return r.stdout or r.stderr

        if skill_name == "PYTHON_EXECUTION":
            r = py.run_file(arg); return r.stdout or r.stderr

        if skill_name == "CRON_MANAGER":
            if action == "add":
                parts = arg.split(maxsplit=5)
                if len(parts) >= 6:
                    schedule = " ".join(parts[:5])
                    command  = parts[5]
                    return cron.add(schedule, command)
                return "[ERROR] Usage: schedule <min> <hr> <day> <mon> <dow> <command>"
            r = executor.run(f"crontab -l 2>/dev/null"); return r.stdout or "(empty)"

        return f"[INFO] Dispatched {skill_name}/{action} — no output handler."

    # ────────────────────────────── shell runner
    def _run_shell(self, command: str, confirmed: bool) -> str:
        r = executor.run(command, confirmed=confirmed)
        if r.returncode == -1:
            return f"[BLOCKED] {r.stderr}"
        if r.returncode == -2:
            return f"[APPROVAL REQUIRED] {r.stderr}"
        out = (r.stdout or "") + (("\n" + r.stderr) if r.stderr else "")
        if r.timed_out:
            out += "\n[TIMEOUT]"
        if not r.success and not out.strip():
            out = f"[rc={r.returncode}]"
        return out.strip()

    # ────────────────────────────── meta responses
    def _help(self) -> str:
        ai_status = "ONLINE" if self._ai.available else "OFFLINE (set ANTHROPIC_KEY)"
        return (
            f"Hermes Linux Super Agent  |  AI Engine: {ai_status}\n"
            "─" * 55 + "\n"
            "SKILL COMMANDS:\n"
            "  install / remove <pkg>   — apt package management\n"
            "  update system            — apt-get update\n"
            "  read file <path>         — read a file\n"
            "  find files <root> <pat>  — recursive file search\n"
            "  grep <pat> [<root>]      — search file contents\n"
            "  list processes           — top processes by CPU\n"
            "  system status            — CPU/RAM/disk snapshot\n"
            "  ping <host>              — network ping\n"
            "  curl <url>              — HTTP request\n"
            "  git <subcmd>            — git passthrough\n"
            "  docker <subcmd>         — docker passthrough\n"
            "  python <file>           — run Python file\n"
            "  schedule <cron> <cmd>   — add cron job\n"
            "  cron list               — list Hermes cron jobs\n"
            "\nINFO COMMANDS:\n"
            "  memory                  — memory statistics\n"
            "  memory search <query>   — search past commands\n"
            "  agents                  — list sub-agents\n"
            "  monitor                 — system monitor status\n"
            "  evolve / report         — self-evolution analysis\n"
            "  leaderboard             — skill usage stats\n"
            "\n  <any shell command>     — direct execution\n"
        )

    def _memory_info(self) -> str:
        lt = self.long_mem.stats()
        st_len = len(self.short_mem)
        return f"Short-term: {st_len} entries (last 200)\nLong-term:  {lt}"

    def _agents_info(self) -> str:
        agents = self.factory.list_agents()
        if not agents:
            return "No sub-agents deployed this session."
        lines = [f"  {a['id']}  {a['name']:20s}  {a['state']:10s}  {a['role']}" for a in agents]
        return "ID       NAME                 STATE       ROLE\n" + "\n".join(lines)

    def _system_status(self) -> str:
        s = process_ctrl.system_summary()
        mon = monitor.summary()
        alerts = mon.get("alerts", [])
        alert_str = "  ALERTS: " + ", ".join(alerts) if alerts else ""
        return (
            f"CPU:   {s['cpu_percent']}%\n"
            f"RAM:   {s['mem_used_pct']}% of {s['mem_total_gb']} GB\n"
            f"Disk:  {s['disk_used_pct']}% of {s['disk_total_gb']} GB\n"
            f"Load:  {s['load_avg']}\n"
            f"Monitor: {'running' if monitor.running else 'stopped'}"
            + (f"\n{alert_str}" if alert_str else "")
        )

    def _monitor_info(self, cmd: str) -> str:
        if "stop" in cmd:
            monitor.stop()
            return "Monitor stopped."
        if "start" in cmd:
            monitor.start()
            return "Monitor started."
        if "top" in cmd:
            procs = monitor.top_processes(5)
            lines = [f"  PID={p['pid']} CPU={p['cpu']}% MEM={p['mem_mb']}MB {p['name']}" for p in procs]
            return "Top processes:\n" + "\n".join(lines)
        s = monitor.summary()
        return json.dumps(s, indent=2)

    def _setup_bus(self) -> None:
        def _on_alert(event):
            p = event.payload
            logger.warning("ALERT: %s %s=%.1f%%", p.get("level",""), p.get("metric",""), p.get("value",0))
        bus.subscribe("monitor.alert", _on_alert)


# Module-level singleton
orchestrator = Orchestrator()
