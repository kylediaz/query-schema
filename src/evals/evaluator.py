"""Evaluation logic for TARGET benchmark with ChromaDB metadata tracking."""

import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import Any

from tqdm import tqdm

from api.services.chromadb import ChromaService
from api.services.postgres import TableInfo

# Version of conversion logic - increment if table conversion changes
CONVERSION_VERSION = "1.0"


def is_dataset_indexed(
    chroma_service: ChromaService,
    dataset_name: str,
    split: str,
) -> bool:
    """
    Check if a dataset is already indexed in ChromaDB via collection metadata.

    Args:
        chroma_service: ChromaService instance
        dataset_name: Name of the dataset (e.g., 'fetaqa')
        split: Data split (test, train, validation)

    Returns:
        True if the dataset is already indexed with matching metadata
    """
    collection = chroma_service.collection
    metadata = collection.metadata or {}

    return (
        metadata.get("indexed_dataset") == dataset_name
        and metadata.get("indexed_split") == split
        and metadata.get("conversion_version") == CONVERSION_VERSION
    )


def mark_dataset_indexed(
    chroma_service: ChromaService,
    dataset_name: str,
    split: str,
    num_tables: int,
) -> None:
    """
    Mark a dataset as indexed in ChromaDB collection metadata.

    Args:
        chroma_service: ChromaService instance
        dataset_name: Name of the dataset
        split: Data split
        num_tables: Number of tables indexed
    """
    collection = chroma_service.collection
    collection.modify(
        metadata={
            "indexed_dataset": dataset_name,
            "indexed_split": split,
            "num_tables": num_tables,
            "indexed_at": datetime.utcnow().isoformat() + "Z",
            "conversion_version": CONVERSION_VERSION,
        }
    )


def index_dataset(
    chroma_service: ChromaService,
    converted_tables: list[TableInfo],
    batch_size: int = 100,
) -> float:
    """
    Index converted tables into ChromaDB with batch processing.

    Args:
        chroma_service: ChromaService instance
        converted_tables: List of TableInfo objects
        batch_size: Number of tables to index per batch

    Returns:
        Time taken to index in seconds
    """
    start_time = time.time()

    # Group tables by database (schema_name in TableInfo)
    tables_by_db: dict[str, list[TableInfo]] = defaultdict(list)
    for table in converted_tables:
        tables_by_db[table.schema_name].append(table)

    # Index in batches per database
    with tqdm(total=len(converted_tables), desc="Indexing tables") as pbar:
        for database_id, tables in tables_by_db.items():
            # Process each database's tables in batches
            for i in range(0, len(tables), batch_size):
                batch = tables[i : i + batch_size]
                chroma_service.index_tables(
                    source_id=database_id,
                    source_name=database_id,
                    tables=batch,
                )
                pbar.update(len(batch))

    elapsed_time = time.time() - start_time
    return elapsed_time


def evaluate_single_query(
    chroma_service: ChromaService,
    query: str,
    ground_truth: list[tuple[str, str]],
    top_k: int,
    dense_weight: float | None = None,
    sparse_weight: float | None = None,
) -> dict[str, Any]:
    """
    Evaluate a single query against ground truth.

    Args:
        chroma_service: ChromaService instance
        query: Natural language query
        ground_truth: List of (database_id, table_id) tuples
        top_k: Number of top results to retrieve
        dense_weight: Weight for dense vector search (optional)
        sparse_weight: Weight for sparse vector search (optional)

    Returns:
        Dict with keys:
        - retrieved: List of (database_id, table_id) tuples
        - ground_truth: List of (database_id, table_id) tuples
        - num_overlap: Number of matching tables
        - num_retrieved: Total tables retrieved
        - num_ground_truth: Total ground truth tables
        - reciprocal_rank: Reciprocal rank of first relevant result (0 if none found)
    """
    # Search ChromaDB
    results = chroma_service.search(
        query=query,
        n_results=top_k,
        dense_weight=dense_weight,
        sparse_weight=sparse_weight,
    )

    # Extract (database_id, table_id) pairs from results
    # ChromaService uses source_id for database_id and table_name for table_id
    retrieved = []
    for result in results:
        database_id = result.source_id
        table_id = result.table_name
        retrieved.append((database_id, table_id))

    # Calculate overlap
    retrieved_set = set(retrieved)
    ground_truth_set = set(ground_truth)
    num_overlap = len(retrieved_set.intersection(ground_truth_set))

    # Calculate reciprocal rank (rank of first relevant result)
    reciprocal_rank = 0.0
    for rank, retrieved_table in enumerate(retrieved, start=1):
        if retrieved_table in ground_truth_set:
            reciprocal_rank = 1.0 / rank
            break

    return {
        "retrieved": retrieved,
        "ground_truth": ground_truth,
        "num_overlap": num_overlap,
        "num_retrieved": len(retrieved),
        "num_ground_truth": len(ground_truth),
        "reciprocal_rank": reciprocal_rank,
    }


