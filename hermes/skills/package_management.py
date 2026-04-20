"""
SKILL: PACKAGE_MANAGEMENT — apt/dpkg install, remove, update, query.
"""

import logging
from typing import Optional

from hermes.skills.shell_execution import executor, ShellResult

logger = logging.getLogger("hermes.skills.pkg")


class PackageManager:

    def _run(self, cmd: str, confirmed: bool = False) -> ShellResult:
        env = {"DEBIAN_FRONTEND": "noninteractive"}
        return executor.run(cmd, confirmed=confirmed, env={**__import__("os").environ, **env})

    def install(self, *packages: str, confirmed: bool = False) -> ShellResult:
        pkgs = " ".join(packages)
        logger.info("Installing: %s", pkgs)
        return self._run(f"sudo apt-get install -y {pkgs}", confirmed=confirmed)

    def remove(self, *packages: str, confirmed: bool = False) -> ShellResult:
        pkgs = " ".join(packages)
        logger.warning("Removing: %s", pkgs)
        return self._run(f"sudo apt-get remove -y {pkgs}", confirmed=confirmed)

    def purge(self, *packages: str, confirmed: bool = False) -> ShellResult:
        pkgs = " ".join(packages)
        return self._run(f"sudo apt-get purge -y {pkgs}", confirmed=confirmed)

    def update(self, confirmed: bool = False) -> ShellResult:
        return self._run("sudo apt-get update -y", confirmed=confirmed)

    def upgrade(self, confirmed: bool = False) -> ShellResult:
        return self._run("sudo apt-get upgrade -y", confirmed=confirmed)

    def is_installed(self, package: str) -> bool:
        r = executor.run(f"dpkg -l {package} 2>/dev/null | grep '^ii'")
        return r.returncode == 0 and bool(r.stdout.strip())

    def list_installed(self) -> list[str]:
        r = executor.run("dpkg-query -W -f='${Package}\n'")
        return r.stdout.strip().splitlines() if r.success else []

    def search(self, query: str) -> list[str]:
        r = executor.run(f"apt-cache search {query}")
        return r.stdout.strip().splitlines() if r.success else []

    def show(self, package: str) -> str:
        r = executor.run(f"apt-cache show {package}")
        return r.stdout if r.success else r.stderr


pkg = PackageManager()
