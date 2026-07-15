from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, WebSocket

from app.agents.registry import build_agents
from app.config.settings import get_settings
from app.core.contracts import AgentRole
from app.execution.tasks import TaskManager
from app.orchestration.orchestrator import OrchestratorService
from app.git.service import GitService
from app.git.intelligence import CodeReviewIntelligence, CommitIntelligence
from app.github.service import GitHubService
from app.indexing.watcher import WorkspaceWatcher
from app.services.workspace import WorkspaceService

settings = get_settings()
agents = build_agents()
workspace_service = WorkspaceService([settings.workspace_root, str(Path.cwd())])
task_manager = TaskManager()
orchestrator = OrchestratorService(workspace_service, task_manager)
git_service = GitService(task_manager.permissions)
git_intelligence = CommitIntelligence()
review_intelligence = CodeReviewIntelligence()
github_service = GitHubService()
app = FastAPI(title=settings.app_name, version="0.2.0")


def serialize(value: Any) -> Any:
    if is_dataclass(value):
        return serialize(asdict(value))
    if isinstance(value, dict):
        return {key: serialize(item) for key, item in value.items()}
    if isinstance(value, list):
        return [serialize(item) for item in value]
    if isinstance(value, Path):
        return str(value)
    return value


def workspace_root(workspace_id: str | None = None) -> Path:
    selected = workspace_id or workspace_service.current_workspace_id
    if not selected:
        raise HTTPException(status_code=400, detail="No workspace selected")
    return workspace_service.workspaces[selected].location


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": settings.app_name}


@app.get("/api/agents")
async def list_agents() -> list[str]:
    return [role.value for role in agents]


@app.post("/api/agents/plan")
async def plan(payload: dict[str, object]) -> dict[str, object]:
    objective = str(payload.get("objective", ""))
    context = payload.get("context", {})
    if not isinstance(context, dict):
        context = {}
    if workspace_service.current_workspace_id:
        context["repository"] = workspace_service.retrieve_context(workspace_service.current_workspace_id, objective)
    return await agents[AgentRole.PLANNER].execute(objective, context)


@app.get("/workspaces")
async def workspaces() -> list[dict[str, Any]]:
    return serialize(workspace_service.recent_workspaces())


@app.post("/workspaces/open")
async def open_workspace(payload: dict[str, object]) -> dict[str, Any]:
    try:
        workspace = workspace_service.open_workspace(str(payload["location"]), bool(payload.get("favorite", False)))
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return serialize(workspace)


@app.post("/workspaces/close")
async def close_workspace(payload: dict[str, object]) -> dict[str, str]:
    workspace_service.close_workspace(str(payload["workspace_id"]))
    return {"status": "closed"}


@app.post("/workspaces/index")
async def index_workspace(payload: dict[str, object]) -> dict[str, Any]:
    return serialize(workspace_service.index_workspace(str(payload["workspace_id"])))


@app.get("/symbols")
async def symbols(workspace_id: str | None = None, query: str = "") -> list[dict[str, Any]]:
    selected = workspace_id or workspace_service.current_workspace_id
    if not selected:
        return []
    values = workspace_service.symbols.get(selected, [])
    if query:
        values = [symbol for symbol in values if query.lower() in symbol.name.lower()]
    return serialize(values)


@app.get("/search")
async def search(query: str, workspace_id: str | None = None, type: str = "hybrid") -> list[dict[str, Any]]:
    selected = workspace_id or workspace_service.current_workspace_id
    if not selected:
        return []
    return serialize(workspace_service.search(selected, query, type))


@app.get("/dependencies")
async def dependencies(workspace_id: str | None = None) -> dict[str, Any]:
    selected = workspace_id or workspace_service.current_workspace_id
    if not selected:
        return {"edges": [], "cycles": []}
    return serialize({"edges": workspace_service.dependency_graph.for_workspace(selected), "cycles": workspace_service.dependency_graph.circular_dependencies(selected)})


