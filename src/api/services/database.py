"""SQLite storage service for managing source metadata using SQLModel."""

import os
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from sqlmodel import Field, Session, SQLModel, create_engine, select

from query_schema.models import Source

DEFAULT_DB_PATH = "data/sources.db"


class SourceTable(SQLModel, table=True):
    __tablename__ = "sources"

    id: str = Field(primary_key=True)
    type: str
    name: str
    connection_string: str
    status: str = "pending"
    table_count: int = 0
    created_at: datetime
    last_synced_at: datetime | None = None

    def to_source(self) -> Source:
        return Source(
            id=self.id,
            type=self.type,
            name=self.name,
            connection_string=self.connection_string,
            status=self.status,
            table_count=self.table_count,
            created_at=self.created_at,
            last_synced_at=self.last_synced_at,
        )


def _get_default_database_url() -> str:
    if os.environ.get("ENVIRONMENT") == "testing":
        return ":memory:"
    return DEFAULT_DB_PATH


class DatabaseService:
    """Service for SQLite storage operations using SQLModel."""

    def __init__(self, database_url: str | None = None):
        if database_url is None:
            database_url = _get_default_database_url()

        if database_url == ":memory:":
            self.engine = create_engine("sqlite:///:memory:")
        else:
            Path(database_url).parent.mkdir(parents=True, exist_ok=True)
            self.engine = create_engine(f"sqlite:///{database_url}")

        SQLModel.metadata.create_all(self.engine)

    def create_source(
        self,
        type: str,
        name: str,
        connection_string: str,
    ) -> Source:
        source_table = SourceTable(
            id=str(uuid.uuid4()),
            type=type,
            name=name,
            connection_string=connection_string,
            status="pending",
            table_count=0,
            created_at=datetime.now(UTC),
        )

        with Session(self.engine) as session:
            session.add(source_table)
            session.commit()
            session.refresh(source_table)
            return source_table.to_source()

    def get_source(self, source_id: str) -> Source | None:
        with Session(self.engine) as session:
            source_table = session.get(SourceTable, source_id)
            return source_table.to_source() if source_table else None

    def get_all_sources(self) -> Sequence[Source]:
        with Session(self.engine) as session:
            statement = select(SourceTable).order_by(SourceTable.created_at.desc())
            results = session.exec(statement).all()
            return [s.to_source() for s in results]

    def update_source_sync_status(
        self,
        source_id: str,
        status: str,
        table_count: int,
        last_synced_at: datetime | None = None,
    ) -> Source | None:
        with Session(self.engine) as session:
            source_table = session.get(SourceTable, source_id)
            if not source_table:
                return None

            source_table.status = status
            source_table.table_count = table_count
            source_table.last_synced_at = last_synced_at or datetime.now(UTC)

            session.add(source_table)
            session.commit()
            session.refresh(source_table)
            return source_table.to_source()

    def delete_source(self, source_id: str) -> bool:
        with Session(self.engine) as session:
            source_table = session.get(SourceTable, source_id)
            if not source_table:
                return False

            session.delete(source_table)
            session.commit()
            return True

    def clear(self) -> None:
        """Clear all sources (useful for testing)."""
        with Session(self.engine) as session:
            statement = select(SourceTable)
            results = session.exec(statement).all()
            for source in results:
                session.delete(source)
            session.commit()
