"""ChromaDB service for vector storage and semantic search."""

import json
from typing import Any

import chromadb
from chromadb.config import Settings

from api.config import Settings as AppSettings
from api.utils.embeddings import get_embedding_function
from query_schema.schemas import ColumnInfo, TableResult


class ChromaService:

    COLLECTION_NAME = "database_schemas"

    def __init__(self, settings: AppSettings):
        self.settings = settings

        if settings.use_chroma_cloud:
            self.client = chromadb.CloudClient(
                api_key=settings.chroma_api_key,
                tenant=settings.chroma_tenant,
                database=settings.chroma_database,
            )
            self.is_cloud = True
        else:
            self.client = chromadb.HttpClient(
                host=self._parse_host(settings.chromadb_host),
                port=self._parse_port(settings.chromadb_host),
                settings=Settings(anonymized_telemetry=False),
            )
            self.is_cloud = False

        self.embedding_function = get_embedding_function(
            environment=settings.environment,
            openai_api_key=settings.openai_api_key,
        )

        self.collection = self._get_or_create_collection()

    def _parse_host(self, url: str) -> str:
        url = url.replace("http://", "").replace("https://", "")
        if ":" in url:
            return url.split(":")[0]
        return url

    def _parse_port(self, url: str) -> int:
        if ":" in url:
            port_str = url.split(":")[-1].rstrip("/")
            try:
                return int(port_str)
            except ValueError:
                return 8000
        return 8000

    def _get_or_create_collection(self) -> Any:
        return self.client.get_or_create_collection(
            name=self.COLLECTION_NAME,
            embedding_function=self.embedding_function,
            metadata={"description": "Database schema information for semantic search"},
        )

    def index_table(
        self,
        source_id: str,
        source_name: str,
        table_schema: str,
        table_name: str,
        description: str,
        columns: list[dict[str, Any]],
    ) -> None:
        # Create a unique ID for this table
        doc_id = f"{source_id}::{table_schema}::{table_name}"

        metadata = {
            "source_id": source_id,
            "source_name": source_name,
            "schema_name": table_schema,
            "table_name": table_name,
            "column_names": json.dumps([col["name"] for col in columns]),
            "data_types": json.dumps([col["data_type"] for col in columns]),
        }

        self.collection.upsert(
            ids=[doc_id],
            documents=[description],
            metadatas=[metadata],
        )

    def index_tables_batch(
        self,
        tables: list[dict[str, Any]],
    ) -> None:
        if not tables:
            return

        ids = []
        documents = []
        metadatas = []

        for table in tables:
            doc_id = (
                f"{table['source_id']}::{table['table_schema']}::{table['table_name']}"
            )
            ids.append(doc_id)
            documents.append(table["description"])

            metadata = {
                "source_id": table["source_id"],
                "source_name": table["source_name"],
                "schema_name": table["table_schema"],
                "table_name": table["table_name"],
                "column_names": json.dumps([col["name"] for col in table["columns"]]),
                "data_types": json.dumps([col["data_type"] for col in table["columns"]]),
            }
            metadatas.append(metadata)

        self.collection.upsert(
            ids=ids,
            documents=documents,
            metadatas=metadatas,
        )

    def search(
        self,
        query: str,
        source_id: str | None = None,
        n_results: int = 10,
    ) -> list[TableResult]:
        where = {"source_id": source_id} if source_id else None

        results = self.collection.query(
            query_texts=[query],
            n_results=n_results,
            where=where,
        )

        table_results = []

        if results["ids"] and results["ids"][0]:
            for i, doc_id in enumerate(results["ids"][0]):
                metadata = results["metadatas"][0][i]
                distance = results["distances"][0][i] if results["distances"] else None
                document = results["documents"][0][i] if results["documents"] else ""

                # Convert distance to similarity score (0-1, higher is better)
                # ChromaDB uses L2 distance, smaller is better
                # Convert to similarity: score = 1 / (1 + distance)
                score = 1.0 / (1.0 + distance) if distance is not None else 0.5

                # Parse column information from metadata
                column_names = json.loads(metadata.get("column_names", "[]"))
                data_types = json.loads(metadata.get("data_types", "[]"))

                columns = [
                    ColumnInfo(
                        name=name,
                        type=dtype,
                        nullable=True,  # We don't store this in metadata for space
                        is_primary_key=False,  # Could be enhanced later
                    )
                    for name, dtype in zip(column_names, data_types)
                ]

                table_result = TableResult(
                    source_id=metadata["source_id"],
                    source_name=metadata["source_name"],
                    schema_name=metadata["schema_name"],
                    table_name=metadata["table_name"],
                    description=document,
                    columns=columns,
                    score=score,
                )
                table_results.append(table_result)

        return table_results

    def delete_source_tables(self, source_id: str) -> None:
        results = self.collection.get(
            where={"source_id": source_id},
        )

        if results["ids"]:
            self.collection.delete(ids=results["ids"])

    def reset_collection(self) -> None:
        try:
            self.client.delete_collection(name=self.COLLECTION_NAME)
        except Exception:
            pass  # Collection might not exist

        self.collection = self._get_or_create_collection()

