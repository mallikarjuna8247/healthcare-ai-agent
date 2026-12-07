"""LangGraph agent state and configuration."""

from dataclasses import dataclass, field
from typing import Any, Literal
from uuid import UUID

from langchain_core.messages import AnyMessage
from langgraph.graph import MessagesState
from pydantic import BaseModel, Field


@dataclass
class AgentConfig:
    """Configuration for agent behavior."""

    max_iterations: int = 10
    recursion_limit: int = 50
    temperature: float = 0.3
    max_tokens: int = 4096
    enable_streaming: bool = True
    system_prompt: str | None = None


class AgentState(MessagesState):
    """Extended state for healthcare agents."""

    # User context
    user_id: UUID | None = None
    user_role: str | None = None
    organization_id: UUID | None = None

    # Conversation context
    conversation_id: UUID | None = None
    agent_type: str | None = None

    # Agent control
    current_agent: str | None = None
    iteration_count: int = 0
    max_iterations: int = 10

    # Tool results
    tool_results: list[dict[str, Any]] = field(default_factory=list)
    retrieved_documents: list[dict[str, Any]] = field(default_factory=list)

    # Output
    final_answer: str | None = None
    citations: list[dict[str, Any]] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    # Error handling
    error: str | None = None
    should_retry: bool = False


class AgentMessage(BaseModel):
    """Structured agent message for streaming."""

    type: Literal["text", "tool_call", "tool_result", "citation", "error", "done"]
    content: str | None = None
    tool_name: str | None = None
    tool_args: dict[str, Any] | None = None
    tool_result: Any | None = None
    citation: dict[str, Any] | None = None
    error: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class RAGDocument(BaseModel):
    """Retrieved document for RAG."""

    id: str
    content: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    score: float
    source: str  # document_id, chunk_id, etc.