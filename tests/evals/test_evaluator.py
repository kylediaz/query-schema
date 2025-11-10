"""Unit tests for evaluator functions."""

import pytest

from evals.evaluator import calculate_metrics


@pytest.mark.unit
def test_calculate_metrics_single_table_queries():
    """Test metrics calculation for single-table queries."""
    # Simulate 3 queries, each with 1 ground truth table
    # Query 1: Found at rank 1 (RR = 1.0)
    # Query 2: Found at rank 3 (RR = 0.333...)
    # Query 3: Not found (RR = 0.0)
    results = [
        {
            "num_overlap": 1,
            "num_retrieved": 10,
            "num_ground_truth": 1,
            "reciprocal_rank": 1.0,
        },
        {
            "num_overlap": 1,
            "num_retrieved": 10,
            "num_ground_truth": 1,
            "reciprocal_rank": 0.3333,
        },
        {
            "num_overlap": 0,
            "num_retrieved": 10,
            "num_ground_truth": 1,
            "reciprocal_rank": 0.0,
        },
    ]

    metrics = calculate_metrics(results)

    # Precision: 2/30 = 0.0667
    assert abs(metrics["precision"] - 0.0667) < 0.0001

    # Recall: 2/3 = 0.6667
    assert abs(metrics["recall"] - 0.6667) < 0.0001

    # MRR: (1.0 + 0.3333 + 0.0) / 3 = 0.4444
    assert abs(metrics["mrr"] - 0.4444) < 0.0001


@pytest.mark.unit
def test_calculate_metrics_perfect_mrr():
    """Test MRR when all queries find correct table at rank 1."""
    results = [
        {
            "num_overlap": 1,
            "num_retrieved": 10,
            "num_ground_truth": 1,
            "reciprocal_rank": 1.0,
        },
        {
            "num_overlap": 1,
            "num_retrieved": 10,
            "num_ground_truth": 1,
            "reciprocal_rank": 1.0,
        },
    ]

    metrics = calculate_metrics(results)

    # MRR should be 1.0 (all found at rank 1)
    assert metrics["mrr"] == 1.0
    assert metrics["precision"] == 0.1  # 2/20
    assert metrics["recall"] == 1.0  # 2/2


@pytest.mark.unit
def test_calculate_metrics_zero_mrr():
    """Test MRR when no queries find correct table."""
    results = [
        {
            "num_overlap": 0,
            "num_retrieved": 10,
            "num_ground_truth": 1,
            "reciprocal_rank": 0.0,
        },
        {
            "num_overlap": 0,
            "num_retrieved": 10,
            "num_ground_truth": 1,
            "reciprocal_rank": 0.0,
        },
    ]

    metrics = calculate_metrics(results)

    # MRR should be 0.0 (none found)
    assert metrics["mrr"] == 0.0
    assert metrics["precision"] == 0.0
    assert metrics["recall"] == 0.0


@pytest.mark.unit
def test_calculate_metrics_multi_table_queries():
    """Test metrics for multi-table queries."""
    results = [
        {
            "num_overlap": 2,
            "num_retrieved": 10,
            "num_ground_truth": 2,
            "reciprocal_rank": 1.0,  # First relevant at rank 1
        },
        {
            "num_overlap": 1,
            "num_retrieved": 10,
            "num_ground_truth": 3,
            "reciprocal_rank": 0.5,  # First relevant at rank 2
        },
    ]

    metrics = calculate_metrics(results)

    # Precision: 3/20 = 0.15
    assert metrics["precision"] == 0.15

    # Recall: 3/5 = 0.6
    assert metrics["recall"] == 0.6

    # Capped recall: 3/5 = 0.6 (both have >=k ground truth)
    assert metrics["capped_recall"] == 0.6

    # MRR: (1.0 + 0.5) / 2 = 0.75
    assert metrics["mrr"] == 0.75


@pytest.mark.unit
def test_calculate_metrics_empty_results():
    """Test metrics with empty results list."""
    metrics = calculate_metrics([])

    assert metrics["precision"] == 0.0
    assert metrics["recall"] == 0.0
    assert metrics["capped_recall"] == 0.0
    assert metrics["mrr"] == 0.0
    assert metrics["total_overlap"] == 0

