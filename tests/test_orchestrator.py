import pytest
from hermes.orchestrator import Orchestrator


@pytest.fixture
def orch(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    o = Orchestrator()
    yield o
    try:
        o.monitor.stop()
    except Exception:
        pass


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

    def test_memory_search(self, orch):
        orch.handle("echo find-this-word-later")
        resp = orch.handle("memory search find-this-word")
        assert resp  # non-empty JSON

    def test_agents_command(self, orch):
        resp = orch.handle("agents")
        assert resp

    def test_unknown_input_treated_as_shell(self, orch):
        resp = orch.handle("uname -s")
        assert resp

    def test_monitor_command(self, orch):
        resp = orch.handle("monitor")
        assert resp

    def test_evolve_command(self, orch):
        resp = orch.handle("evolve")
        assert "Self-Evolution" in resp or "No execution history" in resp

    def test_leaderboard_command(self, orch):
        orch.handle("echo warm-up")
        resp = orch.handle("leaderboard")
        assert "Leaderboard" in resp or "session" in resp

    def test_memory_stores_conversation(self, orch):
        orch.handle("echo first")
        orch.handle("echo second")
        assert len(orch.short_mem) >= 4  # 2 user + 2 agent

    def test_execution_recording(self, orch):
        from hermes.self_evolution import analyzer
        before = sum(analyzer.stats.call_counts.values())
        orch.handle("echo recording-test")
        after = sum(analyzer.stats.call_counts.values())
        assert after > before

    def test_cron_list_via_orchestrator(self, orch):
        resp = orch.handle("cron list")
        assert resp  # non-empty

    def test_ai_offline_falls_to_regex(self, orch):
        assert not orch._ai.available
        resp = orch.handle("system status")
        assert "CPU" in resp
