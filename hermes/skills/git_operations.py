"""
SKILL: GIT_OPERATIONS — clone, commit, push, pull, branch, status, log.
"""

import logging
from pathlib import Path
from typing import Optional

from hermes.skills.shell_execution import executor, ShellResult

logger = logging.getLogger("hermes.skills.git")


class GitSkill:

    def _run(self, cmd: str, cwd: Optional[str] = None) -> ShellResult:
        return executor.run(cmd, cwd=cwd)

    def clone(self, url: str, dest: Optional[str] = None, depth: Optional[int] = None) -> ShellResult:
        depth_flag = f"--depth {depth}" if depth else ""
        dest_arg   = dest or ""
        return self._run(f"git clone {depth_flag} {url} {dest_arg}".strip())

    def status(self, repo: str = ".") -> ShellResult:
        return self._run("git status --porcelain", cwd=repo)

    def log(self, repo: str = ".", n: int = 20, oneline: bool = True) -> ShellResult:
        fmt = "--oneline" if oneline else "--pretty=format:'%h %an %s'"
        return self._run(f"git log {fmt} -n {n}", cwd=repo)

    def diff(self, repo: str = ".", staged: bool = False) -> ShellResult:
        flag = "--cached" if staged else ""
        return self._run(f"git diff {flag}", cwd=repo)

    def add(self, repo: str = ".", paths: str = ".") -> ShellResult:
        return self._run(f"git add {paths}", cwd=repo)

    def commit(self, message: str, repo: str = ".", add_all: bool = True) -> ShellResult:
        if add_all:
            self.add(repo)
        safe_msg = message.replace("'", r"'\''")
        return self._run(f"git commit -m '{safe_msg}'", cwd=repo)

    def push(self, repo: str = ".", remote: str = "origin",
             branch: Optional[str] = None) -> ShellResult:
        branch_arg = branch or ""
        return self._run(f"git push {remote} {branch_arg}".strip(), cwd=repo)

    def pull(self, repo: str = ".", remote: str = "origin",
             branch: Optional[str] = None) -> ShellResult:
        branch_arg = branch or ""
        return self._run(f"git pull {remote} {branch_arg}".strip(), cwd=repo)

    def checkout(self, branch: str, repo: str = ".", create: bool = False) -> ShellResult:
        b_flag = "-b" if create else ""
        return self._run(f"git checkout {b_flag} {branch}", cwd=repo)

    def branch(self, repo: str = ".", all: bool = False) -> ShellResult:
        flag = "-a" if all else ""
        return self._run(f"git branch {flag}", cwd=repo)

    def stash(self, repo: str = ".", pop: bool = False) -> ShellResult:
        action = "pop" if pop else "push"
        return self._run(f"git stash {action}", cwd=repo)

    def tag(self, name: str, message: str = "", repo: str = ".") -> ShellResult:
        if message:
            return self._run(f"git tag -a {name} -m '{message}'", cwd=repo)
        return self._run(f"git tag {name}", cwd=repo)

    def init(self, path: str = ".") -> ShellResult:
        return self._run(f"git init {path}")


git = GitSkill()
