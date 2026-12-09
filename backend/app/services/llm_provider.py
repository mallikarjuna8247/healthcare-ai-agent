"""Shared LLM provider factory."""

from langchain_core.language_models.chat_models import BaseChatModel

from langchain_aws import ChatBedrock
from langchain_ollama import ChatOllama

from app.core.config import settings


def create_chat_model(
    temperature: float = 0.2,
    max_tokens: int = 2048,
    streaming: bool = False,
) -> BaseChatModel:
    """Create a chat model based on configured provider."""

    provider = settings.LLM_PROVIDER.lower()

    if provider == "ollama":
        return ChatOllama(
            model=settings.LLM_MODEL_ID or "qwen3:8b",
            base_url=settings.OLLAMA_BASE_URL,
            temperature=temperature,
            num_predict=max_tokens,
        )

    if provider == "bedrock":
        return ChatBedrock(
            model_id=(
                settings.LLM_MODEL_ID
                or "anthropic.claude-3-5-sonnet-20241022-v2:0"
            ),
            model_kwargs={
                "temperature": temperature,
                "max_tokens": max_tokens,
            },
            region_name=settings.AWS_REGION,
            streaming=streaming,
        )

    raise ValueError(
        f"Unsupported LLM provider: {settings.LLM_PROVIDER}"
    )