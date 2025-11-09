"""ChromaDB service for vector storage and semantic search."""

import json
from typing import Any

import chromadb
from chromadb import Collection, K, Knn, Rrf, Search, SparseVectorIndexConfig, VectorIndexConfig

from api.config import Settings as AppSettings
from api.utils.embeddings import get_dense_embedding_function, get_embedding_function
from query_schema.schemas import ColumnInfo, TableResult


class ChromaService:
    COLLECTION_NAME = "database_schemas"

    collection: Collection = None

    def __init__(self, settings: AppSettings):
        self.settings = settings

        self.client = chromadb.CloudClient(
            api_key=settings.chroma_api_key,
            tenant=settings.chroma_tenant,
            database=settings.chroma_database,
        )

        self.ef = get_embedding_function(
            environment=settings.environment,
            openai_api_key=settings.openai_api_key,
        )
        self.sparse_ef = get_dense_embedding_function(
            settings=settings,
        )

        self.collection = self._get_or_create_collection()

    def _get_or_create_collection(self) -> Collection:
        if self.collection:
            return self.collection

        schema = chromadb.Schema()
        schema.create_index(
            config=SparseVectorIndexConfig(
                source_key=K.DOCUMENT, embedding_function=self.sparse_ef
            ),
            key="sparse_embedding",
        )
        schema.create_index(
            config=VectorIndexConfig(source_key=K.DOCUMENT, embedding_function=self.ef),
        )
        self.collection = self.client.get_or_create_collection(
            name=self.COLLECTION_NAME,
            metadata={"description": "Database schema information for semantic search"},
            schema=schema,
        )
        return self.collection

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
                "data_types": json.dumps(
                    [col["data_type"] for col in table["columns"]]
                ),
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
        dense_weight: float | None = None,
        sparse_weight: float | None = None,
    ) -> list[TableResult]:
        # Use provided weights or fall back to settings
        dense_w = dense_weight if dense_weight is not None else self.settings.rrf_dense_weight
        sparse_w = sparse_weight if sparse_weight is not None else self.settings.rrf_sparse_weight

        rrf = Rrf(
            [
                Knn(query=query, return_rank=True),
                Knn(query=query, key="sparse_embedding", return_rank=True),
            ],
            weights=[dense_w, sparse_w],
            normalize=True,
        )

        search = Search(
            rank=rrf,
            where={"source_id": source_id} if source_id else None,
            limit=n_results,
            select=["#document", "#metadata", "#score"],
        )

        results = self.collection.search(search)

        table_results = []

        if results["ids"] and results["ids"][0]:
            for i, _doc_id in enumerate(results["ids"][0]):
                metadata = results["metadatas"][0][i]
                score = results["scores"][0][i] if results["scores"] else None
                document = results["documents"][0][i] if results["documents"] else ""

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
                    for name, dtype in zip(column_names, data_types, strict=False)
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
