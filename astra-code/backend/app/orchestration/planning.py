from __future__ import annotations

from app.core.contracts import AgentRole
from app.models.orchestration import ExecutionPlan, new_node


class PlanningEngine:
    """Builds deterministic hierarchical DAGs that can later be replaced by LLM-authored plans."""

    def create_plan(self, goal: str, workspace_id: str) -> ExecutionPlan:
        from app.models.orchestration import new_plan

        plan = new_plan(goal, workspace_id)
        research = new_node(plan.id, "Understand repository context", "Gather relevant files, symbols, dependencies, and project memory.", AgentRole.RESEARCH, priority=10)
        architect = new_node(plan.id, "Design implementation approach", "Identify architecture impact and safe change strategy.", AgentRole.ARCHITECT, [research.id], 20)
        coder = new_node(plan.id, "Implement requested change", "Use tool runtime to apply minimal repository changes.", AgentRole.CODER, [architect.id], 30)
        testing = new_node(plan.id, "Run validation pipeline", "Run formatter, lint/static checks, and tests when configured.", AgentRole.TESTING, [coder.id], 40)
        reviewer = new_node(plan.id, "Review final diff", "Review code quality, security-sensitive operations, and completion criteria.", AgentRole.REVIEWER, [testing.id], 50)
        docs = new_node(plan.id, "Update documentation if needed", "Record user-facing and developer-facing changes.", AgentRole.DOCUMENTATION, [reviewer.id], 60)
        for node in [research, architect, coder, testing, reviewer, docs]:
            plan.nodes[node.id] = node
        return plan

    def ready_nodes(self, plan: ExecutionPlan) -> list[str]:
        ready = []
        succeeded = {node_id for node_id, node in plan.nodes.items() if node.status == "succeeded"}
        for node_id, node in plan.nodes.items():
            if node.status == "pending" and all(dep in succeeded for dep in node.dependencies):
                ready.append(node_id)
        return sorted(ready, key=lambda item: plan.nodes[item].priority)
