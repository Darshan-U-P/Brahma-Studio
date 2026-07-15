from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path


class SymbolKind(StrEnum):
    FUNCTION = "function"
    METHOD = "method"
    CLASS = "class"
    INTERFACE = "interface"
    ENUM = "enum"
    STRUCT = "struct"
    IMPORT = "import"
    EXPORT = "export"
    VARIABLE = "variable"
    CONSTANT = "constant"
    MODULE = "module"
    COMMENT = "comment"


@dataclass(slots=True)
class WorkspaceMetadata:
    id: str
    name: str
    location: Path
    git_repository: str | None = None
    language: str | None = None
    framework: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    last_opened_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    last_indexed_at: datetime | None = None
    file_count: int = 0
    dependency_count: int = 0
    favorite: bool = False
    open: bool = True


@dataclass(slots=True)
class FileMetadata:
    id: str
    workspace_id: str
    path: Path
    relative_path: str
    language: str
    checksum: str
    modified_at: datetime
    size: int
    indexed_at: datetime | None = None


@dataclass(slots=True)
class SymbolRecord:
    id: str
    workspace_id: str
    name: str
    kind: SymbolKind
    language: str
    file_path: str
    line: int
    column: int
    parent_id: str | None = None
    children: list[str] = field(default_factory=list)
    visibility: str | None = None
    documentation: str | None = None
    references: list[str] = field(default_factory=list)
    signature: str | None = None
    return_type: str | None = None
    parameters: list[str] = field(default_factory=list)


@dataclass(slots=True)
class DependencyEdge:
    workspace_id: str
    source: str
    target: str
    kind: str
    line: int
    optional: bool = False


@dataclass(slots=True)
class SearchResult:
    path: str
    score: float
    kind: str
    snippet: str
    line: int = 1
    symbol: str | None = None
