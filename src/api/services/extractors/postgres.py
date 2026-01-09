"""PostgreSQL schema extraction service."""

from typing import Any

import psycopg2
from psycopg2.extras import RealDictCursor

from api.services.documents import IndexableDocument, TableDocument
from api.services.extractors.base import SchemaExtractor
from api.services.models import ColumnInfo, TableInfo


class PostgresExtractor(SchemaExtractor):
    """Extracts schema information from PostgreSQL databases."""

    def __init__(self, connection_string: str):
        self.connection_string = connection_string

    @classmethod
    def required_config_fields(cls) -> list[str]:
        return ["connection_string"]

    @classmethod
    def from_config(cls, config: dict[str, Any]) -> "PostgresExtractor":
        cls.validate_config(config)
        connection_string = config["connection_string"]

        if not connection_string.startswith(("postgresql://", "postgres://")):
            raise ValueError("Invalid PostgreSQL connection string format")

        return cls(connection_string=connection_string)

    def _get_connection(self) -> Any:
        return psycopg2.connect(self.connection_string)

    def test_connection(self) -> bool:
        try:
            with self._get_connection() as conn, conn.cursor() as cur:
                cur.execute("SELECT 1")
                return True
        except Exception:
            return False

    def extract(self) -> list[IndexableDocument]:
        """Extract tables and return as IndexableDocuments.

        Note: source_id and source_name must be set by the caller via TableDocument.from_table_info()
        """
        raise NotImplementedError("Use extract_tables() and convert with TableDocument.from_table_info()")

    def extract_tables(self) -> list[TableInfo]:
        """Extract all table schemas from the database."""
        with self._get_connection() as conn:
            tables = self._get_tables(conn)
            result = []

            for table in tables:
                schema_name = table["table_schema"]
                table_name = table["table_name"]
                table_type = table["table_type"]

                columns = self._get_columns(conn, schema_name, table_name)
                primary_keys = self._get_primary_keys(conn, schema_name, table_name)
                foreign_keys = self._get_foreign_keys(conn, schema_name, table_name)

                for col in columns:
                    if col.name in primary_keys:
                        col.is_primary_key = True

                table_info = TableInfo(
                    schema_name=schema_name,
                    table_name=table_name,
                    table_type=table_type,
                    columns=columns,
                    primary_keys=primary_keys,
                    foreign_keys=foreign_keys,
                )
                result.append(table_info)

            return result

    def extract_to_documents(self, source_id: str, source_name: str) -> list[TableDocument]:
        """Extract tables and convert to TableDocuments."""
        tables = self.extract_tables()
        return [
            TableDocument.from_table_info(table, source_id, source_name)
            for table in tables
        ]

    def _get_tables(self, conn: Any) -> list[dict[str, str]]:
        query = """
            SELECT table_schema, table_name, table_type
            FROM information_schema.tables
            WHERE table_schema NOT IN ('pg_catalog', 'information_schema')
            ORDER BY table_schema, table_name
        """

        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(query)
            return cur.fetchall()

    def _get_columns(self, conn: Any, schema_name: str, table_name: str) -> list[ColumnInfo]:
        query = """
            SELECT
                column_name,
                data_type,
                is_nullable,
                column_default
            FROM information_schema.columns
            WHERE table_schema = %s AND table_name = %s
            ORDER BY ordinal_position
        """

        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(query, (schema_name, table_name))
            rows = cur.fetchall()

            return [
                ColumnInfo(
                    name=row["column_name"],
                    data_type=row["data_type"],
                    is_nullable=row["is_nullable"] == "YES",
                    column_default=row["column_default"],
                )
                for row in rows
            ]

    def _get_primary_keys(self, conn: Any, schema_name: str, table_name: str) -> list[str]:
        query = """
            SELECT kcu.column_name
            FROM information_schema.table_constraints tc
            JOIN information_schema.key_column_usage kcu
                ON tc.constraint_name = kcu.constraint_name
                AND tc.table_schema = kcu.table_schema
            WHERE tc.constraint_type = 'PRIMARY KEY'
                AND tc.table_schema = %s
                AND tc.table_name = %s
            ORDER BY kcu.ordinal_position
        """

        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(query, (schema_name, table_name))
            return [row["column_name"] for row in cur.fetchall()]

    def _get_foreign_keys(
        self, conn: Any, schema_name: str, table_name: str
    ) -> list[dict[str, str]]:
        query = """
            SELECT
                kcu.column_name,
                ccu.table_schema AS foreign_table_schema,
                ccu.table_name AS foreign_table_name,
                ccu.column_name AS foreign_column_name
            FROM information_schema.table_constraints tc
            JOIN information_schema.key_column_usage kcu
                ON tc.constraint_name = kcu.constraint_name
                AND tc.table_schema = kcu.table_schema
            JOIN information_schema.constraint_column_usage ccu
                ON ccu.constraint_name = tc.constraint_name
                AND ccu.table_schema = tc.table_schema
            WHERE tc.constraint_type = 'FOREIGN KEY'
                AND tc.table_schema = %s
                AND tc.table_name = %s
        """

        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(query, (schema_name, table_name))
            return [dict(row) for row in cur.fetchall()]
