"""Unit tests for PostgreSQL schema extraction."""

import pytest

from api.services.postgres import PostgresSchemaExtractor


@pytest.mark.usefixtures("wait_for_services")
class TestPostgresSchemaExtractor:
    """Tests for PostgreSQL schema extraction service."""

    def test_connection_success(self, postgres_connection_string: str):
        """Test successful database connection."""
        extractor = PostgresSchemaExtractor(postgres_connection_string)
        assert extractor.test_connection() is True

    def test_connection_failure(self):
        """Test failed database connection."""
        extractor = PostgresSchemaExtractor(
            "postgresql://invalid:invalid@localhost:9999/invalid"
        )
        assert extractor.test_connection() is False

    def test_extract_schemas(self, postgres_connection_string: str):
        """Test schema extraction."""
        extractor = PostgresSchemaExtractor(postgres_connection_string)
        tables = extractor.extract_schemas()

        assert isinstance(tables, list)
        assert len(tables) > 0

        # Check structure of first table
        table = tables[0]
        assert hasattr(table, "schema_name")
        assert hasattr(table, "table_name")
        assert hasattr(table, "columns")
        assert hasattr(table, "primary_keys")
        assert hasattr(table, "foreign_keys")

        # Verify columns have required fields
        if table.columns:
            col = table.columns[0]
            assert hasattr(col, "name")
            assert hasattr(col, "data_type")
            assert hasattr(col, "is_nullable")

    def test_extract_specific_schemas(self, postgres_connection_string: str):
        """Test that we get expected schemas from init.sql."""
        extractor = PostgresSchemaExtractor(postgres_connection_string)
        tables = extractor.extract_schemas()

        # Get all schema names
        schemas = {table.schema_name for table in tables}

        # Should have the schemas we created in init.sql
        expected_schemas = {"ecommerce", "analytics", "auth"}
        assert expected_schemas.issubset(schemas)

        # Check for specific tables
        table_names = {
            (table.schema_name, table.table_name) for table in tables
        }

        # Verify some key tables exist
        assert ("ecommerce", "products") in table_names
        assert ("ecommerce", "customers") in table_names
        assert ("auth", "users") in table_names
        assert ("analytics", "events") in table_names

    def test_text_description_generation(self, postgres_connection_string: str):
        """Test that text descriptions are generated correctly."""
        extractor = PostgresSchemaExtractor(postgres_connection_string)
        tables = extractor.extract_schemas()

        # Find a specific table
        products_table = next(
            (
                t
                for t in tables
                if t.schema_name == "ecommerce" and t.table_name == "products"
            ),
            None,
        )

        assert products_table is not None

        # Generate description
        description = products_table.to_text_description()

        assert isinstance(description, str)
        assert "ecommerce.products" in description
        assert "Columns:" in description

        # Should mention some columns
        assert "id" in description.lower()
        assert "name" in description.lower()

    def test_primary_key_detection(self, postgres_connection_string: str):
        """Test that primary keys are detected correctly."""
        extractor = PostgresSchemaExtractor(postgres_connection_string)
        tables = extractor.extract_schemas()

        # Find products table
        products_table = next(
            (
                t
                for t in tables
                if t.schema_name == "ecommerce" and t.table_name == "products"
            ),
            None,
        )

        assert products_table is not None
        assert "id" in products_table.primary_keys

        # Verify the column is marked as primary key
        id_column = next((c for c in products_table.columns if c.name == "id"), None)
        assert id_column is not None
        assert id_column.is_primary_key is True

    def test_foreign_key_detection(self, postgres_connection_string: str):
        """Test that foreign keys are detected correctly."""
        extractor = PostgresSchemaExtractor(postgres_connection_string)
        tables = extractor.extract_schemas()

        # Find orders table which has a foreign key to customers
        orders_table = next(
            (
                t
                for t in tables
                if t.schema_name == "ecommerce" and t.table_name == "orders"
            ),
            None,
        )

        assert orders_table is not None
        assert len(orders_table.foreign_keys) > 0

        # Check that customer_id foreign key exists
        customer_fk = next(
            (fk for fk in orders_table.foreign_keys if fk["column_name"] == "customer_id"),
            None,
        )

        assert customer_fk is not None
        assert customer_fk["foreign_table_name"] == "customers"

