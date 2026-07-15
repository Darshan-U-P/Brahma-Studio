from pathlib import Path

from app.services.workspace import WorkspaceService
from app.indexing.dependency_graph import DependencyGraph
from app.models.repository import DependencyEdge


def test_workspace_open_indexes_symbols_and_dependencies(tmp_path: Path) -> None:
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text('import os\n\nclass Greeter:\n    """Greets users."""\n\n    def hello(self, name):\n        return f"hi {name}"\n')
    service = WorkspaceService([str(tmp_path)])

    workspace = service.open_workspace(str(project))

    assert workspace.file_count == 1
    assert workspace.dependency_count == 1
    assert any(symbol.name == "Greeter" for symbol in service.symbols[workspace.id])
    assert service.search(workspace.id, "Greeter", "symbol")[0].path == "app.py"


def test_workspace_rejects_unapproved_locations(tmp_path: Path) -> None:
    service = WorkspaceService([str(tmp_path / "approved")])
    outside = tmp_path / "outside"

    try:
        service.open_workspace(str(outside))
    except ValueError as exc:
        assert "outside approved roots" in str(exc)
    else:
        raise AssertionError("workspace outside approved roots should be rejected")


def test_incremental_indexing_handles_modified_and_deleted_files(tmp_path: Path) -> None:
    project = tmp_path / "project"
    project.mkdir()
    source = project / "main.ts"
    source.write_text("export function alpha() { return 1 }\n")
    service = WorkspaceService([str(tmp_path)])
    workspace = service.open_workspace(str(project))

    source.write_text("export function beta() { return 2 }\n")
    result = service.index_workspace(workspace.id)

    assert result["modified"] == ["main.ts"]
    assert any(symbol.name == "beta" for symbol in service.symbols[workspace.id])
    assert not any(symbol.name == "alpha" for symbol in service.symbols[workspace.id])

    source.unlink()
    result = service.index_workspace(workspace.id)
    assert result["deleted"] == ["main.ts"]
    assert service.files[workspace.id] == {}


def test_dependency_graph_detects_cycles() -> None:
    graph = DependencyGraph()
    graph.replace_workspace("w", [DependencyEdge("w", "a", "b", "import", 1), DependencyEdge("w", "b", "a", "import", 1)])

    assert graph.circular_dependencies("w")


def test_context_retrieval_limits_files(tmp_path: Path) -> None:
    project = tmp_path / "project"
    project.mkdir()
    for index in range(10):
        (project / f"file_{index}.py").write_text(f"def function_{index}():\n    return 'needle {index}'\n")
    service = WorkspaceService([str(tmp_path)])
    workspace = service.open_workspace(str(project))

    context = service.retrieve_context(workspace.id, "needle", limit=3)

    assert len(context["files"]) <= 3
    assert context["results"]
