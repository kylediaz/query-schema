import os
from pathlib import Path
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

    # Chroma - Local (development/testing)
    chromadb_host: str = Field(
        default="http://localhost:8000",
        description="Chroma server URL for development/testing",
    )

    # Chroma Cloud (production)
    chroma_api_key: str = Field(
        default="",
        description="Chroma Cloud API key",
    )
    chroma_tenant: str = Field(
        default="",
        description="Chroma Cloud tenant ID",
    )
    chroma_database: str = Field(
        default="",
        description="Chroma Cloud database name",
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

    @property
    def use_chroma_cloud(self) -> bool:
        return (
            self.environment == "production"
            and bool(self.chroma_api_key)
            and bool(self.chroma_tenant)
            and bool(self.chroma_database)
        )



_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings

