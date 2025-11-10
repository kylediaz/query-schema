"""Analyze evaluation results to find and display failed queries."""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from evals.dataset_loader import load_target_dataset


def load_results(results_path: str) -> dict:
    """Load results JSON file."""
    with open(results_path) as f:
        return json.load(f)


def analyze_failures(
    results: dict,
    failure_threshold: float = 0.0,
    show_partial: bool = False,
    limit: int | None = None,
) -> list[dict]:
    """
    Analyze results to find failed queries.

    Args:
        results: Parsed results JSON
        failure_threshold: Threshold for failure (0.0 = no correct tables, 0.5 = less than 50% recall)
        show_partial: Also show partial failures (some but not all tables found)
        limit: Maximum number of failures to return

    Returns:
        List of failure dicts with query index and metrics
    """
    per_query_results = results.get("per_query_results", [])
    failures = []

    for idx, query_result in enumerate(per_query_results):
        num_overlap = query_result["num_overlap"]
        num_ground_truth = query_result["num_ground_truth"]

        # Calculate recall for this query
        recall = num_overlap / num_ground_truth if num_ground_truth > 0 else 0.0

        # Determine if this is a failure
        is_failure = recall <= failure_threshold

        # For partial failures, check if some but not all tables were found
        is_partial = 0 < num_overlap < num_ground_truth

        if is_failure or (show_partial and is_partial):
            failures.append({
                "index": idx,
                "num_overlap": num_overlap,
                "num_ground_truth": num_ground_truth,
                "num_retrieved": query_result["num_retrieved"],
                "recall": recall,
                "reciprocal_rank": query_result.get("reciprocal_rank", 0.0),
                "retrieved": query_result["retrieved"],
                "ground_truth": query_result["ground_truth"],
                "is_partial": is_partial,
            })

    if limit:
        failures = failures[:limit]

    return failures


def build_table_lookup(corpus) -> dict[tuple[str, str], dict[str, Any]]:
    """
    Build a lookup dictionary from (database_id, table_id) to table data.

    Args:
        corpus: Dataset containing table entries

    Returns:
        Dict mapping (database_id, table_id) to table entry dict
    """
    table_lookup = {}
    for entry in corpus:
        database_id = entry.get("database_id", "")
        table_id = entry.get("table_id", "")
        table_lookup[(database_id, table_id)] = entry
    return table_lookup


def format_table_schema(
    table_entry: dict[str, Any],
    show_rows: int = 3,
    max_col_width: int = 30,
) -> str:
    """
    Format a table's schema and sample data for display.

    Args:
        table_entry: Table entry from corpus
        show_rows: Number of data rows to show (default: 3)
        max_col_width: Maximum width for column values (default: 30)

    Returns:
        Formatted string with schema and sample data
    """
    table = table_entry.get("table", [])
    context = table_entry.get("context", {})

    if not table:
        return "  (No table data available)"

    lines = []

    # Add context if available
    if context.get("table_page_title"):
        lines.append(f"  Title: {context['table_page_title']}")
    if context.get("table_section_title"):
        lines.append(f"  Section: {context['table_section_title']}")

    # Column headers (first row)
    if len(table) > 0:
        headers = table[0]
        lines.append(f"  Columns ({len(headers)}): {', '.join(str(h) for h in headers)}")

    # Sample data rows
    if len(table) > 1:
        data_rows = table[1:]
        rows_to_show = min(show_rows, len(data_rows))

        if rows_to_show > 0:
            lines.append(f"  Sample data ({rows_to_show}/{len(data_rows)} rows):")
            for i, row in enumerate(data_rows[:rows_to_show], 1):
                # Truncate long values
                truncated = [
                    str(val)[:max_col_width] + "..." if len(str(val)) > max_col_width else str(val)
                    for val in row
                ]
                lines.append(f"    Row {i}: {truncated}")

    return "\n".join(lines)


def display_failures(
    failures: list[dict],
    queries: list[str],
    table_lookup: dict[tuple[str, str], dict[str, Any]],
    verbose: bool = False,
    show_schemas: bool = False,
) -> None:
    """
    Display failed queries in a readable format.

    Args:
        failures: List of failure dicts from analyze_failures
        queries: List of query texts from dataset
        table_lookup: Dict mapping (db_id, table_id) to table data
        verbose: Show all retrieved tables (not just top 5)
        show_schemas: Show table schemas and sample data
    """
    if not failures:
        print("✓ No failures found! All queries retrieved at least one correct table.")
        return

    print(f"\nFound {len(failures)} failed queries:\n")
    print("=" * 100)

    for failure in failures:
        idx = failure["index"]
        query_text = queries[idx] if idx < len(queries) else "Query text not available"

        # Format header
        status = "PARTIAL FAILURE" if failure["is_partial"] else "FAILED"
        header = f"Query #{idx} ({status} - {failure['num_overlap']}/{failure['num_ground_truth']} correct tables)"

        print(f"\n{header}")
        print("-" * 100)
        print(f"Query: {query_text}")
        print(f"Recall: {failure['recall']:.2%} | Reciprocal Rank: {failure['reciprocal_rank']:.4f}")

        # Display expected tables
        print(f"\nExpected ({len(failure['ground_truth'])} tables):")
        for db_id, table_id in failure["ground_truth"]:
            print(f"  ✓ [{db_id}] {table_id}")

            # Show schema if requested
            if show_schemas:
                table_key = (db_id, table_id)
                if table_key in table_lookup:
                    schema = format_table_schema(table_lookup[table_key])
                    print(schema)
                else:
                    print("  (Table not found in corpus)")
                print()

        # Display retrieved tables
        retrieved_display = failure["retrieved"]
        if not verbose and len(retrieved_display) > 5:
            retrieved_display = retrieved_display[:5]

        print(f"\nRetrieved ({failure['num_retrieved']} tables{', showing top 5' if not verbose and len(failure['retrieved']) > 5 else ''}):")
        for rank, (db_id, table_id) in enumerate(retrieved_display, 1):
            # Mark if this table is in ground truth
            is_correct = (db_id, table_id) in failure["ground_truth"]
            marker = "✓" if is_correct else "✗"
            print(f"  {marker} #{rank:2d} [{db_id}] {table_id}")

            # Show schema if requested
            if show_schemas:
                table_key = (db_id, table_id)
                if table_key in table_lookup:
                    schema = format_table_schema(table_lookup[table_key])
                    print(schema)
                else:
                    print("  (Table not found in corpus)")
                print()

        if not verbose and len(failure["retrieved"]) > 5:
            print(f"  ... and {len(failure['retrieved']) - 5} more")

        print("=" * 100)


