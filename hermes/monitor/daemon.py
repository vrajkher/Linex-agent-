"""
System Monitor Daemon — background thread that samples system metrics,
fires alerts via the event bus, and writes structured metrics to disk.
"""

import json
import logging
import threading
import time
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

import psutil

from hermes.communication import bus
from hermes.config.settings import LOG_DIR

logger = logging.getLogger("hermes.monitor")

_METRICS_FILE = LOG_DIR / "metrics.jsonl"


@dataclass
class MetricSample:
    ts:            str
    cpu_pct:       float
    mem_pct:       float
    disk_pct:      float
    net_bytes_sent: int
    net_bytes_recv: int
    load_1m:       float


class Thresholds:
    cpu_warn:  float = 85.0
    cpu_crit:  float = 95.0
    mem_warn:  float = 80.0
    mem_crit:  float = 95.0
    disk_warn: float = 85.0
    disk_crit: float = 95.0


class SystemMonitor:
    """
    Background daemon that:
    - Samples CPU/RAM/disk/net every `interval` seconds
    - Writes samples to metrics.jsonl
    - Publishes alert events when thresholds are breached
    - Exposes last N samples for querying
    """

    def __init__(self, interval: int = 10, history: int = 360):
        self._interval  = interval
        self._history   = history
        self._samples:  list[MetricSample] = []
        self._thread:   Optional[threading.Thread] = None
        self._stop_evt  = threading.Event()
        self.thresholds = Thresholds()
        self._alert_state: dict[str, bool] = {}
        _METRICS_FILE.touch(exist_ok=True)

    # ─────────────────────────── lifecycle
    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_evt.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="hermes-monitor")
        self._thread.start()
        logger.info("System monitor started (interval=%ds)", self._interval)
        bus.publish("monitor.started", {"interval": self._interval}, sender="monitor")

    def stop(self) -> None:
        self._stop_evt.set()
        if self._thread:
            self._thread.join(timeout=5)
        logger.info("System monitor stopped")
        bus.publish("monitor.stopped", {}, sender="monitor")

    @property
    def running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    # ─────────────────────────── query
    def latest(self) -> Optional[MetricSample]:
        return self._samples[-1] if self._samples else None

    def recent(self, n: int = 60) -> list[MetricSample]:
        return self._samples[-n:]

    def summary(self) -> dict:
        if not self._samples:
            return {"status": "no data yet"}
        s = self._samples[-1]
        return {
            "ts":       s.ts,
            "cpu_pct":  s.cpu_pct,
            "mem_pct":  s.mem_pct,
            "disk_pct": s.disk_pct,
            "load_1m":  s.load_1m,
            "alerts":   [k for k, v in self._alert_state.items() if v],
        }

    def top_processes(self, n: int = 5) -> list[dict]:
        procs = []
        for p in psutil.process_iter(["pid", "name", "cpu_percent", "memory_info"]):
            try:
                mem = p.info["memory_info"].rss // (1024 * 1024) if p.info["memory_info"] else 0
                procs.append({"pid": p.pid, "name": p.info["name"],
                               "cpu": p.info["cpu_percent"], "mem_mb": mem})
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        return sorted(procs, key=lambda x: x["cpu"], reverse=True)[:n]

    # ─────────────────────────── internal
    def _loop(self) -> None:
        # Warm-up: first cpu_percent call always returns 0
        psutil.cpu_percent(interval=None)
        net_prev = psutil.net_io_counters()

        while not self._stop_evt.wait(timeout=self._interval):
            try:
                sample = self._collect(net_prev)
                net_prev = psutil.net_io_counters()
                self._store(sample)
                self._check_thresholds(sample)
            except Exception as exc:
                logger.error("Monitor loop error: %s", exc)

    def _collect(self, net_prev) -> MetricSample:
        vm      = psutil.virtual_memory()
        disk    = psutil.disk_usage("/")
        net_cur = psutil.net_io_counters()
        load    = psutil.getloadavg()
        return MetricSample(
            ts=datetime.utcnow().isoformat(),
            cpu_pct=psutil.cpu_percent(interval=None),
            mem_pct=vm.percent,
            disk_pct=disk.percent,
            net_bytes_sent=net_cur.bytes_sent - net_prev.bytes_sent,
            net_bytes_recv=net_cur.bytes_recv - net_prev.bytes_recv,
            load_1m=load[0],
        )

    def _store(self, sample: MetricSample) -> None:
        if len(self._samples) >= self._history:
            self._samples.pop(0)
        self._samples.append(sample)
        try:
            with open(_METRICS_FILE, "a") as f:
                f.write(json.dumps(asdict(sample)) + "\n")
        except OSError:
            pass

    def _check_thresholds(self, s: MetricSample) -> None:
        checks = [
            ("cpu",  s.cpu_pct,  self.thresholds.cpu_warn,  self.thresholds.cpu_crit),
            ("mem",  s.mem_pct,  self.thresholds.mem_warn,  self.thresholds.mem_crit),
            ("disk", s.disk_pct, self.thresholds.disk_warn, self.thresholds.disk_crit),
        ]
        for name, val, warn, crit in checks:
            key_crit = f"{name}_critical"
            key_warn = f"{name}_warning"
            if val >= crit and not self._alert_state.get(key_crit):
                self._alert_state[key_crit] = True
                self._alert_state[key_warn] = True
                bus.publish("monitor.alert", {"metric": name, "level": "critical",
                                               "value": val, "threshold": crit}, sender="monitor")
                logger.critical("CRITICAL: %s=%.1f%% (threshold=%.1f%%)", name, val, crit)
            elif val >= warn and not self._alert_state.get(key_warn):
                self._alert_state[key_warn] = True
                bus.publish("monitor.alert", {"metric": name, "level": "warning",
                                               "value": val, "threshold": warn}, sender="monitor")
                logger.warning("WARNING: %s=%.1f%% (threshold=%.1f%%)", name, val, warn)
            elif val < warn:
                self._alert_state.pop(key_crit, None)
                self._alert_state.pop(key_warn, None)


# Module-level singleton
monitor = SystemMonitor()
