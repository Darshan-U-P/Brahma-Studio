from pathlib import Path

from app.core.contracts import Tool, ToolCall, ToolResult


class WorkspacePathGuard:
    def __init__(self, workspace_root: str) -> None:
        self.workspace_root = Path(workspace_root).resolve()
        self.workspace_root.mkdir(parents=True, exist_ok=True)

    def resolve(self, relative_path: str) -> Path:
        target = (self.workspace_root / relative_path).resolve()
        if self.workspace_root not in target.parents and target != self.workspace_root:
            raise ValueError("Path escapes the selected workspace")
        return target


class ReadFileTool(Tool):
    name = "read_file"
    description = "Read a UTF-8 text file inside the workspace."

    def __init__(self, guard: WorkspacePathGuard) -> None:
        self.guard = guard

    async def run(self, call: ToolCall) -> ToolResult:
        path = self.guard.resolve(call.arguments["path"])
        return ToolResult(ok=True, output=path.read_text())


class WriteFileTool(Tool):
    name = "write_file"
    description = "Write a UTF-8 text file inside the workspace."

    def __init__(self, guard: WorkspacePathGuard) -> None:
        self.guard = guard

    async def run(self, call: ToolCall) -> ToolResult:
        path = self.guard.resolve(call.arguments["path"])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(call.arguments.get("content", ""))
        return ToolResult(ok=True, output={"path": str(path)})