def evaluate_parallel(
    chroma_service: ChromaService,
    queries: list[str],
    ground_truth_list: list[list[tuple[str, str]]],
    top_k: int,
    max_workers: int = 4,
    dense_weight: float | None = None,
    sparse_weight: float | None = None,
) -> list[dict[str, Any]]:
    """
    Evaluate multiple queries in parallel.

    Args:
        chroma_service: ChromaService instance
        queries: List of natural language queries
        ground_truth_list: List of ground truth lists (one per query)
        top_k: Number of top results to retrieve
        max_workers: Number of parallel workers
        dense_weight: Weight for dense vector search (optional)
        sparse_weight: Weight for sparse vector search (optional)

    Returns:
        List of evaluation result dicts (one per query)
    """
    results = []

    # Use ThreadPoolExecutor for parallel execution
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        # Submit all queries
        future_to_idx = {}
        for idx, (query, ground_truth) in enumerate(zip(queries, ground_truth_list, strict=False)):
            future = executor.submit(
                evaluate_single_query,
                chroma_service,
                query,
                ground_truth,
                top_k,
                dense_weight,
                sparse_weight,
            )
            future_to_idx[future] = idx

        # Collect results with progress bar
        results_dict = {}
        with tqdm(total=len(queries), desc="Evaluating queries") as pbar:
            for future in as_completed(future_to_idx):
                idx = future_to_idx[future]
                result = future.result()
                results_dict[idx] = result
                pbar.update(1)

        # Sort results by original order
        results = [results_dict[i] for i in range(len(queries))]

    return results


def calculate_metrics(results: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Calculate aggregate metrics from evaluation results.

    Args:
        results: List of evaluation result dicts from evaluate_parallel

    Returns:
        Dict with aggregate metrics:
        - precision: Average precision across all queries
        - recall: Average recall across all queries
        - capped_recall: Average capped recall (denominator capped at k)
        - mrr: Mean Reciprocal Rank across all queries
        - total_overlap: Total number of correct retrievals
        - total_retrieved: Total number of tables retrieved
        - total_ground_truth: Total ground truth tables
    """
    if not results:
        return {
            "precision": 0.0,
            "recall": 0.0,
            "capped_recall": 0.0,
            "mrr": 0.0,
            "total_overlap": 0,
            "total_retrieved": 0,
            "total_ground_truth": 0,
        }

    total_overlap = 0
    total_retrieved = 0
    total_ground_truth = 0
    total_capped_ground_truth = 0
    total_reciprocal_rank = 0.0

    for result in results:
        num_overlap = result["num_overlap"]
        num_retrieved = result["num_retrieved"]
        num_ground_truth = result["num_ground_truth"]
        reciprocal_rank = result.get("reciprocal_rank", 0.0)

        total_overlap += num_overlap
        total_retrieved += num_retrieved
        total_ground_truth += num_ground_truth
        total_reciprocal_rank += reciprocal_rank

        # Capped ground truth: min(num_ground_truth, k)
        total_capped_ground_truth += min(num_ground_truth, num_retrieved)

    # Calculate metrics
    precision = total_overlap / total_retrieved if total_retrieved > 0 else 0.0
    recall = total_overlap / total_ground_truth if total_ground_truth > 0 else 0.0
    capped_recall = (
        total_overlap / total_capped_ground_truth if total_capped_ground_truth > 0 else 0.0
    )
    mrr = total_reciprocal_rank / len(results) if results else 0.0

    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "capped_recall": round(capped_recall, 4),
        "mrr": round(mrr, 4),
        "total_overlap": total_overlap,
        "total_retrieved": total_retrieved,
        "total_ground_truth": total_ground_truth,
    }
