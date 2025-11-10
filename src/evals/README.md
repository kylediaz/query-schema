# TARGET Benchmark Evaluation Tools

This directory contains tools for evaluating the query-schema retrieval system on TARGET benchmark datasets.

## Quick Start

### 0. Inspect Datasets (Optional)

Before running evaluations, you can explore the available datasets:

```bash
# List all available datasets
make inspect-list

# Show metadata for a dataset
make inspect DATASET=spider

# Direct command
cd src && PYTHONPATH=. uv run python evals/inspect_datasets.py \
  --dataset spider
```

### 1. Run an Evaluation

```bash
make eval DATASET=spider SPLIT=test RESULTS=results.json

# Direct command
cd src && PYTHONPATH=. uv run python evals/run_eval.py \
  --dataset spider \
  --split test \
  --top-k 10 \
  --results-file ../results.json \
  --parallel-workers 4
```

**Available datasets:**
- `spider` - Text-to-SQL (use --split test/train/validation for different splits)
- `bird-validation` - Text-to-SQL (BIRD benchmark)

**Options:**
- `--dataset` - Dataset to evaluate (required)
- `--split` - Data split (test/train/validation, default: test)
- `--top-k` - Number of tables to retrieve (default: 10)
- `--parallel-workers` - Number of parallel workers (default: 4)
- `--results-file` - Path to save results JSON
- `--reset-collection` - Clear Chroma before indexing

### 2. Analyze Failures

After running an evaluation, analyze which queries failed:

```bash
make analyze RESULTS=results.json

# Direct command
cd src && PYTHONPATH=. uv run python evals/analyze_failures.py \
  --results-file ../results.json \
  --failure-threshold 0.0 \
  --limit 10 \
  --show-partial \
  --verbose \
  --show-schemas
```

## Evaluation Metrics

The evaluation calculates:

- **Precision@k**: Proportion of retrieved tables that are correct
- **Recall@k**: Proportion of correct tables that were retrieved
- **Capped Recall@k**: Recall with denominator capped at k (for multi-table queries)
- **MRR (Mean Reciprocal Rank)**: Average of 1/rank of first correct table
