"""
Hermes Linux Super Agent — Global Configuration
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
LOG_DIR  = BASE_DIR / "logs"
DB_DIR   = BASE_DIR / "data"

LOG_DIR.mkdir(parents=True, exist_ok=True)
DB_DIR.mkdir(parents=True, exist_ok=True)

AGENT_RETRY_LIMIT   = 3
EXECUTION_TIMEOUT   = 30        # seconds per shell command
MAX_OUTPUT_LINES    = 500
MEMORY_MAX_ENTRIES  = 10_000

# Safety: commands that are always blocked
BLOCKED_PATTERNS = [
    r"rm\s+-[rRf]*f?\s+/(?:\s|$)",
    r":\(\)\{.*\}",             # fork bomb
    r"mkfs\.",
    r"dd\s+.*of=/dev/[sh]d",
    r"chmod\s+777\s+/",
    r"shutdown",
    r"reboot",
    r"halt",
    r"poweroff",
    r"init\s+0",
    r">\s*/dev/sda",
]

ROOT_REQUIRE_APPROVAL = True
SANDBOX_UNKNOWN       = True

ANTHROPIC_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-6")
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_KEY", "")
