"""
SKILL: PROCESS_CONTROL — start, stop, list, and monitor Linux processes.
"""

import logging
import os
import signal
import subprocess
from dataclasses import dataclass
from typing import Optional

import psutil

logger = logging.getLogger("hermes.skills.process")


@dataclass
class ProcessInfo:
    pid:     int
    name:    str
    status:  str
    cpu:     float
    mem_mb:  float
    cmdline: str


class ProcessControlSkill:

    def list_processes(self, filter_name: Optional[str] = None) -> list[ProcessInfo]:
        procs = []
        for p in psutil.process_iter(["pid", "name", "status", "cpu_percent",
                                       "memory_info", "cmdline"]):
            try:
                info = p.info
                name = info["name"] or ""
                if filter_name and filter_name.lower() not in name.lower():
                    continue
                mem_mb = (info["memory_info"].rss / 1024 / 1024) if info["memory_info"] else 0
                cmdline = " ".join(info["cmdline"] or [])
                procs.append(ProcessInfo(
                    pid=info["pid"], name=name, status=info["status"] or "",
                    cpu=info["cpu_percent"] or 0.0, mem_mb=round(mem_mb, 2),
                    cmdline=cmdline[:120],
                ))
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        return sorted(procs, key=lambda x: x.cpu, reverse=True)

    def find_by_name(self, name: str) -> list[ProcessInfo]:
        return self.list_processes(filter_name=name)

    def kill(self, pid: int, sig: int = signal.SIGTERM, confirmed: bool = False) -> bool:
        if not confirmed:
            raise PermissionError("Process kill requires confirmed=True")
        try:
            os.kill(pid, sig)
            logger.warning("Sent signal %d to PID %d", sig, pid)
            return True
        except ProcessLookupError:
            logger.warning("PID %d not found", pid)
            return False
        except PermissionError as e:
            logger.error("Permission denied killing PID %d: %s", pid, e)
            return False

    def kill_by_name(self, name: str, confirmed: bool = False) -> list[int]:
        killed = []
        for p in self.find_by_name(name):
            if self.kill(p.pid, confirmed=confirmed):
                killed.append(p.pid)
        return killed

    def start(self, command: str, detach: bool = True) -> int:
        """Start a new process, return its PID."""
        if detach:
            proc = subprocess.Popen(
                command, shell=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        else:
            proc = subprocess.Popen(command, shell=True)
        logger.info("Started '%s' with PID %d", command, proc.pid)
        return proc.pid

    def is_running(self, pid: int) -> bool:
        return psutil.pid_exists(pid)

    def system_summary(self) -> dict:
        """Return top-level system resource snapshot."""
        vm   = psutil.virtual_memory()
        cpu  = psutil.cpu_percent(interval=0.5)
        disk = psutil.disk_usage("/")
        return {
            "cpu_percent":    cpu,
            "mem_total_gb":   round(vm.total / 1e9, 2),
            "mem_used_pct":   vm.percent,
            "disk_total_gb":  round(disk.total / 1e9, 2),
            "disk_used_pct":  disk.percent,
            "load_avg":       os.getloadavg(),
        }


process_ctrl = ProcessControlSkill()
