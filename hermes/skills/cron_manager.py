"""
SKILL: CRON_MANAGER — add, list, and remove cron jobs via crontab.
"""

import logging
import re
from hermes.skills.shell_execution import executor

logger = logging.getLogger("hermes.skills.cron")

_TAG = "# hermes"


class CronManager:

    def add(self, schedule: str, command: str, job_id: str = "hermes") -> str:
        """Add a cron job. Idempotent — replaces existing entry with same job_id."""
        self.remove(job_id)                       # clean old entry first
        entry = f"{schedule} {command} {_TAG}:{job_id}"
        r = executor.run(f'(crontab -l 2>/dev/null; echo "{entry}") | crontab -')
        if r.success:
            logger.info("Cron added [%s]: %s %s", job_id, schedule, command)
            return f"Scheduled [{job_id}]: {schedule} {command}"
        return f"[ERROR] {r.stderr}"

    def remove(self, job_id: str = "hermes") -> str:
        """Remove cron entries tagged with job_id."""
        tag = f"{_TAG}:{job_id}"
        r = executor.run(
            f"crontab -l 2>/dev/null | grep -v '{tag}' | crontab -"
        )
        if r.returncode in (0, 1):               # rc=1 means empty crontab (ok)
            logger.info("Cron removed [%s]", job_id)
            return f"Removed cron job [{job_id}]"
        return f"[ERROR] {r.stderr}"

    def list_jobs(self) -> str:
        """List all cron entries tagged by hermes."""
        r = executor.run(f"crontab -l 2>/dev/null | grep '{_TAG}' || true")
        if not r.stdout.strip():
            return "No Hermes cron jobs scheduled."
        return r.stdout.strip()

    def list_all(self) -> str:
        """List entire crontab."""
        r = executor.run("crontab -l 2>/dev/null || echo '(empty)'")
        return r.stdout.strip()

    def validate_schedule(self, schedule: str) -> bool:
        """Basic 5-field cron schedule validation (supports */N step syntax)."""
        parts = schedule.strip().split()
        if len(parts) != 5:
            return False
        # Matches: *, */N, N, N-M, N,M, N-M/S, and combinations
        field_re = re.compile(r'^(\*\/\d+|\*|(\d+(-\d+)?(,\d+(-\d+)?)*)(\/\d+)?)$')
        return all(field_re.match(p) for p in parts)


cron = CronManager()
