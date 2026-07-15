from typing import Any

from app.core.contracts import Agent, AgentRole


class SpecialistAgent(Agent):
    def __init__(self, role: AgentRole, system_prompt: str) -> None:
        self.role = role
        self.system_prompt = system_prompt

    async def execute(self, objective: str, context: dict[str, Any]) -> dict[str, Any]:
        return {
            "role": self.role.value,
            "objective": objective,
            "status": "ready",
            "guidance": self.system_prompt,
            "context_keys": sorted(context.keys()),
        }
