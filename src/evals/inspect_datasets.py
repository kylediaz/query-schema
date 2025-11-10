"""Simple CLI tool to inspect TARGET benchmark datasets."""

import argparse
import json

from evals.dataset_loader import DATASET_PATHS, load_target_dataset


def show_available_datasets():
    """Display all available datasets."""
    print("\nAvailable TARGET Benchmark Datasets:")
    print("=" * 80)
    for name, paths in DATASET_PATHS.items():
        dataset_type = "Needle-in-Haystack" if paths["queries"] is None else "Retrieval"
        print(f"\n{name}:")
        print(f"  Type: {dataset_type}")
        print(f"  Corpus: {paths['corpus']}")
        print(f"  Queries: {paths['queries'] or 'N/A'}")


def show_queries(dataset_name: str, split: str, n: int = 5):
    """Show N queries from the dataset."""
    print(f"\nLoading {dataset_name} ({split}) queries...")

    try:
        _, queries = load_target_dataset(dataset_name, split)
    except Exception as e:
        print(f"Error loading dataset: {e}")
        return

    if not queries:
        print("No queries available (needle-in-haystack dataset)")
        return

    print(f"\n{len(queries)} total queries")
    print(f"Columns: {', '.join(queries.column_names)}")
    print(f"\nShowing first {min(n, len(queries))} queries:")
    print("=" * 80)

    for i, query in enumerate(queries.select(range(min(n, len(queries))))):
        print(f"\nQuery #{i+1}:")
        for col in queries.column_names:
            value = query.get(col)
            if isinstance(value, (list, dict)):
                value = json.dumps(value, ensure_ascii=False)
            print(f"  {col}: {value}")


def show_tables(dataset_name: str, split: str, n: int = 3):
    """Show N tables from the corpus."""
    print(f"\nLoading {dataset_name} ({split}) corpus...")

    try:
        corpus, _ = load_target_dataset(dataset_name, split)
    except Exception as e:
        print(f"Error loading dataset: {e}")
        return

    print(f"\n{len(corpus)} total tables")
    print(f"Columns: {', '.join(corpus.column_names)}")
    print(f"\nShowing first {min(n, len(corpus))} tables:")
    print("=" * 80)

    for i, table_entry in enumerate(corpus.select(range(min(n, len(corpus))))):
        print(f"\nTable #{i+1}:")

        for col in corpus.column_names:
            value = table_entry.get(col)
            if isinstance(value, (list, dict)):
                value = json.dumps(value, ensure_ascii=False)
            print(f"  {col}: {value}")


def main():
    """Main entry point for dataset inspection CLI."""
    parser = argparse.ArgumentParser(
        description="Inspect TARGET benchmark datasets",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # List all available datasets
  python inspect_datasets.py --list

  # Show queries
  python inspect_datasets.py --dataset spider --queries --n 10

  # Show tables
  python inspect_datasets.py --dataset bird-validation --tables --n 5

  # Show both queries and tables
  python inspect_datasets.py --dataset spider --queries --tables --n 3
        """
    )

    parser.add_argument(
        "--list",
        action="store_true",
        help="List all available datasets",
    )

    parser.add_argument(
        "--dataset",
        type=str,
        choices=list(DATASET_PATHS.keys()),
        help="Dataset name to inspect",
    )

    parser.add_argument(
        "--split",
        type=str,
        default="test",
        choices=["test", "train", "validation"],
        help="Data split to use (default: test)",
    )

    parser.add_argument(
        "--queries",
        action="store_true",
        help="Show queries",
    )

    parser.add_argument(
        "--tables",
        action="store_true",
        help="Show tables from corpus",
    )

    parser.add_argument(
        "--n",
        type=int,
        default=5,
        help="Number of rows to show (default: 5)",
    )

    args = parser.parse_args()

    # Handle --list
    if args.list:
        show_available_datasets()
        return

    # Require --dataset for other operations
    if not args.dataset:
        print("Error: --dataset is required (or use --list)")
        parser.print_help()
        return

    # Execute requested operations
    if args.queries:
        show_queries(args.dataset, args.split, args.n)

    if args.tables:
        show_tables(args.dataset, args.split, args.n)

    # If no specific operation requested, show both
    if not args.queries and not args.tables:
        show_queries(args.dataset, args.split, args.n)
        print("\n")
        show_tables(args.dataset, args.split, args.n)


if __name__ == "__main__":
    main()

