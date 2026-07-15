import asyncio
from pathlib import Path

from app.git.intelligence import CodeReviewIntelligence, CommitIntelligence
from app.git.service import GitService
from app.github.service import GitHubService


def run_git(repo: Path, *args: str) -> None:
    result = GitService()._run(repo, list(args))
    assert result.ok, result.error


def make_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    service = GitService()
    assert service.init(repo).ok
    run_git(repo, "config", "user.email", "test@example.com")
    run_git(repo, "config", "user.name", "Test User")
    (repo / "README.md").write_text("hello\n")
    service.stage(repo, ["README.md"])
    assert service.commit(repo, "docs: initial readme").ok
    return repo


def test_git_status_commit_history_and_diff(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    service = GitService()
    (repo / "README.md").write_text("hello\nworld\n")

    status = service.status(repo)
    diff = service.diff(repo)
    stats = service.patch_stats(repo)
    history = service.history(repo)

    assert status.current_branch in {"master", "main"}
    assert status.dirty
    assert "+world" in diff
    assert stats.changed_files == 1
    assert history[0].title == "docs: initial readme"


def test_branch_merge_and_conflict_detection(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    service = GitService()
    assert service.branch_create(repo, "feature/test", checkout=True).ok
    (repo / "README.md").write_text("feature\n")
    service.stage(repo, ["README.md"])
    assert service.commit(repo, "feat: feature edit").ok
    assert service.checkout(repo, "master").ok or service.checkout(repo, "main").ok
    (repo / "README.md").write_text("main\n")
    service.stage(repo, ["README.md"])
    assert service.commit(repo, "feat: main edit").ok

    result = service.merge(repo, "feature/test")

    assert not result.ok
    assert service.conflicts(repo)[0].path == "README.md"


def test_destructive_git_actions_require_approval(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    service = GitService()

    reset = service.reset(repo, "hard")
    clean = service.clean(repo)
    branch = service.branch_delete(repo, "missing")

    assert reset.requires_approval
    assert clean.requires_approval
    assert branch.requires_approval


def test_commit_and_pr_intelligence() -> None:
    intelligence = CommitIntelligence()
    title, body = intelligence.generate_commit("diff", ["docs/readme.md"], type("Stats", (), {"changed_files": 1, "added_lines": 2, "deleted_lines": 0, "binary_files": [], "renamed_files": []})())
    branch = intelligence.recommend_branch("Fix login bug")
    draft = intelligence.pr_draft("docs: update readme", "Updated docs", "pytest")

    assert title.startswith("docs:")
    assert branch.startswith("bugfix/")
    assert "## Summary" in draft.body
    assert draft.screenshots_placeholder


def test_code_review_detects_secret() -> None:
    findings = CodeReviewIntelligence().review_diff("+API_KEY='secret'\n")

    assert findings[0]["category"] == "security"


def test_github_pat_storage_and_device_flow() -> None:
    service = GitHubService(api_url="https://github.enterprise.test/api/v3")
    account = service.register_pat("octo", "ghp_secret", "https://github.enterprise.test/api/v3")
    flow = service.device_flow_start("client")

    assert account.username == "octo"
    assert "ghp_secret" not in account.token_ref
    assert flow["verification_uri"].startswith("https://github.com")
