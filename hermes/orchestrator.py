"""
Master Orchestrator — central brain that understands user intent,
decomposes tasks, dispatches sub-agents, and synthesizes results.
"""

import json
import logging
import re
import os
from typing import Any, Optional

from hermes.agent_factory import AgentFactory, AgentResult, factory
from hermes.communication import bus
from hermes.memory import ShortTermMemory, LongTermMemory
from hermes.skills import REGISTRY, executor, fs, process_ctrl, net, git, docker, py, pkg
from hermes.safety import PermissionDenied, ApprovalRequired

logger = logging.getLogger("hermes.orchestrator")


# ──────────────────────────────────────────────
# Intent→Agent routing table
# ──────────────────────────────────────────────
_INTENT_MAP = [
    (r"install\s+(\S+)",              "PACKAGE_MANAGEMENT",  "install"),
    (r"remove\s+(\S+)",               "PACKAGE_MANAGEMENT",  "remove"),
    (r"update\s+(?:system|packages?)", "PACKAGE_MANAGEMENT", "update"),
    (r"run\s+(.+)",                   "SHELL_EXECUTION",     "run"),
    (r"exec(?:ute)?\s+(.+)",          "SHELL_EXECUTION",     "run"),
    (r"read\s+file\s+(\S+)",          "FILE_SYSTEM",         "read"),
    (r"write\s+file\s+(\S+)",         "FILE_SYSTEM",         "write"),
    (r"find\s+files?\s+(\S+)",        "FILE_SYSTEM",         "find"),
    (r"grep\s+(.+)",                  "FILE_SYSTEM",         "grep"),
    (r"(?:list|show)\s+processes?",   "PROCESS_CONTROL",     "list"),
    (r"kill\s+process\s+(\S+)",       "PROCESS_CONTROL",     "kill"),
    (r"system\s+(?:info|status)",     "PROCESS_CONTROL",     "summary"),
    (r"ping\s+(\S+)",                 "NETWORK",             "ping"),
    (r"curl\s+(\S+)",                 "NETWORK",             "curl"),
    (r"clone\s+(\S+)",                "GIT_OPERATIONS",      "clone"),
    (r"git\s+(.+)",                   "GIT_OPERATIONS",      "passthrough"),
    (r"docker\s+(.+)",                "DOCKER_CONTROL",      "passthrough"),
    (r"python\s+(.+)",                "PYTHON_EXECUTION",    "run"),
]


