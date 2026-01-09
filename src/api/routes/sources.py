"""Source management API routes."""

import logging
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Request

from api.services.documents import EndpointDocument, ParameterData, TableDocument
from api.services.openapi import OpenAPIExtractor
from api.services.postgres import PostgresSchemaExtractor
from api.services.trino import TrinoSchemaExtractor
from query_schema.schemas import CreateSourceRequest, SourceResponse, SyncResponse

logger = logging.getLogger(__name__)

router = APIRouter(tags=["sources"])


def _sync_postgres_source(
    source_id: str,
    source_name: str,
    config: dict,
    chroma_service,
) -> int:
    """Extract and index PostgreSQL tables.

    Returns:
        Number of documents indexed
    """
    connection_string = config.get("connection_string", "")
    if not connection_string.startswith(("postgresql://", "postgres://")):
        raise HTTPException(
            status_code=400,
            detail="Invalid PostgreSQL connection string format",
        )

    extractor = PostgresSchemaExtractor(connection_string)

    if not extractor.test_connection():
        raise HTTPException(
            status_code=400,
            detail="Failed to connect to PostgreSQL database",
        )

    tables = extractor.extract_schemas()
    logger.info(f"Extracted {len(tables)} tables from source {source_id}")

    documents = [
        TableDocument.from_table_info(table, source_id, source_name)
        for table in tables
    ]

    chroma_service.index_documents(documents)
    logger.info(f"Indexed {len(documents)} documents in Chroma")

    return len(documents)


def _sync_trino_source(
    source_id: str,
    source_name: str,
    config: dict,
    chroma_service,
) -> int:
    """Extract and index Trino tables.

    Returns:
        Number of documents indexed
    """
    required_fields = ["host", "port", "user", "catalog"]
    missing_fields = [f for f in required_fields if f not in config]
    if missing_fields:
        raise HTTPException(
            status_code=400,
            detail=f"Missing required Trino config fields: {', '.join(missing_fields)}",
        )

    extractor = TrinoSchemaExtractor(
        host=config["host"],
        port=config["port"],
        user=config["user"],
        catalog=config["catalog"],
        password=config.get("password"),
    )

    if not extractor.test_connection():
        raise HTTPException(
            status_code=400,
            detail="Failed to connect to Trino",
        )

    tables = extractor.extract_schemas()
    logger.info(f"Extracted {len(tables)} tables from source {source_id}")

    documents = [
        TableDocument.from_table_info(table, source_id, source_name)
        for table in tables
    ]

    chroma_service.index_documents(documents)
    logger.info(f"Indexed {len(documents)} documents in Chroma")

    return len(documents)


def _sync_openapi_source(
    source_id: str,
    source_name: str,
    config: dict,
    chroma_service,
) -> int:
    """Extract and index OpenAPI endpoints.

    Returns:
        Number of documents indexed
    """
    # Support both URL and inline spec
    if "url" in config:
        extractor = OpenAPIExtractor.from_url(config["url"])
    elif "spec" in config:
        extractor = OpenAPIExtractor.from_spec(config["spec"])
    else:
        raise HTTPException(
            status_code=400,
            detail="OpenAPI config must include 'url' or 'spec'",
        )

    if not extractor.test_connection():
        raise HTTPException(
            status_code=400,
            detail="Invalid OpenAPI specification (no paths found)",
        )

    endpoints = extractor.extract_endpoints()
    logger.info(f"Extracted {len(endpoints)} endpoints from source {source_id}")

    documents = [
        EndpointDocument(
            source_id=source_id,
            source_name=source_name,
            path=ep.path,
            method=ep.method,
            summary=ep.summary,
            description=ep.description,
            operation_id=ep.operation_id,
            parameters=[
                ParameterData(
                    name=p.name,
                    location=p.location,
                    type=p.type,
                    required=p.required,
                    description=p.description,
                )
                for p in ep.parameters
            ],
            request_body_schema=ep.request_body_schema,
            response_schemas=ep.response_schemas,
            tags=ep.tags,
        )
        for ep in endpoints
    ]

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

    # Create source in database
    try:
        source = db_service.create_source(
            type=request.type,
            name=request.name,
            config=request.config,
        )
    except Exception as e:
        logger.error(f"Failed to create source: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to create source: {e!s}") from e

    # Auto-sync: Extract and index
    try:
        if request.type == "postgres":
            _sync_postgres_source(
                source.id, source.name, request.config, chroma_service
            )
        elif request.type == "trino":
            _sync_trino_source(
                source.id, source.name, request.config, chroma_service
            )
        elif request.type == "openapi":
            _sync_openapi_source(
                source.id, source.name, request.config, chroma_service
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
        raise HTTPException(status_code=500, detail=f"Failed to list sources: {e!s}") from e


@router.patch("/sources/{source_id}/sync", response_model=SyncResponse)
async def sync_source(source_id: str, app_request: Request):
    """Manually trigger a re-sync for a data source.

    This will re-extract the schema/endpoints and update the embeddings in Chroma.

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

    source = db_service.get_source(source_id)
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")

    try:
        # Delete old entries from Chroma
        chroma_service.delete_source_documents(source.id)

        if source.type == "postgres":
            _sync_postgres_source(
                source.id, source.name, source.config, chroma_service
            )
        elif source.type == "trino":
            _sync_trino_source(
                source.id, source.name, source.config, chroma_service
            )
        elif source.type == "openapi":
            _sync_openapi_source(
                source.id, source.name, source.config, chroma_service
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
