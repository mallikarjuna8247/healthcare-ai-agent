
"""Shared LLM provider factory."""

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_aws import ChatBedrock
from langchain_ollama import ChatOllama
from langchain_groq import ChatGroq

from app.core.config import settings


def create_chat_model(
    temperature: float = 0.2,
    max_tokens: int = 2048,
    streaming: bool = False,
    role: str | None = None,
) -> BaseChatModel:
    """Create a chat model for a specific application role."""

    if role == "patient":
        provider = settings.PATIENT_LLM_PROVIDER.lower()
        model_id = settings.PATIENT_LLM_MODEL_ID

    elif role == "doctor":
        provider = settings.DOCTOR_LLM_PROVIDER.lower()
        model_id = settings.DOCTOR_LLM_MODEL_ID

    else:
        # Preserve legacy behavior for existing callers.
        provider = settings.LLM_PROVIDER.lower()
        model_id = settings.LLM_MODEL_ID

    if provider == "ollama":
        return ChatOllama(
            model=model_id or "qwen3:8b",
            base_url=settings.OLLAMA_BASE_URL,
            temperature=temperature,
            num_predict=max_tokens,
        )

    if provider == "groq":
        if not settings.GROQ_API_KEY:
            raise ValueError("GROQ_API_KEY is not configured.")

        if not model_id:
            raise ValueError("Groq model ID is not configured.")

        return ChatGroq(
            model=model_id,
            api_key=settings.GROQ_API_KEY,
            temperature=temperature,
            max_tokens=max_tokens,
            streaming=streaming,
        )

    if provider == "bedrock":
        return ChatBedrock(
            model_id=(
                model_id
                or "anthropic.claude-3-5-sonnet-20241022-v2:0"
            ),
            model_kwargs={
                "temperature": temperature,
                "max_tokens": max_tokens,
            },
            region_name=settings.AWS_REGION,
            streaming=streaming,
        )

    raise ValueError(f"Unsupported LLM provider: {provider}")
