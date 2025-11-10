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
    convert_fetaqa_table,
    convert_single_table,
    convert_spider_table,
    convert_table_by_dataset,
    extract_columns,
    extract_foreign_keys,
)

__all__ = [
    "calculate_metrics",
    "convert_fetaqa_table",
    "convert_single_table",
    "convert_spider_table",
    "convert_table_by_dataset",
    "evaluate_parallel",
    "evaluate_single_query",
    "extract_columns",
    "extract_foreign_keys",
    "get_dataset_paths",
    "index_dataset",
    "is_dataset_indexed",
    "load_target_dataset",
    "mark_dataset_indexed",
]
