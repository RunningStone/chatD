"""Unit tests for sandbox."""

import tempfile
from pathlib import Path

import pytest

from chatD.tools import CommandBlockedError, PathNotAllowedError, Sandbox


class TestSandbox:
    """Test sandbox security."""

    @pytest.fixture
    def sandbox(self):
        """Create sandbox with temp directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            allowed_paths = [Path(tmpdir)]
            yield Sandbox(allowed_paths=allowed_paths, timeout_seconds=5)

    def test_execute_safe_command(self, sandbox):
        """Test executing a safe command."""
        result = sandbox.execute("echo hello", check_paths=False)

        assert result.success or result.return_code == 0
        assert "hello" in result.stdout

    def test_execute_blocked_command(self, sandbox):
        """Test that blocked commands are rejected."""
        with pytest.raises(CommandBlockedError):
            sandbox.execute("rm -rf /")

    @pytest.mark.parametrize("command", [
        "mkfs /dev/sda",
        "dd if=/dev/zero of=/dev/sda",
        "shutdown -h now",
        "sudo apt install",
    ])
    def test_blocked_dangerous_commands(self, sandbox, command):
        """Test various dangerous commands are blocked."""
        with pytest.raises(CommandBlockedError):
            sandbox.execute(command)

    def test_command_injection(self, sandbox):
        """Test command injection detection."""
        dangerous_commands = [
            "echo hello; rm -rf /",
            "echo hello && cat /etc/passwd",
            "echo `whoami`",
        ]

        for cmd in dangerous_commands:
            is_valid, reason = sandbox.validate_command(cmd)
            # Should be flagged as potentially dangerous
            # (unless it's in SAFE_COMMANDS)
            if ";" in cmd or "&&" in cmd or "`" in cmd:
                assert not is_valid or "dangerous" in reason.lower()

    def test_path_allowed(self, sandbox):
        """Test path validation."""
        # Get the allowed path from sandbox
        allowed_path = sandbox.allowed_paths[0]

        # Path within allowed directory
        valid_path = allowed_path / "subdir" / "file.txt"
        assert sandbox.is_path_allowed(valid_path)

    def test_path_not_allowed(self, sandbox):
        """Test that paths outside allowed list are rejected."""
        forbidden_path = Path("/etc/passwd")
        assert not sandbox.is_path_allowed(forbidden_path)

    def test_path_traversal(self, sandbox):
        """Test path traversal protection."""
        allowed_path = sandbox.allowed_paths[0]

        # Try to escape using ../
        traversal_path = allowed_path / "subdir" / ".." / ".." / ".." / "etc" / "passwd"

        # After resolution, this should be outside allowed path
        assert not sandbox.is_path_allowed(traversal_path)

    def test_execute_timeout(self, sandbox):
        """Test command timeout."""
        # This command should timeout
        result = sandbox.execute("sleep 10", check_paths=False)

        assert result.timed_out
        assert result.execution_time_ms >= 5000  # At least timeout duration

    def test_execute_output_limit(self, sandbox):
        """Test output size limiting."""
        # Generate lots of output
        result = sandbox.execute("seq 1 100000", check_paths=False)

        # Output should be truncated
        assert len(result.stdout) <= sandbox.max_output_bytes + 100  # Some margin

    def test_validate_command_empty(self, sandbox):
        """Test validating empty command."""
        is_valid, reason = sandbox.validate_command("")

        assert not is_valid
        assert "empty" in reason.lower()

    def test_validate_command_invalid_syntax(self, sandbox):
        """Test validating command with invalid syntax."""
        is_valid, reason = sandbox.validate_command("echo 'unclosed quote")

        assert not is_valid
        assert "syntax" in reason.lower() or "invalid" in reason.lower()

    def test_requires_confirmation(self, sandbox):
        """Test confirmation requirement detection."""
        # Commands requiring confirmation
        assert sandbox.requires_confirmation("mv file1 file2")
        assert sandbox.requires_confirmation("apt install package")

        # Safe commands not requiring confirmation
        assert not sandbox.requires_confirmation("ls -la")
        assert not sandbox.requires_confirmation("cat file.txt")
