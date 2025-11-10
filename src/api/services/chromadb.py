"""Chroma service for vector storage and semantic search."""

import hashlib
import json
from typing import Literal

import chromadb
from chromadb import (
    Collection,
    K,
    Knn,
    Rrf,
    Search,
    SparseVectorIndexConfig,
    VectorIndexConfig,
)
from pydantic import BaseModel, Field

from api.config import Settings as AppSettings
from api.services.postgres import TableInfo
from api.services.rewriter import Rewriter
from api.utils.embeddings import get_dense_embedding_function, get_sparse_embedding_function
from query_schema.schemas import ColumnInfo, TableResult


class ChromaCollectionMetadata(BaseModel):
    namespace: str = Field(description="Namespace for the collection")
    document_generation_strategy: Literal["description", "schema"] = Field(
        default="schema", description="Document generation strategy"
    )
    dense_embedding_model: str = Field(description="Dense embedding model")
    sparse_embedding_model: str = Field(description="Sparse embedding model")


class DocumentMetadata(BaseModel):
    source_id: str = Field(description="Source ID")
    source_name: str = Field(description="Source name")
    schema_name: str = Field(description="Schema name")
    table_name: str = Field(description="Table name")
    column_names: list[str] = Field(description="Column names")
    data_types: list[str] = Field(description="Data types")


class ChromaIngestionSettings(BaseModel):
    document_generation_strategy: Literal["description", "schema"] = Field(
        default="schema", description="Document generation strategy"
    )
    dense_embedding_model: str = Field(description="Dense embedding model")
    sparse_embedding_model: str = Field(description="Sparse embedding model")


DEFAULT_CHROMA_INGESTION_SETTINGS = ChromaIngestionSettings(
    document_generation_strategy="schema",
    dense_embedding_model="text-embedding-3-large",
    sparse_embedding_model="prithivida/Splade_PP_en_v1",
)


class ChromaService:
    collection: Collection = None

    def __init__(
        self,
        settings: AppSettings,
        ingestion_settings: ChromaIngestionSettings = DEFAULT_CHROMA_INGESTION_SETTINGS,
        namespace: str = "default",
    ):
        self.ingestion_settings = ingestion_settings
        self.namespace = namespace

        self.settings = settings

        self.client = chromadb.CloudClient(
            api_key=settings.chroma_api_key,
            tenant=settings.chroma_tenant,
            database=settings.chroma_database,
        )

        self.ef = get_dense_embedding_function(
            settings=settings,
            model_name=self.ingestion_settings.dense_embedding_model,
        )
        self.sparse_ef = get_sparse_embedding_function(
            settings=settings,
            model_name=self.ingestion_settings.sparse_embedding_model,
        )

        self.collection = self._get_or_create_collection()

        self.rewriter = Rewriter(
            settings=self.settings,
        )

    def _generate_document(self, table: TableInfo) -> str:
        if self.ingestion_settings.document_generation_strategy == "description":
            return self.rewriter.describe_schema(table.schema_description())
        elif self.ingestion_settings.document_generation_strategy == "schema":
            return table.schema_description()
        else:
            # Default to description
            return table.schema_description()

    def _get_or_create_collection(self) -> Collection:
        if self.collection:
            return self.collection

        metadata = ChromaCollectionMetadata(
            namespace=self.namespace,
            document_generation_strategy=self.ingestion_settings.document_generation_strategy,
            dense_embedding_model=self.ingestion_settings.dense_embedding_model,
            sparse_embedding_model=self.ingestion_settings.sparse_embedding_model,
        )

        collection_key = hashlib.sha1(json.dumps(metadata.model_dump()).encode()).hexdigest()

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
            name=collection_key,
            metadata=metadata.model_dump(),
            schema=schema,
        )
        return self.collection

    def index_tables(
        self,
        source_id: str,
        source_name: str,
        tables: list[TableInfo],
    ) -> None:
        """Index tables in Chroma.

        Args:
            source_id: ID of the source
            source_name: Name of the source
            tables: List of TableInfo objects containing table schema information
        """
        if not tables:
            return

        ids = []
        documents = []
        metadatas = []

        for table in tables:
            doc_id = f"{source_id}::{table.schema_name}::{table.table_name}"
            ids.append(doc_id)

            # Generate document based on strategy
            document = self._generate_document(table)
            documents.append(document)

            metadata = DocumentMetadata(
                source_id=source_id,
                source_name=source_name,
                schema_name=table.schema_name,
                table_name=table.table_name,
                column_names=[col.name for col in table.columns],
                data_types=[col.data_type for col in table.columns],
            )

            # Serialize lists to JSON strings for Chroma storage
            metadata_dict = metadata.model_dump()
            metadata_dict["column_names"] = json.dumps(metadata_dict["column_names"])
            metadata_dict["data_types"] = json.dumps(metadata_dict["data_types"])
            metadatas.append(metadata_dict)

        self.collection.upsert(
            ids=ids,
            embeddings=self.ef(documents),
            documents=documents,
            metadatas=metadatas,
        )

    def search(
        self,
        query: str,
        source_id: str | None = None,
        n_results: int = 10,
    ) -> list[TableResult]:
        """Search for tables using semantic and keyword search.

        Args:
            query: Search query
            source_id: Optional source ID to filter by
            n_results: Number of results to return

        Returns:
            List of table results
        """
        search = Search(
            rank=Knn(query=self.ef(query)[0], limit=n_results, return_rank=True),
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
        name = self.collection.name
        try:
            self.client.delete_collection(name=name)
        except Exception:
            pass  # Collection might not exist

        self.collection = self._get_or_create_collection()
