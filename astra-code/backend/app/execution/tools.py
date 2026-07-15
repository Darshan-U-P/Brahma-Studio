from __future__ import annotations

import asyncio
import shutil
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.execution.diff_engine import DiffEngine
from app.execution.logging import ExecutionLogger
from app.execution.permissions import PermissionService
from app.models.execution import FileSnapshot, RollbackRecord, ToolExecutionRecord


class RuntimeTool(ABC):
    name: str

    def __init__(self, permissions: PermissionService, logger: ExecutionLogger, diff_engine: DiffEngine) -> None:
        self.permissions = permissions
        self.logger = logger
        self.diff_engine = diff_engine

    def validate(self, workspace_root: Path, arguments: dict[str, Any]) -> None:
        decision = self.permissions.validate_tool(self.name, arguments)
        if not decision.allowed or decision.requires_approval:
            raise PermissionError(decision.reason)

    @abstractmethod
    async def execute(self, workspace_root: Path, arguments: dict[str, Any]) -> tuple[Any, list[FileSnapshot], str | None, int | None]:
        raise NotImplementedError

    async def rollback(self, record: RollbackRecord) -> None:
        for snapshot in record.snapshots:
            if snapshot.existed_before and snapshot.before is not None:
                snapshot.path.parent.mkdir(parents=True, exist_ok=True)
                snapshot.path.write_bytes(snapshot.before)
            elif snapshot.path.exists():
                if snapshot.path.is_dir():
                    shutil.rmtree(snapshot.path)
                else:
                    snapshot.path.unlink()

    def serialize(self) -> dict[str, str]:
        return {"name": self.name, "description": self.__class__.__doc__ or ""}

    def _snapshot(self, path: Path) -> FileSnapshot:
        return FileSnapshot(path, path.exists(), path.read_bytes() if path.exists() and path.is_file() else None)


class ReadFileRuntimeTool(RuntimeTool):
    """Read a workspace file."""
    name = "read_file"

    async def execute(self, workspace_root: Path, arguments: dict[str, Any]) -> tuple[Any, list[FileSnapshot], str | None, int | None]:
        path = self.permissions.validate_path(workspace_root, str(arguments["path"]))
        return path.read_text(encoding="utf-8", errors="ignore"), [], None, None


class WriteFileRuntimeTool(RuntimeTool):
    """Write a file and capture a rollback snapshot plus unified diff."""
    name = "write_file"

    async def execute(self, workspace_root: Path, arguments: dict[str, Any]) -> tuple[Any, list[FileSnapshot], str | None, int | None]:
        path = self.permissions.validate_path(workspace_root, str(arguments["path"]))
        snapshot = self._snapshot(path)
        before = snapshot.before.decode(errors="ignore") if snapshot.before else ""
        content = str(arguments.get("content", ""))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        snapshot.after = content.encode()
        return {"path": str(path)}, [snapshot], self.diff_engine.unified_diff(str(arguments["path"]), before, content), None


class EditFileRuntimeTool(RuntimeTool):
    """Apply a literal string replacement to a workspace file."""
    name = "edit_file"

    async def execute(self, workspace_root: Path, arguments: dict[str, Any]) -> tuple[Any, list[FileSnapshot], str | None, int | None]:
        path = self.permissions.validate_path(workspace_root, str(arguments["path"]))
        snapshot = self._snapshot(path)
        before = path.read_text(encoding="utf-8", errors="ignore")
        old = str(arguments["old"])
        new = str(arguments["new"])
        if old not in before:
            raise ValueError("edit target not found")
        after = before.replace(old, new, 1)
        path.write_text(after, encoding="utf-8")
        snapshot.after = after.encode()
        return {"path": str(path), "replacements": 1}, [snapshot], self.diff_engine.unified_diff(str(arguments["path"]), before, after), None


class DeleteFileRuntimeTool(RuntimeTool):
    """Delete a workspace file with rollback support."""
    name = "delete_file"

    async def execute(self, workspace_root: Path, arguments: dict[str, Any]) -> tuple[Any, list[FileSnapshot], str | None, int | None]:
        path = self.permissions.validate_path(workspace_root, str(arguments["path"]))
        snapshot = self._snapshot(path)
        before = snapshot.before.decode(errors="ignore") if snapshot.before else ""
        path.unlink()
        return {"deleted": str(path)}, [snapshot], self.diff_engine.unified_diff(str(arguments["path"]), before, ""), None


class CreateFolderRuntimeTool(RuntimeTool):
    """Create a workspace folder."""
    name = "create_folder"

    async def execute(self, workspace_root: Path, arguments: dict[str, Any]) -> tuple[Any, list[FileSnapshot], str | None, int | None]:
        path = self.permissions.validate_path(workspace_root, str(arguments["path"]))
        snapshot = FileSnapshot(path, path.exists(), None)
        path.mkdir(parents=True, exist_ok=True)
        return {"path": str(path)}, [snapshot], None, None


class DeleteFolderRuntimeTool(RuntimeTool):
    """Delete a workspace folder recursively with rollback limited to files captured before deletion."""
    name = "delete_folder"

    async def execute(self, workspace_root: Path, arguments: dict[str, Any]) -> tuple[Any, list[FileSnapshot], str | None, int | None]:
        path = self.permissions.validate_path(workspace_root, str(arguments["path"]))
        snapshots = [FileSnapshot(child, True, child.read_bytes()) for child in path.rglob("*") if child.is_file()]
        snapshots.append(FileSnapshot(path, True, None))
        shutil.rmtree(path)
        return {"deleted": str(path)}, snapshots, None, None


