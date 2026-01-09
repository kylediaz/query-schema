"""Unit tests for Trino schema extraction."""

from unittest.mock import MagicMock, patch

import pytest

from api.services.extractors.trino import TrinoExtractor
from api.services.models import ColumnInfo, TableInfo


class TestTrinoExtractor:
    """Tests for Trino schema extraction service."""

    @pytest.fixture
    def extractor(self) -> TrinoExtractor:
        """Create a test extractor instance."""
        return TrinoExtractor(
            host="localhost",
            port=8085,
            user="test_user",
            catalog="test_catalog",
            password="test_password",
        )

    @pytest.fixture
    def extractor_no_password(self) -> TrinoExtractor:
        """Create a test extractor instance without password."""
        return TrinoExtractor(
            host="localhost",
            port=8085,
            user="test_user",
            catalog="test_catalog",
        )

    def test_init(self, extractor: TrinoExtractor):
        """Test extractor initialization."""
        assert extractor.host == "localhost"
        assert extractor.port == 8085
        assert extractor.user == "test_user"
        assert extractor.catalog == "test_catalog"
        assert extractor.password == "test_password"

    def test_init_without_password(self, extractor_no_password: TrinoExtractor):
        """Test extractor initialization without password."""
        assert extractor_no_password.password is None

    def test_from_config(self):
        """Test creating extractor from config."""
        config = {
            "host": "trino.example.com",
            "port": 8080,
            "user": "analyst",
            "catalog": "hive",
            "password": "secret",
        }
        extractor = TrinoExtractor.from_config(config)
        assert extractor.host == "trino.example.com"
        assert extractor.port == 8080
        assert extractor.user == "analyst"
        assert extractor.catalog == "hive"
        assert extractor.password == "secret"

    def test_from_config_missing_fields(self):
        """Test that from_config raises error for missing required fields."""
        with pytest.raises(ValueError, match="Missing required config fields"):
            TrinoExtractor.from_config({"host": "localhost"})

    def test_required_config_fields(self):
        """Test required config fields."""
        assert set(TrinoExtractor.required_config_fields()) == {
            "host",
            "port",
            "user",
            "catalog",
        }

    @patch("api.services.extractors.trino.trino.dbapi.connect")
    def test_get_connection_with_password(self, mock_connect, extractor: TrinoExtractor):
        """Test connection creation with password (basic auth)."""
        extractor._get_connection()

        mock_connect.assert_called_once()
        call_kwargs = mock_connect.call_args.kwargs
        assert call_kwargs["host"] == "localhost"
        assert call_kwargs["port"] == 8085
        assert call_kwargs["user"] == "test_user"
        assert call_kwargs["catalog"] == "test_catalog"
        assert call_kwargs["auth"] is not None

    @patch("api.services.extractors.trino.trino.dbapi.connect")
    def test_get_connection_without_password(
        self, mock_connect, extractor_no_password: TrinoExtractor
    ):
        """Test connection creation without password."""
        extractor_no_password._get_connection()

        mock_connect.assert_called_once()
        call_kwargs = mock_connect.call_args.kwargs
        assert call_kwargs["auth"] is None

    @patch("api.services.extractors.trino.trino.dbapi.connect")
    def test_test_connection_success(self, mock_connect, extractor: TrinoExtractor):
        """Test successful connection test."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value = mock_cursor
        mock_cursor.fetchone.return_value = (1,)
        mock_connect.return_value = mock_conn

        result = extractor.test_connection()

        assert result is True
        mock_cursor.execute.assert_called_once_with("SELECT 1")
        mock_conn.close.assert_called_once()

    @patch("api.services.extractors.trino.trino.dbapi.connect")
    def test_test_connection_failure(self, mock_connect, extractor: TrinoExtractor):
        """Test connection test failure."""
        mock_connect.side_effect = Exception("Connection failed")

        result = extractor.test_connection()

        assert result is False

    @patch("api.services.extractors.trino.trino.dbapi.connect")
    def test_extract_tables(self, mock_connect, extractor: TrinoExtractor):
        """Test schema extraction."""
        mock_conn = MagicMock()
        mock_connect.return_value = mock_conn

        table_cursor = MagicMock()
        table_cursor.description = [("table_schema",), ("table_name",), ("table_type",)]
        table_cursor.fetchall.return_value = [("public", "users", "BASE TABLE")]

        column_cursor = MagicMock()
        column_cursor.description = [
            ("column_name",),
            ("data_type",),
            ("is_nullable",),
            ("column_default",),
        ]
        column_cursor.fetchall.return_value = [
            ("id", "bigint", "YES", None),
            ("name", "varchar", "NO", None),
        ]

        mock_conn.cursor.side_effect = [table_cursor, column_cursor]

        tables = extractor.extract_tables()

        assert len(tables) == 1
        assert tables[0].schema_name == "public"
        assert tables[0].table_name == "users"
        assert tables[0].table_type == "BASE TABLE"
        assert len(tables[0].columns) == 2
        mock_conn.close.assert_called_once()

    @patch("api.services.extractors.trino.trino.dbapi.connect")
    def test_extract_tables_multiple(self, mock_connect, extractor: TrinoExtractor):
        """Test schema extraction with multiple tables."""
        mock_conn = MagicMock()
        mock_connect.return_value = mock_conn

        table_cursor = MagicMock()
        table_cursor.description = [("table_schema",), ("table_name",), ("table_type",)]
        table_cursor.fetchall.return_value = [
            ("public", "users", "BASE TABLE"),
            ("public", "orders", "BASE TABLE"),
        ]

        column_cursor_1 = MagicMock()
        column_cursor_1.description = [
            ("column_name",),
            ("data_type",),
            ("is_nullable",),
            ("column_default",),
        ]
        column_cursor_1.fetchall.return_value = [("id", "bigint", "YES", None)]

        column_cursor_2 = MagicMock()
        column_cursor_2.description = [
            ("column_name",),
            ("data_type",),
            ("is_nullable",),
            ("column_default",),
        ]
        column_cursor_2.fetchall.return_value = [("order_id", "bigint", "YES", None)]

        mock_conn.cursor.side_effect = [table_cursor, column_cursor_1, column_cursor_2]

        tables = extractor.extract_tables()

        assert len(tables) == 2
        assert tables[0].table_name == "users"
        assert tables[1].table_name == "orders"

    @patch("api.services.extractors.trino.trino.dbapi.connect")
    def test_get_columns(self, mock_connect, extractor: TrinoExtractor):
        """Test column extraction for a table."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn

        mock_cursor.description = [
            ("column_name",),
            ("data_type",),
            ("is_nullable",),
            ("column_default",),
        ]
        mock_cursor.fetchall.return_value = [
            ("id", "bigint", "NO", None),
            ("name", "varchar(255)", "YES", "'unnamed'"),
            ("created_at", "timestamp", "YES", None),
        ]

        columns = extractor._get_columns(mock_conn, "public", "users")

        assert len(columns) == 3

        assert columns[0].name == "id"
        assert columns[0].data_type == "bigint"
        assert columns[0].is_nullable is False
        assert columns[0].column_default is None

        assert columns[1].name == "name"
        assert columns[1].data_type == "varchar(255)"
        assert columns[1].is_nullable is True
        assert columns[1].column_default == "'unnamed'"

        assert columns[2].name == "created_at"
        assert columns[2].data_type == "timestamp"


