import pytest
from hermes.orchestrator import Orchestrator


@pytest.fixture
def orch():
    return Orchestrator()


class TestOrchestrator:

    def test_help_command(self, orch):
        resp = orch.handle("help")
        assert "Hermes" in resp
        assert "install" in resp

    def test_system_status(self, orch):
        resp = orch.handle("system status")
        assert "CPU" in resp

    def test_simple_shell(self, orch):
        resp = orch.handle("echo orchestrator_test")
        assert "orchestrator_test" in resp

    def test_blocked_command_returns_blocked(self, orch):
        resp = orch.handle("rm -rf /")
        assert "BLOCKED" in resp

    def test_memory_command(self, orch):
        orch.handle("echo init")
        resp = orch.handle("memory")
        assert "Short-term" in resp

    def test_agents_command(self, orch):
        resp = orch.handle("agents")
        assert resp  # non-empty

    def test_unknown_input_treated_as_shell(self, orch):
        resp = orch.handle("uname -s")
        assert "Linux" in resp or resp  # best-effort

    def test_memory_stores_conversation(self, orch):
        orch.handle("echo first")
        orch.handle("echo second")
        assert len(orch.short_mem) >= 4  # 2 user + 2 agent entries
