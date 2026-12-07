"""System health and info endpoints."""

from fastapi import APIRouter

from app.core.config import settings
from app.db.session import check_database_connection
from app.schemas.system import HealthCheck, ReadinessCheck, SystemInfo

router = APIRouter()


@router.get("/health", response_model=HealthCheck, tags=["system"])
async def health_check():
    """Basic health check."""
    return HealthCheck(
        status="ok",
        service="Healthcare AI Agent API",
    )


@router.get("/health/ready", response_model=ReadinessCheck, tags=["system"])
async def readiness_check():
    """Readiness check including database."""
    try:
        await check_database_connection()
        return ReadinessCheck(
            status="ready",
            api="available",
            database="connected",
        )
    except Exception:
        return ReadinessCheck(
            status="not_ready",
            api="available",
            database="unavailable",
        )


@router.get("/info", response_model=SystemInfo, tags=["system"])
async def system_info():
    """System information."""
    return SystemInfo(
        application=settings.APP_NAME,
        environment=settings.APP_ENV,
        agent_framework=settings.AGENT_FRAMEWORK,
        llm_provider=settings.LLM_PROVIDER,
        embedding_model=settings.EMBEDDING_MODEL_ID,
        embedding_dimensions=settings.EMBEDDING_DIMENSIONS,
    )