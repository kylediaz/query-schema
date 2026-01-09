"""Search API routes."""

import json
import logging

from fastapi import APIRouter, HTTPException, Query, Request

from query_schema.schemas import (
    ColumnInfo,
    EndpointResult,
    ParameterInfo,
    SearchResponse,
    TableResult,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["search"])


def _parse_table_result(result) -> TableResult:
    """Parse a search result into a TableResult."""
    metadata = result.metadata
    column_names = json.loads(metadata.get("column_names", "[]"))
    data_types = json.loads(metadata.get("data_types", "[]"))

    columns = [
        ColumnInfo(
            name=name,
            type=dtype,
            nullable=True,
            is_primary_key=False,
        )
        for name, dtype in zip(column_names, data_types, strict=False)
    ]

    return TableResult(
        source_id=metadata["source_id"],
        source_name=metadata["source_name"],
        schema_name=metadata["schema_name"],
        table_name=metadata["table_name"],
        description=result.document,
        columns=columns,
    )


def _parse_endpoint_result(result) -> EndpointResult:
    """Parse a search result into an EndpointResult."""
    metadata = result.metadata
    param_names = json.loads(metadata.get("parameter_names", "[]"))
    param_locations = json.loads(metadata.get("parameter_locations", "[]"))
    param_types = json.loads(metadata.get("parameter_types", "[]"))

    parameters = [
        ParameterInfo(
            name=name,
            location=location,
            type=ptype,
            required=False,
        )
        for name, location, ptype in zip(param_names, param_locations, param_types, strict=False)
    ]

    return EndpointResult(
        source_id=metadata["source_id"],
        source_name=metadata["source_name"],
        path=metadata["path"],
        method=metadata["method"],
        summary=metadata.get("summary") or None,
        description=result.document,
        parameters=parameters,
    )


@router.get("/search", response_model=SearchResponse)
async def search_schemas(
    q: str = Query(..., description="Search query", min_length=1),
    source_id: str | None = Query(None, description="Optional filter by source ID"),
    doc_type: str | None = Query(None, description="Optional filter by document type (table, endpoint)"),
    app_request: Request = None,
):
    """Search for database tables and API endpoints using semantic search.

    This endpoint queries Chroma using natural language to find relevant tables
    and endpoints across all indexed sources.

    Args:
        q: Natural language search query (e.g., "user authentication tables")
        source_id: Optional source ID to filter results
        doc_type: Optional document type filter (table, endpoint)
        app_request: FastAPI request object

    Returns:
        Search results with ranked tables/endpoints

    Raises:
        HTTPException: If search fails
    """
    chroma_service = app_request.app.state.chroma_service

    try:
        raw_results = chroma_service.search(
            query=q,
            source_id=source_id,
            doc_type=doc_type,
            n_results=10,
        )

        results = []
        for raw in raw_results:
            doc_type_val = raw.metadata.get("doc_type", "table")

            if doc_type_val == "table":
                results.append(_parse_table_result(raw))
            elif doc_type_val == "endpoint":
                results.append(_parse_endpoint_result(raw))

        return SearchResponse(
            query=q,
            results=results,
            count=len(results),
        )

    except Exception as e:
        logger.error(f"Search failed: {e}")
        raise HTTPException(status_code=500, detail=f"Search failed: {e!s}") from e