class CopyRuntimeTool(RuntimeTool):
    name = "copy"

    async def execute(self, workspace_root: Path, arguments: dict[str, Any]) -> tuple[Any, list[FileSnapshot], str | None, int | None]:
        source = self.permissions.validate_path(workspace_root, str(arguments["source"]))
        target = self.permissions.validate_path(workspace_root, str(arguments["target"]))
        snapshot = self._snapshot(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        snapshot.after = target.read_bytes()
        return {"source": str(source), "target": str(target)}, [snapshot], None, None


class MoveRuntimeTool(RuntimeTool):
    name = "move"

    async def execute(self, workspace_root: Path, arguments: dict[str, Any]) -> tuple[Any, list[FileSnapshot], str | None, int | None]:
        source = self.permissions.validate_path(workspace_root, str(arguments["source"]))
        target = self.permissions.validate_path(workspace_root, str(arguments["target"]))
        snapshots = [self._snapshot(source), self._snapshot(target)]
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(source, target)
        snapshots[1].after = target.read_bytes() if target.is_file() else None
        return {"source": str(source), "target": str(target)}, snapshots, None, None


class TerminalRuntimeTool(RuntimeTool):
    """Execute a validated command in the workspace and capture stdout/stderr/exit code."""
    name = "terminal"

    async def stream(self, workspace_root: Path, command: str, timeout: float = 120) -> AsyncIterator[str]:
        self.permissions.validate_command(command)
        process = await asyncio.create_subprocess_shell(command, cwd=workspace_root, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
        try:
            assert process.stdout is not None
            async for raw in process.stdout:
                yield raw.decode(errors="ignore")
            await asyncio.wait_for(process.wait(), timeout=timeout)
        except TimeoutError:
            process.kill()
            raise TimeoutError("command timed out")

    async def execute(self, workspace_root: Path, arguments: dict[str, Any]) -> tuple[Any, list[FileSnapshot], str | None, int | None]:
        command = str(arguments["command"])
        timeout = float(arguments.get("timeout", 120))
        decision = self.permissions.validate_command(command)
        if not decision.allowed or decision.requires_approval:
            raise PermissionError(decision.reason)
        process = await asyncio.create_subprocess_shell(command, cwd=workspace_root, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
        chunks = []
        try:
            assert process.stdout is not None
            async for raw in process.stdout:
                chunks.append(raw.decode(errors="ignore"))
            await asyncio.wait_for(process.wait(), timeout=timeout)
        except TimeoutError:
            process.kill()
            raise TimeoutError("command timed out")
        return {"output": "".join(chunks)}, [], None, process.returncode


class DockerRuntimeTool(TerminalRuntimeTool):
    """Run a command in Docker with the workspace mounted read/write."""
    name = "docker"

    async def execute(self, workspace_root: Path, arguments: dict[str, Any]) -> tuple[Any, list[FileSnapshot], str | None, int | None]:
        image = str(arguments.get("image", "python:3.12-slim"))
        command = str(arguments["command"])
        network = "none" if not arguments.get("network", False) else "bridge"
        docker_command = f"docker run --rm --network {network} -v {workspace_root}:/workspace -w /workspace {image} sh -lc {command!r}"
        return await super().execute(workspace_root, {"command": docker_command, "timeout": arguments.get("timeout", 120)})


class ToolRuntime:
    def __init__(self, permissions: PermissionService, logger: ExecutionLogger, diff_engine: DiffEngine) -> None:
        self.permissions = permissions
        self.logger = logger
        self.diff_engine = diff_engine
        self.tools: dict[str, RuntimeTool] = {}
        for tool in [ReadFileRuntimeTool, WriteFileRuntimeTool, EditFileRuntimeTool, DeleteFileRuntimeTool, CreateFolderRuntimeTool, DeleteFolderRuntimeTool, CopyRuntimeTool, MoveRuntimeTool, TerminalRuntimeTool, DockerRuntimeTool]:
            instance = tool(permissions, logger, diff_engine)
            self.tools[instance.name] = instance
        aliases = {"shell": "terminal", "python": "terminal", "git": "terminal", "search": "read_file", "rename": "move"}
        for alias, target in aliases.items():
            self.tools[alias] = self.tools[target]

    async def execute(self, task_id: str, workspace_root: Path, tool_name: str, arguments: dict[str, Any]) -> tuple[ToolExecutionRecord, RollbackRecord | None]:
        tool = self.tools[tool_name]
        record = ToolExecutionRecord(str(uuid4()), task_id, tool_name, arguments)
        rollback = None
        try:
            tool.validate(workspace_root, arguments)
            output, snapshots, diff, exit_code = await tool.execute(workspace_root, arguments)
            record.ok = True
            record.output = output
            record.diff = diff
            record.exit_code = exit_code
            if snapshots:
                rollback = RollbackRecord(str(uuid4()), task_id, record.id, snapshots)
            self.logger.write("tool", f"{tool_name} succeeded", task_id, tool=tool_name)
        except Exception as exc:
            record.error = str(exc)
            self.logger.write("tool", f"{tool_name} failed: {exc}", task_id, tool=tool_name)
        return record, rollback
