
"""Chat endpoints with SSE streaming."""

import asyncio
import logging
import uuid

from datetime import datetime, timezone
from typing import Annotated, AsyncGenerator

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.patient_agent import create_patient_agent
from app.agents.doctor_agent import create_doctor_agent
from app.core.config import settings
from app.db.session import get_db
from app.models.conversation import Conversation, Message, MessageRole
from app.models.user import User
from app.schemas.chat import ChatRequest, ChatResponse, ChatStreamChunk
from app.security.auth import get_current_active_user
from app.models.appointment import Appointment, AppointmentStatus
from app.models.user import User, Role


router = APIRouter()

async def validate_doctor_patient_access(
    doctor: User,
    patient_id: uuid.UUID | None,
    db: AsyncSession,
) -> uuid.UUID:
    """
    Validate that a doctor can access a patient's medical records.

    Only confirmed and completed appointments grant access.
    """

    if patient_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="patient_id is required for Doctor Assistant.",
        )

    if doctor.organization_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Doctor is not associated with an organization.",
        )

    # Verify that the selected patient exists, is active,
    # and belongs to the doctor's organization.
    patient_result = await db.execute(
        select(User).where(
            User.id == patient_id,
            User.role == Role.PATIENT,
            User.organization_id == doctor.organization_id,
            User.is_active.is_(True),
        )
    )

    patient = patient_result.scalar_one_or_none()

    if patient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found.",
        )

    # Verify an eligible appointment between this doctor and patient.
    appointment_result = await db.execute(
        select(Appointment.id).where(
            Appointment.patient_id == patient_id,
            Appointment.doctor_id == doctor.id,
            Appointment.organization_id == doctor.organization_id,
            Appointment.status.in_([
                AppointmentStatus.CONFIRMED,
                AppointmentStatus.COMPLETED,
            ]),
        ).limit(1)
    )

    if appointment_result.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to access this patient's records.",
        )

    return patient.id


# ============================================================
# NON-STREAMING CHAT ENDPOINT
# ============================================================

