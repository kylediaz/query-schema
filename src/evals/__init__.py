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
    convert_bird_table,
    convert_spider_table,
    convert_table_by_dataset,
)

__all__ = [
    "calculate_metrics",
    "convert_bird_table",
    "convert_spider_table",
    "convert_table_by_dataset",
    "evaluate_parallel",
    "evaluate_single_query",
    "get_dataset_paths",
    "index_dataset",
    "is_dataset_indexed",
    "load_target_dataset",
    "mark_dataset_indexed",
]
