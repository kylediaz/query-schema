"""Load TARGET benchmark datasets from HuggingFace Hub."""

from typing import Literal

from datasets import Dataset, load_dataset

# Map dataset names to HuggingFace paths
DATASET_PATHS = {
    "fetaqa": {
        "corpus": "target-benchmark/fetaqa-corpus",
        "queries": "target-benchmark/fetaqa-queries",
    },
    "ottqa": {
        "corpus": "target-benchmark/ottqa-corpus",
        "queries": "target-benchmark/ottqa-queries",
    },
    "tabfact": {
        "corpus": "target-benchmark/tabfact-corpus",
        "queries": "target-benchmark/tabfact-queries",
    },
    "spider-test": {
        "corpus": "target-benchmark/spider-corpus-test",
        "queries": "target-benchmark/spider-queries-test",
    },
    "spider-train": {
        "corpus": "target-benchmark/spider-corpus-train",
        "queries": "target-benchmark/spider-queries-train",
    },
    "spider-validation": {
        "corpus": "target-benchmark/spider-corpus-validation",
        "queries": "target-benchmark/spider-queries-validation",
    },
    "bird-validation": {
        "corpus": "target-benchmark/bird-corpus-validation",
        "queries": "target-benchmark/bird-queries-validation",
    },
    "gittables": {
        "corpus": "target-benchmark/gittables-corpus",
        "queries": None,  # Needle-in-haystack dataset, no queries
    },
}


def get_dataset_paths(dataset_name: str) -> tuple[str, str | None]:
    """
    Map dataset name to HuggingFace paths.

    Args:
        dataset_name: Name of the dataset (e.g., 'fetaqa', 'ottqa')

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
        dataset_name: Name of the dataset (e.g., 'fetaqa', 'ottqa')
        split: Data split to load (test, train, or validation)

    Returns:
        Tuple of (corpus_dataset, queries_dataset)
        queries_dataset can be None for needle-in-haystack datasets

    Raises:
        ValueError: If dataset name is not recognized

    Example:
        >>> corpus, queries = load_target_dataset("fetaqa", "test")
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