@app.get("/workspace/files")
async def workspace_files(workspace_id: str | None = None) -> list[dict[str, Any]]:
    selected = workspace_id or workspace_service.current_workspace_id
    if not selected:
        return []
    return serialize(list(workspace_service.files.get(selected, {}).values()))


@app.get("/workspace/status")
async def workspace_status(workspace_id: str | None = None) -> dict[str, Any]:
    selected = workspace_id or workspace_service.current_workspace_id
    if not selected:
        return {"open": False}
    workspace = workspace_service.workspaces[selected]
    return serialize({"open": workspace.open, "workspace": workspace, "file_count": workspace.file_count, "symbol_count": len(workspace_service.symbols.get(selected, [])), "dependency_count": workspace.dependency_count})


@app.post("/tasks")
async def create_task(payload: dict[str, object]) -> dict[str, Any]:
    workspace_id = str(payload.get("workspace_id") or workspace_service.current_workspace_id or "")
    if not workspace_id:
        raise HTTPException(status_code=400, detail="No workspace selected")
    task = task_manager.create_task(str(payload.get("name", "AI task")), str(payload.get("description", "")), str(payload.get("agent", "planner")), workspace_id, priority=int(payload.get("priority", 100)))
    steps = payload.get("steps", [])
    if isinstance(steps, list) and steps:
        await task_manager.run_tool_task(task.id, workspace_service.workspaces[workspace_id].location, [dict(step) for step in steps])
    return serialize(task)


@app.get("/tasks")
async def list_tasks() -> list[dict[str, Any]]:
    return serialize(list(task_manager.tasks.values()))


@app.get("/tasks/{task_id}")
async def get_task(task_id: str) -> dict[str, Any]:
    return serialize(task_manager.tasks[task_id])


@app.post("/tasks/{task_id}/cancel")
async def cancel_task(task_id: str) -> dict[str, Any]:
    return serialize(task_manager.cancel(task_id))


@app.post("/tasks/{task_id}/retry")
async def retry_task(task_id: str) -> dict[str, Any]:
    return serialize(task_manager.retry(task_id))


@app.get("/logs")
async def logs(task_id: str | None = None) -> list[dict[str, Any]]:
    return serialize(task_manager.logger.list(task_id))


@app.get("/diff")
async def diff(task_id: str) -> list[dict[str, Any]]:
    return serialize([record for record in task_manager.tool_executions.get(task_id, []) if record.diff])


@app.post("/rollback")
async def rollback(payload: dict[str, object]) -> dict[str, Any]:
    restored = await task_manager.rollback(str(payload["task_id"]))
    return {"restored": restored}


@app.post("/orchestrations")
async def create_orchestration(payload: dict[str, object]) -> dict[str, Any]:
    workspace_id = str(payload.get("workspace_id") or workspace_service.current_workspace_id or "")
    if not workspace_id:
        raise HTTPException(status_code=400, detail="No workspace selected")
    plan = orchestrator.create_orchestration(str(payload.get("goal", "")), workspace_id)
    if payload.get("run", True):
        await orchestrator.run(plan.id)
    return serialize(plan)


@app.post("/orchestrations/{plan_id}/pause")
async def pause_orchestration(plan_id: str) -> dict[str, Any]:
    return serialize(orchestrator.pause(plan_id))


@app.post("/orchestrations/{plan_id}/resume")
async def resume_orchestration(plan_id: str) -> dict[str, Any]:
    plan = orchestrator.resume(plan_id)
    if plan.status == "running":
        await orchestrator.run(plan_id)
    return serialize(plan)


@app.post("/orchestrations/{plan_id}/cancel")
async def cancel_orchestration(plan_id: str) -> dict[str, Any]:
    return serialize(orchestrator.cancel(plan_id))


@app.get("/orchestrations/{plan_id}")
async def get_orchestration(plan_id: str) -> dict[str, Any]:
    return serialize(orchestrator.plans[plan_id])