@router.post("", response_model=ChatResponse)
async def chat_non_streaming(
    chat_request: ChatRequest,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    """Non-streaming chat endpoint."""

    # For now, return a simple echo response.
    # Agent integration is currently handled by the streaming endpoint.

    conversation_id = chat_request.conversation_id

    if conversation_id is None:
        conversation = Conversation(
            user_id=current_user.id,
            agent_type=chat_request.agent_type,
            meta=chat_request.metadata,
        )

        db.add(conversation)
        await db.flush()

        conversation_id = conversation.id

    else:
        # Verify conversation ownership.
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

    # Save user message.
    user_message = Message(
        conversation_id=conversation_id,
        user_id=current_user.id,
        role=MessageRole.USER,
        content=chat_request.message,
        meta=chat_request.metadata,
    )

    db.add(user_message)

    # Placeholder response.
    response_content = (
        f"I received your message: '{chat_request.message}'. "
        "This is a placeholder response. Agent integration coming soon."
    )

    assistant_message = Message(
        conversation_id=conversation_id,
        user_id=current_user.id,
        role=MessageRole.ASSISTANT,
        content=response_content,
        model_used=settings.LLM_MODEL_ID or "placeholder",
        meta={"agent_type": chat_request.agent_type},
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


# ============================================================
# AUTHENTICATED STREAMING CHAT ENDPOINT
# ============================================================

@router.post("/stream")
async def chat_streaming(
    chat_request: ChatRequest,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    """Streaming chat endpoint using SSE."""

    # Select the agent using authenticated user information.
    requested_agent = chat_request.agent_type or "patient_assistant"
    user_role = current_user.role.value

    if requested_agent not in {
        "patient_assistant",
        "doctor_assistant",
    }:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported agent type.",
        )

    if requested_agent == "doctor_assistant" and user_role != "doctor":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Doctor AI Assistant is available to doctors only.",
        )

    if requested_agent == "patient_assistant" and user_role != "patient":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Patient AI Assistant is available to patients only.",
        )

    # Resolve the trusted patient scope before creating or persisting
    # any conversation messages.
    if requested_agent == "doctor_assistant":
        authorized_patient_id = await validate_doctor_patient_access(
            doctor=current_user,
            patient_id=chat_request.patient_id,
            db=db,
        )

        agent = create_doctor_agent()

    else:
        # Patient assistant can only access the authenticated
        # patient's own documents.
        authorized_patient_id = current_user.id

        agent = create_patient_agent()

    conversation_id = chat_request.conversation_id

    if conversation_id is None:
        conversation = Conversation(
            user_id=current_user.id,
            agent_type=requested_agent,
            meta=chat_request.metadata,
        )

        db.add(conversation)
        await db.flush()

        conversation_id = conversation.id

    else:
        # Verify conversation ownership and agent consistency.
        result = await db.execute(
            select(Conversation)
            .where(Conversation.id == conversation_id)
            .where(Conversation.user_id == current_user.id)
        )

        conversation = result.scalar_one_or_none()

        if not conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found",
            )

        # Prevent switching agents within an existing conversation.
        if conversation.agent_type and conversation.agent_type != requested_agent:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This conversation belongs to a different AI assistant.",
            )

        # Assign the selected agent to legacy conversations without an agent type.
        if not conversation.agent_type:
            conversation.agent_type = requested_agent

    # Save user message.
    user_message = Message(
        conversation_id=conversation_id,
        user_id=current_user.id,
        role=MessageRole.USER,
        content=chat_request.message,
        meta=chat_request.metadata,
    )

    db.add(user_message)
    await db.commit()

    # --------------------------------------------------------
    # SSE EVENT GENERATOR
    # --------------------------------------------------------

    async def event_generator() -> AsyncGenerator[str, None]:
        """Stream responses from the selected authenticated assistant."""

        message_id = uuid.uuid4()

        # Send metadata event.
        metadata_chunk = ChatStreamChunk(
            type="metadata",
            conversation_id=conversation_id,
            message_id=message_id,
            metadata={
                "agent_type": requested_agent,
            },
        )

        yield f"data: {metadata_chunk.model_dump_json()}\n\n"

        full_response = ""
        citations = []
        agent_metadata = {}

        try:
            # Execute the previously selected agent.
            async for agent_message in agent.astream(
                message=chat_request.message,
                user_id=current_user.id,
                conversation_id=conversation_id,
                organization_id=current_user.organization_id,
                user_role=current_user.role.value,
                patient_id=authorized_patient_id,
            ):

                # --------------------------------------------
                # TEXT RESPONSE
                # --------------------------------------------

                if agent_message.type == "text" and agent_message.content:

                    full_response += agent_message.content

                    chunk = ChatStreamChunk(
                        type="content",
                        content=agent_message.content,
                        conversation_id=conversation_id,
                        message_id=message_id,
                    )

                    yield f"data: {chunk.model_dump_json()}\n\n"

                # --------------------------------------------
                # TOOL CALL EVENT
                # --------------------------------------------

                elif agent_message.type == "tool_call":

                    chunk = ChatStreamChunk(
                        type="tool_call",
                        tool_calls=[
                            {
                                "name": agent_message.tool_name,
                                "args": agent_message.tool_args or {},
                            }
                        ],
                        conversation_id=conversation_id,
                        message_id=message_id,
                    )

                    yield f"data: {chunk.model_dump_json()}\n\n"

                # --------------------------------------------
                # AGENT COMPLETION
                # --------------------------------------------

                elif agent_message.type == "done":

                    agent_metadata = agent_message.metadata or {}

                    citations = agent_metadata.get("citations", [])

            # ------------------------------------------------
            # PERSIST ASSISTANT RESPONSE
            # ------------------------------------------------

            token_count = len(full_response.split())

            assistant_message = Message(
                id=message_id,
                conversation_id=conversation_id,
                user_id=current_user.id,
                role=MessageRole.ASSISTANT,
                content=full_response,
                model_used=(
                    settings.DOCTOR_LLM_MODEL_ID
                    if requested_agent == "doctor_assistant"
                    else settings.PATIENT_LLM_MODEL_ID
                ),
                token_count=token_count,
                meta={
                    "agent_type": requested_agent,
                    "citations": citations,
                    "iterations": agent_metadata.get("iterations", 0),
                    "tool_calls": agent_metadata.get("tool_calls", 0),
                },
            )

            db.add(assistant_message)

            # Update conversation timestamp.
            conv_result = await db.execute(
                select(Conversation).where(
                    Conversation.id == conversation_id
                )
            )

            conversation = conv_result.scalar_one_or_none()

            if conversation:
                conversation.updated_at = datetime.now(timezone.utc)

            # Commit assistant response.
            await db.commit()

            # ------------------------------------------------
            # SEND DONE EVENT
            # ------------------------------------------------

            done_chunk = ChatStreamChunk(
                type="done",
                conversation_id=conversation_id,
                message_id=message_id,
                metadata={
                    "token_count": token_count,
                    "citations": citations,
                    "iterations": agent_metadata.get("iterations", 0),
                    "tool_calls": agent_metadata.get("tool_calls", 0),
                },
            )

            yield f"data: {done_chunk.model_dump_json()}\n\n"

        except Exception:

            logging.getLogger(__name__).exception(
                "%s streaming failed",
                requested_agent,
            )

            await db.rollback()

            error_chunk = ChatStreamChunk(
                type="error",
                error=(
                    "The assistant could not complete your request. "
                    "Please try again."
                ),
                conversation_id=conversation_id,
                message_id=message_id,
            )

            yield f"data: {error_chunk.model_dump_json()}\n\n"

    # --------------------------------------------------------
    # IMPORTANT:
    # StreamingResponse MUST BE OUTSIDE event_generator().
    # --------------------------------------------------------

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# ============================================================
# ANONYMOUS STREAMING CHAT ENDPOINT
# ============================================================

@router.post("/stream/anonymous")
async def chat_streaming_anonymous(
    chat_request: ChatRequest,
):
    """Anonymous streaming chat without database persistence."""

    conversation_id = uuid.uuid4()
    message_id = uuid.uuid4()

    # --------------------------------------------------------
    # ANONYMOUS SSE EVENT GENERATOR
    # --------------------------------------------------------

    async def event_generator() -> AsyncGenerator[str, None]:

        # Send metadata event.
        metadata_chunk = ChatStreamChunk(
            type="metadata",
            conversation_id=conversation_id,
            message_id=message_id,
            metadata={
                "anonymous": True,
            },
        )

        yield f"data: {metadata_chunk.model_dump_json()}\n\n"

        # Generate anonymous response.
        response_parts = [
            "Hello! I'm the Healthcare AI Assistant (anonymous mode). ",
            f"You asked: '{chat_request.message}'. ",
            "For full features including conversation history and personalized responses, ",
            "please create an account or log in.",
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

            await asyncio.sleep(0.05)

        # Send completion event.
        done_chunk = ChatStreamChunk(
            type="done",
            conversation_id=conversation_id,
            message_id=message_id,
            metadata={
                "token_count": len(full_response.split()),
                "anonymous": True,
            },
        )

        yield f"data: {done_chunk.model_dump_json()}\n\n"

    # --------------------------------------------------------
    # IMPORTANT:
    # StreamingResponse MUST BE OUTSIDE event_generator().
    # --------------------------------------------------------

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
