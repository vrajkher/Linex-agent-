"""
Agent Factory — dynamically create and deploy specialized sub-agents.
Each agent has a role, skill set, and async execution capability.
"""

import logging
import threading
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Callable, Optional

from hermes.skills import REGISTRY

logger = logging.getLogger("hermes.factory")


class AgentState(Enum):
    IDLE    = auto()
    RUNNING = auto()
    DONE    = auto()
    FAILED  = auto()


@dataclass
class AgentResult:
    agent_id:   str
    task:       str
    output:     Any
    state:      AgentState
    error:      Optional[str] = None
    duration_s: float = 0.0


class SubAgent:
    """
    A specialized agent spawned by the factory.
    Wraps a callable task with retry logic and state tracking.
    """

    MAX_RETRIES = 3

    def __init__(self, name: str, role: str, skills: list[str],
                 task_fn: Callable, task_args: dict):
        self.id       = str(uuid.uuid4())[:8]
        self.name     = name
        self.role     = role
        self.skills   = {s: REGISTRY[s] for s in skills if s in REGISTRY}
        self._task_fn = task_fn
        self._args    = task_args
        self.state    = AgentState.IDLE
        self.result:  Optional[AgentResult] = None
        self._thread: Optional[threading.Thread] = None

    def run_sync(self) -> AgentResult:
        return self._execute()

    def run_async(self) -> threading.Thread:
        self._thread = threading.Thread(target=self._execute, daemon=True)
        self._thread.start()
        return self._thread

    def wait(self, timeout: Optional[float] = None) -> AgentResult:
        if self._thread:
            self._thread.join(timeout=timeout)
        return self.result  # type: ignore

    def _execute(self) -> AgentResult:
        self.state = AgentState.RUNNING
        t0 = time.monotonic()
        last_error = None

        for attempt in range(1, self.MAX_RETRIES + 1):
            try:
                logger.info("[%s/%s] attempt %d/%d", self.name, self.id, attempt, self.MAX_RETRIES)
                output = self._task_fn(skills=self.skills, **self._args)
                duration = time.monotonic() - t0
                self.result = AgentResult(
                    agent_id=self.id, task=self.role,
                    output=output, state=AgentState.DONE,
                    duration_s=round(duration, 2),
                )
                self.state = AgentState.DONE
                logger.info("[%s] done in %.2fs", self.name, duration)
                return self.result
            except Exception as exc:
                last_error = exc
                logger.warning("[%s] attempt %d failed: %s", self.name, attempt, exc)
                if attempt < self.MAX_RETRIES:
                    time.sleep(2 ** (attempt - 1))

        duration = time.monotonic() - t0
        self.state  = AgentState.FAILED
        self.result = AgentResult(
            agent_id=self.id, task=self.role, output=None,
            state=AgentState.FAILED, error=str(last_error),
            duration_s=round(duration, 2),
        )
        logger.error("[%s] all retries exhausted: %s", self.name, last_error)
        return self.result


class AgentFactory:
    """Builds and tracks sub-agents."""

    def __init__(self):
        self._agents: dict[str, SubAgent] = {}

    def create(
        self,
        name: str,
        role: str,
        skills: list[str],
        task_fn: Callable,
        task_args: Optional[dict] = None,
    ) -> SubAgent:
        agent = SubAgent(
            name=name, role=role, skills=skills,
            task_fn=task_fn, task_args=task_args or {},
        )
        self._agents[agent.id] = agent
        logger.info("Created agent '%s' [%s] with skills: %s", name, agent.id, skills)
        return agent

    def deploy(self, agent: SubAgent, mode: str = "sync") -> AgentResult:
        """Deploy agent. mode='sync' blocks; mode='async' returns immediately."""
        if mode == "async":
            agent.run_async()
            return AgentResult(agent.id, agent.role, None, AgentState.RUNNING)
        return agent.run_sync()

    def get(self, agent_id: str) -> Optional[SubAgent]:
        return self._agents.get(agent_id)

    def list_agents(self) -> list[dict]:
        return [
            {"id": a.id, "name": a.name, "role": a.role, "state": a.state.name}
            for a in self._agents.values()
        ]

    def build_and_run(
        self, name: str, role: str, skills: list[str],
        task_fn: Callable, task_args: Optional[dict] = None,
        mode: str = "sync",
    ) -> AgentResult:
        agent = self.create(name, role, skills, task_fn, task_args)
        return self.deploy(agent, mode=mode)


factory = AgentFactory()
