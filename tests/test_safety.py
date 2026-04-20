import pytest
from hermes.safety import PermissionDenied, ApprovalRequired, check_command


class TestSafetyLayer:

    def test_blocks_rm_rf_root(self):
        with pytest.raises(PermissionDenied):
            check_command("rm -rf /")

    def test_blocks_fork_bomb(self):
        with pytest.raises(PermissionDenied):
            check_command(":(){ :|:& };:")

    def test_blocks_mkfs(self):
        with pytest.raises(PermissionDenied):
            check_command("mkfs.ext4 /dev/sda1")

    def test_blocks_shutdown(self):
        with pytest.raises(PermissionDenied):
            check_command("shutdown -h now")

    def test_allows_safe_command(self):
        check_command("ls -la /tmp")  # should not raise

    def test_sudo_requires_approval(self):
        with pytest.raises(ApprovalRequired):
            check_command("sudo apt-get update")

    def test_sudo_allowed_when_confirmed(self):
        check_command("sudo apt-get update", confirmed=True)  # no raise
