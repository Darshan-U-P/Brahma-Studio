# Git Engine, GitHub Integration, and Version Control Intelligence

The Version Control Engine lets Brahma Studio reason about and safely operate on Git repositories through backend services and auditable APIs.

## Git service

`GitService` wraps Git CLI operations for repository initialization, cloning, status, staging, unstaging, commits/amends, branch creation/deletion, checkout, merge, cherry-pick, rebase, reset, stash/pop, tags, diff, history, blame, revert, clean, remotes, conflict detection, and Git LFS awareness.

## Safety model

Destructive operations return approval-required results unless explicitly approved. This includes hard reset, force push, branch deletion, rebase, `git clean -fd`, and other history-rewrite or destructive actions. Every Git command records a Git event.

## Commit and branch intelligence

`CommitIntelligence` generates Conventional Commit titles, descriptions, changed-file summaries, line statistics, rename/binary notes, and branch names using configurable prefixes such as `feature/`, `bugfix/`, `refactor/`, `docs/`, `test/`, `release/`, and `hotfix/`.

## Diff and review intelligence

Diff APIs return unified diffs, patch statistics, rename/binary metadata, and reviewer findings. `CodeReviewIntelligence` flags potential secrets, very long lines, TODOs, and oversized diffs for reviewer-agent workflows.

## Merge conflict resolution

Conflict detection scans unmerged files and reports file paths plus conflict marker counts. The engine is prepared to surface merge previews and escalate conflicts that cannot be safely resolved automatically.

## GitHub integration

`GitHubService` supports PAT registration, enterprise API URLs, OAuth device-flow bootstrap metadata, repository listing, issues, pulls, PR creation, and review submission. Tokens are referenced through credential metadata and are never returned by API models.

## PR workflow

AI PR drafts include title, description, checklist, testing notes, breaking changes, migration notes, and screenshot placeholders. These drafts can be submitted through the GitHub PR API endpoint.

## UI

The React IDE now includes Git sidebar status, branch/dirty-state indicators, changed files, commit intelligence, review findings, and history-ready service/component foundations.
