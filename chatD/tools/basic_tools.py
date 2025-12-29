"""Basic tool implementations."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Dict

from .sandbox import Sandbox
from .types import ITool, ParameterSchema, ToolResult


class ShellTool(ITool):
    """Tool for executing shell commands."""

    def __init__(self, sandbox: Sandbox | None = None):
        """Initialize shell tool.

        Args:
            sandbox: Sandbox instance for safe execution
        """
        self.sandbox = sandbox or Sandbox()

    @property
    def name(self) -> str:
        """Tool name."""
        return "shell"

    @property
    def description(self) -> str:
        """Tool description."""
        return "执行shell命令。可以运行ls、cat、grep等安全命令。"

    @property
    def parameters(self) -> ParameterSchema:
        """Tool parameters."""
        return ParameterSchema(
            type="object",
            properties={
                "command": {
                    "type": "string",
                    "description": "要执行的shell命令",
                },
                "working_dir": {
                    "type": "string",
                    "description": "工作目录路径（可选）",
                },
            },
            required=["command"],
        )

    @property
    def requires_confirmation(self) -> bool:
        """Check if confirmation is required for this tool."""
        # Dynamically determined based on command
        return False

    def execute(self, params: Dict[str, Any]) -> ToolResult:
        """Execute shell command.

        Args:
            params: Parameters with 'command' and optional 'working_dir'

        Returns:
            ToolResult with command output
        """
        start_time = time.time()

        try:
            command = params["command"]
            working_dir = params.get("working_dir")

            # Convert working_dir to Path if provided
            working_dir_path = Path(working_dir) if working_dir else None

            # Execute in sandbox
            result = self.sandbox.execute(
                command=command,
                working_dir=working_dir_path,
            )

            execution_time_ms = (time.time() - start_time) * 1000

            if result.timed_out:
                return ToolResult(
                    success=False,
                    output=result.stdout,
                    error=f"Command timed out. stderr: {result.stderr}",
                    execution_time_ms=execution_time_ms,
                )

            if result.return_code != 0:
                return ToolResult(
                    success=False,
                    output=result.stdout,
                    error=f"Command failed with return code {result.return_code}. stderr: {result.stderr}",
                    execution_time_ms=execution_time_ms,
                )

            return ToolResult(
                success=True,
                output=result.stdout,
                error=None,
                execution_time_ms=execution_time_ms,
            )

        except Exception as e:
            execution_time_ms = (time.time() - start_time) * 1000
            return ToolResult(
                success=False,
                output="",
                error=str(e),
                execution_time_ms=execution_time_ms,
            )


class FileTool(ITool):
    """Tool for file operations."""

    def __init__(self, sandbox: Sandbox | None = None):
        """Initialize file tool.

        Args:
            sandbox: Sandbox instance for path validation
        """
        self.sandbox = sandbox or Sandbox()

    @property
    def name(self) -> str:
        """Tool name."""
        return "file"

    @property
    def description(self) -> str:
        """Tool description."""
        return "文件操作工具。支持读取、写入、列表、删除、移动文件。"

    @property
    def parameters(self) -> ParameterSchema:
        """Tool parameters."""
        return ParameterSchema(
            type="object",
            properties={
                "action": {
                    "type": "string",
                    "description": "操作类型: read, write, list, delete, move",
                    "enum": ["read", "write", "list", "delete", "move"],
                },
                "path": {
                    "type": "string",
                    "description": "文件或目录路径",
                },
                "content": {
                    "type": "string",
                    "description": "写入的内容（仅用于write操作）",
                },
                "dest": {
                    "type": "string",
                    "description": "目标路径（仅用于move操作）",
                },
            },
            required=["action", "path"],
        )

    @property
    def requires_confirmation(self) -> bool:
        """File operations may require confirmation."""
        return True  # Always require confirmation for safety

    def execute(self, params: Dict[str, Any]) -> ToolResult:
        """Execute file operation.

        Args:
            params: Parameters with action, path, and optional content/dest

        Returns:
            ToolResult with operation outcome
        """
        start_time = time.time()

        try:
            action = params["action"]
            path = Path(params["path"])

            # Validate path
            if not self.sandbox.is_path_allowed(path):
                return ToolResult(
                    success=False,
                    output="",
                    error=f"Path '{path}' is not in allowed paths",
                    execution_time_ms=0.0,
                )

            # Execute action
            if action == "read":
                result = self._read_file(path)
            elif action == "write":
                content = params.get("content", "")
                result = self._write_file(path, content)
            elif action == "list":
                result = self._list_directory(path)
            elif action == "delete":
                result = self._delete_file(path)
            elif action == "move":
                dest = Path(params.get("dest", ""))
                if not self.sandbox.is_path_allowed(dest):
                    return ToolResult(
                        success=False,
                        output="",
                        error=f"Destination path '{dest}' is not in allowed paths",
                        execution_time_ms=0.0,
                    )
                result = self._move_file(path, dest)
            else:
                result = ToolResult(
                    success=False,
                    output="",
                    error=f"Unknown action: {action}",
                    execution_time_ms=0.0,
                )

            execution_time_ms = (time.time() - start_time) * 1000
            result.execution_time_ms = execution_time_ms
            return result

        except Exception as e:
            execution_time_ms = (time.time() - start_time) * 1000
            return ToolResult(
                success=False,
                output="",
                error=str(e),
                execution_time_ms=execution_time_ms,
            )

    def _read_file(self, path: Path) -> ToolResult:
        """Read file contents."""
        if not path.exists():
            return ToolResult(
                success=False,
                output="",
                error=f"File '{path}' does not exist",
            )

        if not path.is_file():
            return ToolResult(
                success=False,
                output="",
                error=f"Path '{path}' is not a file",
            )

        try:
            content = path.read_text(encoding="utf-8")
            return ToolResult(
                success=True,
                output=content,
            )
        except UnicodeDecodeError:
            return ToolResult(
                success=False,
                output="",
                error="File is not valid UTF-8 text",
            )

    def _write_file(self, path: Path, content: str) -> ToolResult:
        """Write content to file."""
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            return ToolResult(
                success=True,
                output=f"Successfully wrote {len(content)} bytes to {path}",
            )
        except Exception as e:
            return ToolResult(
                success=False,
                output="",
                error=f"Failed to write file: {e}",
            )

    def _list_directory(self, path: Path) -> ToolResult:
        """List directory contents."""
        if not path.exists():
            return ToolResult(
                success=False,
                output="",
                error=f"Directory '{path}' does not exist",
            )

        if not path.is_dir():
            return ToolResult(
                success=False,
                output="",
                error=f"Path '{path}' is not a directory",
            )

        try:
            items = sorted(path.iterdir())
            output_lines = []
            for item in items:
                item_type = "DIR " if item.is_dir() else "FILE"
                output_lines.append(f"{item_type} {item.name}")

            return ToolResult(
                success=True,
                output="\n".join(output_lines),
            )
        except Exception as e:
            return ToolResult(
                success=False,
                output="",
                error=f"Failed to list directory: {e}",
            )

    def _delete_file(self, path: Path) -> ToolResult:
        """Delete file."""
        if not path.exists():
            return ToolResult(
                success=False,
                output="",
                error=f"Path '{path}' does not exist",
            )

        try:
            if path.is_file():
                path.unlink()
            elif path.is_dir():
                return ToolResult(
                    success=False,
                    output="",
                    error="Cannot delete directory (use rmdir or shell tool)",
                )
            else:
                return ToolResult(
                    success=False,
                    output="",
                    error=f"Unknown file type: {path}",
                )

            return ToolResult(
                success=True,
                output=f"Successfully deleted {path}",
            )
        except Exception as e:
            return ToolResult(
                success=False,
                output="",
                error=f"Failed to delete file: {e}",
            )

    def _move_file(self, source: Path, dest: Path) -> ToolResult:
        """Move file to destination."""
        if not source.exists():
            return ToolResult(
                success=False,
                output="",
                error=f"Source '{source}' does not exist",
            )

        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            source.rename(dest)
            return ToolResult(
                success=True,
                output=f"Successfully moved {source} to {dest}",
            )
        except Exception as e:
            return ToolResult(
                success=False,
                output="",
                error=f"Failed to move file: {e}",
            )
