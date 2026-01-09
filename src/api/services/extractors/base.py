"""Base class for schema extractors."""

from abc import ABC, abstractmethod
from typing import Any

from api.services.documents import IndexableDocument


class SchemaExtractor(ABC):
    """Abstract base class for all schema extractors."""

    @classmethod
    @abstractmethod
    def from_config(cls, config: dict[str, Any]) -> "SchemaExtractor":
        """Create an extractor from a configuration dictionary.

        Args:
            config: Source configuration dictionary

        Returns:
            Configured extractor instance

        Raises:
            ValueError: If required config fields are missing
        """
        ...

    @abstractmethod
    def test_connection(self) -> bool:
        """Test if the connection/source is valid.

        Returns:
            True if connection succeeds, False otherwise
        """
        ...

    @abstractmethod
    def extract(self) -> list[IndexableDocument]:
        """Extract schema information and return indexable documents.

        Returns:
            List of documents ready for indexing

        Raises:
            Exception: If extraction fails
        """
        ...

    @classmethod
    def required_config_fields(cls) -> list[str]:
        """Return list of required configuration fields.

        Override in subclasses to specify required fields.
        """
        return []

    @classmethod
    def validate_config(cls, config: dict[str, Any]) -> None:
        """Validate that all required config fields are present.

        Args:
            config: Configuration dictionary to validate

        Raises:
            ValueError: If required fields are missing
        """
        missing = [f for f in cls.required_config_fields() if f not in config]
        if missing:
            raise ValueError(f"Missing required config fields: {', '.join(missing)}")
