"""
Safety & Permission Layer — blocks dangerous commands, enforces approval flows.
"""

import re
import shlex
import logging
from typing import Optional
from hermes.config.settings import BLOCKED_PATTERNS, ROOT_REQUIRE_APPROVAL, SANDBOX_UNKNOWN

logger = logging.getLogger("hermes.safety")


class PermissionDenied(Exception):
    pass


class ApprovalRequired(Exception):
    def __init__(self, command: str, reason: str):
        self.command = command
        self.reason = reason
        super().__init__(f"Approval required: {reason} | cmd={command}")


class PermissionManager:

    _compiled = [re.compile(p, re.IGNORECASE) for p in BLOCKED_PATTERNS]

    def check(self, command: str, force: bool = False) -> None:
        """
        Raises PermissionDenied or ApprovalRequired if the command is unsafe.
        Set force=True only when the user has explicitly confirmed.
        """
        for pattern in self._compiled:
            if pattern.search(command):
                raise PermissionDenied(
                    f"Blocked: command matches safety rule '{pattern.pattern}'\n"
                    f"  cmd: {command}"
                )

        if ROOT_REQUIRE_APPROVAL and not force:
            if self._requires_root(command):
                raise ApprovalRequired(command, "root/sudo operation detected")

    def _requires_root(self, command: str) -> bool:
        try:
            tokens = shlex.split(command)
        except ValueError:
            return False
        return bool(tokens) and tokens[0] in ("sudo", "su", "doas")

    def assert_allowed(self, command: str, confirmed: bool = False) -> None:
        """Convenience: raises on disallowed, silent on success."""
        self.check(command, force=confirmed)
        logger.debug("Allowed: %s", command[:120])


_manager = PermissionManager()


def check_command(command: str, confirmed: bool = False) -> None:
    _manager.assert_allowed(command, confirmed)
