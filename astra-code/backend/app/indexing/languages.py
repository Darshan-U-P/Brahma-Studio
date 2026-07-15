from pathlib import Path

LANGUAGE_BY_SUFFIX = {
    ".py": "python", ".ts": "typescript", ".tsx": "typescript", ".js": "javascript",
    ".jsx": "javascript", ".java": "java", ".go": "go", ".rs": "rust", ".cs": "csharp",
    ".cpp": "cpp", ".cc": "cpp", ".cxx": "cpp", ".hpp": "cpp", ".h": "cpp",
    ".html": "html", ".css": "css", ".md": "markdown", ".yaml": "yaml", ".yml": "yaml",
    ".json": "json", ".sql": "sql",
}

SUPPORTED_LANGUAGES = set(LANGUAGE_BY_SUFFIX.values()) | {"dockerfile"}

IGNORE_DIRS = {
    ".git", "node_modules", "dist", "build", "venv", ".venv", ".pytest_cache", "__pycache__",
    ".next", "coverage", "target", "vendor", "bin", "obj",
}


def detect_language(path: Path) -> str | None:
    if path.name == "Dockerfile" or path.name.endswith(".Dockerfile"):
        return "dockerfile"
    return LANGUAGE_BY_SUFFIX.get(path.suffix.lower())