class TestTableInfo:
    """Tests for TableInfo dataclass."""

    def test_schema_description(self):
        """Test schema_description output."""
        table = TableInfo(
            schema_name="public",
            table_name="users",
            table_type="BASE TABLE",
            columns=[
                ColumnInfo(
                    name="id",
                    data_type="bigint",
                    is_nullable=False,
                    column_default=None,
                    is_primary_key=True,
                ),
                ColumnInfo(
                    name="email",
                    data_type="varchar",
                    is_nullable=False,
                    column_default=None,
                ),
            ],
            primary_keys=["id"],
            foreign_keys=[],
        )

        desc = table.schema_description()

        assert "Table: public.users" in desc
        assert "Type: BASE TABLE" in desc
        assert "id (bigint) not null [PRIMARY KEY]" in desc
        assert "email (varchar) not null" in desc
        assert "Primary Key: id" in desc

    def test_schema_description_with_foreign_keys(self):
        """Test schema_description with foreign keys."""
        table = TableInfo(
            schema_name="public",
            table_name="orders",
            table_type="BASE TABLE",
            columns=[
                ColumnInfo(name="id", data_type="bigint", is_nullable=False, column_default=None),
                ColumnInfo(
                    name="user_id", data_type="bigint", is_nullable=False, column_default=None
                ),
            ],
            primary_keys=[],
            foreign_keys=[
                {
                    "column_name": "user_id",
                    "foreign_table_schema": "public",
                    "foreign_table_name": "users",
                    "foreign_column_name": "id",
                }
            ],
        )

        desc = table.schema_description()

        assert "Foreign Keys:" in desc
        assert "user_id -> public.users.id" in desc

    def test_schema_description_with_defaults(self):
        """Test schema_description with column defaults."""
        table = TableInfo(
            schema_name="public",
            table_name="settings",
            table_type="BASE TABLE",
            columns=[
                ColumnInfo(
                    name="enabled",
                    data_type="boolean",
                    is_nullable=False,
                    column_default="true",
                ),
            ],
            primary_keys=[],
            foreign_keys=[],
        )

        desc = table.schema_description()

        assert "default: true" in desc
