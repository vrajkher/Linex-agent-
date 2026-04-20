import pytest
from hermes.skills.shell_execution import ShellExecutor


@pytest.fixture
def shell():
    return ShellExecutor()


class TestShellExecution:

    def test_simple_command(self, shell):
        r = shell.run("echo hello")
        assert r.success
        assert "hello" in r.stdout

    def test_nonzero_exit(self, shell):
        r = shell.run("exit 1", shell=True)
        assert not r.success
        assert r.returncode == 1

    def test_blocked_command(self, shell):
        r = shell.run("rm -rf /")
        assert r.returncode == -1
        assert "Blocked" in r.stderr

    def test_timeout(self, shell):
        r = shell.run("sleep 60", timeout=1)
        assert r.timed_out

    def test_stdout_capture(self, shell):
        r = shell.run("echo 'hermes test'")
        assert "hermes test" in r.stdout

    def test_script_execution(self, shell):
        r = shell.run_script("echo script_ok")
        assert "script_ok" in r.stdout
