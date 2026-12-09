from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):

    APP_NAME: str = "Healthcare AI Agent"

    APP_ENV: str = "development"

    DEBUG: bool = True

    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str

    AWS_REGION: str = "us-east-1"

    AWS_PROFILE: str = "default"

    LLM_PROVIDER: str = "bedrock"

    OLLAMA_BASE_URL: str = "http://host.docker.internal:11434"

    EMBEDDING_PROVIDER: str = "bedrock"

    LLM_MODEL_ID: str = ""

    EMBEDDING_MODEL_ID: str = (
        "amazon.titan-embed-text-v2:0"
    )

    EMBEDDING_DIMENSIONS: int = 1024

    AGENT_FRAMEWORK: str = "langgraph"

    MAX_AGENT_ITERATIONS: int = 10

    SECRET_KEY: str

    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    ALLOWED_ORIGINS: str = "http://localhost:5173"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    @property
    def cors_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.ALLOWED_ORIGINS.split(",")
            if origin.strip()
        ]

@lru_cache
def get_settings() -> Settings:
    return Settings()

settings = get_settings()
