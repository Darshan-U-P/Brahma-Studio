from __future__ import annotations

import re

from app.models.version_control import PullRequestDraft, PatchStats


class CommitIntelligence:
    def conventional_type(self, files: list[str]) -> str:
        if files and all(path.endswith(('.md', '.txt')) or '/docs/' in path for path in files):
            return 'docs'
        if any('test' in path.lower() for path in files):
            return 'test'
        if any(path.endswith(('.css', '.tsx', '.ts', '.py', '.rs', '.go', '.java')) for path in files):
            return 'feat'
        return 'chore'

    def generate_commit(self, diff: str, files: list[str], stats: PatchStats, scope: str | None = None) -> tuple[str, str]:
        change_type = self.conventional_type(files)
        scope_text = f"({scope})" if scope else ""
        summary = self._summarize_diff(diff, files)
        title = f"{change_type}{scope_text}: {summary}"
        body = [f"Changed files: {stats.changed_files}", f"Added lines: {stats.added_lines}", f"Deleted lines: {stats.deleted_lines}"]
        if stats.binary_files:
            body.append(f"Binary files: {', '.join(stats.binary_files)}")
        if stats.renamed_files:
            body.append("Renames: " + ", ".join(f"{old} -> {new}" for old, new in stats.renamed_files))
        return title[:72], "\n".join(body)

    def recommend_branch(self, goal: str) -> str:
        lower = goal.lower()
        prefix = 'feature'
        if 'bug' in lower or 'fix' in lower:
            prefix = 'bugfix'
        elif 'refactor' in lower:
            prefix = 'refactor'
        elif 'doc' in lower:
            prefix = 'docs'
        elif 'test' in lower:
            prefix = 'test'
        elif 'release' in lower:
            prefix = 'release'
        elif 'hotfix' in lower:
            prefix = 'hotfix'
        slug = re.sub(r'[^a-z0-9]+', '-', lower).strip('-')[:48] or 'work'
        return f"{prefix}/{slug}"

    def pr_draft(self, title: str, diff_summary: str, testing_notes: str = 'Not run') -> PullRequestDraft:
        body = f"## Summary\n{diff_summary}\n\n## Testing\n{testing_notes}\n\n## Breaking Changes\nNone identified.\n\n## Migration Notes\nNone.\n\n## Screenshots\n_Not applicable / pending._"
        return PullRequestDraft(title, body, ['Summary reviewed', 'Tests documented', 'Breaking changes considered'], testing_notes)

    def _summarize_diff(self, diff: str, files: list[str]) -> str:
        if files:
            first = files[0].split('/')[-1]
            return f"update {first}" if len(files) == 1 else f"update {len(files)} files"
        if 'new file mode' in diff:
            return 'add files'
        return 'update repository'


class CodeReviewIntelligence:
    def review_diff(self, diff: str) -> list[dict[str, str]]:
        findings: list[dict[str, str]] = []
        added_lines = [line[1:] for line in diff.splitlines() if line.startswith('+') and not line.startswith('+++')]
        for line in added_lines:
            lowered = line.lower()
            if 'password' in lowered or 'secret' in lowered or 'api_key' in lowered:
                findings.append({'severity': 'high', 'category': 'security', 'message': 'Potential secret introduced in diff.'})
            if 'todo' in lowered:
                findings.append({'severity': 'low', 'category': 'style', 'message': 'TODO added; ensure it is tracked.'})
            if len(line) > 140:
                findings.append({'severity': 'medium', 'category': 'maintainability', 'message': 'Very long line added.'})
        if len(added_lines) > 300:
            findings.append({'severity': 'medium', 'category': 'reviewability', 'message': 'Large diff; consider splitting into smaller changes.'})
        return findings
