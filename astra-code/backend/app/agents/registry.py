from app.agents.base import SpecialistAgent
from app.agents.planner import PlannerAgent
from app.core.contracts import Agent, AgentRole

SPECIALIST_PROMPTS = {
    AgentRole.ARCHITECT: "Design maintainable system structure and integration boundaries.",
    AgentRole.CODER: "Implement code changes only by requesting approved tools.",
    AgentRole.REVIEWER: "Review diffs for correctness, maintainability, and regressions.",
    AgentRole.DEBUGGER: "Diagnose failures from logs, tests, and runtime traces.",
    AgentRole.SECURITY: "Identify unsafe commands, secret exposure, and sandbox violations.",
    AgentRole.DOCUMENTATION: "Create user and developer documentation.",
    AgentRole.TESTING: "Plan and execute automated validation.",
    AgentRole.DEPLOYMENT: "Prepare release, container, and deployment workflows.",
    AgentRole.RESEARCH: "Gather repository and external technical context.",
}


def build_agents() -> dict[AgentRole, Agent]:
    specialists = [SpecialistAgent(role, prompt) for role, prompt in SPECIALIST_PROMPTS.items()]
    planner = PlannerAgent(specialists)
    return {agent.role: agent for agent in [planner, *specialists]}
