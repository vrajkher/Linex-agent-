"""
SKILL: PYTHON_EXECUTION — run Python code strings/files, manage venvs, install packages.
"""

import logging
import sys
import tempfile
import os
from typing import Optional

from hermes.skills.shell_execution import executor, ShellResult

logger = logging.getLogger("hermes.skills.python")

PYTHON = sys.executable


class PythonSkill:

    def run_code(self, code: str, timeout: int = 30,
                 python: str = PYTHON) -> ShellResult:
        """Execute a Python code string in a subprocess."""
        with tempfile.NamedTemporaryFile(suffix=".py", mode="w", delete=False) as f:
            f.write(code)
            path = f.name
        try:
            return executor.run(f"{python} {path}", timeout=timeout)
        finally:
            os.unlink(path)

    def run_file(self, path: str, args: str = "",
                 python: str = PYTHON, timeout: int = 60) -> ShellResult:
        return executor.run(f"{python} {path} {args}".strip(), timeout=timeout)

    def install(self, *packages: str, upgrade: bool = False) -> ShellResult:
        up_flag = "--upgrade" if upgrade else ""
        pkgs = " ".join(packages)
        return executor.run(f"{PYTHON} -m pip install -q {up_flag} {pkgs}")

    def uninstall(self, *packages: str) -> ShellResult:
        pkgs = " ".join(packages)
        return executor.run(f"{PYTHON} -m pip uninstall -y {pkgs}")

    def list_packages(self) -> list[str]:
        r = executor.run(f"{PYTHON} -m pip list --format=columns")
        return r.stdout.strip().splitlines() if r.success else []

    def create_venv(self, path: str) -> ShellResult:
        return executor.run(f"{PYTHON} -m venv {path}")

    def version(self) -> str:
        r = executor.run(f"{PYTHON} --version")
        return r.stdout.strip() or r.stderr.strip()

    def check_syntax(self, code: str) -> ShellResult:
        return self.run_code(f"compile({code!r}, '<string>', 'exec')")


py = PythonSkill()
