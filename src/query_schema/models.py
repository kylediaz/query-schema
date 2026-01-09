from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any


@dataclass
class Source:
    id: str
    type: str
    name: str
    config: dict[str, Any]
    status: str = "pending"  # pending, synced, error
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    last_synced_at: datetime | None = None

    def __repr__(self) -> str:
        return f"<Source(id={self.id}, name={self.name}, type={self.type}, status={self.status})>"
