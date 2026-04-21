import json
import pytest
from datetime import datetime
from hermes.self_evolution.analyzer import SelfEvolutionAnalyzer


@pytest.fixture
def ev(tmp_path):
    a = SelfEvolutionAnalyzer(log_dir=tmp_path, db_dir=tmp_path)
    return a


class TestSelfEvolutionAnalyzer:

    def test_record_success(self, ev):
        ev.record_execution("SHELL_EXECUTION", "ls -la", True, 120.5)
        assert ev.stats.call_counts["SHELL_EXECUTION"] == 1
        assert ev.stats.fail_counts["SHELL_EXECUTION"] == 0

    def test_record_failure(self, ev):
        ev.record_execution("NETWORK", "curl bad-url", False, 5000, error="connection refused")
        assert ev.stats.fail_counts["NETWORK"] == 1

    def test_failure_rate(self, ev):
        ev.record_execution("GIT_OPERATIONS", "git push", True, 200)
        ev.record_execution("GIT_OPERATIONS", "git push", False, 200, error="auth failed")
        assert ev.stats.failure_rate("GIT_OPERATIONS") == pytest.approx(0.5)

    def test_avg_time(self, ev):
        ev.record_execution("FILE_SYSTEM", "read", True, 100)
        ev.record_execution("FILE_SYSTEM", "write", True, 200)
        assert ev.stats.avg_time("FILE_SYSTEM") == pytest.approx(150)

    def test_analyze_empty(self, ev):
        report = ev.analyze(since_hours=1)
        assert "No execution history" in report

    def test_analyze_with_data(self, ev):
        for i in range(5):
            ev.record_execution(
                "SHELL_EXECUTION", f"cmd {i}",
                success=(i % 2 == 0),
                duration_ms=100 + i * 50,
                error="" if i % 2 == 0 else "fail",
            )
        report = ev.analyze(since_hours=1)
        assert "SHELL_EXECUTION" in report
        assert "Recommendations" in report

    def test_analyze_slow_commands(self, ev):
        ev.record_execution("NETWORK", "long curl", True, 6000)
        report = ev.analyze(since_hours=1)
        assert "Slow Executions" in report or "slow" in report.lower()

    def test_leaderboard_empty(self, ev):
        result = ev.skill_leaderboard()
        assert "No in-session data" in result

    def test_leaderboard_with_data(self, ev):
        ev.record_execution("FILE_SYSTEM", "read", True, 50)
        ev.record_execution("NETWORK", "ping", True, 300)
        result = ev.skill_leaderboard()
        assert "FILE_SYSTEM" in result
        assert "NETWORK" in result

    def test_persistence_to_disk(self, ev):
        ev.record_execution("DOCKER_CONTROL", "docker ps", True, 80)
        records = json.loads(ev._evolution_log.read_text().splitlines()[-1])
        assert records["skill"] == "DOCKER_CONTROL"

    def test_recommendations_generated(self, ev):
        for _ in range(4):
            ev.record_execution("PKG", "apt install", False, 100, error="404")
        report = ev.analyze(since_hours=1)
        assert "Recommendations" in report
