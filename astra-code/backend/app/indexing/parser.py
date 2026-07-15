from __future__ import annotations

import ast
import hashlib
import re
from pathlib import Path

from app.models.repository import DependencyEdge, FileMetadata, SymbolKind, SymbolRecord

_DECLARATION_PATTERNS: dict[str, list[tuple[SymbolKind, re.Pattern[str]]]] = {
    "typescript": [
        (SymbolKind.CLASS, re.compile(r"^\s*export\s+class\s+(\w+)|^\s*class\s+(\w+)")),
        (SymbolKind.INTERFACE, re.compile(r"^\s*export\s+interface\s+(\w+)|^\s*interface\s+(\w+)")),
        (SymbolKind.FUNCTION, re.compile(r"^\s*export\s+function\s+(\w+)|^\s*function\s+(\w+)")),
        (SymbolKind.CONSTANT, re.compile(r"^\s*export\s+const\s+(\w+)|^\s*const\s+(\w+)")),
    ],
    "javascript": [
        (SymbolKind.CLASS, re.compile(r"^\s*class\s+(\w+)")),
        (SymbolKind.FUNCTION, re.compile(r"^\s*function\s+(\w+)")),
        (SymbolKind.CONSTANT, re.compile(r"^\s*(?:export\s+)?const\s+(\w+)")),
    ],
    "go": [(SymbolKind.FUNCTION, re.compile(r"^\s*func\s+(?:\([^)]*\)\s*)?(\w+)")), (SymbolKind.STRUCT, re.compile(r"^\s*type\s+(\w+)\s+struct"))],
    "rust": [(SymbolKind.FUNCTION, re.compile(r"^\s*(?:pub\s+)?fn\s+(\w+)")), (SymbolKind.STRUCT, re.compile(r"^\s*(?:pub\s+)?struct\s+(\w+)"))],
    "java": [(SymbolKind.CLASS, re.compile(r"\bclass\s+(\w+)")), (SymbolKind.INTERFACE, re.compile(r"\binterface\s+(\w+)"))],
    "csharp": [(SymbolKind.CLASS, re.compile(r"\bclass\s+(\w+)")), (SymbolKind.INTERFACE, re.compile(r"\binterface\s+(\w+)"))],
    "cpp": [(SymbolKind.CLASS, re.compile(r"\bclass\s+(\w+)")), (SymbolKind.STRUCT, re.compile(r"\bstruct\s+(\w+)"))],
}

_IMPORT_PATTERNS = [
    re.compile(r"^\s*import\s+(?:[^'\"]+from\s+)?['\"]([^'\"]+)['\"]"),
    re.compile(r"^\s*from\s+([\w.]+)\s+import\s+"),
    re.compile(r"^\s*require\(['\"]([^'\"]+)['\"]\)"),
    re.compile(r"^\s*use\s+([\w:]+)"),
    re.compile(r"^\s*#include\s+[<\"]([^>\"]+)"),
]


def checksum_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest()


class CodeParser:
    """Extracts symbols and dependencies with tree-sitter-ready parser boundaries.

    Python uses the standard AST for precise functions, classes, imports and docstrings. Other languages use
    conservative declaration regexes until their tree-sitter grammars are configured by deployment.
    """

    def parse(self, file: FileMetadata, content: str) -> tuple[list[SymbolRecord], list[DependencyEdge]]:
        if file.language == "python":
            return self._parse_python(file, content)
        return self._parse_generic(file, content)

    def _symbol_id(self, file: FileMetadata, name: str, kind: SymbolKind, line: int) -> str:
        return hashlib.sha1(f"{file.id}:{kind}:{name}:{line}".encode()).hexdigest()

    def _parse_python(self, file: FileMetadata, content: str) -> tuple[list[SymbolRecord], list[DependencyEdge]]:
        symbols: list[SymbolRecord] = []
        dependencies: list[DependencyEdge] = []
        tree = ast.parse(content)
        parents: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                target = node.module if isinstance(node, ast.ImportFrom) else node.names[0].name
                if target:
                    dependencies.append(DependencyEdge(file.workspace_id, file.relative_path, target, "import", node.lineno))
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                kind = SymbolKind.CLASS if isinstance(node, ast.ClassDef) else SymbolKind.FUNCTION
                doc = ast.get_docstring(node)
                signature = None
                params: list[str] = []
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    params = [arg.arg for arg in node.args.args]
                    signature = f"{node.name}({', '.join(params)})"
                symbol_id = self._symbol_id(file, node.name, kind, node.lineno)
                symbols.append(SymbolRecord(symbol_id, file.workspace_id, node.name, kind, file.language, file.relative_path, node.lineno, node.col_offset, parents[-1] if parents else None, documentation=doc, signature=signature, parameters=params))
        return symbols, dependencies

    def _parse_generic(self, file: FileMetadata, content: str) -> tuple[list[SymbolRecord], list[DependencyEdge]]:
        symbols: list[SymbolRecord] = []
        dependencies: list[DependencyEdge] = []
        for line_no, line in enumerate(content.splitlines(), start=1):
            for pattern in _IMPORT_PATTERNS:
                match = pattern.search(line)
                if match:
                    dependencies.append(DependencyEdge(file.workspace_id, file.relative_path, match.group(1), "import", line_no))
                    break
            for kind, pattern in _DECLARATION_PATTERNS.get(file.language, []):
                match = pattern.search(line)
                if match:
                    name = next(group for group in match.groups() if group)
                    symbols.append(SymbolRecord(self._symbol_id(file, name, kind, line_no), file.workspace_id, name, kind, file.language, file.relative_path, line_no, line.find(name), signature=line.strip()))
                    break
        return symbols, dependencies
