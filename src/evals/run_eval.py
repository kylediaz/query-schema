"""Main CLI script for running TARGET benchmark evaluations."""

import argparse
import json
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

from api.config import Settings
from api.services.chromadb import ChromaService
from evals.dataset_loader import load_target_dataset
from evals.evaluator import (
    calculate_metrics,
    evaluate_parallel,
    index_dataset,
    is_dataset_indexed,
    mark_dataset_indexed,
)
from evals.table_converter import convert_table_by_dataset

# Load environment variables from .env file into os.environ
load_dotenv()


def parse_args():
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Evaluate query-schema retrieval on TARGET benchmarks"
    )
    parser.add_argument(
        "--dataset",
        type=str,
        required=True,
        choices=[
            "fetaqa",
            "ottqa",
            "tabfact",
            "spider",
            "bird-validation",
        ],
        help="Dataset name to evaluate",
    )
    parser.add_argument(
        "--split",
        type=str,
        default="test",
        choices=["test", "train", "validation"],
        help="Data split to use (default: test)",
    )
    parser.add_argument(
        "--top-k",
        type=int,
        default=10,
        help="Number of tables to retrieve (default: 10)",
    )
    parser.add_argument(
        "--reset-collection",
        action="store_true",
        help="Clear ChromaDB collection before indexing",
    )
    parser.add_argument(
        "--skip-indexing",
        action="store_true",
        default=True,
        help="Skip indexing if dataset already indexed (default: True)",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=100,
        help="Batch size for indexing (default: 100)",
    )
    parser.add_argument(
        "--parallel-workers",
        type=int,
        default=4,
        help="Number of parallel workers for queries (default: 4)",
    )
    parser.add_argument(
        "--results-file",
        type=str,
        help="Optional path to save detailed results JSON",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress progress bars",
    )
    parser.add_argument(
        "--tune-weights",
        action="store_true",
        help="Run evaluation with multiple weight combinations to find optimal weights",
    )
    parser.add_argument(
        "--dense-weight",
        type=float,
        help="Dense vector weight for RRF (0.0-1.0). If not provided, uses config default.",
    )
    parser.add_argument(
        "--sparse-weight",
        type=float,
        help="Sparse vector weight for RRF (0.0-1.0). If not provided, uses config default.",
    )
    return parser.parse_args()


def prepare_ground_truth(queries_dataset) -> list[list[tuple[str, str]]]:
    """
    Prepare ground truth from queries dataset.

    Args:
        queries_dataset: Dataset with 'database_id' and 'table_id' columns

    Returns:
        List of ground truth lists (one per query), where each is a list of
        (database_id, table_id) tuples
    """
    ground_truth_list = []

    for query in queries_dataset:
        database_id = query["database_id"]
        table_id = query.get("table_id", query.get("table_ids", []))

        # Handle both single table and multi-table queries
        if isinstance(table_id, list):
            # Multi-table query
            gt = [(database_id, tid) for tid in table_id]
        else:
            # Single table query
            gt = [(database_id, table_id)]

        ground_truth_list.append(gt)

    return ground_truth_list


