"""
SKILL: SHELL_EXECUTION — execute bash commands with timeout, output capture, safety gating.
"""

import logging
import subprocess
import threading
from dataclasses import dataclass
from typing import Optional

from hermes.config.settings import EXECUTION_TIMEOUT, MAX_OUTPUT_LINES
from hermes.safety import check_command, PermissionDenied, ApprovalRequired

logger = logging.getLogger("hermes.skills.shell")


@dataclass
class ShellResult:
    command:    str
    returncode: int
    stdout:     str
    stderr:     str
    timed_out:  bool = False

    @property
    def success(self) -> bool:
        return self.returncode == 0 and not self.timed_out

    def __str__(self) -> str:
        status = "OK" if self.success else f"FAIL(rc={self.returncode})"
        if self.timed_out:
            status = "TIMEOUT"
        return f"[{status}] {self.command!r}\n{self.stdout or ''}{self.stderr or ''}"


class ShellExecutor:

    def run(
        self,
        command: str,
        timeout: int = EXECUTION_TIMEOUT,
        confirmed: bool = False,
        shell: bool = True,
        env: Optional[dict] = None,
        cwd: Optional[str] = None,
    ) -> ShellResult:
        try:
            check_command(command, confirmed=confirmed)
        except PermissionDenied as exc:
            logger.warning("Blocked: %s", exc)
            return ShellResult(command=command, returncode=-1, stdout="", stderr=str(exc))
        except ApprovalRequired as exc:
            logger.warning("Approval required: %s", exc)
            return ShellResult(command=command, returncode=-2, stdout="", stderr=str(exc))

        logger.info("Executing: %s", command[:200])
        try:
            proc = subprocess.run(
                command,
                shell=shell,
                capture_output=True,
                text=True,
                timeout=timeout,
                env=env,
                cwd=cwd,
            )
            stdout = self._truncate(proc.stdout)
            stderr = self._truncate(proc.stderr)
            result = ShellResult(command, proc.returncode, stdout, stderr)
        except subprocess.TimeoutExpired:
            result = ShellResult(command, -3, "", f"Timed out after {timeout}s", timed_out=True)

        logger.debug("Result: %s", result)
        return result

    def run_script(self, script: str, interpreter: str = "bash", **kwargs) -> ShellResult:
        """Write script to temp file and execute."""
        import tempfile, os
        with tempfile.NamedTemporaryFile(suffix=".sh", mode="w", delete=False) as f:
            f.write(script)
            path = f.name
        os.chmod(path, 0o700)
        try:
            return self.run(f"{interpreter} {path}", **kwargs)
        finally:
            os.unlink(path)

    @staticmethod
    def _truncate(text: str) -> str:
        lines = text.splitlines()
        if len(lines) > MAX_OUTPUT_LINES:
            dropped = len(lines) - MAX_OUTPUT_LINES
            lines = lines[:MAX_OUTPUT_LINES]
            lines.append(f"... [{dropped} lines truncated]")
        return "\n".join(lines)


executor = ShellExecutor()
