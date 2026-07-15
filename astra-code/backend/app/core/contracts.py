from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class AgentRole(StrEnum):
    PLANNER = "planner"
    ARCHITECT = "architect"
    CODER = "coder"
    REVIEWER = "reviewer"
    DEBUGGER = "debugger"
    SECURITY = "security"
    DOCUMENTATION = "documentation"
    TESTING = "testing"
    DEPLOYMENT = "deployment"
    RESEARCH = "research"


@dataclass(frozen=True)
class ToolCall:
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class ToolResult:
    ok: bool
    output: Any = None
    error: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


class Tool(ABC):
    name: str
    description: str

    @abstractmethod
    async def run(self, call: ToolCall) -> ToolResult:
        raise NotImplementedError


@dataclass(frozen=True)
class ChatMessage:
    role: str
    content: str


class LLMProvider(ABC):
    @abstractmethod
    async def stream(self, messages: list[ChatMessage], **parameters: Any) -> AsyncIterator[str]:
        raise NotImplementedError


class Agent(ABC):
    role: AgentRole

    @abstractmethod
    async def execute(self, objective: str, context: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError
