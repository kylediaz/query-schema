"""Indexable document models for Chroma storage."""

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass

from chromadb import Metadata
from pydantic import BaseModel, Field

from api.services.models import ParameterInfo, TableInfo


@dataclass
class ColumnData:
    """Column data for document storage (subset of ColumnInfo)."""

    name: str
    data_type: str
    is_nullable: bool
    is_primary_key: bool = False


@dataclass
class ParameterData:
    """Parameter data for document storage."""

    name: str
    location: str  # query, path, header, cookie
    type: str
    required: bool = False
    description: str | None = None


class IndexableDocument(BaseModel, ABC):
    """Base class for documents that can be indexed in Chroma."""

    source_id: str = Field(description="Source ID")
    source_name: str = Field(description="Source name")
    doc_type: str = Field(description="Document type identifier")

    @abstractmethod
    def document_id(self) -> str:
        """Generate a unique document ID for Chroma."""
        ...

    @abstractmethod
    def generate_document(self) -> str:
        """Generate the text content to be embedded."""
        ...

    @abstractmethod
    def to_chroma_metadata(self) -> Metadata:
        """Convert to Chroma metadata dict (must be flat, JSON-serializable)."""
        ...


class TableDocument(IndexableDocument):
    """Document representing a database table."""

    doc_type: str = "table"
    schema_name: str = Field(description="Database schema name")
    table_name: str = Field(description="Table name")
    table_type: str = Field(description="Table type (BASE TABLE, VIEW, etc.)")
    columns: list[ColumnData] = Field(description="Table columns")
    primary_keys: list[str] = Field(default_factory=list, description="Primary key columns")
    foreign_keys: list[dict[str, str]] = Field(
        default_factory=list, description="Foreign key relationships"
    )

    def document_id(self) -> str:
        return f"{self.source_id}::table::{self.schema_name}::{self.table_name}"

    def generate_document(self) -> str:
        lines = [
            f"Table: {self.schema_name}.{self.table_name}",
            f"Type: {self.table_type}",
            "",
            "Columns:",
        ]

        for col in self.columns:
            nullable = "nullable" if col.is_nullable else "not null"
            pk_marker = " [PRIMARY KEY]" if col.is_primary_key else ""
            lines.append(f"  - {col.name} ({col.data_type}) {nullable}{pk_marker}")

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

    def to_chroma_metadata(self) -> Metadata:
        return {
            "source_id": self.source_id,
            "source_name": self.source_name,
            "doc_type": self.doc_type,
            "schema_name": self.schema_name,
            "table_name": self.table_name,
            "column_names": json.dumps([c.name for c in self.columns]),
            "data_types": json.dumps([c.data_type for c in self.columns]),
        }

    @classmethod
    def from_table_info(
        cls,
        table_info: TableInfo,
        source_id: str,
        source_name: str,
    ) -> "TableDocument":
        """Create a TableDocument from a database TableInfo."""
        columns = [
            ColumnData(
                name=col.name,
                data_type=col.data_type,
                is_nullable=col.is_nullable,
                is_primary_key=col.is_primary_key,
            )
            for col in table_info.columns
        ]

        return cls(
            source_id=source_id,
            source_name=source_name,
            schema_name=table_info.schema_name,
            table_name=table_info.table_name,
            table_type=table_info.table_type,
            columns=columns,
            primary_keys=table_info.primary_keys,
            foreign_keys=table_info.foreign_keys,
        )


class EndpointDocument(IndexableDocument):
    """Document representing an API endpoint."""

    doc_type: str = "endpoint"
    path: str = Field(description="API path (e.g., '/users/{id}')")
    method: str = Field(description="HTTP method (GET, POST, etc.)")
    summary: str | None = Field(None, description="Short summary")
    description: str | None = Field(None, description="Detailed description")
    operation_id: str | None = Field(None, description="Operation ID")
    parameters: list[ParameterData] = Field(
        default_factory=list, description="Endpoint parameters"
    )
    request_body_schema: str | None = Field(None, description="Request body schema as string")
    response_schemas: dict[str, str] = Field(
        default_factory=dict, description="Response schemas by status code"
    )
    tags: list[str] = Field(default_factory=list, description="Endpoint tags")

    def document_id(self) -> str:
        return f"{self.source_id}::endpoint::{self.method}::{self.path}"

    def generate_document(self) -> str:
        lines = [
            f"Endpoint: {self.method.upper()} {self.path}",
        ]

        if self.summary:
            lines.append(f"Summary: {self.summary}")

        if self.description:
            lines.append("")
            lines.append(self.description)

        if self.tags:
            lines.append("")
            lines.append(f"Tags: {', '.join(self.tags)}")

        if self.parameters:
            lines.append("")
            lines.append("Parameters:")
            for param in self.parameters:
                required = " (required)" if param.required else ""
                desc = f" - {param.description}" if param.description else ""
                lines.append(f"  - {param.name} ({param.location}, {param.type}){required}{desc}")

        if self.request_body_schema:
            lines.append("")
            lines.append("Request Body:")
            lines.append(f"  {self.request_body_schema}")

        if self.response_schemas:
            lines.append("")
            lines.append("Responses:")
            for status, schema in self.response_schemas.items():
                lines.append(f"  {status}: {schema}")

        return "\n".join(lines)

    def to_chroma_metadata(self) -> Metadata:
        return {
            "source_id": self.source_id,
            "source_name": self.source_name,
            "doc_type": self.doc_type,
            "path": self.path,
            "method": self.method,
            "summary": self.summary or "",
            "operation_id": self.operation_id or "",
            "tags": json.dumps(self.tags),
            "parameter_names": json.dumps([p.name for p in self.parameters]),
            "parameter_locations": json.dumps([p.location for p in self.parameters]),
            "parameter_types": json.dumps([p.type for p in self.parameters]),
        }

    @classmethod
    def from_endpoint_info(
        cls,
        endpoint_info: "EndpointInfo",
        source_id: str,
        source_name: str,
    ) -> "EndpointDocument":
        """Create an EndpointDocument from an EndpointInfo."""
        from api.services.models import EndpointInfo  # noqa: F811

        parameters = [
            ParameterData(
                name=p.name,
                location=p.location,
                type=p.type,
                required=p.required,
                description=p.description,
            )
            for p in endpoint_info.parameters
        ]

        return cls(
            source_id=source_id,
            source_name=source_name,
            path=endpoint_info.path,
            method=endpoint_info.method,
            summary=endpoint_info.summary,
            description=endpoint_info.description,
            operation_id=endpoint_info.operation_id,
            parameters=parameters,
            request_body_schema=endpoint_info.request_body_schema,
            response_schemas=endpoint_info.response_schemas,
            tags=endpoint_info.tags,
        )
