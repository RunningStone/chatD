"""Sandbox for safe tool execution."""

from __future__ import annotations

import shlex
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List, Set


@dataclass
class ExecResult:
    """Result of command execution."""

    stdout: str
    stderr: str
    return_code: int
    timed_out: bool
    execution_time_ms: float


class CommandBlockedError(Exception):
    """Command is blocked by security policy."""

    pass


class PathNotAllowedError(Exception):
    """Path is not in allowed list."""

    pass


class Sandbox:
    """Security sandbox for executing commands safely."""

    # Commands that are permanently blocked
    BLOCKED_COMMANDS: Set[str] = {
        "rm",  # Dangerous file operations
        "mkfs",  # Format filesystem
        "dd",  # Disk operations
        "shutdown",  # System control
        "reboot",
        "init",
        "passwd",  # User management
        "sudo",  # Privilege escalation
        "su",
    }

    # Commands that require confirmation
    CONFIRMATION_REQUIRED: Set[str] = {
        "mv",  # Move files
        "cp",  # Copy files (can overwrite)
        "chmod",  # Change permissions
        "chown",  # Change ownership
        "apt",  # Package management
        "pip",
        "npm",
    }

    # Safe commands (explicitly allowed)
    SAFE_COMMANDS: Set[str] = {
        "ls",
        "cat",
        "echo",
        "pwd",
        "whoami",
        "date",
        "grep",
        "find",
        "head",
        "tail",
        "wc",
        "sort",
        "uniq",
    }

    def __init__(
        self,
        allowed_paths: List[Path] | None = None,
        timeout_seconds: int = 30,
        max_output_bytes: int = 1024 * 1024,  # 1MB
    ):
        """Initialize sandbox.

        Args:
            allowed_paths: List of allowed paths (default: user home + /tmp)
            timeout_seconds: Maximum execution time
            max_output_bytes: Maximum output size
        """
        self.timeout_seconds = timeout_seconds
        self.max_output_bytes = max_output_bytes

        # Default allowed paths
        if allowed_paths is None:
            home = Path.home()
            allowed_paths = [
                home,
                Path("/tmp"),
                Path("/var/tmp"),
            ]
        self.allowed_paths = [p.resolve() for p in allowed_paths]

    def validate_command(self, command: str) -> tuple[bool, str]:
        """Validate if command is safe to execute.

        Args:
            command: Command to validate

        Returns:
            Tuple of (is_valid, reason)
        """
        # Parse command
        try:
            parts = shlex.split(command)
        except ValueError as e:
            return False, f"Invalid command syntax: {e}"

        if not parts:
            return False, "Empty command"

        base_command = Path(parts[0]).name

        # Check if blocked
        if base_command in self.BLOCKED_COMMANDS:
            return False, f"Command '{base_command}' is blocked"

        # Check for command injection patterns
        # IMPORTANT: Even safe commands should not allow injection characters
        dangerous_chars = [";", "&", "|", "`", "$", "(", ")"]
        for char in dangerous_chars:
            if char in command:
                return False, f"Potentially dangerous character '{char}' detected"

        # Allow redirection operators for safe commands only
        if ("<" in command or ">" in command) and base_command not in self.SAFE_COMMANDS:
            return False, "Redirection operators not allowed for this command"

        return True, "OK"

    def is_path_allowed(self, path: str | Path) -> bool:
        """Check if path is in allowed list.

        Args:
            path: Path to check

        Returns:
            True if path is allowed
        """
        try:
            resolved_path = Path(path).resolve()
        except Exception:
            return False

        # Check if path is under any allowed path
        for allowed_path in self.allowed_paths:
            try:
                resolved_path.relative_to(allowed_path)
                return True
            except ValueError:
                continue

        return False

    def execute(
        self,
        command: str,
        working_dir: Path | None = None,
        check_paths: bool = True,
    ) -> ExecResult:
        """Execute command in sandbox.

        Args:
            command: Command to execute
            working_dir: Working directory (must be in allowed paths)
            check_paths: If True, validate working directory

        Returns:
            ExecResult with execution outcome

        Raises:
            CommandBlockedError: If command is blocked
            PathNotAllowedError: If working_dir is not allowed
        """
        # Validate command
        is_valid, reason = self.validate_command(command)
        if not is_valid:
            raise CommandBlockedError(reason)

        # Validate working directory
        if working_dir is not None:
            if check_paths and not self.is_path_allowed(working_dir):
                raise PathNotAllowedError(
                    f"Working directory '{working_dir}' is not in allowed paths"
                )

        # Execute command
        start_time = time.time()
        timed_out = False

        try:
            proc = subprocess.Popen(
                command,
                shell=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=str(working_dir) if working_dir else None,
                text=True,
            )

            try:
                stdout, stderr = proc.communicate(timeout=self.timeout_seconds)
            except subprocess.TimeoutExpired:
                proc.kill()
                stdout, stderr = proc.communicate()
                timed_out = True

            execution_time_ms = (time.time() - start_time) * 1000

            # Truncate output if needed
            if len(stdout) > self.max_output_bytes:
                stdout = stdout[: self.max_output_bytes] + "\n[... output truncated]"
            if len(stderr) > self.max_output_bytes:
                stderr = stderr[: self.max_output_bytes] + "\n[... output truncated]"

            return ExecResult(
                stdout=stdout,
                stderr=stderr,
                return_code=proc.returncode,
                timed_out=timed_out,
                execution_time_ms=execution_time_ms,
            )

        except Exception as e:
            execution_time_ms = (time.time() - start_time) * 1000
            return ExecResult(
                stdout="",
                stderr=str(e),
                return_code=-1,
                timed_out=False,
                execution_time_ms=execution_time_ms,
            )

    def requires_confirmation(self, command: str) -> bool:
        """Check if command requires user confirmation.

        Args:
            command: Command to check

        Returns:
            True if confirmation is required
        """
        try:
            parts = shlex.split(command)
            if not parts:
                return False

            base_command = Path(parts[0]).name
            return base_command in self.CONFIRMATION_REQUIRED
        except ValueError:
            # If we can't parse it, require confirmation to be safe
            return True
