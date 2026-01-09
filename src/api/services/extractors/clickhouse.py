"""ClickHouse schema extraction service."""

from typing import Any

import clickhouse_connect

from api.services.documents import IndexableDocument, TableDocument
from api.services.extractors.base import SchemaExtractor
from api.services.models import ColumnInfo, TableInfo


class ClickHouseExtractor(SchemaExtractor):
    """Extracts schema information from ClickHouse."""

    def __init__(
        self,
        host: str,
        port: int,
        user: str,
        database: str,
        password: str | None = None,
    ):
        self.host = host
        self.port = port
        self.user = user
        self.database = database
        self.password = password

    @classmethod
    def required_config_fields(cls) -> list[str]:
        return ["host", "user", "database"]

    @classmethod
    def from_config(cls, config: dict[str, Any]) -> "ClickHouseExtractor":
        cls.validate_config(config)
        return cls(
            host=config["host"],
            port=config.get("port", 8123),
            user=config["user"],
            database=config["database"],
            password=config.get("password", ""),
        )

    def _get_client(self) -> clickhouse_connect.driver.Client:
        return clickhouse_connect.get_client(
            host=self.host,
            port=self.port,
            username=self.user,
            password=self.password or "",
            database=self.database,
        )

    def test_connection(self) -> bool:
        try:
            client = self._get_client()
            result = client.query("SELECT 1")
            return result.result_rows[0][0] == 1
        except Exception:
            return False

    def extract(self) -> list[IndexableDocument]:
        raise NotImplementedError(
            "Use extract_tables() and convert with TableDocument.from_table_info()"
        )

    def extract_tables(self) -> list[TableInfo]:
        """Extract all table schemas from the ClickHouse database."""
        client = self._get_client()

        tables = self._get_tables(client)
        result = []

        for table_name, table_type in tables:
            columns = self._get_columns(client, table_name)

            table_info = TableInfo(
                schema_name=self.database,
                table_name=table_name,
                table_type=table_type,
                columns=columns,
                primary_keys=[],
                foreign_keys=[],
            )
            result.append(table_info)

        return result

    def extract_to_documents(self, source_id: str, source_name: str) -> list[TableDocument]:
        """Extract tables and convert to TableDocuments."""
        tables = self.extract_tables()
        return [
            TableDocument.from_table_info(table, source_id, source_name) for table in tables
        ]

    def _get_tables(self, client: Any) -> list[tuple[str, str]]:
        """Get list of tables in the database."""
        query = """
            SELECT name, engine
            FROM system.tables
            WHERE database = {database:String}
              AND name NOT LIKE '.%'
            ORDER BY name
        """
        result = client.query(query, parameters={"database": self.database})
        return [(row[0], row[1]) for row in result.result_rows]

    def _get_columns(self, client: Any, table_name: str) -> list[ColumnInfo]:
        """Get columns for a specific table."""
        query = """
            SELECT
                name,
                type,
                default_kind,
                default_expression,
                is_in_primary_key
            FROM system.columns
            WHERE database = {database:String}
              AND table = {table:String}
            ORDER BY position
        """
        result = client.query(
            query, parameters={"database": self.database, "table": table_name}
        )

        columns = []
        for row in result.result_rows:
            name, col_type, default_kind, default_expr, is_pk = row
            is_nullable = col_type.startswith("Nullable(")

            default_value = None
            if default_kind and default_expr:
                default_value = default_expr

            columns.append(
                ColumnInfo(
                    name=name,
                    data_type=col_type,
                    is_nullable=is_nullable,
                    column_default=default_value,
                    is_primary_key=bool(is_pk),
                )
            )

        return columns
