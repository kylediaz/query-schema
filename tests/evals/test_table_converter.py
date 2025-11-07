"""Unit tests for table conversion logic."""

import pytest

from evals.table_converter import (
    convert_single_table,
    convert_tables_batch,
    extract_columns,
    generate_table_description,
)

# Test Fixtures


@pytest.fixture
def simple_table():
    """Simple table with header and data rows."""
    return [["name", "age"], ["Alice", "30"], ["Bob", "25"]]


@pytest.fixture
def empty_table():
    """Empty table."""
    return []


@pytest.fixture
def single_column_table():
    """Table with single column."""
    return [["id"], ["1"], ["2"], ["3"]]


@pytest.fixture
def table_with_context():
    """Table entry with context metadata."""
    return {
        "table": [["country", "gold"], ["USA", "39"], ["CHN", "38"]],
        "context": {
            "table_page_title": "2020 Olympics",
            "table_section_title": "Medal Count",
        },
    }


@pytest.fixture
def table_entry_basic():
    """Basic table entry dict."""
    return {
        "table_id": "table_001",
        "database_id": "db_001",
        "table": [["name", "age"], ["Alice", "30"], ["Bob", "25"]],
        "context": {},
    }


# Tests for extract_columns


def test_extract_columns_basic(simple_table):
    """Test extracting columns from simple table."""
    columns = extract_columns(simple_table)

    assert len(columns) == 2
    assert columns[0]["name"] == "name"
    assert columns[0]["data_type"] == "TEXT"
    assert columns[1]["name"] == "age"
    assert columns[1]["data_type"] == "TEXT"


def test_extract_columns_empty(empty_table):
    """Test extracting columns from empty table."""
    columns = extract_columns(empty_table)

    assert columns == []


def test_extract_columns_single_column(single_column_table):
    """Test extracting columns from single column table."""
    columns = extract_columns(single_column_table)

    assert len(columns) == 1
    assert columns[0]["name"] == "id"
    assert columns[0]["data_type"] == "TEXT"


# Tests for generate_table_description


def test_generate_table_description_basic():
    """Test basic description generation."""
    columns = [
        {"name": "name", "data_type": "TEXT"},
        {"name": "age", "data_type": "TEXT"},
    ]

    description = generate_table_description(
        table_id="table_001",
        database_id="db_001",
        columns=columns,
    )

    assert "table_001" in description
    assert "db_001" in description
    assert "name (TEXT)" in description
    assert "age (TEXT)" in description


def test_generate_table_description_with_context():
    """Test description generation with context metadata."""
    columns = [{"name": "country", "data_type": "TEXT"}]
    context = {
        "table_page_title": "2020 Olympics",
        "table_section_title": "Medal Count",
    }

    description = generate_table_description(
        table_id="olympics_medals",
        database_id="sports_db",
        columns=columns,
        context=context,
    )

    assert "olympics_medals" in description
    assert "sports_db" in description
    assert "2020 Olympics" in description
    assert "Medal Count" in description
    assert "country (TEXT)" in description


def test_generate_table_description_with_table_data():
    """Test description includes row count when table data provided."""
    columns = [{"name": "id", "data_type": "TEXT"}]
    table = [["id"], ["1"], ["2"], ["3"]]

    description = generate_table_description(
        table_id="test",
        database_id="test_db",
        columns=columns,
        table=table,
    )

    assert "3 rows" in description


def test_generate_table_description_empty_columns():
    """Test description with no columns."""
    description = generate_table_description(
        table_id="empty_table",
        database_id="test_db",
        columns=[],
    )

    assert "empty_table" in description
    assert "test_db" in description


# Tests for convert_single_table


def test_convert_single_table(table_entry_basic):
    """Test full conversion pipeline for single table."""
    result = convert_single_table(table_entry_basic)

    assert result["source_id"] == "db_001"
    assert result["source_name"] == "db_001"
    assert result["table_schema"] == "db_001"
    assert result["table_name"] == "table_001"
    assert "description" in result
    assert len(result["columns"]) == 2
    assert result["columns"][0]["name"] == "name"
    assert result["columns"][1]["name"] == "age"


def test_convert_single_table_with_context(table_with_context):
    """Test conversion with context metadata."""
    entry = {
        "table_id": "olympics_001",
        "database_id": "sports_db",
        "table": table_with_context["table"],
        "context": table_with_context["context"],
    }

    result = convert_single_table(entry)

    assert result["source_id"] == "sports_db"
    assert result["table_name"] == "olympics_001"
    assert "2020 Olympics" in result["description"]
    assert "Medal Count" in result["description"]


def test_convert_single_table_empty():
    """Test conversion of entry with empty table."""
    entry = {
        "table_id": "empty",
        "database_id": "test",
        "table": [],
        "context": {},
    }

    result = convert_single_table(entry)

    assert result["source_id"] == "test"
    assert result["table_name"] == "empty"
    assert result["columns"] == []


# Tests for convert_tables_batch


def test_convert_tables_batch():
    """Test batch conversion of multiple tables."""
    entries = [
        {
            "table_id": "table_001",
            "database_id": "db_001",
            "table": [["name", "age"], ["Alice", "30"]],
            "context": {},
        },
        {
            "table_id": "table_002",
            "database_id": "db_002",
            "table": [["city", "country"], ["Paris", "France"]],
            "context": {},
        },
    ]

    results = convert_tables_batch(entries)

    assert len(results) == 2
    assert results[0]["table_name"] == "table_001"
    assert results[1]["table_name"] == "table_002"
    assert results[0]["source_id"] == "db_001"
    assert results[1]["source_id"] == "db_002"


def test_convert_tables_batch_empty():
    """Test batch conversion with empty list."""
    results = convert_tables_batch([])

    assert results == []


def test_convert_tables_batch_with_batch_size():
    """Test batch conversion respects batch_size parameter."""
    entries = [
        {
            "table_id": f"table_{i:03d}",
            "database_id": "db",
            "table": [["col"]],
            "context": {},
        }
        for i in range(10)
    ]

    # batch_size doesn't affect output, just kept for API consistency
    results = convert_tables_batch(entries, batch_size=5)

    assert len(results) == 10
    assert all("table_" in r["table_name"] for r in results)


# Tests for conversion output format


def test_conversion_output_format(table_entry_basic):
    """Test that conversion output has all required fields."""
    result = convert_single_table(table_entry_basic)

    # Check all required fields are present
    required_fields = [
        "source_id",
        "source_name",
        "table_schema",
        "table_name",
        "description",
        "columns",
    ]
    for field in required_fields:
        assert field in result, f"Missing required field: {field}"

    # Check columns have correct structure
    for col in result["columns"]:
        assert "name" in col
        assert "data_type" in col


@pytest.mark.parametrize(
    "table_data,expected_col_count",
    [
        ([["a", "b", "c"], ["1", "2", "3"]], 3),
        ([["x"]], 1),
        ([["col1", "col2", "col3", "col4", "col5"]], 5),
    ],
)
def test_extract_columns_parametrized(table_data, expected_col_count):
    """Test column extraction with various table sizes."""
    columns = extract_columns(table_data)
    assert len(columns) == expected_col_count
