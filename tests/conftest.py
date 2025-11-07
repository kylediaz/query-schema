"""Pytest configuration and fixtures."""

import os
import time
from collections.abc import Generator

import httpx
import pytest
from sqlalchemy import create_engine, text

from api.services.chromadb import ChromaService
from api.services.database import DatabaseService


@pytest.fixture(scope="session")
def test_env_vars():
    """Set up test environment variables."""
    os.environ["ENVIRONMENT"] = "testing"
    os.environ["CHROMADB_HOST"] = "http://localhost:8000"
    os.environ["API_HOST"] = "0.0.0.0"
    os.environ["API_PORT"] = "8080"

    # Check for required environment variables
    if "OPENAI_API_KEY" not in os.environ:
        pytest.skip("OPENAI_API_KEY not set in environment")


@pytest.fixture(scope="session")
def postgres_connection_string() -> str:
    """Get PostgreSQL connection string for testing."""
    return "postgresql://postgres:postgres@localhost:5432/testdb"


@pytest.fixture(scope="session")
def api_base_url() -> str:
    """Get API base URL for testing."""
    return "http://localhost:8080"


@pytest.fixture(scope="function")
def db_service() -> Generator[DatabaseService, None, None]:
    """Create a test database service (in-memory)."""
    service = DatabaseService()
    yield service
    # No cleanup needed for in-memory storage


@pytest.fixture(scope="function")
def chroma_service(test_env_vars) -> Generator[ChromaService, None, None]:
    """Create a test ChromaDB service and clean up after."""
    from api.config import get_settings

    settings = get_settings()
    service = ChromaService(settings)

    # Clean up before test
    service.reset_collection()

    yield service

    # Clean up after test
    service.reset_collection()


@pytest.fixture(scope="function")
def http_client(api_base_url: str) -> Generator[httpx.Client, None, None]:
    """Create an HTTP client for API testing."""
    with httpx.Client(base_url=api_base_url, timeout=30.0) as client:
        yield client


@pytest.fixture(scope="session")
def wait_for_services(postgres_connection_string: str, api_base_url: str):
    """Wait for required services to be available."""
    import psycopg2

    # Wait for PostgreSQL
    max_retries = 30
    for i in range(max_retries):
        try:
            conn = psycopg2.connect(postgres_connection_string)
            conn.close()
            break
        except Exception:
            if i == max_retries - 1:
                pytest.skip("PostgreSQL is not available")
            time.sleep(1)

    # Wait for ChromaDB
    for i in range(max_retries):
        try:
            response = httpx.get("http://localhost:8000/api/v1/heartbeat", timeout=5.0)
            if response.status_code == 200:
                break
        except Exception:
            if i == max_retries - 1:
                pytest.skip("ChromaDB is not available")
            time.sleep(1)

    # Wait for API server
    for i in range(max_retries):
        try:
            response = httpx.get(f"{api_base_url}/health", timeout=5.0)
            if response.status_code == 200:
                break
        except Exception:
            if i == max_retries - 1:
                pytest.skip("API server is not available")
            time.sleep(1)


@pytest.fixture
def clean_postgres_test_schema(postgres_connection_string: str):
    """Clean up test schema in PostgreSQL before/after tests."""
    engine = create_engine(postgres_connection_string)

    # Clean before
    with engine.connect() as conn:
        conn.execute(text("DROP SCHEMA IF EXISTS test_schema CASCADE"))
        conn.commit()

    yield

    # Clean after
    with engine.connect() as conn:
        conn.execute(text("DROP SCHEMA IF EXISTS test_schema CASCADE"))
        conn.commit()


@pytest.fixture
def create_test_tables(postgres_connection_string: str) -> Generator[None, None, None]:
    """Create test tables in PostgreSQL."""
    engine = create_engine(postgres_connection_string)

    # Create test schema and tables
    with engine.connect() as conn:
        conn.execute(text("CREATE SCHEMA IF NOT EXISTS test_schema"))
        conn.execute(
            text(
                """
            CREATE TABLE test_schema.test_users (
                id SERIAL PRIMARY KEY,
                username VARCHAR(100) NOT NULL,
                email VARCHAR(255) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """
            )
        )
        conn.execute(
            text(
                """
            CREATE TABLE test_schema.test_posts (
                id SERIAL PRIMARY KEY,
                user_id INTEGER REFERENCES test_schema.test_users(id),
                title VARCHAR(255) NOT NULL,
                content TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """
            )
        )
        conn.commit()

    yield

    # Cleanup
    with engine.connect() as conn:
        conn.execute(text("DROP SCHEMA IF EXISTS test_schema CASCADE"))
        conn.commit()
