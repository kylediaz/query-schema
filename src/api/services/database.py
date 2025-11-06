"""In-memory storage service for managing source metadata.

This module provides operations for Source objects using in-memory storage.
Sources are stored in memory and will be lost when the application restarts.
"""

import uuid
from collections.abc import Sequence
from datetime import datetime

from query_schema.models import Source


class DatabaseService:
    """Service for in-memory storage operations."""

    def __init__(self, database_url: str = "memory://"):
        """Initialize the in-memory storage service.

        Args:
            database_url: Ignored (kept for API compatibility)
        """
        self._sources: dict[str, Source] = {}

    def create_source(
        self,
        type: str,
        name: str,
        connection_string: str,
    ) -> Source:
        """Create a new data source.

        Args:
            type: Source type (e.g., 'postgres')
            name: Human-readable name
            connection_string: Database connection string

        Returns:
            Created source object
        """
        source = Source(
            id=str(uuid.uuid4()),
            type=type,
            name=name,
            connection_string=connection_string,
            status="pending",
            table_count=0,
            created_at=datetime.utcnow(),
        )
        self._sources[source.id] = source
        return source

    def get_source(self, source_id: str) -> Source | None:
        """Get a source by ID.

        Args:
            source_id: Source ID

        Returns:
            Source object or None if not found
        """
        return self._sources.get(source_id)

    def get_all_sources(self) -> Sequence[Source]:
        """Get all sources.

        Returns:
            List of all sources
        """
        return sorted(
            self._sources.values(),
            key=lambda s: s.created_at,
            reverse=True
        )

    def update_source_sync_status(
        self,
        source_id: str,
        status: str,
        table_count: int,
        last_synced_at: datetime | None = None,
    ) -> Source | None:
        """Update source sync status.

        Args:
            source_id: Source ID
            status: New status (e.g., 'synced', 'error')
            table_count: Number of tables synced
            last_synced_at: When the sync completed (defaults to now)

        Returns:
            Updated source or None if not found
        """
        source = self._sources.get(source_id)
        if source:
            source.status = status
            source.table_count = table_count
            source.last_synced_at = last_synced_at or datetime.utcnow()
        return source

    def delete_source(self, source_id: str) -> bool:
        """Delete a source.

        Args:
            source_id: Source ID

        Returns:
            True if deleted, False if not found
        """
        if source_id in self._sources:
            del self._sources[source_id]
            return True
        return False

    def clear(self) -> None:
        """Clear all sources (useful for testing)."""
        self._sources.clear()
