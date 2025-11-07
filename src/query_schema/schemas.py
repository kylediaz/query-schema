"""Pydantic schemas for API request/response validation."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class CreateSourceRequest(BaseModel):
    type: Literal["postgres"] = Field(
        ..., description="Type of data source (currently only postgres supported)"
    )
    name: str = Field(..., description="Human-readable name for the source", min_length=1)
    connection_string: str = Field(
        ...,
        description="Database connection string (e.g., postgresql://user:pass@host:port/db)",
        min_length=1,
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "type": "postgres",
                    "name": "Production Database",
                    "connection_string": "postgresql://user:password@localhost:5432/mydb",
                }
            ]
        }
    }


class SourceResponse(BaseModel):
    id: str = Field(..., description="Unique identifier for the source")
    type: str = Field(..., description="Type of data source")
    name: str = Field(..., description="Human-readable name")
    status: str = Field(..., description="Current status (pending, synced, error)")
    table_count: int = Field(..., description="Number of tables indexed from this source")
    created_at: datetime = Field(..., description="When the source was created")
    last_synced_at: datetime | None = Field(None, description="When the source was last synced")

    model_config = {"from_attributes": True}


class SyncResponse(BaseModel):
    id: str = Field(..., description="Source ID")
    status: str = Field(..., description="Sync status")
    table_count: int = Field(..., description="Number of tables synced")
    last_synced_at: datetime = Field(..., description="When the sync completed")


# Search schemas
class ColumnInfo(BaseModel):
    name: str = Field(..., description="Column name")
    type: str = Field(..., description="Data type")
    nullable: bool = Field(default=True, description="Whether the column is nullable")
    is_primary_key: bool = Field(default=False, description="Whether this is a primary key column")


class TableResult(BaseModel):
    source_id: str = Field(..., description="ID of the source this table belongs to")
    source_name: str = Field(..., description="Name of the source")
    schema_name: str = Field(..., description="Database schema name (e.g., 'public')")
    table_name: str = Field(..., description="Table name")
    description: str = Field(..., description="Full text description of the table")
    columns: list[ColumnInfo] = Field(..., description="List of columns in the table")
    score: float = Field(..., description="Relevance score (0-1)", ge=0, le=1)


class SearchResponse(BaseModel):
    query: str = Field(..., description="The search query that was executed")
    results: list[TableResult] = Field(..., description="List of matching tables")
    count: int = Field(..., description="Number of results returned")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "query": "user authentication tables",
                    "count": 2,
                    "results": [
                        {
                            "source_id": "abc-123",
                            "source_name": "Production DB",
                            "schema_name": "public",
                            "table_name": "users",
                            "description": "Table: public.users\nColumns: id (integer), email (varchar), password_hash (varchar)",
                            "columns": [
                                {
                                    "name": "id",
                                    "type": "integer",
                                    "nullable": False,
                                    "is_primary_key": True,
                                },
                                {
                                    "name": "email",
                                    "type": "varchar",
                                    "nullable": False,
                                    "is_primary_key": False,
                                },
                            ],
                            "score": 0.95,
                        }
                    ],
                }
            ]
        }
    }


class ErrorResponse(BaseModel):
    error: str = Field(..., description="Error message")
    detail: str | None = Field(None, description="Additional error details")
