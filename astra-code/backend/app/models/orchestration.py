from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import uuid4

from app.core.contracts import AgentRole


class PlanStatus(StrEnum):
    DRAFT = "draft"
    RUNNING = "running"
    PAUSED = "paused"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    WAITING_APPROVAL = "waiting_approval"


class PlanNodeStatus(StrEnum):
    PENDING = "pending"
    READY = "ready"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    SKIPPED = "skipped"
    WAITING_APPROVAL = "waiting_approval"


class TimelineEventType(StrEnum):
    PLAN_CREATED = "plan.created"
    AGENT_STARTED = "agent.started"
    AGENT_DECISION = "agent.decision"
    TOOL_CALL = "tool.call"
    VALIDATION = "validation"
    RETRY = "retry"
    APPROVAL_REQUESTED = "approval.requested"
    PLAN_COMPLETED = "plan.completed"
    ERROR = "error"


@dataclass(slots=True)
class PlanNode:
    id: str
    plan_id: str
    title: str
    description: str
    agent: AgentRole
    dependencies: list[str] = field(default_factory=list)
    priority: int = 100
    status: PlanNodeStatus = PlanNodeStatus.PENDING
    task_id: str | None = None
    result: dict[str, Any] | None = None
    retry_count: int = 0
    max_retries: int = 2
    writes: list[str] = field(default_factory=list)


@dataclass(slots=True)
class ExecutionPlan:
    id: str
    goal: str
    workspace_id: str
    status: PlanStatus = PlanStatus.DRAFT
    nodes: dict[str, PlanNode] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    checkpoints: list[str] = field(default_factory=list)
    summary: str | None = None


@dataclass(slots=True)
class AgentTimelineEvent:
    id: str
    plan_id: str
    node_id: str | None
    agent: AgentRole | None
    event_type: TimelineEventType
    message: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ApprovalRequest:
    id: str
    plan_id: str
    node_id: str | None
    reason: str
    action: str
    approved: bool | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    resolved_at: datetime | None = None


@dataclass(slots=True)
class ContextSnapshot:
    id: str
    plan_id: str
    node_id: str
    token_budget: int
    estimated_tokens: int
    files: list[str]
    summary: str
    text: str = ""
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


def new_plan(goal: str, workspace_id: str) -> ExecutionPlan:
    return ExecutionPlan(str(uuid4()), goal, workspace_id)


def new_node(plan_id: str, title: str, description: str, agent: AgentRole, dependencies: list[str] | None = None, priority: int = 100) -> PlanNode:
    return PlanNode(str(uuid4()), plan_id, title, description, agent, dependencies or [], priority)
