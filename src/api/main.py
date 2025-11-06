import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.config import get_settings
from api.routes import search, sources
from api.services.chromadb import ChromaService
from api.services.database import DatabaseService

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


db_service: DatabaseService | None = None
chroma_service: ChromaService | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global db_service, chroma_service

    settings = get_settings()
    logger.info("Initializing services...")

    db_service = DatabaseService()
    logger.info("In-memory storage initialized")

    chroma_service = ChromaService(settings)
    if settings.use_chroma_cloud:
        logger.info(
            f"ChromaDB Cloud connected (tenant: {settings.chroma_tenant}, "
            f"database: {settings.chroma_database}, environment: {settings.environment})"
        )
    else:
        logger.info(
            f"ChromaDB connected at {settings.chromadb_host} "
            f"(environment: {settings.environment})"
        )

    app.state.db_service = db_service
    app.state.chroma_service = chroma_service

    yield

    logger.info("Shutting down services...")


app = FastAPI(
    title="Query Schema API",
    description="Semantic search service for database schemas",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(sources.router)
app.include_router(search.router)


@app.get("/")
async def root():
    return {
        "docs": "/docs",
    }


@app.get("/health")
async def health():
    return {"status": "healthy"}


def get_db_service() -> DatabaseService:
    if db_service is None:
        raise RuntimeError("Database service not initialized")
    return db_service


def get_chroma_service() -> ChromaService:
    if chroma_service is None:
        raise RuntimeError("ChromaDB service not initialized")
    return chroma_service

