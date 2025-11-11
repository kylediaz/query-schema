from dataclasses import dataclass, field
from datetime import UTC, datetime


@dataclass
class Source:
    id: str
    type: str
    name: str
    connection_string: str
    status: str = "pending"  # pending, synced, error
    table_count: int = 0
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    last_synced_at: datetime | None = None

    def __repr__(self) -> str:
        return f"<Source(id={self.id}, name={self.name}, type={self.type}, status={self.status})>"
