"""Schema extractors package with registry for source types."""

from typing import Any

from api.services.extractors.base import SchemaExtractor
from api.services.extractors.clickhouse import ClickHouseExtractor
from api.services.extractors.openapi import OpenAPIExtractor
from api.services.extractors.postgres import PostgresExtractor
from api.services.extractors.trino import TrinoExtractor

EXTRACTOR_REGISTRY: dict[str, type[SchemaExtractor]] = {
    "postgres": PostgresExtractor,
    "trino": TrinoExtractor,
    "clickhouse": ClickHouseExtractor,
    "openapi": OpenAPIExtractor,
}


def get_extractor(source_type: str, config: dict[str, Any]) -> SchemaExtractor:
    """Get an extractor instance for the given source type.

    Args:
        source_type: Type of source (postgres, trino, clickhouse, openapi)
        config: Source configuration dictionary

    Returns:
        Configured extractor instance

    Raises:
        ValueError: If source type is unknown or config is invalid
    """
    extractor_cls = EXTRACTOR_REGISTRY.get(source_type)
    if not extractor_cls:
        supported = ", ".join(EXTRACTOR_REGISTRY.keys())
        raise ValueError(f"Unknown source type: {source_type}. Supported types: {supported}")

    return extractor_cls.from_config(config)


def get_supported_source_types() -> list[str]:
    """Return list of supported source types."""
    return list(EXTRACTOR_REGISTRY.keys())


__all__ = [
    "SchemaExtractor",
    "PostgresExtractor",
    "TrinoExtractor",
    "ClickHouseExtractor",
    "OpenAPIExtractor",
    "EXTRACTOR_REGISTRY",
    "get_extractor",
    "get_supported_source_types",
]
