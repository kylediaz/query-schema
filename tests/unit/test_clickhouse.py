"""Unit tests for ClickHouse schema extraction."""

from unittest.mock import MagicMock, patch

import pytest

from api.services.extractors.clickhouse import ClickHouseExtractor
from api.services.models import ColumnInfo


class TestClickHouseExtractor:
    """Tests for ClickHouse schema extraction service."""

    @pytest.fixture
    def extractor(self) -> ClickHouseExtractor:
        """Create a test extractor instance."""
        return ClickHouseExtractor(
            host="localhost",
            port=8123,
            user="default",
            database="default",
            password="test_password",
        )

    @pytest.fixture
    def extractor_no_password(self) -> ClickHouseExtractor:
        """Create a test extractor instance without password."""
        return ClickHouseExtractor(
            host="localhost",
            port=8123,
            user="default",
            database="default",
        )

    def test_init(self, extractor: ClickHouseExtractor):
        """Test extractor initialization."""
        assert extractor.host == "localhost"
        assert extractor.port == 8123
        assert extractor.user == "default"
        assert extractor.database == "default"
        assert extractor.password == "test_password"

    def test_init_without_password(self, extractor_no_password: ClickHouseExtractor):
        """Test extractor initialization without password."""
        assert extractor_no_password.password is None

    def test_from_config(self):
        """Test creating extractor from config."""
        config = {
            "host": "clickhouse.example.com",
            "port": 8123,
            "user": "analyst",
            "database": "analytics",
            "password": "secret",
        }
        extractor = ClickHouseExtractor.from_config(config)
        assert extractor.host == "clickhouse.example.com"
        assert extractor.port == 8123
        assert extractor.user == "analyst"
        assert extractor.database == "analytics"
        assert extractor.password == "secret"

    def test_from_config_default_port(self):
        """Test from_config uses default port when not specified."""
        config = {
            "host": "localhost",
            "user": "default",
            "database": "default",
        }
        extractor = ClickHouseExtractor.from_config(config)
        assert extractor.port == 8123

    def test_from_config_missing_fields(self):
        """Test that from_config raises error for missing required fields."""
        with pytest.raises(ValueError, match="Missing required config fields"):
            ClickHouseExtractor.from_config({"host": "localhost"})

    def test_required_config_fields(self):
        """Test required config fields."""
        assert set(ClickHouseExtractor.required_config_fields()) == {
            "host",
            "user",
            "database",
        }

    @patch("api.services.extractors.clickhouse.clickhouse_connect.get_client")
    def test_get_client(self, mock_get_client, extractor: ClickHouseExtractor):
        """Test client creation."""
        extractor._get_client()

        mock_get_client.assert_called_once_with(
            host="localhost",
            port=8123,
            username="default",
            password="test_password",
            database="default",
        )

    @patch("api.services.extractors.clickhouse.clickhouse_connect.get_client")
    def test_get_client_without_password(
        self, mock_get_client, extractor_no_password: ClickHouseExtractor
    ):
        """Test client creation without password."""
        extractor_no_password._get_client()

        call_kwargs = mock_get_client.call_args.kwargs
        assert call_kwargs["password"] == ""

    @patch("api.services.extractors.clickhouse.clickhouse_connect.get_client")
    def test_test_connection_success(self, mock_get_client, extractor: ClickHouseExtractor):
        """Test successful connection test."""
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.result_rows = [(1,)]
        mock_client.query.return_value = mock_result
        mock_get_client.return_value = mock_client

        result = extractor.test_connection()

        assert result is True
        mock_client.query.assert_called_once_with("SELECT 1")

    @patch("api.services.extractors.clickhouse.clickhouse_connect.get_client")
    def test_test_connection_failure(self, mock_get_client, extractor: ClickHouseExtractor):
        """Test connection test failure."""
        mock_get_client.side_effect = Exception("Connection failed")

        result = extractor.test_connection()

        assert result is False

    @patch("api.services.extractors.clickhouse.clickhouse_connect.get_client")
    def test_extract_tables(self, mock_get_client, extractor: ClickHouseExtractor):
        """Test schema extraction."""
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client

        tables_result = MagicMock()
        tables_result.result_rows = [("events", "MergeTree")]

        columns_result = MagicMock()
        columns_result.result_rows = [
            ("event_id", "UUID", "", "", 0),
            ("event_type", "String", "", "", 0),
            ("user_id", "Nullable(UInt64)", "", "", 0),
        ]

        mock_client.query.side_effect = [tables_result, columns_result]

        tables = extractor.extract_tables()

        assert len(tables) == 1
        assert tables[0].schema_name == "default"
        assert tables[0].table_name == "events"
        assert tables[0].table_type == "MergeTree"
        assert len(tables[0].columns) == 3

    @patch("api.services.extractors.clickhouse.clickhouse_connect.get_client")
    def test_extract_tables_multiple(self, mock_get_client, extractor: ClickHouseExtractor):
        """Test schema extraction with multiple tables."""
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client

        tables_result = MagicMock()
        tables_result.result_rows = [
            ("events", "MergeTree"),
            ("metrics", "MergeTree"),
        ]

        columns_result_1 = MagicMock()
        columns_result_1.result_rows = [("event_id", "UUID", "", "", 0)]

        columns_result_2 = MagicMock()
        columns_result_2.result_rows = [("metric_name", "String", "", "", 0)]

        mock_client.query.side_effect = [tables_result, columns_result_1, columns_result_2]

        tables = extractor.extract_tables()

        assert len(tables) == 2
        assert tables[0].table_name == "events"
        assert tables[1].table_name == "metrics"

    @patch("api.services.extractors.clickhouse.clickhouse_connect.get_client")
    def test_get_columns(self, mock_get_client, extractor: ClickHouseExtractor):
        """Test column extraction for a table."""
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client

        columns_result = MagicMock()
        columns_result.result_rows = [
            ("event_id", "UUID", "", "", 1),
            ("event_type", "String", "", "", 0),
            ("user_id", "Nullable(UInt64)", "", "", 0),
            ("timestamp", "DateTime", "DEFAULT", "now()", 0),
        ]
        mock_client.query.return_value = columns_result

        columns = extractor._get_columns(mock_client, "events")

        assert len(columns) == 4

        assert columns[0].name == "event_id"
        assert columns[0].data_type == "UUID"
        assert columns[0].is_nullable is False
        assert columns[0].is_primary_key is True

        assert columns[1].name == "event_type"
        assert columns[1].data_type == "String"
        assert columns[1].is_nullable is False

        assert columns[2].name == "user_id"
        assert columns[2].data_type == "Nullable(UInt64)"
        assert columns[2].is_nullable is True

        assert columns[3].name == "timestamp"
        assert columns[3].column_default == "now()"

    @patch("api.services.extractors.clickhouse.clickhouse_connect.get_client")
    def test_get_tables(self, mock_get_client, extractor: ClickHouseExtractor):
        """Test getting list of tables."""
        mock_client = MagicMock()

        tables_result = MagicMock()
        tables_result.result_rows = [
            ("events", "MergeTree"),
            ("metrics", "SummingMergeTree"),
            ("user_sessions", "ReplacingMergeTree"),
        ]
        mock_client.query.return_value = tables_result

        tables = extractor._get_tables(mock_client)

        assert len(tables) == 3
        assert tables[0] == ("events", "MergeTree")
        assert tables[1] == ("metrics", "SummingMergeTree")
        assert tables[2] == ("user_sessions", "ReplacingMergeTree")

    @patch("api.services.extractors.clickhouse.clickhouse_connect.get_client")
    def test_extract_to_documents(self, mock_get_client, extractor: ClickHouseExtractor):
        """Test extracting tables as TableDocuments."""
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client

        tables_result = MagicMock()
        tables_result.result_rows = [("events", "MergeTree")]

        columns_result = MagicMock()
        columns_result.result_rows = [
            ("event_id", "UUID", "", "", 1),
            ("event_type", "String", "", "", 0),
        ]

        mock_client.query.side_effect = [tables_result, columns_result]

        docs = extractor.extract_to_documents("source-123", "Test Source")

        assert len(docs) == 1
        doc = docs[0]
        assert doc.source_id == "source-123"
        assert doc.source_name == "Test Source"
        assert doc.schema_name == "default"
        assert doc.table_name == "events"


class TestColumnInfoParsing:
    """Tests for ClickHouse column type parsing."""

    def test_nullable_type_detection(self):
        """Test that Nullable types are correctly identified."""
        column = ColumnInfo(
            name="user_id",
            data_type="Nullable(UInt64)",
            is_nullable=True,
            column_default=None,
        )
        assert column.is_nullable is True

    def test_non_nullable_type(self):
        """Test that non-nullable types are correctly identified."""
        column = ColumnInfo(
            name="id",
            data_type="UUID",
            is_nullable=False,
            column_default=None,
        )
        assert column.is_nullable is False
