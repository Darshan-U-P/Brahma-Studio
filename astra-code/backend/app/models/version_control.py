from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any
from uuid import uuid4


class GitActionRisk(StrEnum):
    SAFE = "safe"
    APPROVAL_REQUIRED = "approval_required"


@dataclass(slots=True)
class GitRemote:
    name: str
    url: str


@dataclass(slots=True)
class GitStatus:
    repository_root: Path
    current_branch: str | None
    dirty: bool
    staged: list[str]
    unstaged: list[str]
    untracked: list[str]
    ahead: int = 0
    behind: int = 0
    remotes: list[GitRemote] = field(default_factory=list)
    last_commit: str | None = None
    lfs_enabled: bool = False


@dataclass(slots=True)
class CommitInfo:
    hash: str
    author: str
    email: str
    date: datetime
    title: str
    description: str
    files: list[str] = field(default_factory=list)


@dataclass(slots=True)
class PatchStats:
    changed_files: int
    added_lines: int
    deleted_lines: int
    renamed_files: list[tuple[str, str]] = field(default_factory=list)
    binary_files: list[str] = field(default_factory=list)


@dataclass(slots=True)
class GitOperationResult:
    ok: bool
    action: str
    output: str = ""
    error: str | None = None
    requires_approval: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class MergeConflict:
    path: str
    ours: str | None = None
    theirs: str | None = None
    base: str | None = None
    markers: int = 0


@dataclass(slots=True)
class PullRequestDraft:
    title: str
    body: str
    checklist: list[str]
    testing_notes: str
    breaking_changes: str | None = None
    migration_notes: str | None = None
    screenshots_placeholder: bool = True


@dataclass(slots=True)
class GitHubAccount:
    id: str
    username: str
    api_url: str
    token_ref: str
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(slots=True)
class GitEvent:
    id: str
    action: str
    repository: str
    message: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))
    metadata: dict[str, Any] = field(default_factory=dict)


def new_event(action: str, repository: str, message: str, **metadata: Any) -> GitEvent:
    return GitEvent(str(uuid4()), action, repository, message, metadata=metadata)
