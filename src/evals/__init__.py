"""TARGET benchmark evaluation module for query-schema."""

from evals.dataset_loader import get_dataset_paths, load_target_dataset
from evals.evaluator import (
    calculate_metrics,
    evaluate_parallel,
    evaluate_single_query,
    index_dataset,
    is_dataset_indexed,
    mark_dataset_indexed,
)
from evals.table_converter import (
    convert_single_table,
    convert_tables_batch,
    extract_columns,
    generate_table_description,
)

__all__ = [
    "calculate_metrics",
    "convert_single_table",
    "convert_tables_batch",
    "evaluate_parallel",
    "evaluate_single_query",
    "extract_columns",
    "generate_table_description",
    "get_dataset_paths",
    "index_dataset",
    "is_dataset_indexed",
    "load_target_dataset",
    "mark_dataset_indexed",
]
