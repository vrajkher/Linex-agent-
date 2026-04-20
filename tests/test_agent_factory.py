import pytest
from hermes.agent_factory import AgentFactory, AgentState


@pytest.fixture
def factory():
    return AgentFactory()


class TestAgentFactory:

    def test_create_agent(self, factory):
        agent = factory.create(
            name="test-agent",
            role="echo task",
            skills=["SHELL_EXECUTION"],
            task_fn=lambda skills, msg: f"echo: {msg}",
            task_args={"msg": "hello"},
        )
        assert agent.name == "test-agent"
        assert "SHELL_EXECUTION" in agent.skills

    def test_run_sync_success(self, factory):
        result = factory.build_and_run(
            name="adder",
            role="add two numbers",
            skills=[],
            task_fn=lambda skills, a, b: a + b,
            task_args={"a": 3, "b": 4},
        )
        assert result.state == AgentState.DONE
        assert result.output == 7

    def test_run_sync_failure_retries(self, factory):
        calls = {"n": 0}

        def flaky(skills):
            calls["n"] += 1
            if calls["n"] < 3:
                raise ValueError("not yet")
            return "ok"

        result = factory.build_and_run(
            name="flaky", role="flaky task", skills=[],
            task_fn=flaky, task_args={},
        )
        assert result.state == AgentState.DONE
        assert result.output == "ok"
        assert calls["n"] == 3

    def test_run_sync_all_fail(self, factory):
        result = factory.build_and_run(
            name="broken", role="always fails", skills=[],
            task_fn=lambda skills: (_ for _ in ()).throw(RuntimeError("boom")),
            task_args={},
        )
        assert result.state == AgentState.FAILED
        assert "boom" in result.error

    def test_list_agents(self, factory):
        factory.create("a1", "r1", [], lambda skills: None, {})
        factory.create("a2", "r2", [], lambda skills: None, {})
        agents = factory.list_agents()
        assert len(agents) == 2
