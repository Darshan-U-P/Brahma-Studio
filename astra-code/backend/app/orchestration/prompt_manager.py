from __future__ import annotations

from dataclasses import dataclass

from app.core.contracts import AgentRole


@dataclass(frozen=True, slots=True)
class PromptTemplate:
    version: str
    role: AgentRole
    template: str


class PromptManager:
    def __init__(self) -> None:
        self.templates = {
            role: PromptTemplate("v1", role, "You are the {role} agent for Brahma Studio. Goal: {goal}. Context: {context}. Return structured decisions and tool requests only.")
            for role in AgentRole
        }

    def render(self, role: AgentRole, goal: str, context: str, token_budget: int) -> str:
        template = self.templates[role]
        trimmed_context = context[: max(0, token_budget * 4)]
        return template.template.format(role=role.value, goal=goal, context=trimmed_context)