@app.get("/orchestrations/{plan_id}/timeline")
async def orchestration_timeline(plan_id: str) -> list[dict[str, Any]]:
    return serialize(orchestrator.timeline.get(plan_id, []))


@app.get("/orchestrations/{plan_id}/status")
async def orchestration_status(plan_id: str) -> dict[str, Any]:
    plan = orchestrator.plans[plan_id]
    return serialize({"plan_id": plan_id, "status": plan.status, "nodes": list(plan.nodes.values()), "approvals": [approval for approval in orchestrator.approvals.values() if approval.plan_id == plan_id]})


@app.post("/approvals/{approval_id}")
async def resolve_approval(approval_id: str, payload: dict[str, object]) -> dict[str, Any]:
    return serialize(orchestrator.approve(approval_id, bool(payload.get("approved"))))


@app.get("/git/status")
async def git_status(workspace_id: str | None = None) -> dict[str, Any]:
    return serialize(git_service.status(workspace_root(workspace_id)))


@app.get("/git/history")
async def git_history(workspace_id: str | None = None, limit: int = 50, query: str | None = None) -> list[dict[str, Any]]:
    return serialize(git_service.history(workspace_root(workspace_id), limit, query))


@app.get("/git/diff")
async def git_diff(workspace_id: str | None = None, staged: bool = False, ref: str | None = None) -> dict[str, Any]:
    root = workspace_root(workspace_id)
    diff_text = git_service.diff(root, staged, ref)
    return {"diff": diff_text, "stats": serialize(git_service.patch_stats(root, staged)), "review": review_intelligence.review_diff(diff_text)}


@app.post("/git/commit")
async def git_commit(payload: dict[str, object]) -> dict[str, Any]:
    root = workspace_root(str(payload.get("workspace_id")) if payload.get("workspace_id") else None)
    title = str(payload.get("title") or "")
    description = str(payload.get("description") or "")
    if not title:
        status = git_service.status(root)
        title, description = git_intelligence.generate_commit(git_service.diff(root, staged=True), status.staged, git_service.patch_stats(root, staged=True))
    return serialize(git_service.commit(root, title, description, bool(payload.get("amend", False))))


@app.post("/git/checkout")
async def git_checkout(payload: dict[str, object]) -> dict[str, Any]:
    return serialize(git_service.checkout(workspace_root(str(payload.get("workspace_id")) if payload.get("workspace_id") else None), str(payload["ref"])))


@app.post("/git/branch")
async def git_branch(payload: dict[str, object]) -> dict[str, Any]:
    root = workspace_root(str(payload.get("workspace_id")) if payload.get("workspace_id") else None)
    action = str(payload.get("action", "create"))
    if action == "delete":
        return serialize(git_service.branch_delete(root, str(payload["name"]), bool(payload.get("approved", False))))
    name = str(payload.get("name") or git_intelligence.recommend_branch(str(payload.get("goal", "work"))))
    return serialize(git_service.branch_create(root, name, bool(payload.get("checkout", False))))


@app.post("/git/pull")
async def git_pull(payload: dict[str, object]) -> dict[str, Any]:
    return serialize(git_service._run(workspace_root(str(payload.get("workspace_id")) if payload.get("workspace_id") else None), ["pull", str(payload.get("remote", "origin")), str(payload.get("branch", ""))]))


@app.post("/git/push")
async def git_push(payload: dict[str, object]) -> dict[str, Any]:
    force = bool(payload.get("force", False))
    if force and not payload.get("approved", False):
        return serialize(git_service.approval_required("force_push"))
    args = ["push", str(payload.get("remote", "origin")), str(payload.get("branch", "HEAD"))]
    if force:
        args.append("--force-with-lease")
    return serialize(git_service._run(workspace_root(str(payload.get("workspace_id")) if payload.get("workspace_id") else None), args))


@app.post("/git/stash")
async def git_stash(payload: dict[str, object]) -> dict[str, Any]:
    root = workspace_root(str(payload.get("workspace_id")) if payload.get("workspace_id") else None)
    if payload.get("pop"):
        return serialize(git_service.pop_stash(root))
    return serialize(git_service.stash(root, str(payload.get("message")) if payload.get("message") else None))