def main():
    """Main entry point for evaluation script."""
    args = parse_args()

    print(f"Loading dataset {args.dataset} (split: {args.split})...")

    # Load dataset from HuggingFace
    try:
        corpus, queries = load_target_dataset(args.dataset, args.split)
    except Exception as e:
        print(f"Error loading dataset: {e}")
        sys.exit(1)

    if queries is None:
        print(f"Error: Dataset {args.dataset} has no queries (needle-in-haystack)")
        sys.exit(1)

    print(f"✓ Loaded {len(corpus)} tables and {len(queries)} queries")

    # Initialize ChromaService
    settings = Settings()
    chroma_service = ChromaService(settings, namespace=f'{args.dataset}_{args.split}')

    # Check if dataset is already indexed
    print("\nChecking ChromaDB collection metadata...")
    already_indexed = is_dataset_indexed(chroma_service, args.dataset, args.split)

    if args.reset_collection:
        print("Resetting ChromaDB collection...")
        chroma_service.reset_collection()
        already_indexed = False

    # Index if needed
    if already_indexed and args.skip_indexing:
        metadata = chroma_service.collection.metadata or {}
        num_tables = metadata.get("num_tables", "unknown")
        indexed_at = metadata.get("indexed_at", "unknown")
        print(
            f"✓ Collection shows {args.dataset}:{args.split} already indexed "
            f"({num_tables} tables, indexed_at: {indexed_at})"
        )
        print("✓ Skipping indexing (use --reset-collection to re-index)")
    else:
        print(f"\nConverting {len(corpus)} tables to query-schema format...")
        converted_tables = [
            convert_table_by_dataset(entry, args.dataset) for entry in corpus
        ]

        print(f"Indexing {len(converted_tables)} tables into ChromaDB...")
        embedding_time = index_dataset(chroma_service, converted_tables, args.batch_size)
        print(f"✓ Indexing completed in {embedding_time:.1f}s")

        # Mark as indexed
        mark_dataset_indexed(chroma_service, args.dataset, args.split, len(corpus))

    # Prepare queries and ground truth
    query_texts = [q["query"] for q in queries]
    ground_truth_list = prepare_ground_truth(queries)

    # Run weight tuning or single evaluation
    if args.tune_weights:
        print(f"\nTuning RRF weights (top_k={args.top_k})...")
        print("Testing weight combinations:")

        # Define weight combinations to test
        weight_combinations = [
            (1.0, 0.0),  # Dense only
            (0.9, 0.1),
            (0.8, 0.2),
            (0.7, 0.3),
            (0.6, 0.4),
            (0.5, 0.5),  # Equal weights
            (0.4, 0.6),
            (0.3, 0.7),
            (0.2, 0.8),
            (0.1, 0.9),
            (0.0, 1.0),  # Sparse only
        ]

        all_results = []

        for dense_w, sparse_w in weight_combinations:
            print(f"\n  Testing dense={dense_w:.1f}, sparse={sparse_w:.1f}...")
            start_time = time.time()
            results = evaluate_parallel(
                chroma_service=chroma_service,
                queries=query_texts,
                ground_truth_list=ground_truth_list,
                top_k=args.top_k,
                max_workers=args.parallel_workers,
                dense_weight=dense_w,
                sparse_weight=sparse_w,
            )
            query_time = time.time() - start_time

            metrics = calculate_metrics(results)
            metrics["dense_weight"] = dense_w
            metrics["sparse_weight"] = sparse_w
            metrics["query_time"] = query_time

            all_results.append(metrics)

            # Print compact results
            print(f"    Precision: {metrics['precision']:.4f} | "
                  f"Recall: {metrics['recall']:.4f} | "
                  f"MRR: {metrics['mrr']:.4f}")

        # Print summary sorted by MRR
        print("\n" + "="*80)
        print("Weight Tuning Results (sorted by MRR):")
        print("="*80)
        sorted_results = sorted(all_results, key=lambda x: x["mrr"], reverse=True)

        print(f"{'Dense':>6} | {'Sparse':>6} | {'Precision':>9} | {'Recall':>9} | {'MRR':>9} | {'Time (s)':>8}")
        print("-" * 80)
        for r in sorted_results:
            print(f"{r['dense_weight']:>6.1f} | {r['sparse_weight']:>6.1f} | "
                  f"{r['precision']:>9.4f} | {r['recall']:>9.4f} | "
                  f"{r['mrr']:>9.4f} | {r['query_time']:>8.1f}")

        # Save tuning results if requested
        if args.results_file:
            output_data = {
                "dataset": args.dataset,
                "split": args.split,
                "top_k": args.top_k,
                "weight_tuning_results": sorted_results,
            }
            with open(args.results_file, "w") as f:
                json.dump(output_data, f, indent=2)
            print(f"\nTuning results saved to {args.results_file}")

    else:
        # Single evaluation with specified or default weights
        dense_w = args.dense_weight
        sparse_w = args.sparse_weight

        if dense_w is not None or sparse_w is not None:
            print(f"\nRunning evaluation with dense={dense_w}, sparse={sparse_w} "
                  f"(top_k={args.top_k}, workers={args.parallel_workers})...")
        else:
            print(f"\nRunning evaluation with default weights "
                  f"(top_k={args.top_k}, workers={args.parallel_workers})...")

        start_time = time.time()
        results = evaluate_parallel(
            chroma_service=chroma_service,
            queries=query_texts,
            ground_truth_list=ground_truth_list,
            top_k=args.top_k,
            max_workers=args.parallel_workers,
            dense_weight=dense_w,
            sparse_weight=sparse_w,
        )
        total_query_time = time.time() - start_time

        # Calculate metrics
        metrics = calculate_metrics(results)

        # Print results
        print(f"\nResults for {args.dataset} ({args.split}):")
        if dense_w is not None or sparse_w is not None:
            print(f"  Dense weight: {dense_w if dense_w is not None else 'default'}")
            print(f"  Sparse weight: {sparse_w if sparse_w is not None else 'default'}")
        print(f"  Precision@{args.top_k}: {metrics['precision']:.4f}")
        print(f"  Recall@{args.top_k}: {metrics['recall']:.4f}")
        print(f"  Capped Recall@{args.top_k}: {metrics['capped_recall']:.4f}")
        print(f"  MRR (Mean Reciprocal Rank): {metrics['mrr']:.4f}")
        print(f"\n  Total query time: {total_query_time:.1f}s")
        print(f"  Avg query time: {total_query_time / len(query_texts):.4f}s")
        print(f"  Queries/sec: {len(query_texts) / total_query_time:.1f}")

        # Save detailed results if requested (for single evaluation only)
        if args.results_file:
            output_data = {
                "dataset": args.dataset,
                "split": args.split,
                "top_k": args.top_k,
                "dense_weight": dense_w,
                "sparse_weight": sparse_w,
                "metrics": metrics,
                "timing": {
                    "total_query_time": total_query_time,
                    "avg_query_time": total_query_time / len(query_texts),
                    "queries_per_sec": len(query_texts) / total_query_time,
                },
                "per_query_results": results,
            }

            output_path = Path(args.results_file)
            output_path.parent.mkdir(parents=True, exist_ok=True)

            with open(output_path, "w") as f:
                json.dump(output_data, f, indent=2)

            print(f"\n✓ Saved detailed results to {output_path}")


if __name__ == "__main__":
    main()
