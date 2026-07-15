from __future__ import annotations

import shlex
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.execution.permissions import PermissionService
from app.models.version_control import CommitInfo, GitActionRisk, GitOperationResult, GitRemote, GitStatus, MergeConflict, PatchStats, new_event


class GitService:
    destructive_actions = {"reset_hard", "clean_force", "branch_delete", "rebase", "force_push"}

    def __init__(self, permission_service: PermissionService | None = None) -> None:
        self.permissions = permission_service or PermissionService()
        self.events = []

    def _run(self, repo: Path, args: list[str], check: bool = False) -> GitOperationResult:
        command = ["git", *args]
        process = subprocess.run(command, cwd=repo, text=True, capture_output=True, check=False)
        result = GitOperationResult(process.returncode == 0, " ".join(shlex.quote(part) for part in command), process.stdout, process.stderr or None, metadata={"exit_code": process.returncode})
        if check and not result.ok:
            raise RuntimeError(result.error or result.output)
        self.events.append(new_event(args[0] if args else "git", str(repo), result.output or result.error or "git command executed", command=command, ok=result.ok))
        return result

    def approval_required(self, action: str) -> GitOperationResult | None:
        if action in self.destructive_actions:
            return GitOperationResult(False, action, requires_approval=True, error="Git action requires human approval")
        return None

    def init(self, path: Path) -> GitOperationResult:
        path.mkdir(parents=True, exist_ok=True)
        return self._run(path, ["init"])

    def clone(self, url: str, destination: Path, branch: str | None = None) -> GitOperationResult:
        args = ["clone", url, str(destination)]
        if branch:
            args.extend(["--branch", branch])
        return self._run(destination.parent, args)

    def status(self, repo: Path) -> GitStatus:
        root = Path(self._run(repo, ["rev-parse", "--show-toplevel"], check=True).output.strip())
        branch_result = self._run(root, ["branch", "--show-current"])
        current_branch = branch_result.output.strip() or None
        porcelain = self._run(root, ["status", "--porcelain=v1", "--branch"]).output.splitlines()
        staged: list[str] = []
        unstaged: list[str] = []
        untracked: list[str] = []
        ahead = behind = 0
        for line in porcelain:
            if line.startswith("##"):
                if "ahead" in line:
                    ahead = int(line.split("ahead ")[1].split("]")[0].split(",")[0])
                if "behind" in line:
                    behind = int(line.split("behind ")[1].split("]")[0].split(",")[0])
                continue
            if line.startswith("??"):
                untracked.append(line[3:])
                continue
            if line[0] != " ":
                staged.append(line[3:])
            if line[1] != " ":
                unstaged.append(line[3:])
        remotes = [GitRemote(*remote.split("\t", 1)) for remote in self._run(root, ["remote", "-v"]).output.splitlines() if "(fetch)" in remote for remote in [remote.replace(" (fetch)", "")]]
        last_commit = self._run(root, ["rev-parse", "--short", "HEAD"]).output.strip() or None
        lfs_enabled = (root / ".gitattributes").exists() and "filter=lfs" in (root / ".gitattributes").read_text(errors="ignore")
        return GitStatus(root, current_branch, bool(staged or unstaged or untracked), staged, unstaged, untracked, ahead, behind, remotes, last_commit, lfs_enabled)

    def stage(self, repo: Path, paths: list[str]) -> GitOperationResult:
        return self._run(repo, ["add", *paths])

    def unstage(self, repo: Path, paths: list[str]) -> GitOperationResult:
        return self._run(repo, ["restore", "--staged", *paths])

    def commit(self, repo: Path, title: str, description: str = "", amend: bool = False) -> GitOperationResult:
        args = ["commit", "-m", title]
        if description:
            args.extend(["-m", description])
        if amend:
            args.append("--amend")
        return self._run(repo, args)

    def branch_create(self, repo: Path, name: str, checkout: bool = False) -> GitOperationResult:
        return self._run(repo, ["checkout", "-b", name] if checkout else ["branch", name])

    def branch_delete(self, repo: Path, name: str, approved: bool = False) -> GitOperationResult:
        if not approved:
            required = self.approval_required("branch_delete")
            if required:
                return required
        return self._run(repo, ["branch", "-D", name])

    def checkout(self, repo: Path, ref: str) -> GitOperationResult:
        return self._run(repo, ["checkout", ref])

    def merge(self, repo: Path, ref: str, no_commit: bool = False) -> GitOperationResult:
        args = ["merge", ref]
        if no_commit:
            args.append("--no-commit")
        return self._run(repo, args)

    def cherry_pick(self, repo: Path, ref: str) -> GitOperationResult:
        return self._run(repo, ["cherry-pick", ref])

    def rebase(self, repo: Path, ref: str, approved: bool = False) -> GitOperationResult:
        if not approved:
            required = self.approval_required("rebase")
            if required:
                return required
        return self._run(repo, ["rebase", ref])

    def reset(self, repo: Path, mode: str, ref: str = "HEAD", approved: bool = False) -> GitOperationResult:
        if mode == "hard" and not approved:
            required = self.approval_required("reset_hard")
            if required:
                return required
        return self._run(repo, ["reset", f"--{mode}", ref])

    def stash(self, repo: Path, message: str | None = None) -> GitOperationResult:
        args = ["stash", "push"]
        if message:
            args.extend(["-m", message])
        return self._run(repo, args)

    def pop_stash(self, repo: Path) -> GitOperationResult:
        return self._run(repo, ["stash", "pop"])

    def tag(self, repo: Path, name: str, message: str | None = None) -> GitOperationResult:
        return self._run(repo, ["tag", "-a", name, "-m", message or name])

    def diff(self, repo: Path, staged: bool = False, ref: str | None = None) -> str:
        args = ["diff"]
        if staged:
            args.append("--staged")
        if ref:
            args.append(ref)
        return self._run(repo, args).output

    def patch_stats(self, repo: Path, staged: bool = False) -> PatchStats:
        args = ["diff", "--numstat", "--summary"]
        if staged:
            args.insert(1, "--staged")
        output = self._run(repo, args).output.splitlines()
        changed = added = deleted = 0
        renamed: list[tuple[str, str]] = []
        binary: list[str] = []
        for line in output:
            parts = line.split("\t")
            if len(parts) == 3:
                changed += 1
                if parts[0] == "-" or parts[1] == "-":
                    binary.append(parts[2])
                else:
                    added += int(parts[0])
                    deleted += int(parts[1])
            if line.strip().startswith("rename "):
                renamed.append((line.split(" from ")[-1].split(" to ")[0], line.split(" to ")[-1]))
        return PatchStats(changed, added, deleted, renamed, binary)

    def history(self, repo: Path, limit: int = 50, query: str | None = None) -> list[CommitInfo]:
        fmt = "%H%x1f%an%x1f%ae%x1f%aI%x1f%s%x1f%b"
        args = ["log", f"-{limit}", f"--pretty=format:{fmt}%x1e"]
        if query:
            args.insert(1, f"--grep={query}")
        raw = self._run(repo, args).output
        commits = []
        for record in raw.split("\x1e"):
            record = record.strip("\n")
            if not record:
                continue
            header = record.split("\x1f")
            if len(header) < 6:
                continue
            files = self._run(repo, ["show", "--pretty=format:", "--name-only", header[0]]).output.splitlines()
            commits.append(CommitInfo(header[0], header[1], header[2], datetime.fromisoformat(header[3]).astimezone(UTC), header[4], header[5], [line for line in files if line]))
        return commits

    def blame(self, repo: Path, path: str) -> str:
        return self._run(repo, ["blame", "--", path]).output

    def revert(self, repo: Path, ref: str) -> GitOperationResult:
        return self._run(repo, ["revert", "--no-edit", ref])

    def clean(self, repo: Path, approved: bool = False) -> GitOperationResult:
        if not approved:
            required = self.approval_required("clean_force")
            if required:
                return required
        return self._run(repo, ["clean", "-fd"])

    def conflicts(self, repo: Path) -> list[MergeConflict]:
        output = self._run(repo, ["diff", "--name-only", "--diff-filter=U"]).output.splitlines()
        conflicts = []
        for path in output:
            content = (repo / path).read_text(errors="ignore") if (repo / path).exists() else ""
            conflicts.append(MergeConflict(path, markers=content.count("<<<<<<<")))
        return conflicts
