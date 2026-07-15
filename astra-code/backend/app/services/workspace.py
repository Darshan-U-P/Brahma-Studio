from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from pathlib import Path
from dataclasses import asdict
from typing import Any

from app.embeddings.service import EmbeddingRecord, EmbeddingService
from app.indexing.dependency_graph import DependencyGraph
from app.indexing.parser import CodeParser
from app.indexing.scanner import RepositoryScanner
from app.indexing.search import SearchEngine
from app.models.repository import DependencyEdge, FileMetadata, SearchResult, SymbolRecord, WorkspaceMetadata


class WorkspaceService:
    """Coordinates workspace lifecycle, incremental indexing, search and agent context retrieval."""

    def __init__(self, approved_roots: list[str]) -> None:
        self.approved_roots = [Path(root).resolve() for root in approved_roots]
        for root in self.approved_roots:
            root.mkdir(parents=True, exist_ok=True)
        self.workspaces: dict[str, WorkspaceMetadata] = {}
        self.current_workspace_id: str | None = None
        self.files: dict[str, dict[str, FileMetadata]] = {}
        self.symbols: dict[str, list[SymbolRecord]] = {}
        self.embeddings: dict[str, list[EmbeddingRecord]] = {}
        self.scanner = RepositoryScanner()
        self.parser = CodeParser()
        self.embedding_service = EmbeddingService()
        self.search_engine = SearchEngine(self.embedding_service)
        self.dependency_graph = DependencyGraph()

    def _validate_location(self, location: str) -> Path:
        path = Path(location).resolve()
        if not any(path == root or root in path.parents for root in self.approved_roots):
            raise ValueError("Workspace location is outside approved roots")
        path.mkdir(parents=True, exist_ok=True)
        return path

    def open_workspace(self, location: str, favorite: bool = False) -> WorkspaceMetadata:
        path = self._validate_location(location)
        workspace_id = hashlib.sha1(str(path).encode()).hexdigest()
        metadata = self.workspaces.get(workspace_id) or WorkspaceMetadata(workspace_id, path.name, path)
        metadata.open = True
        metadata.favorite = favorite or metadata.favorite
        metadata.last_opened_at = datetime.now(UTC)
        git_dir = path / ".git"
        metadata.git_repository = str(path) if git_dir.exists() else None
        self.workspaces[workspace_id] = metadata
        self.current_workspace_id = workspace_id
        self.index_workspace(workspace_id)
        return metadata

    def close_workspace(self, workspace_id: str) -> None:
        self.workspaces[workspace_id].open = False
        if self.current_workspace_id == workspace_id:
            self.current_workspace_id = None

    def switch_workspace(self, workspace_id: str) -> WorkspaceMetadata:
        self.current_workspace_id = workspace_id
        self.workspaces[workspace_id].last_opened_at = datetime.now(UTC)
        return self.workspaces[workspace_id]

    def recent_workspaces(self) -> list[WorkspaceMetadata]:
        return sorted(self.workspaces.values(), key=lambda workspace: workspace.last_opened_at, reverse=True)

    def favorite_workspaces(self) -> list[WorkspaceMetadata]:
        return [workspace for workspace in self.recent_workspaces() if workspace.favorite]

    def index_workspace(self, workspace_id: str) -> dict[str, Any]:
        workspace = self.workspaces[workspace_id]
        scanned = {file.relative_path: file for file in self.scanner.scan(workspace_id, workspace.location)}
        previous = self.files.get(workspace_id, {})
        added = sorted(set(scanned) - set(previous))
        deleted = sorted(set(previous) - set(scanned))
        modified = sorted(path for path in set(scanned) & set(previous) if scanned[path].checksum != previous[path].checksum)
        affected = added + modified
        retained_symbols = [symbol for symbol in self.symbols.get(workspace_id, []) if symbol.file_path not in affected and symbol.file_path not in deleted]
        retained_edges = [edge for edge in self.dependency_graph.for_workspace(workspace_id) if edge.source not in affected and edge.source not in deleted]
        retained_embeddings = [record for record in self.embeddings.get(workspace_id, []) if record.source_id not in affected and not any(record.source_id.endswith(f"#{path}") for path in deleted)]
        new_symbols: list[SymbolRecord] = []
        new_edges: list[DependencyEdge] = []
        new_embeddings: list[EmbeddingRecord] = []
        for relative_path in affected:
            file = scanned[relative_path]
            content = file.path.read_text(encoding="utf-8", errors="ignore")
            symbols, edges = self.parser.parse(file, content)
            file.indexed_at = datetime.now(UTC)
            new_symbols.extend(symbols)
            new_edges.extend(edges)
            text = f"{relative_path}\n{content[:4000]}"
            new_embeddings.append(EmbeddingRecord(hashlib.sha1(f"file:{file.id}".encode()).hexdigest(), workspace_id, "file", relative_path, text, self.embedding_service.embed(text)))
            for symbol in symbols:
                symbol_text = " ".join(part for part in [symbol.name, symbol.signature, symbol.documentation] if part)
                new_embeddings.append(EmbeddingRecord(hashlib.sha1(f"symbol:{symbol.id}".encode()).hexdigest(), workspace_id, "symbol", f"{relative_path}:{symbol.line}", symbol_text, self.embedding_service.embed(symbol_text)))
        self.files[workspace_id] = scanned
        self.symbols[workspace_id] = retained_symbols + new_symbols
        self.embeddings[workspace_id] = retained_embeddings + new_embeddings
        self.dependency_graph.replace_workspace(workspace_id, retained_edges + new_edges)
        workspace.file_count = len(scanned)
        workspace.dependency_count = len(self.dependency_graph.for_workspace(workspace_id))
        workspace.last_indexed_at = datetime.now(UTC)
        languages = {file.language for file in scanned.values()}
        workspace.language = ", ".join(sorted(languages)) if languages else None
        workspace.framework = self._detect_framework(workspace.location)
        return {"workspace_id": workspace_id, "added": added, "modified": modified, "deleted": deleted, "file_count": workspace.file_count, "symbol_count": len(self.symbols[workspace_id])}

    def _detect_framework(self, root: Path) -> str | None:
        package_json = root / "package.json"
        if package_json.exists():
            text = package_json.read_text(errors="ignore")
            if "next" in text:
                return "Next.js"
            if "react" in text:
                return "React"
            return "Node"
        if (root / "pyproject.toml").exists():
            return "Python"
        return None

    def search(self, workspace_id: str, query: str, search_type: str = "hybrid") -> list[SearchResult]:
        files = list(self.files.get(workspace_id, {}).values())
        symbols = self.symbols.get(workspace_id, [])
        root = self.workspaces[workspace_id].location
        results: list[SearchResult] = []
        if search_type in {"hybrid", "filename"}:
            results.extend(self.search_engine.filename_search(files, query))
        if search_type in {"hybrid", "symbol", "class", "function", "import"}:
            kind = {"class": "class", "function": "function", "import": "import"}.get(search_type)
            results.extend(self.search_engine.symbol_search(symbols, query, kind))
        if search_type in {"hybrid", "text", "regex", "documentation"}:
            results.extend(self.search_engine.text_search(root, files, query, regex=search_type == "regex"))
        if search_type in {"hybrid", "semantic"}:
            results.extend(self.search_engine.semantic_search(self.embeddings.get(workspace_id, []), query))
        return sorted(results, key=lambda result: result.score, reverse=True)[:25]

    def retrieve_context(self, workspace_id: str, prompt: str, limit: int = 6) -> dict[str, Any]:
        results = self.search(workspace_id, prompt, "hybrid")[:limit]
        files = []
        for result in results:
            path = result.path.split(":", 1)[0]
            file_path = self.workspaces[workspace_id].location / path
            if file_path.exists() and file_path.is_file():
                files.append({"path": path, "score": result.score, "content": file_path.read_text(encoding="utf-8", errors="ignore")[:4000]})
        return {"workspace_id": workspace_id, "intent": "code_context", "results": [asdict(result) for result in results], "files": files}
