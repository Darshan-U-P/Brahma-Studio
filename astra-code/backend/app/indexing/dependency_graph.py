from __future__ import annotations

from collections import defaultdict

from app.models.repository import DependencyEdge


class DependencyGraph:
    def __init__(self) -> None:
        self.edges: list[DependencyEdge] = []

    def replace_workspace(self, workspace_id: str, edges: list[DependencyEdge]) -> None:
        self.edges = [edge for edge in self.edges if edge.workspace_id != workspace_id] + edges

    def for_workspace(self, workspace_id: str) -> list[DependencyEdge]:
        return [edge for edge in self.edges if edge.workspace_id == workspace_id]

    def circular_dependencies(self, workspace_id: str) -> list[list[str]]:
        graph: dict[str, list[str]] = defaultdict(list)
        for edge in self.for_workspace(workspace_id):
            graph[edge.source].append(edge.target)
        cycles: list[list[str]] = []
        visiting: list[str] = []

        def visit(node: str) -> None:
            if node in visiting:
                cycles.append(visiting[visiting.index(node):] + [node])
                return
            visiting.append(node)
            for target in graph.get(node, []):
                if target in graph:
                    visit(target)
            visiting.pop()

        for source in graph:
            visit(source)
        return cycles
