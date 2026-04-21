"""
AI Engine — uses Claude API with tool_use to power intelligent orchestration.
Claude receives the user's natural-language request, chooses which Hermes
skill tools to invoke, receives their results, and synthesises a final answer.
"""

import json
import logging
import os
from typing import Any, Optional

from hermes.ai.tool_definitions import TOOLS
from hermes.config.settings import ANTHROPIC_MODEL

logger = logging.getLogger("hermes.ai")

try:
    import anthropic
    _ANTHROPIC_AVAILABLE = True
except ImportError:
    _ANTHROPIC_AVAILABLE = False
    logger.warning("anthropic package not installed — AI engine disabled")


class AIEngine:
    """
    Wraps the Anthropic Messages API.
    Exposes a single `think()` method that runs the agentic tool-use loop
    until Claude emits a stop_reason of 'end_turn'.
    """

    MAX_TOOL_ROUNDS = 8

    def __init__(self, tool_executor: "ToolExecutor"):
        self._executor = tool_executor
        self._client: Optional[Any] = None
        self._available = _ANTHROPIC_AVAILABLE and bool(
            os.environ.get("ANTHROPIC_KEY") or os.environ.get("ANTHROPIC_API_KEY")
        )
        if self._available:
            key = os.environ.get("ANTHROPIC_KEY") or os.environ.get("ANTHROPIC_API_KEY")
            self._client = anthropic.Anthropic(api_key=key)
            logger.info("AI engine ready (model=%s)", ANTHROPIC_MODEL)
        else:
            logger.info("AI engine offline — set ANTHROPIC_KEY to enable")

    @property
    def available(self) -> bool:
        return self._available

    def think(self, user_message: str, context: list[dict] | None = None) -> str:
        """
        Run the full Claude tool-use loop for a user request.
        Returns the final text response.
        """
        if not self._available:
            return ""

        system = (
            "You are Hermes, an autonomous Linux Super Agent. "
            "You have direct access to the host system through tools. "
            "Always use the most specific tool available. "
            "Be concise, accurate, and safe — never run destructive commands. "
            "When you have enough information, synthesise a clear final answer."
        )

        messages = list(context or [])
        messages.append({"role": "user", "content": user_message})

        for round_num in range(self.MAX_TOOL_ROUNDS):
            response = self._client.messages.create(
                model=ANTHROPIC_MODEL,
                max_tokens=4096,
                system=system,
                tools=TOOLS,
                messages=messages,
            )

            # Append assistant message (may contain text + tool_use blocks)
            messages.append({"role": "assistant", "content": response.content})

            if response.stop_reason == "end_turn":
                return self._extract_text(response.content)

            if response.stop_reason != "tool_use":
                break

            # Execute all requested tool calls
            tool_results = []
            for block in response.content:
                if block.type != "tool_use":
                    continue
                logger.info("AI → tool call: %s(%s)", block.name, json.dumps(block.input)[:120])
                result = self._executor.execute(block.name, block.input)
                logger.debug("Tool result (%s): %s", block.name, str(result)[:200])
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": str(result)[:8000],
                })

            messages.append({"role": "user", "content": tool_results})

        return self._extract_text(response.content) if "response" in dir() else "[AI loop exhausted]"

    @staticmethod
    def _extract_text(content: list) -> str:
        parts = [b.text for b in content if hasattr(b, "text") and b.text]
        return "\n".join(parts).strip() or "[No text response]"


class ToolExecutor:
    """
    Bridges Claude's tool_use calls to the actual Hermes skill objects.
    """

    def __init__(self):
        # Import lazily to avoid circular deps at module load
        from hermes.skills import executor as shell, fs, process_ctrl, net, git, docker, py, pkg
        from hermes.skills.cron_manager import cron

        self._shell        = shell
        self._fs           = fs
        self._process      = process_ctrl
        self._net          = net
        self._git          = git
        self._docker       = docker
        self._py           = py
        self._pkg          = pkg
        self._cron         = cron
        self._long_mem: Optional[Any] = None  # injected by orchestrator

    def set_memory(self, long_mem) -> None:
        self._long_mem = long_mem

    def execute(self, tool_name: str, inputs: dict) -> str:
        try:
            return self._dispatch(tool_name, inputs)
        except Exception as exc:
            logger.error("Tool %s failed: %s", tool_name, exc)
            return f"[ERROR] {tool_name}: {exc}"

    def _dispatch(self, name: str, inp: dict) -> str:
        # ── shell
        if name == "run_shell":
            r = self._shell.run(inp["command"], timeout=inp.get("timeout", 30))
            return (r.stdout + r.stderr).strip() or f"[rc={r.returncode}]"

        # ── file system
        if name == "read_file":
            return self._fs.read(inp["path"])
        if name == "write_file":
            self._fs.write(inp["path"], inp["content"])
            return f"Written: {inp['path']}"
        if name == "find_files":
            results = self._fs.find(inp["root"], inp["pattern"])
            return "\n".join(results) if results else "No matches"
        if name == "grep_files":
            hits = self._fs.grep(inp["root"], inp["pattern"], glob=inp.get("glob", "**/*"))
            return "\n".join(f"{h['file']}:{h['line']}: {h['text']}" for h in hits[:50]) or "No matches"

        # ── process
        if name == "list_processes":
            procs = self._process.list_processes(filter_name=inp.get("filter_name"))[:25]
            lines = [f"PID={p.pid} CPU={p.cpu}% MEM={p.mem_mb}MB NAME={p.name}" for p in procs]
            return "\n".join(lines)
        if name == "kill_process":
            ok = self._process.kill(inp["pid"], confirmed=inp.get("confirmed", False))
            return "Killed" if ok else "Failed"
        if name == "system_status":
            s = self._process.system_summary()
            return json.dumps(s, indent=2)

        # ── packages
        if name == "install_package":
            r = self._pkg.install(*inp["packages"], confirmed=True)
            return (r.stdout + r.stderr).strip()
        if name == "remove_package":
            r = self._pkg.remove(*inp["packages"], confirmed=True)
            return (r.stdout + r.stderr).strip()

        # ── network
        if name == "network_ping":
            r = self._net.ping(inp["host"], count=inp.get("count", 4))
            return (r.stdout + r.stderr).strip()
        if name == "http_request":
            r = self._net.curl(inp["url"], method=inp.get("method", "GET"),
                               data=inp.get("data"))
            return r.stdout[:4000] or r.stderr

        # ── git
        if name == "git_command":
            r = self._shell.run(f"git {inp['subcommand']}", cwd=inp.get("repo", "."))
            return (r.stdout + r.stderr).strip()

        # ── docker
        if name == "docker_command":
            r = self._shell.run(f"docker {inp['subcommand']}")
            return (r.stdout + r.stderr).strip()

        # ── python
        if name == "run_python":
            if "file" in inp and inp["file"]:
                r = self._py.run_file(inp["file"])
            else:
                r = self._py.run_code(inp.get("code", ""))
            return (r.stdout + r.stderr).strip()

        # ── cron
        if name == "schedule_cron":
            action = inp["action"]
            if action == "list":
                return self._cron.list_jobs()
            if action == "add":
                return self._cron.add(inp["schedule"], inp["command"],
                                       job_id=inp.get("job_id", "hermes"))
            if action == "remove":
                return self._cron.remove(job_id=inp.get("job_id", "hermes"))

        # ── memory
        if name == "memory_search":
            if self._long_mem:
                results = self._long_mem.search(inp["query"])
                return json.dumps(results[-10:], indent=2)
            return "Memory not available"

        return f"[Unknown tool: {name}]"
