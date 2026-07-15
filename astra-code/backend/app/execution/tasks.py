from __future__ import annotations

import asyncio
from collections import deque
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.execution.diff_engine import DiffEngine
from app.execution.logging import ExecutionLogger
from app.execution.permissions import PermissionService
from app.execution.tools import ToolRuntime
from app.models.execution import PermissionMode, RollbackRecord, TaskRecord, TaskStatus, ToolExecutionRecord, new_task


class TaskManager:
    """Queues tasks, executes runtime tools, records logs, supports retries, cancellation and rollback."""

    def __init__(self, permission_mode: PermissionMode = PermissionMode.TRUSTED_WORKSPACE, concurrency_limit: int = 2) -> None:
        self.logger = ExecutionLogger()
        self.permissions = PermissionService(permission_mode)
        self.diff_engine = DiffEngine()
        self.tool_runtime = ToolRuntime(self.permissions, self.logger, self.diff_engine)
        self.tasks: dict[str, TaskRecord] = {}
        self.queue: deque[str] = deque()
        self.tool_executions: dict[str, list[ToolExecutionRecord]] = {}
        self.rollback_records: dict[str, list[RollbackRecord]] = {}
        self.concurrency_limit = concurrency_limit
        self._running: set[str] = set()
        self._cancelled: set[str] = set()
        self._paused = False

    def create_task(self, name: str, description: str, agent: str, workspace_id: str, parent_task_id: str | None = None, priority: int = 100) -> TaskRecord:
        task = new_task(name, description, agent, workspace_id, parent_task_id, priority)
        self.tasks[task.id] = task
        self.tool_executions[task.id] = []
        self.rollback_records[task.id] = []
        if parent_task_id and parent_task_id in self.tasks:
            self.tasks[parent_task_id].child_task_ids.append(task.id)
        self.queue.append(task.id)
        self.logger.write("task", f"queued task {task.name}", task.id)
        return task

    def cancel(self, task_id: str) -> TaskRecord:
        task = self.tasks[task_id]
        self._cancelled.add(task_id)
        if task.status == TaskStatus.QUEUED:
            task.status = TaskStatus.CANCELLED
            task.end_time = datetime.now(UTC)
        self.logger.write("task", "task cancellation requested", task_id)
        return task

    def pause(self) -> None:
        self._paused = True

    def resume(self) -> None:
        self._paused = False

    async def run_tool_task(self, task_id: str, workspace_root: Path, steps: list[dict[str, Any]]) -> TaskRecord:
        task = self.tasks[task_id]
        if task_id in self._cancelled:
            task.status = TaskStatus.CANCELLED
            task.end_time = datetime.now(UTC)
            return task
        task.status = TaskStatus.RUNNING
        task.start_time = task.start_time or datetime.now(UTC)
        self._running.add(task_id)
        try:
            for index, step in enumerate(steps, start=1):
                if task_id in self._cancelled:
                    task.status = TaskStatus.CANCELLED
                    break
                record, rollback = await self.tool_runtime.execute(task_id, workspace_root, str(step["tool"]), dict(step.get("arguments", {})))
                self.tool_executions[task_id].append(record)
                if rollback:
                    self.rollback_records[task_id].append(rollback)
                if not record.ok:
                    task.errors.append(record.error or "tool failed")
                    task.status = TaskStatus.FAILED
                    break
                task.progress = index / len(steps)
            if task.status == TaskStatus.RUNNING:
                task.status = TaskStatus.SUCCEEDED
                task.result = {"tool_executions": len(self.tool_executions[task_id])}
        finally:
            task.end_time = datetime.now(UTC)
            self._running.discard(task_id)
            self.logger.write("task", f"task finished with status {task.status}", task_id)
        return task

    async def drain_queue(self, workspace_roots: dict[str, Path], steps_by_task: dict[str, list[dict[str, Any]]]) -> None:
        while self.queue:
            if self._paused:
                await asyncio.sleep(0.05)
                continue
            task_id = self.queue.popleft()
            task = self.tasks[task_id]
            if task.status == TaskStatus.CANCELLED:
                continue
            await self.run_tool_task(task_id, workspace_roots[task.workspace_id], steps_by_task.get(task_id, []))

    def retry(self, task_id: str) -> TaskRecord:
        task = self.tasks[task_id]
        task.retry_count += 1
        self._cancelled.discard(task_id)
        task.status = TaskStatus.QUEUED
        task.progress = 0.0
        task.errors.clear()
        task.end_time = None
        self.queue.append(task_id)
        self.logger.write("task", "task retry queued", task_id)
        return task

    async def rollback(self, task_id: str) -> list[str]:
        restored: list[str] = []
        for rollback in reversed(self.rollback_records.get(task_id, [])):
            tool_record = next((record for record in self.tool_executions[task_id] if record.id == rollback.tool_execution_id), None)
            if not tool_record:
                continue
            tool = self.tool_runtime.tools[tool_record.tool_name]
            await tool.rollback(rollback)
            rollback.rolled_back_at = datetime.now(UTC)
            restored.extend(str(snapshot.path) for snapshot in rollback.snapshots)
        self.logger.write("rollback", f"rolled back {len(restored)} snapshots", task_id)
        return restored