class Orchestrator:
    """
    The Hermes master orchestrator.

    Workflow:
      receive → analyse → decompose → dispatch agents → collect → respond
    """

    def __init__(self):
        self.short_mem = ShortTermMemory(max_entries=200)
        self.long_mem  = LongTermMemory("hermes")
        self.factory   = factory
        self._setup_bus()

    # ────────────────────────────── public API
    def handle(self, user_input: str, confirmed: bool = False) -> str:
        """Main entry point. Returns a human-readable response."""
        self.short_mem.store("user", user_input)
        self.long_mem.store("user", user_input)
        bus.publish("user.input", {"text": user_input}, sender="orchestrator")

        try:
            response = self._process(user_input, confirmed)
        except PermissionDenied as e:
            response = f"[BLOCKED] {e}"
        except ApprovalRequired as e:
            response = (
                f"[APPROVAL REQUIRED]\n{e.reason}\n"
                f"Command: {e.command}\n"
                "Run again with --confirmed flag to proceed."
            )
        except Exception as e:
            logger.exception("Orchestrator error")
            response = f"[ERROR] {type(e).__name__}: {e}"

        self.short_mem.store("agent", response)
        self.long_mem.store("agent", response[:2000])
        bus.publish("agent.response", {"text": response[:500]}, sender="orchestrator")
        return response

    # ────────────────────────────── routing / dispatch
    def _process(self, text: str, confirmed: bool) -> str:
        text_lower = text.strip().lower()

        # Special meta-commands
        if text_lower in ("help", "?", "/help"):
            return self._help()
        if text_lower.startswith("memory"):
            return self._memory_info()
        if text_lower.startswith("agents"):
            return self._agents_info()
        if text_lower.startswith("status"):
            return self._system_status()

        # Intent matching
        for pattern, skill_name, action in _INTENT_MAP:
            m = re.search(pattern, text_lower)
            if m:
                return self._dispatch(skill_name, action, m, text, confirmed)

        # Fallback: treat entire input as a shell command
        return self._run_shell(text, confirmed)

    def _dispatch(self, skill_name: str, action: str, match: re.Match,
                  raw: str, confirmed: bool) -> str:

        skill = REGISTRY.get(skill_name)
        if skill is None:
            return f"[ERROR] Unknown skill: {skill_name}"

        arg = match.group(1) if match.lastindex else raw

        # ── SHELL_EXECUTION
        if skill_name == "SHELL_EXECUTION":
            return self._run_shell(arg, confirmed)

        # ── FILE_SYSTEM
        if skill_name == "FILE_SYSTEM":
            if action == "read":
                return fs.read(arg)
            if action == "find":
                parts = arg.split()
                root  = parts[0] if len(parts) >= 2 else "."
                pat   = parts[-1]
                return "\n".join(fs.find(root, pat))
            if action == "grep":
                parts = arg.split()
                pat  = parts[0]
                root = parts[1] if len(parts) > 1 else "."
                hits = fs.grep(root, pat)
                return "\n".join(f"{h['file']}:{h['line']}: {h['text']}" for h in hits[:50])

        # ── PROCESS_CONTROL
        if skill_name == "PROCESS_CONTROL":
            if action == "list":
                procs = process_ctrl.list_processes()[:20]
                lines = [f"{p.pid:>7}  {p.cpu:>5.1f}%  {p.mem_mb:>7.1f}M  {p.name}" for p in procs]
                return "    PID    CPU      MEM  NAME\n" + "\n".join(lines)
            if action == "summary":
                return self._system_status()

        # ── NETWORK
        if skill_name == "NETWORK":
            if action == "ping":
                r = net.ping(arg, count=3)
                return r.stdout or r.stderr
            if action == "curl":
                r = net.curl(arg)
                return r.stdout[:2000] or r.stderr

        # ── PACKAGE_MANAGEMENT
        if skill_name == "PACKAGE_MANAGEMENT":
            if action == "update":
                r = pkg.update(confirmed=confirmed)
                return r.stdout or r.stderr
            if action == "install":
                r = pkg.install(arg, confirmed=confirmed)
                return r.stdout or r.stderr
            if action == "remove":
                r = pkg.remove(arg, confirmed=confirmed)
                return r.stdout or r.stderr

        # ── GIT passthrough
        if skill_name == "GIT_OPERATIONS":
            if action == "clone":
                r = git.clone(arg)
            else:
                r = executor.run(f"git {arg}")
            return r.stdout or r.stderr

        # ── DOCKER passthrough
        if skill_name == "DOCKER_CONTROL":
            r = executor.run(f"docker {arg}")
            return r.stdout or r.stderr

        # ── PYTHON_EXECUTION
        if skill_name == "PYTHON_EXECUTION":
            r = py.run_file(arg)
            return r.stdout or r.stderr

        return f"[INFO] Dispatched {skill_name}/{action} — no output handler yet."

    def _run_shell(self, command: str, confirmed: bool) -> str:
        r = executor.run(command, confirmed=confirmed)
        out = ""
        if r.returncode == -1:          # PermissionDenied path
            return f"[BLOCKED] {r.stderr}"
        if r.returncode == -2:          # ApprovalRequired path
            return f"[APPROVAL REQUIRED] {r.stderr}"
        if r.stdout:
            out += r.stdout
        if r.stderr:
            out += ("\n" if out else "") + r.stderr
        if r.timed_out:
            out += "\n[TIMEOUT]"
        if not r.success and not out:
            out = f"[rc={r.returncode}]"
        return out.strip()

    # ────────────────────────────── meta responses
    def _help(self) -> str:
        return (
            "Hermes Linux Super Agent — available commands:\n"
            "  <shell command>         — run any shell command\n"
            "  install <pkg>           — install apt package\n"
            "  remove <pkg>            — remove apt package\n"
            "  update system           — apt-get update\n"
            "  read file <path>        — read file contents\n"
            "  find files <root> <pat> — recursive file search\n"
            "  grep <pat> [<root>]     — search file contents\n"
            "  list processes          — show top processes\n"
            "  system status           — CPU/RAM/disk snapshot\n"
            "  ping <host>             — network ping\n"
            "  curl <url>              — HTTP request\n"
            "  git <subcmd>            — git passthrough\n"
            "  docker <subcmd>         — docker passthrough\n"
            "  python <file>           — run Python file\n"
            "  memory                  — show memory stats\n"
            "  agents                  — list active agents\n"
            "  status                  — system status\n"
        )

    def _memory_info(self) -> str:
        lt = self.long_mem.stats()
        st_len = len(self.short_mem)
        return f"Short-term: {st_len} entries\nLong-term: {lt}"

    def _agents_info(self) -> str:
        agents = self.factory.list_agents()
        if not agents:
            return "No agents deployed yet."
        lines = [f"  {a['id']}  {a['name']:20s}  {a['state']:10s}  {a['role']}" for a in agents]
        return "ID       NAME                 STATE       ROLE\n" + "\n".join(lines)

    def _system_status(self) -> str:
        s = process_ctrl.system_summary()
        return (
            f"CPU:   {s['cpu_percent']}%\n"
            f"RAM:   {s['mem_used_pct']}% of {s['mem_total_gb']} GB\n"
            f"Disk:  {s['disk_used_pct']}% of {s['disk_total_gb']} GB\n"
            f"Load:  {s['load_avg']}"
        )

    def _setup_bus(self) -> None:
        def _on_error(event):
            logger.error("Bus error event: %s", event.payload)
        bus.subscribe("agent.error", _on_error)


# Module-level singleton
orchestrator = Orchestrator()
