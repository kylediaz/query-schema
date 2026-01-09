"""Source management API routes."""

import logging
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Request

from api.services.extractors import get_extractor
from api.services.extractors.openapi import OpenAPIExtractor
from api.services.extractors.postgres import PostgresExtractor
from api.services.extractors.trino import TrinoExtractor
from query_schema.schemas import CreateSourceRequest, SourceResponse, SyncResponse

logger = logging.getLogger(__name__)

router = APIRouter(tags=["sources"])


def _sync_source(
    source_type: str,
    source_id: str,
    source_name: str,
    config: dict,
    chroma_service,
) -> int:
    """Extract and index documents from a source.

    Args:
        source_type: Type of source (postgres, trino, openapi)
        source_id: Unique source identifier
        source_name: Human-readable source name
        config: Source configuration
        chroma_service: Chroma service for indexing

    Returns:
        Number of documents indexed

    Raises:
        HTTPException: If extraction or indexing fails
    """
    try:
        extractor = get_extractor(source_type, config)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

    if not extractor.test_connection():
        raise HTTPException(
            status_code=400,
            detail=f"Failed to connect to {source_type} source",
        )

    # Use the appropriate extraction method based on extractor type
    if isinstance(extractor, (PostgresExtractor, TrinoExtractor)):
        documents = extractor.extract_to_documents(source_id, source_name)
    elif isinstance(extractor, OpenAPIExtractor):
        documents = extractor.extract_to_documents(source_id, source_name)
    else:
        raise HTTPException(
            status_code=500,
            detail=f"Unknown extractor type: {type(extractor).__name__}",
        )

    logger.info(f"Extracted {len(documents)} documents from source {source_id}")

    chroma_service.index_documents(documents)
    logger.info(f"Indexed {len(documents)} documents in Chroma")

    return len(documents)


@router.post("/sources", response_model=SourceResponse, status_code=201)
async def create_source(request: CreateSourceRequest, app_request: Request):
    """Create a new data source and automatically sync its schema.

    This endpoint:
    1. Validates and stores the source in SQLite
    2. Connects to the source and extracts schema/endpoint information
    3. Generates embeddings and indexes documents in Chroma
    """
    db_service = app_request.app.state.db_service
    chroma_service = app_request.app.state.chroma_service

    try:
        source = db_service.create_source(
            type=request.type,
            name=request.name,
            config=request.config,
        )
    except Exception as e:
        logger.error(f"Failed to create source: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to create source: {e!s}") from e

    try:
        _sync_source(
            request.type, source.id, source.name, request.config, chroma_service
        )

        source = db_service.update_source_sync_status(
            source_id=source.id,
            status="synced",
            last_synced_at=datetime.now(UTC),
        )

    except HTTPException:
        db_service.update_source_sync_status(source_id=source.id, status="error")
        raise
    except Exception as e:
        logger.error(f"Failed to sync source {source.id}: {e}")
        db_service.update_source_sync_status(source_id=source.id, status="error")
        raise HTTPException(status_code=500, detail=f"Failed to sync source: {e!s}") from e

    return SourceResponse.model_validate(source)


@router.get("/sources", response_model=list[SourceResponse])
async def list_sources(app_request: Request):
    """List all configured data sources."""
    db_service = app_request.app.state.db_service

    try:
        sources = db_service.get_all_sources()
        return [SourceResponse.model_validate(source) for source in sources]
    except Exception as e:
        logger.error(f"Failed to list sources: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to list sources: {e!s}") from e


@router.patch("/sources/{source_id}/sync", response_model=SyncResponse)
async def sync_source(source_id: str, app_request: Request):
    """Manually trigger a re-sync for a data source.

    This will re-extract the schema/endpoints and update the embeddings in Chroma.
    """
    db_service = app_request.app.state.db_service
    chroma_service = app_request.app.state.chroma_service

    source = db_service.get_source(source_id)
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")

    try:
        chroma_service.delete_source_documents(source.id)

        _sync_source(
            source.type, source.id, source.name, source.config, chroma_service
        )

        source = db_service.update_source_sync_status(
            source_id=source.id,
            status="synced",
            last_synced_at=datetime.now(UTC),
        )

    except HTTPException:
        db_service.update_source_sync_status(source_id=source.id, status="error")
        raise
    except Exception as e:
        logger.error(f"Failed to sync source {source.id}: {e}")
        db_service.update_source_sync_status(source_id=source.id, status="error")
        raise HTTPException(status_code=500, detail=f"Failed to sync source: {e!s}") from e

    return SyncResponse(
        id=source.id,
        status=source.status,
        last_synced_at=source.last_synced_at,
    )
