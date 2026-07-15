from __future__ import annotations

import asyncio
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.agents.registry import build_agents
from app.core.contracts import AgentRole
from app.execution.tasks import TaskManager
from app.models.execution import TaskStatus
from app.models.orchestration import (
    AgentTimelineEvent,
    ApprovalRequest,
    ContextSnapshot,
    ExecutionPlan,
    PlanNode,
    PlanNodeStatus,
    PlanStatus,
    TimelineEventType,
)
from app.orchestration.context_budget import ContextBudgeter
from app.orchestration.planning import PlanningEngine
from app.orchestration.prompt_manager import PromptManager
from app.services.workspace import WorkspaceService


class ConflictDetector:
    def detect(self, running_nodes: list[PlanNode], candidate: PlanNode) -> list[str]:
        conflicts: list[str] = []
        candidate_writes = set(candidate.writes)
        for node in running_nodes:
            overlap = candidate_writes & set(node.writes)
            conflicts.extend(sorted(overlap))
        return conflicts


class ValidationPipeline:
    def configured_steps(self, workspace_root: Path) -> list[dict[str, Any]]:
        steps: list[dict[str, Any]] = []
        if (workspace_root / "package.json").exists():
            steps.append({"tool": "terminal", "arguments": {"command": "npm run lint --if-present", "timeout": 180}})
            steps.append({"tool": "terminal", "arguments": {"command": "npm test --if-present", "timeout": 300}})
        if (workspace_root / "pyproject.toml").exists() or (workspace_root / "pytest.ini").exists():
            steps.append({"tool": "terminal", "arguments": {"command": "python -m pytest -q", "timeout": 300}})
        return steps


