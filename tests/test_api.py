"""Integration tests for the API endpoints."""

import time

import httpx
import pytest


@pytest.mark.integration
class TestSourcesAPI:
    """Tests for source management endpoints."""

    @pytest.mark.usefixtures("wait_for_services")
    def test_create_postgres_source(
        self,
        http_client: httpx.Client,
        postgres_connection_string: str,
        chroma_service,
    ):
        """Test creating a PostgreSQL source."""
        # Create source
        response = http_client.post(
            "/sources",
            json={
                "type": "postgres",
                "name": "Test Database",
                "connection_string": postgres_connection_string,
            },
        )

        assert response.status_code == 201
        data = response.json()

        assert data["type"] == "postgres"
        assert data["name"] == "Test Database"
        assert data["status"] == "synced"
        assert data["table_count"] > 0  # Should have tables from init.sql
        assert "id" in data
        assert "created_at" in data

    @pytest.mark.usefixtures("wait_for_services")
    def test_create_source_invalid_connection(self, http_client: httpx.Client):
        """Test creating a source with invalid connection string."""
        response = http_client.post(
            "/sources",
            json={
                "type": "postgres",
                "name": "Invalid DB",
                "connection_string": "postgresql://invalid:invalid@localhost:9999/invalid",
            },
        )

        assert response.status_code == 400
        assert "connect" in response.json()["detail"].lower()

    @pytest.mark.usefixtures("wait_for_services")
    def test_list_sources(
        self,
        http_client: httpx.Client,
        postgres_connection_string: str,
    ):
        """Test listing all sources."""
        # Create a source first
        create_response = http_client.post(
            "/sources",
            json={
                "type": "postgres",
                "name": "Test Source 1",
                "connection_string": postgres_connection_string,
            },
        )
        assert create_response.status_code == 201

        # List sources
        list_response = http_client.get("/sources")
        assert list_response.status_code == 200

        sources = list_response.json()
        assert isinstance(sources, list)
        assert len(sources) >= 1

        # Find our created source
        created_id = create_response.json()["id"]
        found = any(s["id"] == created_id for s in sources)
        assert found

    @pytest.mark.usefixtures("wait_for_services", "create_test_tables")
    def test_sync_source(
        self,
        http_client: httpx.Client,
        postgres_connection_string: str,
    ):
        """Test manually syncing a source."""
        # Create source
        create_response = http_client.post(
            "/sources",
            json={
                "type": "postgres",
                "name": "Sync Test DB",
                "connection_string": postgres_connection_string,
            },
        )
        assert create_response.status_code == 201
        source_id = create_response.json()["id"]
        initial_count = create_response.json()["table_count"]

        # Wait a bit
        time.sleep(1)

        # Trigger sync
        sync_response = http_client.patch(f"/sources/{source_id}/sync")
        assert sync_response.status_code == 200

        sync_data = sync_response.json()
        assert sync_data["id"] == source_id
        assert sync_data["status"] == "synced"
        assert sync_data["table_count"] >= initial_count
        assert "last_synced_at" in sync_data

    @pytest.mark.usefixtures("wait_for_services")
    def test_sync_nonexistent_source(self, http_client: httpx.Client):
        """Test syncing a source that doesn't exist."""
        response = http_client.patch("/sources/nonexistent-id/sync")
        assert response.status_code == 404


@pytest.mark.integration
class TestSearchAPI:
    """Tests for search endpoint."""

    @pytest.mark.usefixtures("wait_for_services")
    def test_search_tables(
        self,
        http_client: httpx.Client,
        postgres_connection_string: str,
    ):
        """Test searching for tables."""
        # Create source first
        create_response = http_client.post(
            "/sources",
            json={
                "type": "postgres",
                "name": "Search Test DB",
                "connection_string": postgres_connection_string,
            },
        )
        assert create_response.status_code == 201

        # Wait for indexing to complete
        time.sleep(2)

        # Search for user-related tables
        search_response = http_client.get("/search", params={"q": "user authentication"})
        assert search_response.status_code == 200

        search_data = search_response.json()
        assert "results" in search_data
        assert "query" in search_data
        assert search_data["query"] == "user authentication"
        assert isinstance(search_data["results"], list)

        # Should find auth.users table
        if search_data["results"]:
            result = search_data["results"][0]
            assert "table_name" in result
            assert "schema_name" in result
            assert "columns" in result
            assert "score" in result
            assert isinstance(result["columns"], list)

    @pytest.mark.usefixtures("wait_for_services")
    def test_search_with_source_filter(
        self,
        http_client: httpx.Client,
        postgres_connection_string: str,
    ):
        """Test searching with source ID filter."""
        # Create source
        create_response = http_client.post(
            "/sources",
            json={
                "type": "postgres",
                "name": "Filter Test DB",
                "connection_string": postgres_connection_string,
            },
        )
        assert create_response.status_code == 201
        source_id = create_response.json()["id"]

        # Wait for indexing
        time.sleep(2)

        # Search with source filter
        search_response = http_client.get(
            "/search",
            params={"q": "products", "source_id": source_id},
        )
        assert search_response.status_code == 200

        search_data = search_response.json()
        assert isinstance(search_data["results"], list)

        # All results should be from the specified source
        for result in search_data["results"]:
            assert result["source_id"] == source_id

    @pytest.mark.usefixtures("wait_for_services")
    def test_search_empty_query(self, http_client: httpx.Client):
        """Test searching with empty query."""
        response = http_client.get("/search", params={"q": ""})
        assert response.status_code == 422  # Validation error


@pytest.mark.integration
class TestHealthEndpoints:
    @pytest.mark.usefixtures("wait_for_services")
    def test_root_endpoint(self, http_client: httpx.Client):
        response = http_client.get("/")
        assert response.status_code == 200

    @pytest.mark.usefixtures("wait_for_services")
    def test_health_endpoint(self, http_client: httpx.Client):
        response = http_client.get("/health")
        assert response.status_code == 200

        data = response.json()
        assert data["status"] == "healthy"
