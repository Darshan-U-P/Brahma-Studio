from typing import Any

from app.core.contracts import Agent, AgentRole


class PlannerAgent(Agent):
    role = AgentRole.PLANNER

    def __init__(self, specialists: list[Agent]) -> None:
        self.specialists = specialists

    async def execute(self, objective: str, context: dict[str, Any]) -> dict[str, Any]:
        steps = []
        for agent in self.specialists:
            steps.append({"agent": agent.role.value, "task": f"Contribute to: {objective}"})
        return {"role": self.role.value, "objective": objective, "plan": steps}
