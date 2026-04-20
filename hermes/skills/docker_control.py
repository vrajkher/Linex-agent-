"""
SKILL: DOCKER_CONTROL — build, run, stop, inspect containers and images.
"""

import logging
from typing import Optional

from hermes.skills.shell_execution import executor, ShellResult

logger = logging.getLogger("hermes.skills.docker")


class DockerSkill:

    def _run(self, cmd: str) -> ShellResult:
        return executor.run(cmd)

    # ------------------------------------------------------------------ build
    def build(self, tag: str, context: str = ".", dockerfile: Optional[str] = None,
              build_args: Optional[dict] = None) -> ShellResult:
        df_flag = f"-f {dockerfile}" if dockerfile else ""
        args = ""
        if build_args:
            args = " ".join(f"--build-arg {k}={v}" for k, v in build_args.items())
        cmd = f"docker build {df_flag} {args} -t {tag} {context}"
        logger.info("Building image: %s", tag)
        return self._run(cmd)

    # ------------------------------------------------------------------ run
    def run(self, image: str, name: Optional[str] = None, ports: Optional[dict] = None,
            volumes: Optional[dict] = None, env: Optional[dict] = None,
            command: str = "", detach: bool = True) -> ShellResult:
        flags = "-d" if detach else "--rm"
        name_flag = f"--name {name}" if name else ""
        port_flags = " ".join(f"-p {h}:{c}" for h, c in (ports or {}).items())
        vol_flags = " ".join(f"-v {h}:{c}" for h, c in (volumes or {}).items())
        env_flags = " ".join(f"-e {k}={v}" for k, v in (env or {}).items())
        cmd = f"docker run {flags} {name_flag} {port_flags} {vol_flags} {env_flags} {image} {command}"
        return self._run(cmd.strip())

    # ------------------------------------------------------------------ manage
    def stop(self, container: str, timeout: int = 10) -> ShellResult:
        return self._run(f"docker stop -t {timeout} {container}")

    def remove(self, container: str, force: bool = False) -> ShellResult:
        f_flag = "-f" if force else ""
        return self._run(f"docker rm {f_flag} {container}")

    def logs(self, container: str, tail: int = 100, follow: bool = False) -> ShellResult:
        f_flag = "-f" if follow else ""
        return self._run(f"docker logs {f_flag} --tail={tail} {container}")

    def exec(self, container: str, command: str) -> ShellResult:
        return self._run(f"docker exec {container} {command}")

    def inspect(self, target: str) -> ShellResult:
        return self._run(f"docker inspect {target}")

    # ------------------------------------------------------------------ list
    def ps(self, all: bool = False) -> ShellResult:
        flag = "-a" if all else ""
        return self._run(f"docker ps {flag} --format '{{{{.Names}}}}\\t{{{{.Image}}}}\\t{{{{.Status}}}}'")

    def images(self) -> ShellResult:
        return self._run("docker images --format '{{.Repository}}:{{.Tag}}\\t{{.Size}}'")

    # ------------------------------------------------------------------ compose
    def compose_up(self, file: str = "docker-compose.yml", detach: bool = True) -> ShellResult:
        d_flag = "-d" if detach else ""
        return self._run(f"docker compose -f {file} up {d_flag}")

    def compose_down(self, file: str = "docker-compose.yml") -> ShellResult:
        return self._run(f"docker compose -f {file} down")

    def is_running(self, container: str) -> bool:
        r = self._run(f"docker ps -q -f name=^{container}$")
        return r.success and bool(r.stdout.strip())


docker = DockerSkill()
