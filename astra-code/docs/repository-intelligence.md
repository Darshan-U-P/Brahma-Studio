# Repository Intelligence Engine

The Repository Intelligence Engine is the context source for Brahma Studio agents. It opens approved workspaces, scans supported source files, extracts symbols and dependencies, maintains embeddings, and returns focused retrieval context instead of sending entire repositories to the LLM.

## Workspace architecture

`WorkspaceService` owns workspace lifecycle operations: open, close, switch, recent projects, favorites, metadata, and indexing. Workspace locations are validated against approved roots before any filesystem access.

Stored metadata includes name, location, Git repository detection, languages, framework, creation time, last opened time, last indexed time, file count, and dependency count.

## Indexing flow

1. `RepositoryScanner` recursively scans supported source files while ignoring large generated folders such as `.git`, `node_modules`, `dist`, `build`, `.next`, `coverage`, `target`, `vendor`, `bin`, and `obj`.
2. File metadata records path, language, checksum, modified time, size, and index timestamp.
3. Incremental indexing compares checksums to detect added, modified, and deleted files.
4. Only affected files are reparsed and re-embedded.
5. Symbols, dependency edges, and embeddings for unaffected files are retained.

## Parser strategy

The parser boundary is tree-sitter-ready. Python uses the standard AST for robust class, function, import, signature, parameter, and docstring extraction. TypeScript, JavaScript, Java, Go, Rust, C#, C++, and web/config formats use conservative parsing patterns until deployment-specific tree-sitter grammars are installed.

## Embedding pipeline

`EmbeddingService` uses `sentence-transformers` when available. In constrained local/test environments it falls back to deterministic normalized token vectors so search and tests remain functional. Embedding records are created for files and symbols and are shaped for Qdrant storage.

## Search architecture

The search engine supports filename, symbol, class/function/import, text, regex, documentation, semantic, and hybrid search. Hybrid search combines structural and semantic signals, then ranks by score before returning a bounded result set.

## Context retrieval

`retrieve_context` performs hybrid search and returns a small, ranked set of files/snippets. This prevents agents from sending entire repositories to the LLM while still supplying relevant code, documentation, symbols, and dependency context.

## API and events

REST endpoints expose workspaces, indexing, symbols, search, dependencies, files, and status. `/ws/workspace` streams file-change and incremental-index events to the frontend.