class OrchestratorService:
    """Planner-led multi-agent orchestration over repository intelligence and execution runtime."""

    approval_actions = ["git push", "git reset --hard", "rm -rf", "alembic upgrade", "prisma migrate", "npm install", "pnpm install", "pip install"]

    def __init__(self, workspace_service: WorkspaceService, task_manager: TaskManager) -> None:
        self.workspace_service = workspace_service
        self.task_manager = task_manager
        self.planning = PlanningEngine()
        self.prompt_manager = PromptManager()
        self.context_budgeter = ContextBudgeter()
        self.conflicts = ConflictDetector()
        self.validation = ValidationPipeline()
        self.agents = build_agents()
        self.plans: dict[str, ExecutionPlan] = {}
        self.timeline: dict[str, list[AgentTimelineEvent]] = {}
        self.approvals: dict[str, ApprovalRequest] = {}
        self.context_snapshots: dict[str, ContextSnapshot] = {}
        self._paused: set[str] = set()
        self._cancelled: set[str] = set()

    def create_orchestration(self, goal: str, workspace_id: str) -> ExecutionPlan:
        plan = self.planning.create_plan(goal, workspace_id)
        self.plans[plan.id] = plan
        self.timeline[plan.id] = []
        self._event(plan.id, None, None, TimelineEventType.PLAN_CREATED, f"Created plan for: {goal}")
        return plan

    def pause(self, plan_id: str) -> ExecutionPlan:
        self._paused.add(plan_id)
        self.plans[plan_id].status = PlanStatus.PAUSED
        self._touch(self.plans[plan_id])
        return self.plans[plan_id]

    def resume(self, plan_id: str) -> ExecutionPlan:
        self._paused.discard(plan_id)
        plan = self.plans[plan_id]
        if plan.status == PlanStatus.PAUSED:
            plan.status = PlanStatus.RUNNING
        self._touch(plan)
        return plan

    def cancel(self, plan_id: str) -> ExecutionPlan:
        self._cancelled.add(plan_id)
        plan = self.plans[plan_id]
        plan.status = PlanStatus.CANCELLED
        self._touch(plan)
        return plan

    def approve(self, approval_id: str, approved: bool) -> ApprovalRequest:
        approval = self.approvals[approval_id]
        approval.approved = approved
        approval.resolved_at = datetime.now(UTC)
        if approved:
            self.resume(approval.plan_id)
        return approval

    async def run(self, plan_id: str) -> ExecutionPlan:
        plan = self.plans[plan_id]
        plan.status = PlanStatus.RUNNING
        while plan.status == PlanStatus.RUNNING:
            if plan_id in self._cancelled:
                plan.status = PlanStatus.CANCELLED
                break
            if plan_id in self._paused:
                plan.status = PlanStatus.PAUSED
                break
            ready = self.planning.ready_nodes(plan)
            if not ready:
                if all(node.status == PlanNodeStatus.SUCCEEDED for node in plan.nodes.values()):
                    plan.status = PlanStatus.SUCCEEDED
                    plan.summary = self._summarize(plan)
                    self._event(plan.id, None, None, TimelineEventType.PLAN_COMPLETED, plan.summary)
                elif any(node.status == PlanNodeStatus.FAILED for node in plan.nodes.values()):
                    plan.status = PlanStatus.FAILED
                    plan.summary = "Plan failed; see timeline for failed agent node."
                break
            await self._run_ready_nodes(plan, ready)
        self._touch(plan)
        return plan

    async def _run_ready_nodes(self, plan: ExecutionPlan, ready: list[str]) -> None:
        running: list[PlanNode] = []
        batches: list[PlanNode] = []
        for node_id in ready:
            node = plan.nodes[node_id]
            if self.conflicts.detect(running, node):
                continue
            running.append(node)
            batches.append(node)
        await asyncio.gather(*(self._run_node(plan, node) for node in batches))

    async def _run_node(self, plan: ExecutionPlan, node: PlanNode) -> None:
        node.status = PlanNodeStatus.RUNNING
        self._event(plan.id, node.id, node.agent, TimelineEventType.AGENT_STARTED, f"{node.agent.value} started {node.title}")
        context = self._context_for(plan, node)
        prompt = self.prompt_manager.render(node.agent, node.description, context.summary + "\n" + context.text, 4000)
        decision = await self.agents[node.agent].execute(node.description, {"prompt": prompt, "context_snapshot": asdict(context)})
        self._event(plan.id, node.id, node.agent, TimelineEventType.AGENT_DECISION, "Agent produced structured decision", decision=decision)
        approval = self._approval_required(plan, node, decision)
        if approval:
            node.status = PlanNodeStatus.WAITING_APPROVAL
            plan.status = PlanStatus.WAITING_APPROVAL
            self._paused.add(plan.id)
            self._event(plan.id, node.id, node.agent, TimelineEventType.APPROVAL_REQUESTED, approval.reason, approval_id=approval.id)
            return
        task = self.task_manager.create_task(node.title, node.description, node.agent.value, plan.workspace_id, priority=node.priority)
        node.task_id = task.id
        steps = self._steps_for_node(plan, node, decision)
        self._event(plan.id, node.id, node.agent, TimelineEventType.TOOL_CALL, f"Executing {len(steps)} runtime steps", steps=steps)
        workspace_root = self.workspace_service.workspaces[plan.workspace_id].location
        result = await self.task_manager.run_tool_task(task.id, workspace_root, steps)
        node.result = {"task": asdict(result)}
        if result.status == TaskStatus.SUCCEEDED:
            node.status = PlanNodeStatus.SUCCEEDED
            self._event(plan.id, node.id, node.agent, TimelineEventType.VALIDATION, "Node succeeded")
        else:
            await self._recover(plan, node, result.errors)
        self._touch(plan)

    def _context_for(self, plan: ExecutionPlan, node: PlanNode) -> ContextSnapshot:
        retrieved = self.workspace_service.retrieve_context(plan.workspace_id, node.description, limit=6)
        budgeted = self.context_budgeter.fit(retrieved, 4000)
        snapshot = ContextSnapshot(str(uuid4()), plan.id, node.id, 4000, budgeted.estimated_tokens, budgeted.files, budgeted.summary, budgeted.text)
        self.context_snapshots[snapshot.id] = snapshot
        return snapshot

    def _steps_for_node(self, plan: ExecutionPlan, node: PlanNode, decision: dict[str, Any]) -> list[dict[str, Any]]:
        workspace_root = self.workspace_service.workspaces[plan.workspace_id].location
        if node.agent == AgentRole.TESTING:
            return self.validation.configured_steps(workspace_root)
        if node.agent in {AgentRole.RESEARCH, AgentRole.ARCHITECT, AgentRole.REVIEWER, AgentRole.DOCUMENTATION}:
            return []
        tool_steps = decision.get("tool_steps") if isinstance(decision, dict) else None
        return list(tool_steps) if isinstance(tool_steps, list) else []

    async def _recover(self, plan: ExecutionPlan, node: PlanNode, errors: list[str]) -> None:
        self._event(plan.id, node.id, node.agent, TimelineEventType.ERROR, "Node failed", errors=errors)
        if node.retry_count < node.max_retries:
            node.retry_count += 1
            node.status = PlanNodeStatus.PENDING
            self._event(plan.id, node.id, node.agent, TimelineEventType.RETRY, f"Retrying node; attempt {node.retry_count}")
        else:
            debugger = next((candidate for candidate in plan.nodes.values() if candidate.agent == AgentRole.DEBUGGER), None)
            if debugger is None:
                from app.models.orchestration import new_node

                debugger = new_node(plan.id, "Recover failed execution", "Inspect errors and propose correction plan.", AgentRole.DEBUGGER, [node.id], node.priority + 1)
                plan.nodes[debugger.id] = debugger
            node.status = PlanNodeStatus.FAILED

    def _approval_required(self, plan: ExecutionPlan, node: PlanNode, decision: dict[str, Any]) -> ApprovalRequest | None:
        text = str(decision).lower()
        if not any(action in text for action in self.approval_actions):
            return None
        approval = ApprovalRequest(str(uuid4()), plan.id, node.id, "Human approval required for destructive or external side-effect action.", text[:500])
        self.approvals[approval.id] = approval
        return approval

    def _event(self, plan_id: str, node_id: str | None, agent: AgentRole | None, event_type: TimelineEventType, message: str, **metadata: Any) -> None:
        self.timeline.setdefault(plan_id, []).append(AgentTimelineEvent(str(uuid4()), plan_id, node_id, agent, event_type, message, metadata=metadata))

    def _touch(self, plan: ExecutionPlan) -> None:
        plan.updated_at = datetime.now(UTC)

    def _summarize(self, plan: ExecutionPlan) -> str:
        completed = sum(1 for node in plan.nodes.values() if node.status == PlanNodeStatus.SUCCEEDED)
        return f"Completed {completed}/{len(plan.nodes)} plan nodes for goal: {plan.goal}"
