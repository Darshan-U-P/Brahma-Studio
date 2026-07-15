from __future__ import annotations

from app.models.execution import ExecutionLog, LogLevel


class ExecutionLogger:
    def __init__(self) -> None:
        self.logs: list[ExecutionLog] = []

    def write(self, source: str, message: str, task_id: str | None = None, level: LogLevel = LogLevel.INFO, **metadata: object) -> ExecutionLog:
        log = ExecutionLog(str(len(self.logs) + 1), task_id, source, level, message, metadata=metadata)
        self.logs.append(log)
        return log

    def list(self, task_id: str | None = None) -> list[ExecutionLog]:
        if task_id is None:
            return list(self.logs)
        return [log for log in self.logs if log.task_id == task_id]
