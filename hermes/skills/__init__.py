"""Skill registry — exposes all skill singletons under one namespace."""

from .shell_execution   import executor,     ShellResult
from .file_system       import fs
from .process_control   import process_ctrl
from .package_management import pkg
from .network           import net
from .docker_control    import docker
from .git_operations    import git
from .python_execution  import py
from .cron_manager      import cron
from .ui_automation     import ui

REGISTRY = {
    "FILE_SYSTEM":        fs,
    "SHELL_EXECUTION":    executor,
    "PROCESS_CONTROL":    process_ctrl,
    "PACKAGE_MANAGEMENT": pkg,
    "NETWORK":            net,
    "DOCKER_CONTROL":     docker,
    "GIT_OPERATIONS":     git,
    "PYTHON_EXECUTION":   py,
    "CRON_MANAGER":       cron,
    "UI_AUTOMATION":      ui,
}

__all__ = [
    "executor", "ShellResult",
    "fs", "process_ctrl", "pkg",
    "net", "docker", "git", "py",
    "cron", "ui",
    "REGISTRY",
]
