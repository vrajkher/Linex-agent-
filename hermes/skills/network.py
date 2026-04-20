"""
SKILL: NETWORK — curl, wget, SSH, port scanning, connectivity checks.
"""

import logging
import socket
from typing import Optional

from hermes.skills.shell_execution import executor, ShellResult

logger = logging.getLogger("hermes.skills.network")


class NetworkSkill:

    def curl(self, url: str, method: str = "GET", headers: Optional[dict] = None,
             data: Optional[str] = None, timeout: int = 15) -> ShellResult:
        cmd = f"curl -s -S -L --max-time {timeout} -X {method}"
        if headers:
            for k, v in headers.items():
                cmd += f" -H '{k}: {v}'"
        if data:
            cmd += f" --data '{data}'"
        cmd += f" '{url}'"
        return executor.run(cmd)

    def wget(self, url: str, dest: str = ".", timeout: int = 30) -> ShellResult:
        return executor.run(f"wget -q --timeout={timeout} -P '{dest}' '{url}'")

    def ping(self, host: str, count: int = 4) -> ShellResult:
        return executor.run(f"ping -c {count} {host}")

    def dns_lookup(self, host: str) -> ShellResult:
        return executor.run(f"dig +short {host} || nslookup {host}")

    def port_open(self, host: str, port: int, timeout: float = 3.0) -> bool:
        """Check if a TCP port is reachable."""
        try:
            with socket.create_connection((host, port), timeout=timeout):
                return True
        except OSError:
            return False

    def scan_ports(self, host: str, ports: list[int]) -> dict[int, bool]:
        return {p: self.port_open(host, p) for p in ports}

    def ssh_run(self, host: str, command: str, user: str = "",
                key: Optional[str] = None, port: int = 22) -> ShellResult:
        user_at = f"{user}@" if user else ""
        key_flag = f"-i {key}" if key else ""
        cmd = (f"ssh -o StrictHostKeyChecking=no -p {port} {key_flag} "
               f"{user_at}{host} '{command}'")
        return executor.run(cmd)

    def scp_upload(self, local: str, remote: str, host: str,
                   user: str = "", port: int = 22) -> ShellResult:
        user_at = f"{user}@" if user else ""
        cmd = f"scp -P {port} '{local}' '{user_at}{host}:{remote}'"
        return executor.run(cmd)

    def interfaces(self) -> ShellResult:
        return executor.run("ip addr show")

    def routes(self) -> ShellResult:
        return executor.run("ip route show")

    def connections(self, filter_state: str = "") -> ShellResult:
        cmd = "ss -tunp"
        if filter_state:
            cmd += f" state {filter_state}"
        return executor.run(cmd)


net = NetworkSkill()
