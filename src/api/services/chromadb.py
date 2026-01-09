"""Chroma service for vector storage and semantic search."""

import contextlib
import hashlib
import json
from typing import Any, Literal

import chromadb
from chromadb import (
    Collection,
    K,
    Knn,
    Search,
    SparseVectorIndexConfig,
    VectorIndexConfig,
)
from pydantic import BaseModel, Field

from api.config import Settings as AppSettings
from api.services.documents import IndexableDocument
from api.services.rewriter import Rewriter
from api.utils.embeddings import get_dense_embedding_function, get_sparse_embedding_function


class ChromaCollectionMetadata(BaseModel):
    namespace: str = Field(description="Namespace for the collection")
    document_generation_strategy: Literal["description", "schema"] = Field(
        default="schema", description="Document generation strategy"
    )
    dense_embedding_model: str = Field(description="Dense embedding model")
    sparse_embedding_model: str = Field(description="Sparse embedding model")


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


class SearchResult(BaseModel):
    """Raw search result from Chroma."""

    id: str
    document: str
    metadata: dict[str, Any]
    score: float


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

        self.rewriter = Rewriter(settings=self.settings)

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

    def _generate_document(self, doc: IndexableDocument) -> str:
        """Generate document text based on the configured strategy."""
        raw_document = doc.generate_document()

        if self.ingestion_settings.document_generation_strategy == "description":
            return self.rewriter.describe_schema(raw_document)

        return raw_document

    def _hash_id(self, doc_id: str) -> str:
        return hashlib.sha256(doc_id.encode()).hexdigest()

    def index_documents(self, documents: list[IndexableDocument]) -> None:
        """Index documents in Chroma.

        Args:
            documents: List of IndexableDocument objects to index
        """
        if not documents:
            return

        ids = []
        doc_texts = []
        metadatas = []

        for doc in documents:
            ids.append(self._hash_id(doc.document_id()))
            doc_texts.append(self._generate_document(doc))
            metadatas.append(doc.to_chroma_metadata())

        self.collection.upsert(
            ids=ids,
            embeddings=self.ef(doc_texts),
            documents=doc_texts,
            metadatas=metadatas,
        )

    def search(
        self,
        query: str,
        source_id: str | None = None,
        doc_type: str | None = None,
        n_results: int = 10,
    ) -> list[SearchResult]:
        """Search for documents using semantic and keyword search.

        Args:
            query: Search query
            source_id: Optional source ID to filter by
            doc_type: Optional document type to filter by (e.g., "table", "endpoint")
            n_results: Number of results to return

        Returns:
            List of raw search results
        """
        where_clause = None
        conditions = []

        if source_id:
            conditions.append({"source_id": source_id})
        if doc_type:
            conditions.append({"doc_type": doc_type})

        if len(conditions) == 1:
            where_clause = conditions[0]
        elif len(conditions) > 1:
            where_clause = {"$and": conditions}

        search = Search(
            rank=Knn(query=query, limit=n_results, return_rank=True),
            where=where_clause,
            limit=n_results,
            select=["#document", "#metadata", "#score"],
        )

        results = self.collection.search(search)

        search_results = []

        if results["ids"] and results["ids"][0]:
            for i, doc_id in enumerate(results["ids"][0]):
                metadata = results["metadatas"][0][i]
                score = results["scores"][0][i] if results["scores"] else 0.0
                document = results["documents"][0][i] if results["documents"] else ""

                search_results.append(
                    SearchResult(
                        id=doc_id,
                        document=document,
                        metadata=metadata,
                        score=score,
                    )
                )

        return search_results

    def delete_source_documents(self, source_id: str) -> None:
        """Delete all documents for a source."""
        results = self.collection.get(
            where={"source_id": source_id},
        )

        if results["ids"]:
            self.collection.delete(ids=results["ids"])

    def reset_collection(self) -> None:
        name = self.collection.name
        with contextlib.suppress(Exception):
            self.client.delete_collection(name=name)

        self.collection = self._get_or_create_collection()
