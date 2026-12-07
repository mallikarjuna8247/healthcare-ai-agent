"""Conversation and message schemas."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class ConversationCreate(BaseModel):
    """Create conversation request."""

    title: str | None = Field(None, max_length=500)
    agent_type: str | None = Field(None, max_length=50)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ConversationUpdate(BaseModel):
    """Update conversation request."""

    title: str | None = Field(None, max_length=500)
    is_archived: bool | None = None
    metadata: dict[str, Any] | None = None


class ConversationResponse(BaseModel):
    """Conversation response."""

    id: UUID
    user_id: UUID
    title: str | None
    agent_type: str | None
    metadata: dict[str, Any]
    is_archived: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class MessageCreate(BaseModel):
    """Create message request."""

    role: str = Field(..., pattern="^(user|assistant|system|tool)$")
    content: str = Field(..., min_length=1)
    tool_calls: list[dict[str, Any]] | None = None
    tool_call_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class MessageResponse(BaseModel):
    """Message response."""

    id: UUID
    conversation_id: UUID
    user_id: UUID | None
    role: str
    content: str
    tool_calls: list[dict[str, Any]] | None
    tool_call_id: str | None
    metadata: dict[str, Any]
    token_count: int | None
    model_used: str | None
    created_at: datetime

    class Config:
        from_attributes = True