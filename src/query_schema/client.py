"""HTTP client for interacting with the Query Schema API."""

from typing import Any

import httpx

from .schemas import CreateSourceRequest, SearchResponse, SourceResponse, SyncResponse


class QuerySchemaClient:

    def __init__(self, base_url: str = "http://localhost:8080", timeout: float = 30.0):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._client = httpx.Client(base_url=self.base_url, timeout=timeout)

    def __enter__(self) -> "QuerySchemaClient":
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

    def create_source(self, request: CreateSourceRequest) -> SourceResponse:
        response = self._client.post("/sources", json=request.model_dump())
        response.raise_for_status()
        return SourceResponse(**response.json())

    def get_sources(self) -> list[SourceResponse]:
        response = self._client.get("/sources")
        response.raise_for_status()
        return [SourceResponse(**item) for item in response.json()]

    def sync_source(self, source_id: str) -> SyncResponse:
        response = self._client.patch(f"/sources/{source_id}/sync")
        response.raise_for_status()
        return SyncResponse(**response.json())

    def search(self, query: str, source_id: str | None = None) -> SearchResponse:
        params = {"q": query}
        if source_id:
            params["source_id"] = source_id

        response = self._client.get("/search", params=params)
        response.raise_for_status()
        return SearchResponse(**response.json())

