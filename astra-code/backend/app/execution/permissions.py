from __future__ import annotations

import shlex
from dataclasses import dataclass
from pathlib import Path

from app.models.execution import PermissionMode


@dataclass(slots=True)
class PermissionDecision:
    allowed: bool
    reason: str
    requires_approval: bool = False


class PermissionService:
    destructive_tools = {"delete_file", "delete_folder", "git_reset"}
    shell_tools = {"terminal", "shell", "python", "docker"}
    install_commands = {"npm install", "pnpm install", "yarn add", "pip install", "uv add", "cargo install"}

    def __init__(self, mode: PermissionMode = PermissionMode.TRUSTED_WORKSPACE) -> None:
        self.mode = mode

    def validate_path(self, workspace_root: Path, candidate: str) -> Path:
        root = workspace_root.resolve()
        target = (root / candidate).resolve()
        if target != root and root not in target.parents:
            raise ValueError("Path escapes workspace")
        return target

    def validate_tool(self, tool_name: str, arguments: dict[str, object]) -> PermissionDecision:
        if self.mode == PermissionMode.FULL_ACCESS:
            return PermissionDecision(True, "full access")
        if self.mode == PermissionMode.READ_ONLY and tool_name not in {"read_file", "search"}:
            return PermissionDecision(False, "read-only mode blocks mutating tools")
        if tool_name in self.destructive_tools:
            return PermissionDecision(self.mode != PermissionMode.ASK_FIRST, "destructive operation requires approval", self.mode == PermissionMode.ASK_FIRST)
        if tool_name in self.shell_tools:
            command = str(arguments.get("command", ""))
            return self.validate_command(command)
        return PermissionDecision(True, "allowed")

    def validate_command(self, command: str) -> PermissionDecision:
        lowered = command.lower().strip()
        if not lowered:
            return PermissionDecision(False, "empty command")
        blocked = ["rm -rf /", "mkfs", ":(){", "shutdown", "reboot"]
        if any(pattern in lowered for pattern in blocked):
            return PermissionDecision(False, "blocked dangerous command")
        if any(lowered.startswith(prefix) for prefix in self.install_commands):
            return PermissionDecision(self.mode != PermissionMode.ASK_FIRST, "package installation requires approval", self.mode == PermissionMode.ASK_FIRST)
        if lowered.startswith("git push") or lowered.startswith("git reset"):
            return PermissionDecision(self.mode != PermissionMode.ASK_FIRST, "git remote/destructive command requires approval", self.mode == PermissionMode.ASK_FIRST)
        shlex.split(command)
        return PermissionDecision(True, "allowed")
