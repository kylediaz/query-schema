"""Search API routes."""

import logging

from fastapi import APIRouter, HTTPException, Query, Request

from query_schema.schemas import SearchResponse

logger = logging.getLogger(__name__)

router = APIRouter(tags=["search"])


@router.get("/search", response_model=SearchResponse)
async def search_schemas(
    q: str = Query(..., description="Search query", min_length=1),
    source_id: str | None = Query(None, description="Optional filter by source ID"),
    app_request: Request = None,
):
    """Search for database tables using semantic search.

    This endpoint queries Chroma using natural language to find relevant tables
    across all indexed sources.

    Args:
        q: Natural language search query (e.g., "user authentication tables")
        source_id: Optional source ID to filter results
        app_request: FastAPI request object

    Returns:
        Search results with ranked tables

    Raises:
        HTTPException: If search fails
    """
    chroma_service = app_request.app.state.chroma_service

    try:
        # Perform semantic search
        results = chroma_service.search(
            query=q,
            source_id=source_id,
            n_results=10,
        )

        return SearchResponse(
            query=q,
            results=results,
            count=len(results),
        )

    except Exception as e:
        logger.error(f"Search failed: {e}")
        raise HTTPException(status_code=500, detail=f"Search failed: {e!s}") from e
