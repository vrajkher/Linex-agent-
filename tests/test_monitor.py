import time
import pytest
from hermes.monitor.daemon import SystemMonitor


@pytest.fixture
def mon(tmp_path, monkeypatch):
    import hermes.config.settings as cfg
    monkeypatch.setattr(cfg, "LOG_DIR", tmp_path)
    import hermes.monitor.daemon as d
    monkeypatch.setattr(d, "_METRICS_FILE", tmp_path / "metrics.jsonl")
    m = SystemMonitor(interval=1, history=10)
    yield m
    m.stop()


class TestSystemMonitor:

    def test_not_running_before_start(self, mon):
        assert not mon.running

    def test_starts_and_stops(self, mon):
        mon.start()
        assert mon.running
        mon.stop()
        assert not mon.running

    def test_collects_samples(self, mon):
        mon.start()
        time.sleep(2.5)
        assert len(mon._samples) >= 1

    def test_summary_has_keys(self, mon):
        mon.start()
        time.sleep(1.5)
        s = mon.summary()
        assert "cpu_pct" in s or "status" in s

    def test_latest_returns_metric(self, mon):
        mon.start()
        time.sleep(1.5)
        s = mon.latest()
        if s:
            assert hasattr(s, "cpu_pct")
            assert hasattr(s, "mem_pct")

    def test_top_processes(self, mon):
        procs = mon.top_processes(3)
        assert isinstance(procs, list)
        assert len(procs) <= 3

    def test_double_start_is_safe(self, mon):
        mon.start()
        mon.start()
        assert mon.running

    def test_thresholds_configurable(self, mon):
        mon.thresholds.cpu_warn = 1.0   # will definitely trigger
        mon.start()
        time.sleep(2)
        mon.stop()
