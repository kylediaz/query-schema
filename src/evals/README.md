# TARGET Benchmark Evaluation Tools

This directory contains tools for evaluating the query-schema retrieval system on TARGET benchmark datasets.

## Files

- `run_eval.py` - Main evaluation script that runs retrieval on TARGET datasets
- `analyze_failures.py` - Analyzes evaluation results to identify and display failed queries
- `inspect_datasets.py` - Interactive tool to inspect and explore TARGET datasets
- `evaluator.py` - Core evaluation logic (metrics, parallel execution)
- `dataset_loader.py` - Loads TARGET datasets from HuggingFace Hub
- `table_converter.py` - Converts TARGET tables to query-schema format

## Quick Start

### 0. Inspect Datasets (Optional)

Before running evaluations, you can explore the available datasets:

```bash
# List all available datasets
make inspect-list

# Show metadata for a dataset
make inspect DATASET=fetaqa

# Show comprehensive information (metadata, stats, samples)
make inspect DATASET=fetaqa ALL=1

# Show specific information
make inspect DATASET=ottqa CORPUS_STATS=1 QUERY_STATS=1
make inspect DATASET=spider SAMPLES=1 N=10

# Direct command
cd src && PYTHONPATH=. uv run python evals/inspect_datasets.py \
  --dataset fetaqa \
  --split test \
  --all
```

**Inspection options:**
- `--list` - List all available datasets with their HuggingFace paths
- `--metadata` - Show dataset metadata and schema
- `--corpus-stats` - Show corpus statistics (table counts, column/row distributions)
- `--query-stats` - Show query statistics (single vs multi-table queries)
- `--sample-queries` - Display sample queries with ground truth
- `--sample-tables` - Display sample tables with column details
- `--all` - Show all information
- `--n` - Number of samples to show (default: 5)

### 1. Run an Evaluation

```bash
# Using Makefile (recommended)
make eval DATASET=fetaqa SPLIT=test RESULTS=results.json

# Direct command
cd src && PYTHONPATH=. uv run python evals/run_eval.py \
  --dataset fetaqa \
  --split test \
  --top-k 10 \
  --results-file ../results.json \
  --parallel-workers 4
```

**Available datasets:**
- `fetaqa` - Question answering over tables
- `ottqa` - Open table-and-text QA
- `tabfact` - Fact verification over tables
- `spider` - Text-to-SQL (use --split test/train/validation for different splits)
- `bird-validation` - Text-to-SQL (BIRD benchmark)

**Options:**
- `--dataset` - Dataset to evaluate (required)
- `--split` - Data split (test/train/validation, default: test)
- `--top-k` - Number of tables to retrieve (default: 10)
- `--parallel-workers` - Number of parallel workers (default: 4)
- `--results-file` - Path to save results JSON
- `--reset-collection` - Clear ChromaDB before indexing
- `--tune-weights` - Run with multiple weight combinations

### 2. Analyze Failures

After running an evaluation, analyze which queries failed:

```bash
# Using Makefile (auto-detects results.json)
make analyze

# With custom parameters
make analyze RESULTS=results.json LIMIT=10 PARTIAL=1 VERBOSE=1 SCHEMAS=1

# Direct command
cd src && PYTHONPATH=. uv run python evals/analyze_failures.py \
  --results-file ../results.json \
  --failure-threshold 0.0 \
  --limit 10 \
  --show-partial \
  --verbose \
  --show-schemas
```

**Options:**
- `--results-file` - Path to results JSON (required)
- `--failure-threshold` - Recall threshold for failure (default: 0.0 = no correct tables)
  - `0.0` = Complete failures only (no correct tables retrieved)
  - `0.5` = Show queries with <50% recall
- `--show-partial` - Also show partial failures (some but not all correct)
- `--limit` - Show only first N failures
- `--verbose` - Show all retrieved tables (not just top 5)
- `--show-schemas` - Show table schemas and sample data for expected and retrieved tables
- `--save-to` - Save failures to a JSON file

### 3. Example Output

**Without schemas:**
```
Found 42 failed queries:

====================================================================================================

Query #15 (FAILED - 0/2 correct tables)
----------------------------------------------------------------------------------------------------
Query: What is the population of Berlin?
Recall: 0.00% | Reciprocal Rank: 0.0000

Expected (2 tables):
  ✓ [db1] cities
  ✓ [db1] populations

Retrieved (10 tables, showing top 5):
  ✗ # 1 [db2] countries
  ✗ # 2 [db3] regions
  ✗ # 3 [db1] demographics
  ✗ # 4 [db5] locations
  ✗ # 5 [db2] census_data
  ... and 5 more
====================================================================================================
```

