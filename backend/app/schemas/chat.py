"""Chat schemas for SSE streaming."""

from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    """Chat request."""

    message: str = Field(..., min_length=1, max_length=10000)
    conversation_id: UUID | None = None
    agent_type: str | None = Field(None, max_length=50)
    patient_id: UUID | None = None
    stream: bool = True
    metadata: dict[str, Any] = Field(default_factory=dict)


class ChatResponse(BaseModel):
    """Chat response (non-streaming)."""

    conversation_id: UUID
    message_id: UUID
    content: str
    role: str = "assistant"
    metadata: dict[str, Any] = Field(default_factory=dict)
    token_count: int | None = None
    model_used: str | None = None


class ChatStreamChunk(BaseModel):
    """SSE stream chunk."""

    type: Literal["content", "tool_call", "tool_result", "error", "done", "metadata"]
    content: str | None = None
    tool_calls: list[dict[str, Any]] | None = None
    tool_call_id: str | None = None
    tool_name: str | None = None
    tool_result: Any | None = None
    error: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    conversation_id: UUID | None = None
    message_id: UUID | None = None