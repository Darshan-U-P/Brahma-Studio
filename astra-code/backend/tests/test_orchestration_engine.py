import asyncio
from pathlib import Path

from app.execution.tasks import TaskManager
from app.models.orchestration import PlanStatus
from app.orchestration.context_budget import ContextBudgeter
from app.orchestration.orchestrator import ConflictDetector, OrchestratorService
from app.orchestration.planning import PlanningEngine
from app.services.workspace import WorkspaceService


def make_workspace(tmp_path: Path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("def hello():\n    return 'hello'\n")
    workspace = WorkspaceService([str(tmp_path)])
    metadata = workspace.open_workspace(str(project))
    return workspace, metadata


def test_plan_generation_creates_dag(tmp_path: Path) -> None:
    workspace, metadata = make_workspace(tmp_path)
    engine = PlanningEngine()

    plan = engine.create_plan("add feature", metadata.id)

    assert len(plan.nodes) >= 5
    assert engine.ready_nodes(plan)
    assert any(node.dependencies for node in plan.nodes.values())


def test_orchestrator_runs_agents_to_completion(tmp_path: Path) -> None:
    async def scenario():
        workspace, metadata = make_workspace(tmp_path)
        orchestrator = OrchestratorService(workspace, TaskManager())
        plan = orchestrator.create_orchestration("understand project", metadata.id)

        result = await orchestrator.run(plan.id)

        assert result.status == PlanStatus.SUCCEEDED
        assert result.summary
        assert orchestrator.timeline[plan.id]
        assert orchestrator.context_snapshots

    asyncio.run(scenario())


def test_failure_recovery_retries_failed_node(tmp_path: Path) -> None:
    async def scenario():
        workspace, metadata = make_workspace(tmp_path)
        manager = TaskManager()
        orchestrator = OrchestratorService(workspace, manager)
        plan = orchestrator.create_orchestration("recover", metadata.id)
        node = next(iter(plan.nodes.values()))

        await orchestrator._recover(plan, node, ["boom"])

        assert node.retry_count == 1
        assert node.status == "pending"
        assert any(event.event_type == "retry" for event in orchestrator.timeline[plan.id])

    asyncio.run(scenario())


def test_approval_workflow_pauses_plan(tmp_path: Path) -> None:
    workspace, metadata = make_workspace(tmp_path)
    orchestrator = OrchestratorService(workspace, TaskManager())
    plan = orchestrator.create_orchestration("deploy", metadata.id)
    node = next(iter(plan.nodes.values()))

    approval = orchestrator._approval_required(plan, node, {"tool_steps": [{"tool": "terminal", "arguments": {"command": "git push origin main"}}]})

    assert approval is not None
    resolved = orchestrator.approve(approval.id, True)
    assert resolved.approved is True


def test_conflict_detection_for_overlapping_writes() -> None:
    engine = PlanningEngine()
    plan = engine.create_plan("conflict", "workspace")
    first, second = list(plan.nodes.values())[:2]
    first.writes = ["src/app.py"]
    second.writes = ["src/app.py"]

    assert ConflictDetector().detect([first], second) == ["src/app.py"]


def test_context_budget_never_includes_entire_repository() -> None:
    retrieved = {"files": [{"path": f"file_{index}.py", "content": "x" * 1000} for index in range(20)]}
    budgeted = ContextBudgeter().fit(retrieved, token_budget=500)

    assert budgeted.estimated_tokens <= 550
    assert len(budgeted.files) < 20
