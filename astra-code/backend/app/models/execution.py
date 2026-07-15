from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any
from uuid import uuid4


class TaskStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    WAITING = "waiting"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    PAUSED = "paused"


class PermissionMode(StrEnum):
    READ_ONLY = "read_only"
    ASK_FIRST = "ask_first"
    TRUSTED_WORKSPACE = "trusted_workspace"
    FULL_ACCESS = "full_access"


class LogLevel(StrEnum):
    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


@dataclass(slots=True)
class ExecutionLog:
    id: str
    task_id: str | None
    source: str
    level: LogLevel
    message: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class TaskRecord:
    id: str
    name: str
    description: str
    agent: str
    workspace_id: str
    status: TaskStatus = TaskStatus.QUEUED
    progress: float = 0.0
    start_time: datetime | None = None
    end_time: datetime | None = None
    parent_task_id: str | None = None
    child_task_ids: list[str] = field(default_factory=list)
    retry_count: int = 0
    logs: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    result: dict[str, Any] | None = None
    priority: int = 100

    @property
    def duration_seconds(self) -> float | None:
        if not self.start_time:
            return None
        end = self.end_time or datetime.now(UTC)
        return (end - self.start_time).total_seconds()


@dataclass(slots=True)
class FileSnapshot:
    path: Path
    existed_before: bool
    before: bytes | None
    after: bytes | None = None


@dataclass(slots=True)
class RollbackRecord:
    id: str
    task_id: str
    tool_execution_id: str
    snapshots: list[FileSnapshot]
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    rolled_back_at: datetime | None = None


@dataclass(slots=True)
class ToolExecutionRecord:
    id: str
    task_id: str
    tool_name: str
    arguments: dict[str, Any]
    started_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    ended_at: datetime | None = None
    ok: bool = False
    output: Any = None
    error: str | None = None
    exit_code: int | None = None
    diff: str | None = None


def new_task(name: str, description: str, agent: str, workspace_id: str, parent_task_id: str | None = None, priority: int = 100) -> TaskRecord:
    return TaskRecord(str(uuid4()), name, description, agent, workspace_id, parent_task_id=parent_task_id, priority=priority)
