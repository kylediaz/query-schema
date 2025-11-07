"""Convert TARGET benchmark tables to query-schema format."""

from typing import Any


def extract_columns(table: list[list[str]]) -> list[dict[str, str]]:
    """
    Extract column names and infer types from a TARGET table.

    Args:
        table: Nested array format [[col1, col2], [val1, val2], ...]
               First row is assumed to be column names.

    Returns:
        List of column dicts with 'name' and 'data_type' keys.
    """
    if not table or len(table) == 0:
        return []

    # First row is column names
    column_names = table[0]
    columns = []

    for col_name in column_names:
        # Infer type as TEXT for simplicity
        # Could enhance with actual type inference from data rows
        columns.append({"name": str(col_name), "data_type": "TEXT"})

    return columns


def generate_table_description(
    table_id: str,
    database_id: str,
    columns: list[dict[str, str]],
    context: dict[str, Any] | None = None,
    table: list[list[str]] | None = None,
) -> str:
    """
    Generate a rich text description of a table for better embeddings.

    Args:
        table_id: Identifier for the table
        database_id: Identifier for the database
        columns: List of column dicts with 'name' and 'data_type'
        context: Optional metadata (e.g., table_page_title, table_section_title, foreign keys)
        table: Optional table data for additional context

    Returns:
        Rich text description suitable for embedding.
    """
    parts = []

    # Basic table info
    parts.append(f"Table {table_id} from database {database_id}.")

    # Add context metadata if available
    if context:
        if "table_page_title" in context:
            parts.append(f"Page title: {context['table_page_title']}.")
        if "table_section_title" in context:
            parts.append(f"Section: {context['table_section_title']}.")
        if "section_title" in context:
            parts.append(f"Section: {context['section_title']}.")

    # Column information
    if columns:
        col_desc = ", ".join([f"{col['name']} ({col['data_type']})" for col in columns])
        parts.append(f"Columns: {col_desc}.")

    # Row count if table data available
    if table and len(table) > 1:
        # Subtract 1 for header row
        row_count = len(table) - 1
        parts.append(f"Contains {row_count} rows.")

    # Foreign key information for text-2-sql datasets
    if context:
        if context.get("foreign_keys"):
            fk_desc = ", ".join([str(fk) for fk in context["foreign_keys"]])
            parts.append(f"Foreign keys: {fk_desc}.")
        if context.get("primary_keys"):
            pk_desc = ", ".join([str(pk) for pk in context["primary_keys"]])
            parts.append(f"Primary keys: {pk_desc}.")

    return " ".join(parts)


def convert_single_table(table_entry: dict[str, Any]) -> dict[str, Any]:
    """
    Convert a single TARGET table entry to query-schema format.

    Args:
        table_entry: Dict with keys like 'table_id', 'database_id', 'table', 'context'

    Returns:
        Dict formatted for ChromaService.index_tables_batch():
        {
            'source_id': database_id,
            'source_name': database_id,
            'table_schema': database_id,
            'table_name': table_id,
            'description': rich_text,
            'columns': [{'name': ..., 'data_type': ...}]
        }
    """
    table_id = table_entry.get("table_id", "")
    database_id = table_entry.get("database_id", "")
    table = table_entry.get("table", [])
    context = table_entry.get("context", {})

    # Extract columns
    columns = extract_columns(table)

    # Generate description
    description = generate_table_description(
        table_id=table_id,
        database_id=database_id,
        columns=columns,
        context=context,
        table=table,
    )

    return {
        "source_id": database_id,
        "source_name": database_id,
        "table_schema": database_id,
        "table_name": table_id,
        "description": description,
        "columns": columns,
    }


def convert_tables_batch(
    table_entries: list[dict[str, Any]],
    batch_size: int = 100,
) -> list[dict[str, Any]]:
    """
    Convert multiple TARGET table entries to query-schema format.

    Args:
        table_entries: List of table entry dicts
        batch_size: Not used in conversion, but kept for API consistency

    Returns:
        List of converted table dicts ready for ChromaService.index_tables_batch()
    """
    return [convert_single_table(entry) for entry in table_entries]
