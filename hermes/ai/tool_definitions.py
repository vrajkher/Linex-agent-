"""
Claude tool schemas — every Hermes skill exposed as a Claude API tool.
These are passed to the Anthropic client so Claude can decide which to invoke.
"""

TOOLS: list[dict] = [
    {
        "name": "run_shell",
        "description": (
            "Execute a bash shell command on the Linux system. "
            "Use for any system operation not covered by a more specific tool. "
            "Returns stdout, stderr, and exit code."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": "The shell command to execute",
                },
                "timeout": {
                    "type": "integer",
                    "description": "Timeout in seconds (default 30)",
                    "default": 30,
                },
            },
            "required": ["command"],
        },
    },
    {
        "name": "read_file",
        "description": "Read the contents of a file on disk.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Absolute or relative file path"},
            },
            "required": ["path"],
        },
    },
    {
        "name": "write_file",
        "description": "Write content to a file, creating parent directories as needed.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path":    {"type": "string", "description": "File path to write"},
                "content": {"type": "string", "description": "Content to write"},
            },
            "required": ["path", "content"],
        },
    },
    {
        "name": "find_files",
        "description": "Recursively search for files matching a glob pattern under a root directory.",
        "input_schema": {
            "type": "object",
            "properties": {
                "root":    {"type": "string", "description": "Root directory to search"},
                "pattern": {"type": "string", "description": "Glob pattern e.g. '*.py'"},
            },
            "required": ["root", "pattern"],
        },
    },
    {
        "name": "grep_files",
        "description": "Search file contents using a regex pattern. Returns file:line matches.",
        "input_schema": {
            "type": "object",
            "properties": {
                "root":    {"type": "string", "description": "Root directory to search"},
                "pattern": {"type": "string", "description": "Regex pattern to search for"},
                "glob":    {"type": "string", "description": "File glob filter e.g. '*.py'", "default": "**/*"},
            },
            "required": ["root", "pattern"],
        },
    },
    {
        "name": "list_processes",
        "description": "List running Linux processes, sorted by CPU usage. Optionally filter by name.",
        "input_schema": {
            "type": "object",
            "properties": {
                "filter_name": {
                    "type": "string",
                    "description": "Optional substring to filter process names",
                },
            },
        },
    },
    {
        "name": "kill_process",
        "description": "Kill a process by PID. Requires confirmed=true for safety.",
        "input_schema": {
            "type": "object",
            "properties": {
                "pid":       {"type": "integer", "description": "Process ID to kill"},
                "confirmed": {"type": "boolean", "description": "Must be true to execute"},
            },
            "required": ["pid", "confirmed"],
        },
    },
    {
        "name": "system_status",
        "description": "Get a snapshot of system resources: CPU, RAM, disk usage, load average.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "install_package",
        "description": "Install one or more apt/dpkg packages on the system.",
        "input_schema": {
            "type": "object",
            "properties": {
                "packages": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of package names to install",
                },
            },
            "required": ["packages"],
        },
    },
    {
        "name": "remove_package",
        "description": "Remove an installed apt package.",
        "input_schema": {
            "type": "object",
            "properties": {
                "packages": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of package names to remove",
                },
            },
            "required": ["packages"],
        },
    },
    {
        "name": "network_ping",
        "description": "Ping a hostname or IP address to check connectivity.",
        "input_schema": {
            "type": "object",
            "properties": {
                "host":  {"type": "string", "description": "Hostname or IP"},
                "count": {"type": "integer", "description": "Number of ping packets", "default": 4},
            },
            "required": ["host"],
        },
    },
    {
        "name": "http_request",
        "description": "Make an HTTP request using curl. Returns response body.",
        "input_schema": {
            "type": "object",
            "properties": {
                "url":    {"type": "string", "description": "URL to request"},
                "method": {"type": "string", "enum": ["GET", "POST", "PUT", "DELETE", "PATCH"], "default": "GET"},
                "data":   {"type": "string", "description": "Request body for POST/PUT"},
            },
            "required": ["url"],
        },
    },
    {
        "name": "git_command",
        "description": "Run a git subcommand (status, log, commit, push, pull, clone, branch, etc).",
        "input_schema": {
            "type": "object",
            "properties": {
                "subcommand": {"type": "string", "description": "Git subcommand and args e.g. 'log --oneline -5'"},
                "repo":       {"type": "string", "description": "Path to repo (default: current dir)", "default": "."},
            },
            "required": ["subcommand"],
        },
    },
    {
        "name": "docker_command",
        "description": "Run a docker subcommand (ps, images, run, stop, logs, build, exec, etc).",
        "input_schema": {
            "type": "object",
            "properties": {
                "subcommand": {"type": "string", "description": "Docker subcommand and args e.g. 'ps -a'"},
            },
            "required": ["subcommand"],
        },
    },
    {
        "name": "run_python",
        "description": "Execute a Python code snippet or file. Returns stdout/stderr.",
        "input_schema": {
            "type": "object",
            "properties": {
                "code": {"type": "string", "description": "Python code to execute as a string"},
                "file": {"type": "string", "description": "Path to a .py file to run (alternative to code)"},
            },
        },
    },
    {
        "name": "schedule_cron",
        "description": "Add, list, or remove cron jobs for task scheduling.",
        "input_schema": {
            "type": "object",
            "properties": {
                "action":   {"type": "string", "enum": ["add", "list", "remove"], "description": "Action to perform"},
                "schedule": {"type": "string", "description": "Cron schedule expression e.g. '0 * * * *'"},
                "command":  {"type": "string", "description": "Command to schedule (for add action)"},
                "job_id":   {"type": "string", "description": "Identifier comment for add/remove"},
            },
            "required": ["action"],
        },
    },
    {
        "name": "memory_search",
        "description": "Search the agent's long-term memory for past commands and results.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Keyword query to search past memory"},
            },
            "required": ["query"],
        },
    },
]

# Fast lookup by name
TOOL_MAP: dict[str, dict] = {t["name"]: t for t in TOOLS}
