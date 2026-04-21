import shutil
import pytest
from hermes.skills.cron_manager import CronManager


def _crontab_writable() -> bool:
    """Return True only if crontab write+read round-trip works in this env."""
    if not shutil.which("crontab"):
        return False
    import subprocess
    r = subprocess.run(
        '(crontab -l 2>/dev/null; echo "# hermes:probe") | crontab - && '
        'crontab -l 2>/dev/null | grep -q hermes:probe && '
        'crontab -l 2>/dev/null | grep -v hermes:probe | crontab -',
        shell=True, capture_output=True
    )
    return r.returncode == 0


_CRONTAB_OK = _crontab_writable()
needs_crontab = pytest.mark.skipif(not _CRONTAB_OK, reason="crontab not writable in this environment")


@pytest.fixture
def cron():
    return CronManager()


class TestCronValidation:
    """Regex validation — no crontab access needed."""

    def test_simple_schedule(self, cron):
        assert cron.validate_schedule("0 * * * *")

    def test_step_syntax(self, cron):
        assert cron.validate_schedule("*/5 * * * *")

    def test_range_syntax(self, cron):
        assert cron.validate_schedule("0 9 * * 1-5")

    def test_list_syntax(self, cron):
        assert cron.validate_schedule("0 0 1,15 * *")

    def test_every_minute(self, cron):
        assert cron.validate_schedule("* * * * *")

    def test_complex_step(self, cron):
        assert cron.validate_schedule("*/15 */2 * * *")

    def test_invalid_too_few_fields(self, cron):
        assert not cron.validate_schedule("* * * *")

    def test_invalid_garbage(self, cron):
        assert not cron.validate_schedule("not a cron expression")

    def test_invalid_empty(self, cron):
        assert not cron.validate_schedule("")


@needs_crontab
class TestCronOperations:
    """These require a working crontab in the environment."""

    def test_add_and_list(self, cron):
        cron.add("*/10 * * * *", "echo hermes_test", job_id="pytest_hermes")
        listing = cron.list_jobs()
        assert "pytest_hermes" in listing or "hermes_test" in listing
        cron.remove(job_id="pytest_hermes")

    def test_remove(self, cron):
        cron.add("*/10 * * * *", "echo removeme", job_id="pytest_remove")
        cron.remove(job_id="pytest_remove")
        listing = cron.list_jobs()
        assert "pytest_remove" not in listing

    def test_idempotent_add(self, cron):
        cron.add("0 * * * *", "echo idempotent", job_id="idem_test")
        cron.add("0 * * * *", "echo idempotent", job_id="idem_test")
        listing = cron.list_all()
        assert listing.count("idem_test") == 1
        cron.remove(job_id="idem_test")
