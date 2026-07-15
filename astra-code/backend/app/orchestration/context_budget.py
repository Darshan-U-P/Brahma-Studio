from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class BudgetedContext:
    text: str
    estimated_tokens: int
    files: list[str]
    summary: str


class ContextBudgeter:
    def estimate_tokens(self, text: str) -> int:
        return max(1, len(text) // 4)

    def fit(self, retrieved: dict[str, Any], token_budget: int = 4000) -> BudgetedContext:
        chunks: list[str] = []
        files: list[str] = []
        used = 0
        for item in retrieved.get("files", []):
            content = str(item.get("content", ""))
            path = str(item.get("path", ""))
            tokens = self.estimate_tokens(content)
            if used + tokens > token_budget and chunks:
                break
            chunks.append(f"File: {path}\n{content}")
            files.append(path)
            used += min(tokens, token_budget - used)
            if used >= token_budget:
                break
        text = "\n\n".join(chunks)
        return BudgetedContext(text, self.estimate_tokens(text), files, f"Selected {len(files)} relevant files within {token_budget} token budget.")
