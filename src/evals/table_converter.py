"""Convert TARGET benchmark tables to query-schema format."""

from typing import Any

from api.services.postgres import ColumnInfo, TableInfo


def convert_spider_table(table_entry: dict[str, Any]) -> TableInfo:
    """
    Convert a Spider dataset table to TableInfo.

    Spider tables have rich metadata:
    - context.column_types: ["text", "number", ...]
    - context.primary_key: ["column_name"]
    - context.foreign_keys: [...]

    Args:
        table_entry: Dict with keys 'table_id', 'database_id', 'table', 'context'

    Returns:
        TableInfo object containing table schema information
    """
    table_id = str(table_entry.get("table_id", ""))
    database_id = str(table_entry.get("database_id", ""))
    table = table_entry.get("table", [])
    context = table_entry.get("context", {})

    # Extract column names from first row
    column_names = table[0] if table else []

    # Get column types from context
    column_types = context.get("column_types", [])

    # Type mapping
    type_map = {"text": "TEXT", "number": "NUMERIC"}

    # Build columns
    columns = []
    primary_key_list = context.get("primary_key", [])

    for i, col_name in enumerate(column_names):
        col_type = "TEXT"
        if i < len(column_types):
            col_type = type_map.get(column_types[i].lower(), "TEXT")

        columns.append(
            ColumnInfo(
                name=str(col_name),
                data_type=col_type,
                is_nullable=True,
                column_default=None,
                is_primary_key=str(col_name) in primary_key_list,
            )
        )

    # Extract foreign keys from context
    foreign_keys = []
    for fk in context.get("foreign_keys", []):
        if isinstance(fk, (list, tuple)) and len(fk) >= 2:
            foreign_keys.append(
                {
                    "column_name": str(fk[0]),
                    "foreign_table_schema": database_id,
                    "foreign_table_name": str(fk[1]) if len(fk) > 1 else "unknown",
                    "foreign_column_name": str(fk[2]) if len(fk) > 2 else "unknown",
                }
            )

    return TableInfo(
        schema_name=database_id,
        table_name=table_id,
        table_type="BASE TABLE",
        columns=columns,
        primary_keys=primary_key_list,
        foreign_keys=foreign_keys,
    )


def convert_bird_table(table_entry: dict[str, Any]) -> TableInfo:
    """
    Convert a BIRD dataset table to TableInfo.

    BIRD tables have rich metadata similar to Spider:
    - context.column_names_cleaned: Human-readable column names
    - context.column_descriptions: Descriptions for each column
    - context.column_types: ["integer", "text", "real", "date", ...]
    - context.primary_key: ["column_name", ...]
    - context.foreign_keys: [{column_name, referenced_column_name, referenced_table_name}, ...]

    Args:
        table_entry: Dict with keys 'table_id', 'database_id', 'table', 'context'

    Returns:
        TableInfo object containing table schema information
    """
    table_id = str(table_entry.get("table_id", ""))
    database_id = str(table_entry.get("database_id", ""))
    table = table_entry.get("table", [])
    context = table_entry.get("context", {})

    # Extract column names - prefer cleaned names from context, fall back to table data
    column_names_cleaned = context.get("column_names_cleaned", [])
    # Get original column names from table for primary key matching
    column_names_original = table[0] if table else []

    # Use cleaned names if available, otherwise use original
    column_names = column_names_cleaned if column_names_cleaned else column_names_original

    # Get column types from context
    column_types = context.get("column_types", [])

    # Type mapping for BIRD datasets
    type_map = {
        "integer": "INTEGER",
        "text": "TEXT",
        "real": "REAL",
        "date": "DATE",
        "number": "NUMERIC",
        "boolean": "BOOLEAN",
        "time": "TIME",
    }

    # Build columns
    columns = []
    primary_key_list = context.get("primary_key", [])

    for i, col_name in enumerate(column_names):
        col_type = "TEXT"
        if i < len(column_types):
            col_type = type_map.get(column_types[i].lower(), "TEXT")

        # Check primary key against original column name
        original_col_name = column_names_original[i] if i < len(column_names_original) else col_name

        columns.append(
            ColumnInfo(
                name=str(col_name),
                data_type=col_type,
                is_nullable=True,
                column_default=None,
                is_primary_key=str(original_col_name) in primary_key_list,
            )
        )

    # Extract foreign keys from context
    # BIRD format: {"column_name": "...", "referenced_column_name": "...", "referenced_table_name": "..."}
    foreign_keys = []
    for fk in context.get("foreign_keys", []):
        if isinstance(fk, dict):
            foreign_keys.append(
                {
                    "column_name": str(fk.get("column_name", "")),
                    "foreign_table_schema": database_id,
                    "foreign_table_name": str(fk.get("referenced_table_name", "unknown")),
                    "foreign_column_name": str(fk.get("referenced_column_name", "unknown")),
                }
            )

    return TableInfo(
        schema_name=database_id,
        table_name=table_id,
        table_type="BASE TABLE",
        columns=columns,
        primary_keys=primary_key_list,
        foreign_keys=foreign_keys,
    )


def convert_table_by_dataset(
    table_entry: dict[str, Any],
    dataset_name: str,
) -> TableInfo:
    if dataset_name == "spider":
        return convert_spider_table(table_entry)
    elif dataset_name == "bird-validation":
        return convert_bird_table(table_entry)
    else:
        raise NotImplementedError(
            f"Dataset '{dataset_name}' is not supported. "
            f"Supported datasets: spider, bird-validation"
        )

