from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # OpenAI
    openai_api_key: str = Field(..., description="OpenAI API key for embeddings")

    # Chroma Cloud
    chroma_api_key: str = Field(..., description="Chroma Cloud API key")
    chroma_tenant: str = Field(..., description="Chroma Cloud tenant ID")
    chroma_database: str = Field(..., description="Chroma Cloud database name")
    # RRF (Reciprocal Rank Fusion) weights for hybrid search
    rrf_dense_weight: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
        description="Weight for dense vector (semantic) search in RRF (0.0-1.0)",
    )
    rrf_sparse_weight: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
        description="Weight for sparse vector (keyword) search in RRF (0.0-1.0)",
    )

    # API
    api_host: str = Field(default="0.0.0.0", description="API host")
    api_port: int = Field(default=8080, description="API port")
    log_level: str = Field(default="INFO", description="Logging level")

    # Environment
    environment: Literal["development", "testing", "production"] = Field(
        default="development",
        description="Application environment",
    )


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
