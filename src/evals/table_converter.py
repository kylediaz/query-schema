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


def convert_fetaqa_table(table_entry: dict[str, Any]) -> TableInfo:
    """
    Convert a FetaQA dataset table to TableInfo.

    FetaQA tables have minimal metadata:
    - context.table_page_title: Wikipedia page title
    - context.table_section_title: Section on the page
    - No column types or constraints

    Args:
        table_entry: Dict with keys 'table_id', 'database_id', 'table', 'context'

    Returns:
        TableInfo object containing table schema information
    """
    table_id = str(table_entry.get("table_id", ""))
    database_id = str(table_entry.get("database_id", ""))
    table = table_entry.get("table", [])

    # Extract column names from first row
    column_names = table[0] if table else []

    # Build columns (all TEXT since FetaQA has no type metadata)
    columns = []
    for col_name in column_names:
        columns.append(
            ColumnInfo(
                name=str(col_name),
                data_type="TEXT",
                is_nullable=True,
                column_default=None,
                is_primary_key=False,
            )
        )

    return TableInfo(
        schema_name=database_id,
        table_name=table_id,
        table_type="BASE TABLE",
        columns=columns,
        primary_keys=[],
        foreign_keys=[],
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
    elif dataset_name == "fetaqa":
        return convert_fetaqa_table(table_entry)
    elif dataset_name == "bird-validation":
        return convert_bird_table(table_entry)
    else:
        raise NotImplementedError(
            f"Dataset '{dataset_name}' is not supported. "
            f"Supported datasets: spider, fetaqa, bird-validation"
        )


def extract_columns(table: list[list[str]]) -> list[ColumnInfo]:
    """
    Extract column names and infer types from a TARGET table.

    Args:
        table: Nested array format [[col1, col2], [val1, val2], ...]
               First row is assumed to be column names.

    Returns:
        List of ColumnInfo objects.
    """
    if not table or len(table) == 0:
        return []

    # First row is column names
    column_names = table[0]
    columns = []

    for col_name in column_names:
        # Infer type as TEXT for simplicity
        # Could enhance with actual type inference from data rows
        columns.append(
            ColumnInfo(
                name=str(col_name),
                data_type="TEXT",
                is_nullable=True,
                column_default=None,
                is_primary_key=False,
            )
        )

    return columns


def extract_foreign_keys(context: dict[str, Any] | None) -> list[dict[str, str]]:
    """
    Extract foreign key information from TARGET benchmark context.

    Args:
        context: Optional metadata dict

    Returns:
        List of foreign key dicts with column info
    """
    if not context or not context.get("foreign_keys"):
        return []

    # TARGET benchmark foreign keys are typically in format:
    # [[column_idx, ref_table, ref_column_idx], ...]
    # We'll convert to a simple dict format
    fks = []
    for fk in context.get("foreign_keys", []):
        if isinstance(fk, (list, tuple)) and len(fk) >= 3:
            fks.append(
                {
                    "column_name": str(fk[0]),
                    "foreign_table_schema": "unknown",
                    "foreign_table_name": str(fk[1]),
                    "foreign_column_name": str(fk[2]),
                }
            )
    return fks


def convert_single_table(table_entry: dict[str, Any]) -> TableInfo:
    """
    Convert a single TARGET table entry to TableInfo.

    Args:
        table_entry: Dict with keys like 'table_id', 'database_id', 'table', 'context'

    Returns:
        TableInfo object containing table schema information
    """
    table_id = table_entry.get("table_id", "")
    database_id = table_entry.get("database_id", "")
    table = table_entry.get("table", [])
    context = table_entry.get("context", {})

    # Extract columns
    columns = extract_columns(table)

    # Extract foreign keys
    foreign_keys = extract_foreign_keys(context)

    # Extract primary keys if available in context
    primary_keys = []
    if context and context.get("primary_keys"):
        primary_keys = [str(pk) for pk in context["primary_keys"]]

    # Create TableInfo object
    return TableInfo(
        schema_name=database_id,
        table_name=table_id,
        table_type="BASE TABLE",
        columns=columns,
        primary_keys=primary_keys,
        foreign_keys=foreign_keys,
    )


