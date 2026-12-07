"""System schemas."""

from pydantic import BaseModel


class HealthCheck(BaseModel):
    """Health check response."""

    status: str
    service: str


class ReadinessCheck(BaseModel):
    """Readiness check response."""

    status: str
    api: str
    database: str


class SystemInfo(BaseModel):
    """System info response."""

    application: str
    environment: str
    agent_framework: str
    llm_provider: str
    embedding_model: str
    embedding_dimensions: int