from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from pathlib import Path

from app.indexing.languages import IGNORE_DIRS, detect_language
from app.indexing.parser import checksum_text
from app.models.repository import FileMetadata


class RepositoryScanner:
    """Scans supported source files while honoring repository-scale ignore rules."""

    def should_ignore(self, path: Path) -> bool:
        return any(part in IGNORE_DIRS for part in path.parts)

    def scan(self, workspace_id: str, root: Path) -> list[FileMetadata]:
        files: list[FileMetadata] = []
        for path in root.rglob("*"):
            if not path.is_file() or self.should_ignore(path.relative_to(root)):
                continue
            language = detect_language(path)
            if language is None:
                continue
            content = path.read_text(encoding="utf-8", errors="ignore")
            stat = path.stat()
            relative = path.relative_to(root).as_posix()
            file_id = hashlib.sha1(f"{workspace_id}:{relative}".encode()).hexdigest()
            files.append(FileMetadata(file_id, workspace_id, path, relative, language, checksum_text(content), datetime.fromtimestamp(stat.st_mtime, UTC), stat.st_size))
        return files