**With schemas (using `--show-schemas`):**
```
Expected (1 tables):
  ✓ [2002] totto_source/dev_json/example-2577.json
  Title: List of Olympic medalists in archery
  Section: Men's individual
  Columns (5): Games, Gold, Silver, Bronze, Total
  Sample data (3/12 rows):
    Row 1: ['1900 Paris', 'Hubert Van Innis', 'Victor Thibaud', 'Charles Petit', '3']
    Row 2: ['1904 St. Louis', 'George Bryant', 'Robert Williams', 'William Thompson', '3']
    Row 3: ['1908 London', 'William Dod', 'Reginald Brooks-King', 'Henry Richardson', '3']

Retrieved (2 tables):
  ✗ # 1 [1313] totto_source/dev_json/example-1840.json
  Title: 2014 New York City Marathon
  Section: Results
  Columns (6): Place, Name, Time, Country, Prize, Bonus
  Sample data (3/10 rows):
    Row 1: ['1', 'Wilson Kipsang', '2:10:59', 'Kenya', '$100,000', '$25,000']
    Row 2: ['2', 'Lelisa Desisa', '2:11:06', 'Ethiopia', '$60,000', '']
    Row 3: ['3', 'Gebre Gebremariam', '2:12:13', 'Ethiopia', '$40,000', '']
```

## Evaluation Metrics

The evaluation calculates:

- **Precision@k**: Proportion of retrieved tables that are correct
- **Recall@k**: Proportion of correct tables that were retrieved
- **Capped Recall@k**: Recall with denominator capped at k (for multi-table queries)
- **MRR (Mean Reciprocal Rank)**: Average of 1/rank of first correct table

## Results File Structure

When you run an evaluation with `--results-file`, it saves:

```json
{
  "dataset": "fetaqa",
  "split": "test",
  "top_k": 10,
  "dense_weight": null,
  "sparse_weight": null,
  "metrics": {
    "precision": 0.1736,
    "recall": 0.8008,
    "capped_recall": 0.8213,
    "mrr": 0.7304,
    "total_overlap": 1604,
    "total_retrieved": 9240,
    "total_ground_truth": 2003
  },
  "timing": {
    "total_query_time": 158.8,
    "avg_query_time": 0.079,
    "queries_per_sec": 12.6
  },
  "per_query_results": [
    {
      "retrieved": [["db_id", "table_id"], ...],
      "ground_truth": [["db_id", "table_id"], ...],
      "num_overlap": 1,
      "num_retrieved": 7,
      "num_ground_truth": 1,
      "reciprocal_rank": 1.0
    },
    ...
  ]
}
```

## Weight Tuning

To find optimal dense/sparse weights for hybrid search:

```bash
cd src && PYTHONPATH=. uv run python evals/run_eval.py \
  --dataset fetaqa \
  --split test \
  --top-k 10 \
  --tune-weights \
  --results-file ../weights_results.json
```

This will test 11 weight combinations (from 1.0/0.0 to 0.0/1.0) and report the best performing weights.

## Advanced Usage

### Custom Weight Evaluation

Test a specific dense/sparse weight combination:

```bash
cd src && PYTHONPATH=. uv run python evals/run_eval.py \
  --dataset fetaqa \
  --dense-weight 0.7 \
  --sparse-weight 0.3 \
  --results-file ../results_custom_weights.json
```

### Save Failures for Further Analysis

```bash
cd src && PYTHONPATH=. uv run python evals/analyze_failures.py \
  --results-file ../results.json \
  --save-to ../failures.json

# The failures.json will contain query text and all failure details
```

## Development

To add support for a new dataset:

1. Add the dataset to `dataset_loader.py` in the `DATASET_PATHS` dict
2. Ensure the dataset follows TARGET format (corpus with tables, queries with ground truth)
3. Run evaluation with the new dataset name

## Troubleshooting

**ChromaDB not indexed:**
- The first run will index the entire corpus (may take a few minutes)
- Subsequent runs skip indexing (use `--reset-collection` to re-index)

**Query texts not found:**
- The analyzer reloads the dataset to get query texts
- Ensure the dataset name in results.json matches a valid TARGET dataset

**Out of memory:**
- Reduce `--parallel-workers`
- Reduce `--batch-size` for indexing

