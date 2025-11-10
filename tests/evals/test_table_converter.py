"""Unit tests for table conversion logic."""

import pytest

from api.services.postgres import ColumnInfo, TableInfo
from evals.table_converter import (
    convert_bird_table,
    convert_fetaqa_table,
    convert_single_table,
    convert_spider_table,
    convert_table_by_dataset,
    extract_columns,
    extract_foreign_keys,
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
    assert isinstance(columns[0], ColumnInfo)
    assert columns[0].name == "name"
    assert columns[0].data_type == "TEXT"
    assert columns[1].name == "age"
    assert columns[1].data_type == "TEXT"


def test_extract_columns_empty(empty_table):
    """Test extracting columns from empty table."""
    columns = extract_columns(empty_table)

    assert columns == []


def test_extract_columns_single_column(single_column_table):
    """Test extracting columns from single column table."""
    columns = extract_columns(single_column_table)

    assert len(columns) == 1
    assert isinstance(columns[0], ColumnInfo)
    assert columns[0].name == "id"
    assert columns[0].data_type == "TEXT"


# Tests for convert_single_table


def test_convert_single_table(table_entry_basic):
    """Test full conversion pipeline for single table."""
    result = convert_single_table(table_entry_basic)

    assert isinstance(result, TableInfo)
    assert result.schema_name == "db_001"
    assert result.table_name == "table_001"
    assert result.table_type == "BASE TABLE"
    assert len(result.columns) == 2
    assert result.columns[0].name == "name"
    assert result.columns[1].name == "age"


def test_convert_single_table_with_context(table_with_context):
    """Test conversion with context metadata."""
    entry = {
        "table_id": "olympics_001",
        "database_id": "sports_db",
        "table": table_with_context["table"],
        "context": table_with_context["context"],
    }

    result = convert_single_table(entry)

    assert isinstance(result, TableInfo)
    assert result.schema_name == "sports_db"
    assert result.table_name == "olympics_001"
    # TableInfo.to_text_description() generates the description
    description = result.schema_description()
    assert "olympics_001" in description


def test_convert_single_table_empty():
    """Test conversion of entry with empty table."""
    entry = {
        "table_id": "empty",
        "database_id": "test",
        "table": [],
        "context": {},
    }

    result = convert_single_table(entry)

    assert isinstance(result, TableInfo)
    assert result.schema_name == "test"
    assert result.table_name == "empty"
    assert result.columns == []


# Tests for conversion output format


def test_conversion_output_format(table_entry_basic):
    """Test that conversion output has all required fields."""
    result = convert_single_table(table_entry_basic)

    # Check TableInfo has expected attributes
    assert isinstance(result, TableInfo)
    assert hasattr(result, "schema_name")
    assert hasattr(result, "table_name")
    assert hasattr(result, "table_type")
    assert hasattr(result, "columns")
    assert hasattr(result, "primary_keys")
    assert hasattr(result, "foreign_keys")

    # Check columns are ColumnInfo objects with correct structure
    for col in result.columns:
        assert isinstance(col, ColumnInfo)
        assert hasattr(col, "name")
        assert hasattr(col, "data_type")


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


# Tests for dataset-specific converters


@pytest.fixture
def spider_table_entry():
    """Spider dataset table entry with rich metadata."""
    return {
        "table_id": "branch",
        "database_id": "restaurant_bills",
        "table": [
            ["Branch_ID", "Manager", "Years_opened", "Location_of_office"],
            ["1", "Ashby Lazale", "5", "Hartford"],
            ["2", "Breton Robert", "4", "Waterbury"],
        ],
        "context": {
            "column_descriptions": [],
            "column_names_cleaned": ["branch id", "manager", "years opened", "location of office"],
            "column_types": ["number", "text", "number", "text"],
            "foreign_keys": [],
            "primary_key": ["Branch_ID"],
        },
    }


@pytest.fixture
def fetaqa_table_entry():
    """FetaQA dataset table entry with minimal metadata."""
    return {
        "table_id": "totto_source/dev_json/example-2205.json",
        "database_id": "0",
        "table": [
            ["Year", "Title", "Role", "Channel"],
            ["2015", "Kuch Toh Hai Tere Mere Darmiyaan", "Sanjana Kapoor", "Star Plus"],
            ["2016", "Kuch Rang Pyar Ke Aise Bhi", "Khushi", "Sony TV"],
        ],
        "context": {
            "table_page_title": "Shagun Sharma",
            "table_section_title": "Television",
        },
    }


@pytest.fixture
def bird_table_entry():
    """BIRD dataset table entry with rich metadata."""
    return {
        "table_id": "yearmonth",
        "database_id": "debit_card_specializing",
        "table": [
            ["CustomerID", "Date", "Consumption"],
            ["5", "201207", "528.3"],
            ["5", "201302", "1598.28"],
            ["6", "201203", "51.06"],
        ],
        "context": {
            "column_descriptions": ["Customer ID", "Date", "consumption"],
            "column_names_cleaned": ["Customer ID", "Date", "Consumption"],
            "column_types": ["integer", "text", "real"],
            "foreign_keys": [
                {
                    "column_name": "CustomerID",
                    "referenced_column_name": "CustomerID",
                    "referenced_table_name": "customers",
                }
            ],
            "primary_key": ["CustomerID", "Date"],
        },
    }


def test_convert_spider_table(spider_table_entry):
    """Test Spider-specific table conversion."""
    result = convert_spider_table(spider_table_entry)

    assert isinstance(result, TableInfo)
    assert result.schema_name == "restaurant_bills"
    assert result.table_name == "branch"
    assert result.table_type == "BASE TABLE"

    # Check columns
    assert len(result.columns) == 4
    assert result.columns[0].name == "Branch_ID"
    assert result.columns[0].data_type == "NUMERIC"  # number -> NUMERIC
    assert result.columns[0].is_primary_key is True

    assert result.columns[1].name == "Manager"
    assert result.columns[1].data_type == "TEXT"
    assert result.columns[1].is_primary_key is False

    assert result.columns[2].name == "Years_opened"
    assert result.columns[2].data_type == "NUMERIC"

    assert result.columns[3].name == "Location_of_office"
    assert result.columns[3].data_type == "TEXT"

    # Check primary keys
    assert result.primary_keys == ["Branch_ID"]

    # Check foreign keys
    assert result.foreign_keys == []


def test_convert_fetaqa_table(fetaqa_table_entry):
    """Test FetaQA-specific table conversion."""
    result = convert_fetaqa_table(fetaqa_table_entry)

    assert isinstance(result, TableInfo)
    assert result.schema_name == "0"
    assert result.table_name == "totto_source/dev_json/example-2205.json"
    assert result.table_type == "BASE TABLE"

    # Check columns - all should be TEXT
    assert len(result.columns) == 4
    assert result.columns[0].name == "Year"
    assert result.columns[0].data_type == "TEXT"
    assert result.columns[0].is_primary_key is False

    assert result.columns[1].name == "Title"
    assert result.columns[1].data_type == "TEXT"

    assert result.columns[2].name == "Role"
    assert result.columns[2].data_type == "TEXT"

    assert result.columns[3].name == "Channel"
    assert result.columns[3].data_type == "TEXT"

    # Check no primary keys or foreign keys
    assert result.primary_keys == []
    assert result.foreign_keys == []


def test_convert_bird_table(bird_table_entry):
    """Test BIRD-specific table conversion."""
    result = convert_bird_table(bird_table_entry)

    assert isinstance(result, TableInfo)
    assert result.schema_name == "debit_card_specializing"
    assert result.table_name == "yearmonth"
    assert result.table_type == "BASE TABLE"

    # Check columns - should use cleaned names and proper types
    assert len(result.columns) == 3
    assert result.columns[0].name == "Customer ID"
    assert result.columns[0].data_type == "INTEGER"
    assert result.columns[0].is_primary_key is True

    assert result.columns[1].name == "Date"
    assert result.columns[1].data_type == "TEXT"
    assert result.columns[1].is_primary_key is True

    assert result.columns[2].name == "Consumption"
    assert result.columns[2].data_type == "REAL"
    assert result.columns[2].is_primary_key is False

    # Check primary keys (composite key)
    assert result.primary_keys == ["CustomerID", "Date"]

    # Check foreign keys
    assert len(result.foreign_keys) == 1
    assert result.foreign_keys[0]["column_name"] == "CustomerID"
    assert result.foreign_keys[0]["foreign_table_name"] == "customers"
    assert result.foreign_keys[0]["foreign_column_name"] == "CustomerID"
    assert result.foreign_keys[0]["foreign_table_schema"] == "debit_card_specializing"


def test_convert_table_by_dataset_spider(spider_table_entry):
    """Test dispatcher routes to Spider converter."""
    result = convert_table_by_dataset(spider_table_entry, "spider")

    assert isinstance(result, TableInfo)
    assert result.schema_name == "restaurant_bills"
    assert result.columns[0].data_type == "NUMERIC"


def test_convert_table_by_dataset_spider_with_suffix(spider_table_entry):
    """Test dispatcher handles spider dataset."""
    result = convert_table_by_dataset(spider_table_entry, "spider")

    assert isinstance(result, TableInfo)
    assert result.schema_name == "restaurant_bills"


def test_convert_table_by_dataset_fetaqa(fetaqa_table_entry):
    """Test dispatcher routes to FetaQA converter."""
    result = convert_table_by_dataset(fetaqa_table_entry, "fetaqa")

    assert isinstance(result, TableInfo)
    assert result.schema_name == "0"
    assert all(col.data_type == "TEXT" for col in result.columns)


def test_convert_table_by_dataset_bird(bird_table_entry):
    """Test dispatcher routes to BIRD converter."""
    result = convert_table_by_dataset(bird_table_entry, "bird-validation")

    assert isinstance(result, TableInfo)
    assert result.schema_name == "debit_card_specializing"
    assert result.columns[0].data_type == "INTEGER"
    assert result.columns[2].data_type == "REAL"


def test_convert_table_by_dataset_unsupported():
    """Test dispatcher raises NotImplementedError for unsupported datasets."""
    entry = {
        "table_id": "test",
        "database_id": "test",
        "table": [["col"]],
        "context": {},
    }

    with pytest.raises(NotImplementedError) as exc_info:
        convert_table_by_dataset(entry, "unsupported_dataset")

    assert "unsupported_dataset" in str(exc_info.value)
    assert "not supported" in str(exc_info.value)


def test_spider_table_with_foreign_keys():
    """Test Spider table with foreign key metadata."""
    entry = {
        "table_id": "order",
        "database_id": "ecommerce",
        "table": [["order_id", "customer_id"], ["1", "100"]],
        "context": {
            "column_types": ["number", "number"],
            "primary_key": ["order_id"],
            "foreign_keys": [["customer_id", "customer", "id"]],
        },
    }

    result = convert_spider_table(entry)

    assert len(result.foreign_keys) == 1
    assert result.foreign_keys[0]["column_name"] == "customer_id"
    assert result.foreign_keys[0]["foreign_table_name"] == "customer"
    assert result.foreign_keys[0]["foreign_column_name"] == "id"
    assert result.foreign_keys[0]["foreign_table_schema"] == "ecommerce"


def test_spider_table_empty():
    """Test Spider converter with empty table."""
    entry = {
        "table_id": "empty",
        "database_id": "test",
        "table": [],
        "context": {"column_types": [], "primary_key": []},
    }

    result = convert_spider_table(entry)

    assert isinstance(result, TableInfo)
    assert result.columns == []
    assert result.primary_keys == []


def test_fetaqa_table_empty():
    """Test FetaQA converter with empty table."""
    entry = {
        "table_id": "empty",
        "database_id": "test",
        "table": [],
        "context": {},
    }

    result = convert_fetaqa_table(entry)

    assert isinstance(result, TableInfo)
    assert result.columns == []
    assert result.primary_keys == []


def test_bird_table_empty():
    """Test BIRD converter with empty table."""
    entry = {
        "table_id": "empty",
        "database_id": "test",
        "table": [],
        "context": {"column_types": [], "primary_key": []},
    }

    result = convert_bird_table(entry)

    assert isinstance(result, TableInfo)
    assert result.columns == []
    assert result.primary_keys == []
