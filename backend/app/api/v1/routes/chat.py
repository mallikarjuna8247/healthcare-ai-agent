"""Chat endpoints with SSE streaming."""

import json
import uuid
from typing import Annotated, AsyncGenerator
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import get_db
from app.models.conversation import Conversation, Message, MessageRole
from app.models.user import User
from app.schemas.chat import ChatRequest, ChatResponse, ChatStreamChunk
from app.security.auth import get_current_active_user, get_optional_user

router = APIRouter()


@router.post("", response_model=ChatResponse)
async def chat_non_streaming(
    chat_request: ChatRequest,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    """Non-streaming chat endpoint."""
    # For now, return a simple echo response
    # In production, this would call the agent orchestrator

    conversation_id = chat_request.conversation_id
    if conversation_id is None:
        # Create new conversation
        conversation = Conversation(
            user_id=current_user.id,
            agent_type=chat_request.agent_type,
            metadata=chat_request.metadata,
        )
        db.add(conversation)
        await db.flush()
        conversation_id = conversation.id
    else:
        # Verify ownership
        result = await db.execute(
            select(Conversation)
            .where(Conversation.id == conversation_id)
            .where(Conversation.user_id == current_user.id)
        )
        if not result.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found",
            )

    # Save user message
    user_message = Message(
        conversation_id=conversation_id,
        user_id=current_user.id,
        role=MessageRole.USER,
        content=chat_request.message,
        metadata=chat_request.metadata,
    )
    db.add(user_message)

    # Generate response (placeholder - replace with agent call)
    response_content = f"I received your message: '{chat_request.message}'. This is a placeholder response. Agent integration coming soon."

    assistant_message = Message(
        conversation_id=conversation_id,
        user_id=current_user.id,
        role=MessageRole.ASSISTANT,
        content=response_content,
        model_used=settings.LLM_MODEL_ID or "placeholder",
        metadata={"agent_type": chat_request.agent_type},
    )
    db.add(assistant_message)

    await db.commit()
    await db.refresh(assistant_message)

    return ChatResponse(
        conversation_id=conversation_id,
        message_id=assistant_message.id,
        content=response_content,
        role="assistant",
        token_count=len(response_content.split()),
        model_used=settings.LLM_MODEL_ID,
    )


@router.post("/stream")
async def chat_streaming(
    chat_request: ChatRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    """Streaming chat endpoint using SSE."""

    conversation_id = chat_request.conversation_id
    if conversation_id is None:
        conversation = Conversation(
            user_id=current_user.id,
            agent_type=chat_request.agent_type,
            metadata=chat_request.metadata,
        )
        db.add(conversation)
        await db.flush()
        conversation_id = conversation.id
    else:
        result = await db.execute(
            select(Conversation)
            .where(Conversation.id == conversation_id)
            .where(Conversation.user_id == current_user.id)
        )
        if not result.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found",
            )

    # Save user message
    user_message = Message(
        conversation_id=conversation_id,
        user_id=current_user.id,
        role=MessageRole.USER,
        content=chat_request.message,
        metadata=chat_request.metadata,
    )
    db.add(user_message)
    await db.commit()

    async def event_generator() -> AsyncGenerator[str, None]:
        """Generate SSE events."""
        message_id = uuid.uuid4()

        # Send conversation_id and message_id first
        yield f"data: {ChatStreamChunk(type='metadata', conversation_id=conversation_id, message_id=message_id, metadata={'agent_type': chat_request.agent_type}).model_dump_json()}\n\n"

        # Simulate streaming response (replace with actual agent streaming)
        response_parts = [
            "I understand you're asking about ",
            f"'{chat_request.message}'. ",
            "This is a streaming response from the Healthcare AI Agent. ",
            "In production, this would stream tokens from the LLM via LangGraph. ",
            "The agent would use RAG to retrieve relevant medical knowledge ",
            "and provide accurate, cited responses."
        ]

        full_response = ""
        for part in response_parts:
            full_response += part
            chunk = ChatStreamChunk(
                type="content",
                content=part,
                conversation_id=conversation_id,
                message_id=message_id,
            )
            yield f"data: {chunk.model_dump_json()}\n\n"
            # Simulate network delay
            import asyncio
            await asyncio.sleep(0.05)

        # Send completion event
        yield f"data: {ChatStreamChunk(type='done', conversation_id=conversation_id, message_id=message_id, metadata={'token_count': len(full_response.split())}).model_dump_json()}\n\n"

        # Save assistant message
        assistant_message = Message(
            id=message_id,
            conversation_id=conversation_id,
            user_id=current_user.id,
            role=MessageRole.ASSISTANT,
            content=full_response,
            model_used=settings.LLM_MODEL_ID or "placeholder",
            token_count=len(full_response.split()),
            metadata={"agent_type": chat_request.agent_type},
        )
        db.add(assistant_message)

        # Update conversation timestamp
        from datetime import datetime, timezone
        conv_result = await db.execute(
            select(Conversation).where(Conversation.id == conversation_id)
        )
        conversation = conv_result.scalar_one_or_none()
        if conversation:
            conversation.updated_at = datetime.now(timezone.utc)

        await db.commit()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Disable nginx buffering
        },
    )


@router.post("/stream/anonymous")
async def chat_streaming_anonymous(
    chat_request: ChatRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Anonymous streaming chat (no auth required) - for demo/testing."""
    # Create anonymous conversation
    conversation = Conversation(
        user_id=None,  # Anonymous
        agent_type=chat_request.agent_type,
        metadata={**chat_request.metadata, "anonymous": True},
    )
    db.add(conversation)
    await db.flush()
    conversation_id = conversation.id

    # Save user message
    user_message = Message(
        conversation_id=conversation_id,
        user_id=None,
        role=MessageRole.USER,
        content=chat_request.message,
        metadata=chat_request.metadata,
    )
    db.add(user_message)
    await db.commit()

    async def event_generator() -> AsyncGenerator[str, None]:
        message_id = uuid.uuid4()

        yield f"data: {ChatStreamChunk(type='metadata', conversation_id=conversation_id, message_id=message_id, metadata={'anonymous': True}).model_dump_json()}\n\n"

        response_parts = [
            "Hello! I'm the Healthcare AI Assistant (anonymous mode). ",
            f"You asked: '{chat_request.message}'. ",
            "For full features including conversation history and personalized responses, ",
            "please create an account or log in."
        ]

        full_response = ""
        for part in response_parts:
            full_response += part
            chunk = ChatStreamChunk(
                type="content",
                content=part,
                conversation_id=conversation_id,
                message_id=message_id,
            )
            yield f"data: {chunk.model_dump_json()}\n\n"
            import asyncio
            await asyncio.sleep(0.05)

        yield f"data: {ChatStreamChunk(type='done', conversation_id=conversation_id, message_id=message_id, metadata={'token_count': len(full_response.split())}).model_dump_json()}\n\n"

        assistant_message = Message(
            id=message_id,
            conversation_id=conversation_id,
            user_id=None,
            role=MessageRole.ASSISTANT,
            content=full_response,
            model_used=settings.LLM_MODEL_ID or "placeholder",
            token_count=len(full_response.split()),
            metadata={"anonymous": True},
        )
        db.add(assistant_message)

        from datetime import datetime, timezone
        conversation.updated_at = datetime.now(timezone.utc)
        await db.commit()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )