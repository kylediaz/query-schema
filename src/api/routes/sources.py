"""Source management API routes."""

import logging
from datetime import datetime

from fastapi import APIRouter, HTTPException, Request

from api.services.postgres import PostgresSchemaExtractor
from query_schema.schemas import CreateSourceRequest, SourceResponse, SyncResponse

logger = logging.getLogger(__name__)

router = APIRouter(tags=["sources"])


@router.post("/sources", response_model=SourceResponse, status_code=201)
async def create_source(request: CreateSourceRequest, app_request: Request):
    """Create a new data source and automatically sync its schema.

    This endpoint:
    1. Validates and stores the source in SQLite
    2. Connects to the database and extracts schema information
    3. Generates embeddings and indexes tables in ChromaDB

    Args:
        request: Source creation request
        app_request: FastAPI request object (for accessing app state)

    Returns:
        Created source with sync status

    Raises:
        HTTPException: If source creation or sync fails
    """
    db_service = app_request.app.state.db_service
    chroma_service = app_request.app.state.chroma_service

    # Validate connection string based on type
    if request.type == "postgres":
        if not request.connection_string.startswith(("postgresql://", "postgres://")):
            raise HTTPException(
                status_code=400,
                detail="Invalid PostgreSQL connection string format",
            )

    # Create source in database
    try:
        source = db_service.create_source(
            type=request.type,
            name=request.name,
            connection_string=request.connection_string,
        )
    except Exception as e:
        logger.error(f"Failed to create source: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to create source: {e!s}")

    # Auto-sync: Extract and index schema
    try:
        if request.type == "postgres":
            # Extract schema from PostgreSQL
            extractor = PostgresSchemaExtractor(request.connection_string)

            # Test connection first
            if not extractor.test_connection():
                db_service.update_source_sync_status(
                    source_id=source.id,
                    status="error",
                    table_count=0,
                )
                raise HTTPException(
                    status_code=400,
                    detail="Failed to connect to PostgreSQL database",
                )

            # Extract schemas
            tables = extractor.extract_schemas()
            logger.info(f"Extracted {len(tables)} tables from source {source.id}")

            # Index in ChromaDB
            tables_data = []
            for table in tables:
                tables_data.append(
                    {
                        "source_id": source.id,
                        "source_name": source.name,
                        "table_schema": table.schema_name,
                        "table_name": table.table_name,
                        "description": table.to_text_description(),
                        "columns": [
                            {
                                "name": col.name,
                                "data_type": col.data_type,
                                "is_nullable": col.is_nullable,
                                "is_primary_key": col.is_primary_key,
                            }
                            for col in table.columns
                        ],
                    }
                )

            chroma_service.index_tables_batch(tables_data)
            logger.info(f"Indexed {len(tables)} tables in ChromaDB")

            # Update source status
            source = db_service.update_source_sync_status(
                source_id=source.id,
                status="synced",
                table_count=len(tables),
                last_synced_at=datetime.utcnow(),
            )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to sync source {source.id}: {e}")
        db_service.update_source_sync_status(
            source_id=source.id,
            status="error",
            table_count=0,
        )
        raise HTTPException(status_code=500, detail=f"Failed to sync source: {e!s}")

    return SourceResponse.model_validate(source)


@router.get("/sources", response_model=list[SourceResponse])
async def list_sources(app_request: Request):
    """List all configured data sources.

    Args:
        app_request: FastAPI request object

    Returns:
        List of all sources with their metadata
    """
    db_service = app_request.app.state.db_service

    try:
        sources = db_service.get_all_sources()
        return [SourceResponse.model_validate(source) for source in sources]
    except Exception as e:
        logger.error(f"Failed to list sources: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to list sources: {e!s}")


@router.patch("/sources/{source_id}/sync", response_model=SyncResponse)
async def sync_source(source_id: str, app_request: Request):
    """Manually trigger a re-sync for a data source.

    This will re-extract the schema and update the embeddings in ChromaDB.

    Args:
        source_id: ID of the source to sync
        app_request: FastAPI request object

    Returns:
        Sync status information

    Raises:
        HTTPException: If source not found or sync fails
    """
    db_service = app_request.app.state.db_service
    chroma_service = app_request.app.state.chroma_service

    # Get source
    source = db_service.get_source(source_id)
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")

    try:
        if source.type == "postgres":
            # Extract schema
            extractor = PostgresSchemaExtractor(source.connection_string)

            if not extractor.test_connection():
                db_service.update_source_sync_status(
                    source_id=source.id,
                    status="error",
                    table_count=0,
                )
                raise HTTPException(
                    status_code=400,
                    detail="Failed to connect to PostgreSQL database",
                )

            tables = extractor.extract_schemas()
            logger.info(f"Re-syncing source {source.id}: extracted {len(tables)} tables")

            # Delete old entries from ChromaDB
            chroma_service.delete_source_tables(source.id)

            # Index new data
            tables_data = []
            for table in tables:
                tables_data.append(
                    {
                        "source_id": source.id,
                        "source_name": source.name,
                        "table_schema": table.schema_name,
                        "table_name": table.table_name,
                        "description": table.to_text_description(),
                        "columns": [
                            {
                                "name": col.name,
                                "data_type": col.data_type,
                                "is_nullable": col.is_nullable,
                                "is_primary_key": col.is_primary_key,
                            }
                            for col in table.columns
                        ],
                    }
                )

            chroma_service.index_tables_batch(tables_data)

            # Update source status
            source = db_service.update_source_sync_status(
                source_id=source.id,
                status="synced",
                table_count=len(tables),
                last_synced_at=datetime.utcnow(),
            )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to sync source {source.id}: {e}")
        db_service.update_source_sync_status(
            source_id=source.id,
            status="error",
            table_count=source.table_count,  # Keep old count
        )
        raise HTTPException(status_code=500, detail=f"Failed to sync source: {e!s}")

    return SyncResponse(
        id=source.id,
        status=source.status,
        table_count=source.table_count,
        last_synced_at=source.last_synced_at,
    )
