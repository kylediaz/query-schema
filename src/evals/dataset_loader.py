"""Load TARGET benchmark datasets from HuggingFace Hub."""

from typing import Literal

from datasets import Dataset, load_dataset

# Map dataset names to HuggingFace paths
DATASET_PATHS = {
    "spider": {
        "corpus": "target-benchmark/spider-corpus",
        "queries": "target-benchmark/spider-queries",
    },
    "bird-validation": {
        "corpus": "target-benchmark/bird-corpus",
        "queries": "target-benchmark/bird-queries",
    },
}


def get_dataset_paths(dataset_name: str) -> tuple[str, str | None]:
    """
    Map dataset name to HuggingFace paths.

    Args:
        dataset_name: Name of the dataset (e.g., 'spider', 'bird-validation')

    Returns:
        Tuple of (corpus_path, queries_path)
        queries_path can be None for needle-in-haystack datasets

    Raises:
        ValueError: If dataset name is not recognized
    """
    if dataset_name not in DATASET_PATHS:
        available = ", ".join(DATASET_PATHS.keys())
        raise ValueError(f"Unknown dataset '{dataset_name}'. Available datasets: {available}")

    paths = DATASET_PATHS[dataset_name]
    return paths["corpus"], paths["queries"]


def load_target_dataset(
    dataset_name: str,
    split: Literal["test", "train", "validation"] = "test",
) -> tuple[Dataset, Dataset | None]:
    """
    Load a TARGET benchmark dataset from HuggingFace Hub.

    Args:
        dataset_name: Name of the dataset (e.g., 'spider', 'bird-validation')
        split: Data split to load (test, train, or validation)

    Returns:
        Tuple of (corpus_dataset, queries_dataset)

    Raises:
        ValueError: If dataset name is not recognized

    Example:
        >>> corpus, queries = load_target_dataset("spider", "test")
        >>> print(f"Loaded {len(corpus)} tables and {len(queries)} queries")
    """
    corpus_path, queries_path = get_dataset_paths(dataset_name)

    # Load corpus
    corpus = load_dataset(corpus_path, split=split)

    # Load queries (if available)
    queries = None
    if queries_path:
        queries = load_dataset(queries_path, split=split)

    return corpus, queries
