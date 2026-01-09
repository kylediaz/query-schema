"""Trino schema extraction service."""

from typing import Any

import trino

from api.services.documents import IndexableDocument, TableDocument
from api.services.extractors.base import SchemaExtractor
from api.services.models import ColumnInfo, TableInfo


class TrinoExtractor(SchemaExtractor):
    """Extracts schema information from Trino."""

    def __init__(
        self,
        host: str,
        port: int,
        user: str,
        catalog: str,
        password: str | None = None,
    ):
        self.host = host
        self.port = port
        self.user = user
        self.catalog = catalog
        self.password = password

    @classmethod
    def required_config_fields(cls) -> list[str]:
        return ["host", "port", "user", "catalog"]

    @classmethod
    def from_config(cls, config: dict[str, Any]) -> "TrinoExtractor":
        cls.validate_config(config)
        return cls(
            host=config["host"],
            port=config["port"],
            user=config["user"],
            catalog=config["catalog"],
            password=config.get("password"),
        )

    def _get_connection(self) -> Any:
        auth = trino.auth.BasicAuthentication(self.user, self.password) if self.password else None
        return trino.dbapi.connect(
            host=self.host,
            port=self.port,
            user=self.user,
            catalog=self.catalog,
            auth=auth,
        )

    def test_connection(self) -> bool:
        try:
            conn = self._get_connection()
            cur = conn.cursor()
            cur.execute("SELECT 1")
            cur.fetchone()
            conn.close()
            return True
        except Exception:
            return False

    def extract(self) -> list[IndexableDocument]:
        """Extract tables and return as IndexableDocuments.

        Note: source_id and source_name must be set by the caller via TableDocument.from_table_info()
        """
        raise NotImplementedError("Use extract_tables() and convert with TableDocument.from_table_info()")

    def extract_tables(self) -> list[TableInfo]:
        """Extract all table schemas from the Trino catalog."""
        conn = self._get_connection()
        try:
            tables = self._get_tables(conn)
            result = []

            for table in tables:
                schema_name = table["table_schema"]
                table_name = table["table_name"]
                table_type = table["table_type"]

                columns = self._get_columns(conn, schema_name, table_name)

                table_info = TableInfo(
                    schema_name=schema_name,
                    table_name=table_name,
                    table_type=table_type,
                    columns=columns,
                    primary_keys=[],
                    foreign_keys=[],
                )
                result.append(table_info)

            return result
        finally:
            conn.close()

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
            WHERE table_schema NOT IN ('information_schema')
            ORDER BY table_schema, table_name
        """

        cur = conn.cursor()
        cur.execute(query)
        rows = cur.fetchall()
        columns = [desc[0] for desc in cur.description]
        return [dict(zip(columns, row)) for row in rows]

    def _get_columns(self, conn: Any, schema_name: str, table_name: str) -> list[ColumnInfo]:
        query = """
            SELECT
                column_name,
                data_type,
                is_nullable,
                column_default
            FROM information_schema.columns
            WHERE table_schema = ? AND table_name = ?
            ORDER BY ordinal_position
        """

        cur = conn.cursor()
        cur.execute(query, (schema_name, table_name))
        rows = cur.fetchall()
        columns = [desc[0] for desc in cur.description]

        result = []
        for row in rows:
            row_dict = dict(zip(columns, row))
            result.append(
                ColumnInfo(
                    name=row_dict["column_name"],
                    data_type=row_dict["data_type"],
                    is_nullable=row_dict["is_nullable"] == "YES",
                    column_default=row_dict["column_default"],
                )
            )
        return result
