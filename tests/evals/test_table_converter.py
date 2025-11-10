"""Unit tests for table conversion logic."""

import pytest

from api.services.postgres import TableInfo
from evals.table_converter import (
    convert_bird_table,
    convert_spider_table,
    convert_table_by_dataset,
)

# Test Fixtures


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


@pytest.mark.unit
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


@pytest.mark.unit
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


@pytest.mark.unit
def test_convert_table_by_dataset_spider(spider_table_entry):
    """Test dispatcher routes to Spider converter."""
    result = convert_table_by_dataset(spider_table_entry, "spider")

    assert isinstance(result, TableInfo)
    assert result.schema_name == "restaurant_bills"
    assert result.columns[0].data_type == "NUMERIC"


@pytest.mark.unit
def test_convert_table_by_dataset_bird(bird_table_entry):
    """Test dispatcher routes to BIRD converter."""
    result = convert_table_by_dataset(bird_table_entry, "bird-validation")

    assert isinstance(result, TableInfo)
    assert result.schema_name == "debit_card_specializing"
    assert result.columns[0].data_type == "INTEGER"
    assert result.columns[2].data_type == "REAL"


@pytest.mark.unit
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


@pytest.mark.unit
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


@pytest.mark.unit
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


@pytest.mark.unit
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
