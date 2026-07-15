from pathlib import Path

import asyncio

import pytest

from app.execution.diff_engine import DiffEngine
from app.execution.permissions import PermissionService
from app.execution.tasks import TaskManager
from app.models.execution import PermissionMode, TaskStatus


def test_task_lifecycle_write_edit_and_rollback(tmp_path: Path) -> None:
    async def scenario():
        manager = TaskManager()
        task = manager.create_task("change file", "write and edit", "coder", "workspace")

        result = await manager.run_tool_task(task.id, tmp_path, [
        {"tool": "write_file", "arguments": {"path": "hello.txt", "content": "hello"}},
        {"tool": "edit_file", "arguments": {"path": "hello.txt", "old": "hello", "new": "hello world"}},
    ])

        assert result.status == TaskStatus.SUCCEEDED
        assert (tmp_path / "hello.txt").read_text() == "hello world"
        assert manager.tool_executions[task.id][0].diff

        restored = await manager.rollback(task.id)
        assert restored
        assert not (tmp_path / "hello.txt").exists()

    asyncio.run(scenario())


def test_terminal_runtime_captures_output_and_exit_code(tmp_path: Path) -> None:
    async def scenario():
        manager = TaskManager()
        task = manager.create_task("terminal", "run command", "debugger", "workspace")

        await manager.run_tool_task(task.id, tmp_path, [{"tool": "terminal", "arguments": {"command": "python -c 'print(42)'"}}])

        record = manager.tool_executions[task.id][0]
        assert record.ok
        assert record.exit_code == 0
        assert "42" in record.output["output"]

    asyncio.run(scenario())


def test_permission_blocks_workspace_escape_and_dangerous_command(tmp_path: Path) -> None:
    permissions = PermissionService(PermissionMode.TRUSTED_WORKSPACE)

    with pytest.raises(ValueError):
        permissions.validate_path(tmp_path, "../outside.txt")

    decision = permissions.validate_command("rm -rf /")
    assert not decision.allowed


def test_ask_first_requires_approval_for_installs() -> None:
    permissions = PermissionService(PermissionMode.ASK_FIRST)
    decision = permissions.validate_command("npm install")

    assert decision.requires_approval


def test_diff_engine_unified_and_side_by_side() -> None:
    engine = DiffEngine()

    unified = engine.unified_diff("a.txt", "one\n", "two\n")
    side = engine.side_by_side("one\n", "two\n")

    assert "--- a/a.txt" in unified
    assert any(row["type"] == "removed" for row in side)
    assert any(row["type"] == "added" for row in side)


def test_queue_retry_and_cancel(tmp_path: Path) -> None:
    async def scenario():
        manager = TaskManager()
        task = manager.create_task("queued", "queued", "planner", "workspace")

        manager.cancel(task.id)
        await manager.drain_queue({"workspace": tmp_path}, {task.id: []})
        assert manager.tasks[task.id].status == TaskStatus.CANCELLED

        manager.retry(task.id)
        await manager.drain_queue({"workspace": tmp_path}, {task.id: []})
        assert manager.tasks[task.id].status == TaskStatus.SUCCEEDED
        assert manager.tasks[task.id].retry_count == 1

    asyncio.run(scenario())
