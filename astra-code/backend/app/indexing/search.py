from __future__ import annotations

import re
from pathlib import Path

from app.embeddings.service import EmbeddingRecord, EmbeddingService
from app.models.repository import FileMetadata, SearchResult, SymbolRecord


class SearchEngine:
    def __init__(self, embeddings: EmbeddingService) -> None:
        self.embeddings = embeddings

    def filename_search(self, files: list[FileMetadata], query: str) -> list[SearchResult]:
        query_lower = query.lower()
        return [SearchResult(file.relative_path, 1.0 if Path(file.relative_path).name.lower() == query_lower else 0.6, "file", file.relative_path) for file in files if query_lower in file.relative_path.lower()]

    def symbol_search(self, symbols: list[SymbolRecord], query: str, kind: str | None = None) -> list[SearchResult]:
        query_lower = query.lower()
        results = []
        for symbol in symbols:
            if kind and symbol.kind != kind:
                continue
            if query_lower in symbol.name.lower():
                score = 1.0 if symbol.name.lower() == query_lower else 0.75
                results.append(SearchResult(symbol.file_path, score, symbol.kind.value, symbol.signature or symbol.name, symbol.line, symbol.name))
        return sorted(results, key=lambda result: result.score, reverse=True)

    def text_search(self, root: Path, files: list[FileMetadata], query: str, regex: bool = False) -> list[SearchResult]:
        results: list[SearchResult] = []
        pattern = re.compile(query) if regex else None
        for file in files:
            for line_no, line in enumerate((root / file.relative_path).read_text(encoding="utf-8", errors="ignore").splitlines(), start=1):
                matched = bool(pattern.search(line)) if pattern else query.lower() in line.lower()
                if matched:
                    results.append(SearchResult(file.relative_path, 0.5, "text", line.strip(), line_no))
        return results

    def semantic_search(self, records: list[EmbeddingRecord], query: str, limit: int = 10) -> list[SearchResult]:
        vector = self.embeddings.embed(query)
        ranked = sorted(records, key=lambda record: self.embeddings.similarity(vector, record.vector), reverse=True)
        return [SearchResult(record.source_id, self.embeddings.similarity(vector, record.vector), record.source_type, record.text[:240]) for record in ranked[:limit]]
