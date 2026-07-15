from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass

from app.services.workspace import WorkspaceService


@dataclass(slots=True)
class WorkspaceEvent:
    type: str
    workspace_id: str
    payload: dict[str, object]


class WorkspaceWatcher:
    """Polling watcher that triggers incremental indexing and streams workspace events."""

    def __init__(self, service: WorkspaceService, interval_seconds: float = 2.0) -> None:
        self.service = service
        self.interval_seconds = interval_seconds
        self._running = False

    async def watch(self, workspace_id: str) -> AsyncIterator[WorkspaceEvent]:
        self._running = True
        while self._running:
            result = self.service.index_workspace(workspace_id)
            if result["added"] or result["modified"] or result["deleted"]:
                yield WorkspaceEvent("workspace.changed", workspace_id, result)
            await asyncio.sleep(self.interval_seconds)

    def stop(self) -> None:
        self._running = False
