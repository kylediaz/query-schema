"""Unit tests for OpenAPI specification extraction."""

import pytest

from api.services.extractors.openapi import OpenAPIExtractor


class TestOpenAPIExtractor:
    """Tests for OpenAPI extraction service."""

    @pytest.fixture
    def simple_spec(self) -> dict:
        """A simple OpenAPI 3.0 spec for testing."""
        return {
            "openapi": "3.0.0",
            "info": {"title": "Test API", "version": "1.0.0"},
            "paths": {
                "/users": {
                    "get": {
                        "summary": "List users",
                        "description": "Returns a list of all users",
                        "operationId": "listUsers",
                        "tags": ["users"],
                        "parameters": [
                            {
                                "name": "limit",
                                "in": "query",
                                "schema": {"type": "integer"},
                                "description": "Max number of results",
                            }
                        ],
                        "responses": {
                            "200": {
                                "description": "Success",
                                "content": {
                                    "application/json": {
                                        "schema": {
                                            "type": "array",
                                            "items": {"$ref": "#/components/schemas/User"},
                                        }
                                    }
                                },
                            }
                        },
                    },
                    "post": {
                        "summary": "Create user",
                        "operationId": "createUser",
                        "tags": ["users"],
                        "requestBody": {
                            "content": {
                                "application/json": {
                                    "schema": {"$ref": "#/components/schemas/User"}
                                }
                            }
                        },
                        "responses": {"201": {"description": "Created"}},
                    },
                },
                "/users/{id}": {
                    "parameters": [
                        {
                            "name": "id",
                            "in": "path",
                            "required": True,
                            "schema": {"type": "string"},
                        }
                    ],
                    "get": {
                        "summary": "Get user by ID",
                        "operationId": "getUser",
                        "responses": {"200": {"description": "Success"}},
                    },
                    "delete": {
                        "summary": "Delete user",
                        "operationId": "deleteUser",
                        "responses": {"204": {"description": "Deleted"}},
                    },
                },
            },
            "components": {
                "schemas": {
                    "User": {
                        "type": "object",
                        "required": ["name", "email"],
                        "properties": {
                            "id": {"type": "string"},
                            "name": {"type": "string"},
                            "email": {"type": "string"},
                        },
                    }
                }
            },
        }

    def test_from_spec(self, simple_spec: dict):
        """Test creating extractor from inline spec."""
        extractor = OpenAPIExtractor.from_spec(simple_spec)
        assert extractor.spec == simple_spec
        assert extractor.openapi_version == "3.0.0"

    def test_from_config_with_spec(self, simple_spec: dict):
        """Test creating extractor from config with spec."""
        extractor = OpenAPIExtractor.from_config({"spec": simple_spec})
        assert extractor.spec == simple_spec

    def test_from_config_missing_url_and_spec(self):
        """Test that from_config raises error when missing url and spec."""
        with pytest.raises(ValueError, match="must include 'url' or 'spec'"):
            OpenAPIExtractor.from_config({})

    def test_test_connection_valid(self, simple_spec: dict):
        """Test connection check with valid spec."""
        extractor = OpenAPIExtractor.from_spec(simple_spec)
        assert extractor.test_connection() is True

    def test_test_connection_invalid(self):
        """Test connection check with empty spec."""
        extractor = OpenAPIExtractor.from_spec({})
        assert extractor.test_connection() is False

    def test_extract_endpoints(self, simple_spec: dict):
        """Test endpoint extraction."""
        extractor = OpenAPIExtractor.from_spec(simple_spec)
        endpoints = extractor.extract_endpoints()

        assert len(endpoints) == 4

        paths = {(ep.path, ep.method) for ep in endpoints}
        assert ("/users", "GET") in paths
        assert ("/users", "POST") in paths
        assert ("/users/{id}", "GET") in paths
        assert ("/users/{id}", "DELETE") in paths

    def test_endpoint_metadata(self, simple_spec: dict):
        """Test that endpoint metadata is extracted correctly."""
        extractor = OpenAPIExtractor.from_spec(simple_spec)
        endpoints = extractor.extract_endpoints()

        list_users = next(ep for ep in endpoints if ep.operation_id == "listUsers")

        assert list_users.path == "/users"
        assert list_users.method == "GET"
        assert list_users.summary == "List users"
        assert list_users.description == "Returns a list of all users"
        assert list_users.tags == ["users"]

    def test_parameters_extraction(self, simple_spec: dict):
        """Test that parameters are extracted correctly."""
        extractor = OpenAPIExtractor.from_spec(simple_spec)
        endpoints = extractor.extract_endpoints()

        list_users = next(ep for ep in endpoints if ep.operation_id == "listUsers")

        assert len(list_users.parameters) == 1
        param = list_users.parameters[0]
        assert param.name == "limit"
        assert param.location == "query"
        assert param.type == "integer"
        assert param.description == "Max number of results"

    def test_path_level_parameters(self, simple_spec: dict):
        """Test that path-level parameters are inherited."""
        extractor = OpenAPIExtractor.from_spec(simple_spec)
        endpoints = extractor.extract_endpoints()

        get_user = next(ep for ep in endpoints if ep.operation_id == "getUser")

        assert len(get_user.parameters) == 1
        param = get_user.parameters[0]
        assert param.name == "id"
        assert param.location == "path"
        assert param.required is True

    def test_request_body_extraction(self, simple_spec: dict):
        """Test that request body schema is extracted."""
        extractor = OpenAPIExtractor.from_spec(simple_spec)
        endpoints = extractor.extract_endpoints()

        create_user = next(ep for ep in endpoints if ep.operation_id == "createUser")

        assert create_user.request_body_schema is not None
        assert "name" in create_user.request_body_schema
        assert "email" in create_user.request_body_schema

    def test_response_schema_extraction(self, simple_spec: dict):
        """Test that response schemas are extracted."""
        extractor = OpenAPIExtractor.from_spec(simple_spec)
        endpoints = extractor.extract_endpoints()

        list_users = next(ep for ep in endpoints if ep.operation_id == "listUsers")

        assert "200" in list_users.response_schemas

    def test_empty_paths(self):
        """Test handling of spec with no paths."""
        spec = {"openapi": "3.0.0", "paths": {}}
        extractor = OpenAPIExtractor.from_spec(spec)
        endpoints = extractor.extract_endpoints()

        assert endpoints == []

    def test_schema_to_string_primitives(self):
        """Test schema string conversion for primitive types."""
        extractor = OpenAPIExtractor.from_spec({"paths": {}})

        assert extractor._schema_to_string({"type": "string"}) == "string"
        assert extractor._schema_to_string({"type": "integer"}) == "integer"
        assert extractor._schema_to_string({"type": "boolean"}) == "boolean"

    def test_schema_to_string_array(self):
        """Test schema string conversion for arrays."""
        extractor = OpenAPIExtractor.from_spec({"paths": {}})

        schema = {"type": "array", "items": {"type": "string"}}
        assert extractor._schema_to_string(schema) == "array[string]"

    def test_schema_to_string_enum(self):
        """Test schema string conversion for enums."""
        extractor = OpenAPIExtractor.from_spec({"paths": {}})

        schema = {"type": "string", "enum": ["active", "inactive"]}
        result = extractor._schema_to_string(schema)
        assert "'active'" in result
        assert "'inactive'" in result

    def test_schema_to_string_object(self):
        """Test schema string conversion for objects."""
        extractor = OpenAPIExtractor.from_spec({"paths": {}})

        schema = {
            "type": "object",
            "required": ["name"],
            "properties": {
                "name": {"type": "string"},
                "age": {"type": "integer"},
            },
        }
        result = extractor._schema_to_string(schema)
        assert "name*" in result  # Required field marker
        assert "age" in result