@app.post("/git/rebase")
async def git_rebase(payload: dict[str, object]) -> dict[str, Any]:
    return serialize(git_service.rebase(workspace_root(str(payload.get("workspace_id")) if payload.get("workspace_id") else None), str(payload["ref"]), bool(payload.get("approved", False))))


@app.post("/git/reset")
async def git_reset(payload: dict[str, object]) -> dict[str, Any]:
    return serialize(git_service.reset(workspace_root(str(payload.get("workspace_id")) if payload.get("workspace_id") else None), str(payload.get("mode", "mixed")), str(payload.get("ref", "HEAD")), bool(payload.get("approved", False))))


@app.get("/github/repos")
async def github_repos(account_id: str) -> Any:
    return await github_service.repos(account_id)


@app.get("/github/issues")
async def github_issues(account_id: str, owner: str, repo: str) -> Any:
    return await github_service.issues(account_id, owner, repo)


@app.get("/github/pulls")
async def github_pulls(account_id: str, owner: str, repo: str) -> Any:
    return await github_service.pulls(account_id, owner, repo)


@app.post("/github/pr")
async def github_pr(payload: dict[str, object]) -> Any:
    draft = git_intelligence.pr_draft(str(payload.get("title", "Update repository")), str(payload.get("summary", "Automated Brahma Studio changes.")), str(payload.get("testing", "Not run")))
    return await github_service.create_pr(str(payload["account_id"]), str(payload["owner"]), str(payload["repo"]), str(payload["head"]), str(payload.get("base", "main")), draft)


@app.post("/github/review")
async def github_review(payload: dict[str, object]) -> Any:
    return await github_service.review(str(payload["account_id"]), str(payload["owner"]), str(payload["repo"]), int(payload["pull_number"]), str(payload.get("event", "COMMENT")), str(payload.get("body", "Brahma Studio review.")))


@app.websocket("/ws/git")
async def git_socket(websocket: WebSocket) -> None:
    await websocket.accept()
    try:
        await websocket.send_json({"type": "git.status", "status": serialize(git_service.status(workspace_root()))})
    except Exception as exc:
        await websocket.send_json({"type": "git.error", "message": str(exc)})
    await websocket.close()


@app.websocket("/ws/workspace")
async def workspace_socket(websocket: WebSocket) -> None:
    await websocket.accept()
    workspace_id = websocket.query_params.get("workspace_id") or workspace_service.current_workspace_id
    if not workspace_id:
        await websocket.send_json({"type": "error", "message": "No workspace selected"})
        await websocket.close()
        return
    watcher = WorkspaceWatcher(workspace_service)
    async for event in watcher.watch(workspace_id):
        await websocket.send_json(serialize(event))


@app.websocket("/ws/orchestrations/{plan_id}")
async def orchestration_socket(websocket: WebSocket, plan_id: str) -> None:
    await websocket.accept()
    await websocket.send_json({"type": "snapshot", "plan": serialize(orchestrator.plans.get(plan_id)), "timeline": serialize(orchestrator.timeline.get(plan_id, []))})
    await websocket.close()


@app.websocket("/ws/tasks")
async def tasks_socket(websocket: WebSocket) -> None:
    await websocket.accept()
    await websocket.send_json({"type": "snapshot", "tasks": serialize(list(task_manager.tasks.values())), "logs": serialize(task_manager.logger.list())})
    await websocket.close()


@app.websocket("/ws/terminal")
async def terminal_socket(websocket: WebSocket) -> None:
    await websocket.accept()
    await websocket.send_json({"type": "ready", "message": "Terminal streaming channel connected"})
    await websocket.close()


@app.websocket("/ws/chat")
async def chat_socket(websocket: WebSocket) -> None:
    await websocket.accept()
    await websocket.send_json({"type": "ready", "message": "Chat streaming channel connected"})
    await websocket.close()
