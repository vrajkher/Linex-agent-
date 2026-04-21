"""
Self-Evolution — Execution Analyzer.

Reads the long-term memory log and metrics, identifies:
  - Most-used commands / skills
  - High-failure commands
  - Slow executions
  - Repeated error patterns
  - Optimization opportunities

Produces a human-readable improvement report and updates skill performance
counters so the orchestrator can adapt routing.
"""

import json
import logging
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from hermes.config.settings import LOG_DIR, DB_DIR

logger = logging.getLogger("hermes.evolution")

_METRICS_FILE = LOG_DIR / "metrics.jsonl"
_EVOLUTION_LOG = DB_DIR / "evolution.jsonl"


class ExecutionStats:
    def __init__(self):
        self.call_counts:   Counter = Counter()
        self.fail_counts:   Counter = Counter()
        self.total_time_ms: Counter = Counter()
        self.error_msgs:    defaultdict = defaultdict(list)

    def record(self, skill: str, success: bool, duration_ms: float, error: str = "") -> None:
        self.call_counts[skill] += 1
        if not success:
            self.fail_counts[skill] += 1
            if error:
                self.error_msgs[skill].append(error[:200])
        self.total_time_ms[skill] += duration_ms

    def avg_time(self, skill: str) -> float:
        calls = self.call_counts[skill]
        return self.total_time_ms[skill] / calls if calls else 0.0

    def failure_rate(self, skill: str) -> float:
        calls = self.call_counts[skill]
        return self.fail_counts[skill] / calls if calls else 0.0


class SelfEvolutionAnalyzer:
    """
    Analyzes execution history and produces improvement recommendations.
    """

    def __init__(self, log_dir: Optional[Path] = None, db_dir: Optional[Path] = None):
        _log = log_dir if log_dir is not None else LOG_DIR
        _db  = db_dir  if db_dir  is not None else DB_DIR
        self._evolution_log = _db  / "evolution.jsonl"
        self._metrics_file  = _log / "metrics.jsonl"
        self._evolution_log.touch(exist_ok=True)
        self.stats = ExecutionStats()

    # ─────────────────────────── record
    def record_execution(self, skill: str, command: str, success: bool,
                         duration_ms: float, error: str = "") -> None:
        self.stats.record(skill, success, duration_ms, error)
        entry = {
            "ts":         datetime.utcnow().isoformat(),
            "skill":      skill,
            "command":    command[:300],
            "success":    success,
            "duration_ms": round(duration_ms, 2),
            "error":      error[:200],
        }
        with open(self._evolution_log, "a") as f:
            f.write(json.dumps(entry) + "\n")

    # ─────────────────────────── analyze
    def analyze(self, since_hours: int = 24) -> str:
        """Generate a self-improvement report for the last N hours."""
        entries = self._load_recent(since_hours)
        if not entries:
            return f"No execution history in the last {since_hours}h."

        skill_calls:  Counter = Counter()
        skill_fails:  Counter = Counter()
        error_lines:  list[str] = []
        slow_commands: list[tuple] = []

        for e in entries:
            skill = e.get("skill", "unknown")
            skill_calls[skill] += 1
            if not e.get("success", True):
                skill_fails[skill] += 1
                if e.get("error"):
                    error_lines.append(f"  [{skill}] {e['error'][:120]}")
            dur = e.get("duration_ms", 0)
            if dur > 5000:
                slow_commands.append((dur, e.get("command", "")[:80]))

        lines = [
            f"Self-Evolution Report ({since_hours}h window, {len(entries)} executions)",
            "=" * 60,
            "",
            "Top Skills by Usage:",
        ]
        for skill, count in skill_calls.most_common(10):
            fail = skill_fails.get(skill, 0)
            rate = f"{100*fail/count:.0f}% fail" if fail else "100% success"
            lines.append(f"  {skill:<28} {count:>4} calls  {rate}")

        if skill_fails:
            lines += ["", "High-Failure Skills (needs attention):"]
            for skill, fails in skill_fails.most_common(5):
                total = skill_calls[skill]
                lines.append(f"  {skill:<28} {fails}/{total} failures")

        if error_lines:
            lines += ["", "Recent Error Patterns (last 5):"]
            lines += error_lines[-5:]

        if slow_commands:
            slow_commands.sort(reverse=True)
            lines += ["", "Slow Executions (>5s):"]
            for dur, cmd in slow_commands[:5]:
                lines.append(f"  {dur/1000:.1f}s  {cmd}")

        lines += ["", "Recommendations:"]
        lines += self._generate_recommendations(skill_calls, skill_fails, slow_commands)

        report = "\n".join(lines)
        self._save_report(report)
        return report

    def _generate_recommendations(self, calls, fails, slow) -> list[str]:
        recs = []
        for skill, count in fails.most_common(3):
            rate = count / calls[skill]
            if rate > 0.3:
                recs.append(f"  - {skill}: {rate:.0%} fail rate — check permissions or dependencies")
        if slow:
            recs.append(f"  - {len(slow)} slow commands detected — consider async execution")
        top = calls.most_common(1)
        if top and top[0][1] > 50:
            recs.append(f"  - {top[0][0]} is heavily used ({top[0][1]} calls) — cache common results")
        if not recs:
            recs.append("  - System operating optimally. No changes recommended.")
        return recs

    def skill_leaderboard(self) -> str:
        if not self.stats.call_counts:
            return "No in-session data yet."
        lines = ["Skill Leaderboard (this session):", "-" * 50]
        for skill, count in self.stats.call_counts.most_common():
            avg = self.stats.avg_time(skill)
            fail_r = self.stats.failure_rate(skill)
            lines.append(
                f"  {skill:<28} {count:>4} calls  "
                f"avg={avg:.0f}ms  fail={fail_r:.0%}"
            )
        return "\n".join(lines)

    # ─────────────────────────── helpers
    def _load_recent(self, hours: int) -> list[dict]:
        cutoff = (datetime.utcnow() - timedelta(hours=hours)).isoformat()
        records = []
        try:
            for line in self._evolution_log.read_text().splitlines():
                if not line.strip():
                    continue
                rec = json.loads(line)
                if rec.get("ts", "") >= cutoff:
                    records.append(rec)
        except (FileNotFoundError, json.JSONDecodeError):
            pass
        return records

    def _save_report(self, report: str) -> None:
        out = self._metrics_file.parent / f"evolution_report_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.txt"
        try:
            out.write_text(report)
            logger.info("Evolution report saved: %s", out)
        except OSError:
            pass


analyzer = SelfEvolutionAnalyzer()
