"""Pydantic schemas for API requests and responses."""

from app.schemas.auth import (
    Token,
    TokenPayload,
    UserLogin,
    UserRegister,
    UserResponse,
    UserUpdate,
)
from app.schemas.conversation import (
    ConversationCreate,
    ConversationResponse,
    ConversationUpdate,
    MessageCreate,
    MessageResponse,
)
from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    ChatStreamChunk,
)
from app.schemas.document import (
    DocumentResponse,
    DocumentUpload,
    DocumentStatusResponse,
)
from app.schemas.medication import (
    MedicationCreate,
    MedicationUpdate,
    MedicationResponse,
)
from app.schemas.appointment import (
    AppointmentCreate,
    AppointmentUpdate,
    AppointmentResponse,
)
from app.schemas.system import SystemInfo, HealthCheck

__all__ = [
    # Auth
    "Token",
    "TokenPayload",
    "UserLogin",
    "UserRegister",
    "UserResponse",
    "UserUpdate",
    # Conversation
    "ConversationCreate",
    "ConversationResponse",
    "ConversationUpdate",
    "MessageCreate",
    "MessageResponse",
    # Chat
    "ChatRequest",
    "ChatResponse",
    "ChatStreamChunk",
    # Document
    "DocumentResponse",
    "DocumentUpload",
    "DocumentStatusResponse",
    # System
    "SystemInfo",
    "HealthCheck",
    # Medication
    "MedicationCreate",
    "MedicationUpdate",
    "MedicationResponse",
    # Appointment
    "AppointmentCreate",
    "AppointmentUpdate",
    "AppointmentResponse",
]
