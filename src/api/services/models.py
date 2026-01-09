"""Shared data models for schema extraction."""

from dataclasses import dataclass


@dataclass
class ColumnInfo:
    """Column metadata from a database table."""

    name: str
    data_type: str
    is_nullable: bool
    column_default: str | None
    is_primary_key: bool = False


@dataclass
class TableInfo:
    """Table metadata from a database."""

    schema_name: str
    table_name: str
    table_type: str
    columns: list[ColumnInfo]
    primary_keys: list[str]
    foreign_keys: list[dict[str, str]]

    def schema_description(self) -> str:
        """Generate a human-readable description of the table schema."""
        lines = [
            f"Table: {self.schema_name}.{self.table_name}",
            f"Type: {self.table_type}",
            "",
            "Columns:",
        ]

        for col in self.columns:
            nullable = "nullable" if col.is_nullable else "not null"
            pk_marker = " [PRIMARY KEY]" if col.is_primary_key else ""
            default = f" default: {col.column_default}" if col.column_default else ""
            lines.append(f"  - {col.name} ({col.data_type}) {nullable}{pk_marker}{default}")

        if self.primary_keys:
            lines.append("")
            lines.append(f"Primary Key: {', '.join(self.primary_keys)}")

        if self.foreign_keys:
            lines.append("")
            lines.append("Foreign Keys:")
            for fk in self.foreign_keys:
                lines.append(
                    f"  - {fk['column_name']} -> {fk['foreign_table_schema']}.{fk['foreign_table_name']}.{fk['foreign_column_name']}"
                )

        return "\n".join(lines)


@dataclass
class ParameterInfo:
    """Parameter metadata from an API endpoint."""

    name: str
    location: str  # query, path, header, cookie
    type: str
    required: bool = False
    description: str | None = None


@dataclass
class EndpointInfo:
    """Endpoint metadata from an API specification."""

    path: str
    method: str
    summary: str | None
    description: str | None
    operation_id: str | None
    parameters: list[ParameterInfo]
    request_body_schema: str | None
    response_schemas: dict[str, str]
    tags: list[str]