def parse_args():
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Analyze evaluation results to find failed queries"
    )
    parser.add_argument(
        "--results-file",
        type=str,
        required=True,
        help="Path to results JSON file (e.g., results.json)",
    )
    parser.add_argument(
        "--failure-threshold",
        type=float,
        default=0.0,
        help="Recall threshold for failure (default: 0.0 = no correct tables). Use 0.5 for <50%% recall.",
    )
    parser.add_argument(
        "--show-partial",
        action="store_true",
        help="Also show partial failures (some but not all correct tables found)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        help="Show only first N failures",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Show all retrieved tables (not just top 5)",
    )
    parser.add_argument(
        "--show-schemas",
        action="store_true",
        help="Show table schemas and sample data for expected and retrieved tables",
    )
    parser.add_argument(
        "--save-to",
        type=str,
        help="Save failures to a JSON file",
    )
    return parser.parse_args()


def main():
    """Main entry point for failure analysis script."""
    args = parse_args()

    # Load results
    results_path = Path(args.results_file)
    if not results_path.exists():
        print(f"Error: Results file not found: {results_path}")
        sys.exit(1)

    print(f"Loading results from {results_path}...")
    results = load_results(results_path)

    # Extract metadata
    dataset_name = results.get("dataset")
    split = results.get("split", "test")
    top_k = results.get("top_k")

    if not dataset_name:
        print("Error: Results file missing 'dataset' field")
        sys.exit(1)

    print(f"Dataset: {dataset_name} (split: {split}, top_k: {top_k})")

    # Load dataset to get query texts and corpus
    print(f"Loading {dataset_name} dataset...")
    try:
        corpus_dataset, queries_dataset = load_target_dataset(dataset_name, split)
    except Exception as e:
        print(f"Error loading dataset: {e}")
        sys.exit(1)

    if queries_dataset is None:
        print(f"Error: Dataset {dataset_name} has no queries")
        sys.exit(1)

    query_texts = [q["query"] for q in queries_dataset]
    print(f"✓ Loaded {len(corpus_dataset)} tables and {len(query_texts)} queries")

    # Build table lookup if schemas will be displayed
    table_lookup = {}
    if args.show_schemas:
        print("Building table lookup for schema display...")
        table_lookup = build_table_lookup(corpus_dataset)
        print(f"✓ Built lookup for {len(table_lookup)} tables\n")
    else:
        print()

    # Analyze failures
    print(f"Analyzing failures (threshold: {args.failure_threshold}, show_partial: {args.show_partial})...")
    failures = analyze_failures(
        results,
        failure_threshold=args.failure_threshold,
        show_partial=args.show_partial,
        limit=args.limit,
    )

    # Display results
    display_failures(
        failures,
        query_texts,
        table_lookup,
        verbose=args.verbose,
        show_schemas=args.show_schemas,
    )

    # Print summary statistics
    total_queries = len(results.get("per_query_results", []))
    if failures:
        print("\nSummary:")
        print(f"  Total queries: {total_queries}")
        print(f"  Failed queries: {len(failures)} ({len(failures)/total_queries*100:.1f}%)")

        total_failures = sum(1 for f in failures if not f["is_partial"])
        partial_failures = sum(1 for f in failures if f["is_partial"])

        if args.show_partial:
            print(f"    Complete failures: {total_failures}")
            print(f"    Partial failures: {partial_failures}")

    # Save to file if requested
    if args.save_to:
        output_data = {
            "dataset": dataset_name,
            "split": split,
            "top_k": top_k,
            "failure_threshold": args.failure_threshold,
            "total_queries": total_queries,
            "num_failures": len(failures),
            "failures": [
                {
                    **failure,
                    "query": query_texts[failure["index"]],
                }
                for failure in failures
            ],
        }

        output_path = Path(args.save_to)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, "w") as f:
            json.dump(output_data, f, indent=2)

        print(f"\n✓ Saved failures to {output_path}")


if __name__ == "__main__":
    main()

