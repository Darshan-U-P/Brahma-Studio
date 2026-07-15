from __future__ import annotations

import difflib
from pathlib import Path


class DiffEngine:
    def unified_diff(self, path: str, before: str, after: str) -> str:
        return "".join(difflib.unified_diff(before.splitlines(True), after.splitlines(True), fromfile=f"a/{path}", tofile=f"b/{path}"))

    def side_by_side(self, before: str, after: str) -> list[dict[str, str | int | None]]:
        rows = []
        for index, line in enumerate(difflib.ndiff(before.splitlines(), after.splitlines()), start=1):
            if line.startswith("  "):
                rows.append({"line": index, "type": "unchanged", "before": line[2:], "after": line[2:]})
            elif line.startswith("- "):
                rows.append({"line": index, "type": "removed", "before": line[2:], "after": None})
            elif line.startswith("+ "):
                rows.append({"line": index, "type": "added", "before": None, "after": line[2:]})
        return rows

    def file_diff(self, root: Path, relative_path: str, after: str) -> str:
        path = root / relative_path
        before = path.read_text(encoding="utf-8", errors="ignore") if path.exists() else ""
        return self.unified_diff(relative_path, before, after)
