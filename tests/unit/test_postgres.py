"""Unit tests for PostgreSQL schema extraction."""

import pytest

from api.services.extractors.postgres import PostgresExtractor


class TestPostgresExtractor:
    """Unit tests for PostgreSQL extractor."""

    def test_from_config(self):
        """Test creating extractor from config."""
        config = {"connection_string": "postgresql://user:pass@localhost:5432/db"}
        extractor = PostgresExtractor.from_config(config)
        assert extractor.connection_string == "postgresql://user:pass@localhost:5432/db"

    def test_from_config_missing_connection_string(self):
        """Test that from_config raises error for missing connection_string."""
        with pytest.raises(ValueError, match="Missing required config fields"):
            PostgresExtractor.from_config({})

    def test_from_config_invalid_connection_string(self):
        """Test that from_config validates connection string format."""
        with pytest.raises(ValueError, match="Invalid PostgreSQL connection string"):
            PostgresExtractor.from_config({"connection_string": "mysql://localhost"})

    def test_required_config_fields(self):
        """Test required config fields."""
        assert PostgresExtractor.required_config_fields() == ["connection_string"]

    def test_connection_failure_invalid_host(self):
        """Test failed database connection with invalid host."""
        extractor = PostgresExtractor("postgresql://invalid:invalid@localhost:9999/invalid")
        assert extractor.test_connection() is False


@pytest.mark.integration
@pytest.mark.usefixtures("wait_for_services")
class TestPostgresExtractorIntegration:
    """Integration tests for PostgreSQL extractor (requires running database)."""

    def test_connection_success(self, postgres_connection_string: str):
        """Test successful database connection."""
        extractor = PostgresExtractor(postgres_connection_string)
        assert extractor.test_connection() is True

    def test_extract_tables(self, postgres_connection_string: str):
        """Test schema extraction."""
        extractor = PostgresExtractor(postgres_connection_string)
        tables = extractor.extract_tables()

        assert isinstance(tables, list)
        assert len(tables) > 0

        table = tables[0]
        assert hasattr(table, "schema_name")
        assert hasattr(table, "table_name")
        assert hasattr(table, "columns")
        assert hasattr(table, "primary_keys")
        assert hasattr(table, "foreign_keys")

        if table.columns:
            col = table.columns[0]
            assert hasattr(col, "name")
            assert hasattr(col, "data_type")
            assert hasattr(col, "is_nullable")

    def test_extract_specific_schemas(self, postgres_connection_string: str):
        """Test that we get expected schemas from init.sql."""
        extractor = PostgresExtractor(postgres_connection_string)
        tables = extractor.extract_tables()

        schemas = {table.schema_name for table in tables}
        expected_schemas = {"ecommerce", "analytics", "auth"}
        assert expected_schemas.issubset(schemas)

        table_names = {(table.schema_name, table.table_name) for table in tables}
        assert ("ecommerce", "products") in table_names
        assert ("ecommerce", "customers") in table_names
        assert ("auth", "users") in table_names
        assert ("analytics", "events") in table_names

    def test_text_description_generation(self, postgres_connection_string: str):
        """Test that text descriptions are generated correctly."""
        extractor = PostgresExtractor(postgres_connection_string)
        tables = extractor.extract_tables()

        products_table = next(
            (t for t in tables if t.schema_name == "ecommerce" and t.table_name == "products"),
            None,
        )

        assert products_table is not None

        description = products_table.schema_description()

        assert isinstance(description, str)
        assert "ecommerce.products" in description
        assert "Columns:" in description
        assert "id" in description.lower()
        assert "name" in description.lower()

    def test_primary_key_detection(self, postgres_connection_string: str):
        """Test that primary keys are detected correctly."""
        extractor = PostgresExtractor(postgres_connection_string)
        tables = extractor.extract_tables()

        products_table = next(
            (t for t in tables if t.schema_name == "ecommerce" and t.table_name == "products"),
            None,
        )

        assert products_table is not None
        assert "id" in products_table.primary_keys

        id_column = next((c for c in products_table.columns if c.name == "id"), None)
        assert id_column is not None
        assert id_column.is_primary_key is True

    def test_foreign_key_detection(self, postgres_connection_string: str):
        """Test that foreign keys are detected correctly."""
        extractor = PostgresExtractor(postgres_connection_string)
        tables = extractor.extract_tables()

        orders_table = next(
            (t for t in tables if t.schema_name == "ecommerce" and t.table_name == "orders"),
            None,
        )

        assert orders_table is not None
        assert len(orders_table.foreign_keys) > 0

        customer_fk = next(
            (fk for fk in orders_table.foreign_keys if fk["column_name"] == "customer_id"),
            None,
        )

        assert customer_fk is not None
        assert customer_fk["foreign_table_name"] == "customers"
