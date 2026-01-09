"""Pydantic schemas for API request/response validation."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class CreateSourceRequest(BaseModel):
    type: Literal["postgres", "trino", "clickhouse", "openapi"] = Field(
        ..., description="Type of data source"
    )
    name: str = Field(..., description="Human-readable name for the source", min_length=1)
    config: dict[str, Any] = Field(
        ...,
        description="Source configuration (e.g., connection_string for postgres, url/spec for openapi)",
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "type": "postgres",
                    "name": "Production Database",
                    "config": {"connection_string": "postgresql://user:password@localhost:5432/mydb"},
                },
                {
                    "type": "trino",
                    "name": "Data Lake",
                    "config": {
                        "host": "trino.example.com",
                        "port": 8080,
                        "user": "analyst",
                        "password": "secret",
                        "catalog": "hive",
                    },
                },
                {
                    "type": "clickhouse",
                    "name": "Analytics DB",
                    "config": {
                        "host": "localhost",
                        "port": 8123,
                        "user": "default",
                        "password": "clickhouse",
                        "database": "default",
                    },
                },
                {
                    "type": "openapi",
                    "name": "Pet Store API",
                    "config": {"url": "https://petstore.swagger.io/v2/swagger.json"},
                },
            ]
        }
    }


class SourceResponse(BaseModel):
    id: str = Field(..., description="Unique identifier for the source")
    type: str = Field(..., description="Type of data source")
    name: str = Field(..., description="Human-readable name")
    status: str = Field(..., description="Current status (pending, synced, error)")
    created_at: datetime = Field(..., description="When the source was created")
    last_synced_at: datetime | None = Field(None, description="When the source was last synced")

    model_config = {"from_attributes": True}


class SyncResponse(BaseModel):
    id: str = Field(..., description="Source ID")
    status: str = Field(..., description="Sync status")
    last_synced_at: datetime = Field(..., description="When the sync completed")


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


class ParameterInfo(BaseModel):
    name: str = Field(..., description="Parameter name")
    location: str = Field(..., description="Parameter location (query, path, header, cookie)")
    type: str = Field(..., description="Parameter type")
    required: bool = Field(default=False, description="Whether the parameter is required")
    description: str | None = Field(None, description="Parameter description")


class EndpointResult(BaseModel):
    source_id: str = Field(..., description="ID of the source this endpoint belongs to")
    source_name: str = Field(..., description="Name of the source")
    path: str = Field(..., description="API path (e.g., '/users/{id}')")
    method: str = Field(..., description="HTTP method (GET, POST, etc.)")
    summary: str | None = Field(None, description="Short summary of the endpoint")
    description: str = Field(..., description="Full text description of the endpoint")
    parameters: list[ParameterInfo] = Field(default_factory=list, description="Endpoint parameters")


class SearchResponse(BaseModel):
    query: str = Field(..., description="The search query that was executed")
    results: list[TableResult | EndpointResult] = Field(..., description="List of matching results")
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
                        }
                    ],
                }
            ]
        }
    }


class ErrorResponse(BaseModel):
    error: str = Field(..., description="Error message")
    detail: str | None = Field(None, description="Additional error details")
