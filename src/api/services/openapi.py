"""OpenAPI specification extraction service."""

from dataclasses import dataclass
from typing import Any

import httpx


@dataclass
class ParameterInfo:
    name: str
    location: str  # query, path, header, cookie
    type: str
    required: bool = False
    description: str | None = None


@dataclass
class EndpointInfo:
    path: str
    method: str
    summary: str | None
    description: str | None
    operation_id: str | None
    parameters: list[ParameterInfo]
    request_body_schema: str | None
    response_schemas: dict[str, str]
    tags: list[str]


class OpenAPIExtractor:
    """Extracts endpoint information from OpenAPI specifications."""

    def __init__(self, spec: dict[str, Any]):
        """Initialize the extractor with an OpenAPI spec.

        Args:
            spec: Parsed OpenAPI specification as a dictionary
        """
        self.spec = spec
        self.openapi_version = spec.get("openapi", spec.get("swagger", "unknown"))

    @classmethod
    def from_url(cls, url: str) -> "OpenAPIExtractor":
        """Load an OpenAPI spec from a URL.

        Args:
            url: URL to fetch the OpenAPI spec from

        Returns:
            OpenAPIExtractor instance

        Raises:
            httpx.HTTPError: If the request fails
            ValueError: If the response is not valid JSON
        """
        response = httpx.get(url, timeout=30.0, follow_redirects=True)
        response.raise_for_status()
        spec = response.json()
        return cls(spec)

    @classmethod
    def from_spec(cls, spec: dict[str, Any]) -> "OpenAPIExtractor":
        """Create extractor from an inline spec.

        Args:
            spec: OpenAPI specification as a dictionary

        Returns:
            OpenAPIExtractor instance
        """
        return cls(spec)

    def extract_endpoints(self) -> list[EndpointInfo]:
        """Extract all endpoints from the OpenAPI spec.

        Returns:
            List of endpoint information objects
        """
        endpoints = []
        paths = self.spec.get("paths", {})

        for path, path_item in paths.items():
            if not isinstance(path_item, dict):
                continue

            for method in ["get", "post", "put", "patch", "delete", "head", "options", "trace"]:
                if method not in path_item:
                    continue

                operation = path_item[method]
                if not isinstance(operation, dict):
                    continue

                endpoint = self._extract_endpoint(path, method, operation, path_item)
                endpoints.append(endpoint)

        return endpoints

    def _extract_endpoint(
        self,
        path: str,
        method: str,
        operation: dict[str, Any],
        path_item: dict[str, Any],
    ) -> EndpointInfo:
        """Extract information for a single endpoint."""
        # Combine path-level and operation-level parameters
        path_params = path_item.get("parameters", [])
        op_params = operation.get("parameters", [])
        all_params = path_params + op_params

        parameters = [self._extract_parameter(p) for p in all_params if isinstance(p, dict)]

        # Extract request body schema
        request_body_schema = None
        if "requestBody" in operation:
            request_body_schema = self._extract_request_body(operation["requestBody"])

        # Extract response schemas
        response_schemas = {}
        for status_code, response in operation.get("responses", {}).items():
            if isinstance(response, dict):
                schema_str = self._extract_response_schema(response)
                if schema_str:
                    response_schemas[str(status_code)] = schema_str

        return EndpointInfo(
            path=path,
            method=method.upper(),
            summary=operation.get("summary"),
            description=operation.get("description"),
            operation_id=operation.get("operationId"),
            parameters=parameters,
            request_body_schema=request_body_schema,
            response_schemas=response_schemas,
            tags=operation.get("tags", []),
        )

    def _extract_parameter(self, param: dict[str, Any]) -> ParameterInfo:
        """Extract parameter information."""
        # Handle $ref
        if "$ref" in param:
            param = self._resolve_ref(param["$ref"])

        param_type = "string"
        schema = param.get("schema", {})
        if isinstance(schema, dict):
            param_type = schema.get("type", "string")
            if param_type == "array" and "items" in schema:
                items_type = schema["items"].get("type", "any")
                param_type = f"array[{items_type}]"

        return ParameterInfo(
            name=param.get("name", "unknown"),
            location=param.get("in", "query"),
            type=param_type,
            required=param.get("required", False),
            description=param.get("description"),
        )

    def _extract_request_body(self, request_body: dict[str, Any]) -> str | None:
        """Extract request body schema as a string description."""
        if "$ref" in request_body:
            request_body = self._resolve_ref(request_body["$ref"])

        content = request_body.get("content", {})
        for media_type in ["application/json", "application/xml", "text/plain"]:
            if media_type in content:
                schema = content[media_type].get("schema", {})
                return self._schema_to_string(schema)

        # Try first available content type
        if content:
            first_content = next(iter(content.values()))
            schema = first_content.get("schema", {})
            return self._schema_to_string(schema)

        return None

    def _extract_response_schema(self, response: dict[str, Any]) -> str | None:
        """Extract response schema as a string description."""
        if "$ref" in response:
            response = self._resolve_ref(response["$ref"])

        content = response.get("content", {})
        for media_type in ["application/json", "application/xml", "text/plain"]:
            if media_type in content:
                schema = content[media_type].get("schema", {})
                return self._schema_to_string(schema)

        # Try first available content type
        if content:
            first_content = next(iter(content.values()))
            schema = first_content.get("schema", {})
            return self._schema_to_string(schema)

        # Return description if no schema
        return response.get("description")

    def _schema_to_string(self, schema: dict[str, Any], depth: int = 0) -> str:
        """Convert a JSON schema to a readable string representation."""
        if not schema:
            return "any"

        if "$ref" in schema:
            schema = self._resolve_ref(schema["$ref"])

        schema_type = schema.get("type", "object")

        if schema_type == "array":
            items = schema.get("items", {})
            items_str = self._schema_to_string(items, depth + 1)
            return f"array[{items_str}]"

        if schema_type == "object":
            properties = schema.get("properties", {})
            required = set(schema.get("required", []))

            if not properties:
                return "object"

            if depth > 1:
                # Avoid deep nesting
                prop_names = list(properties.keys())[:5]
                if len(properties) > 5:
                    return f"object({', '.join(prop_names)}, ...)"
                return f"object({', '.join(prop_names)})"

            parts = []
            for name, prop in list(properties.items())[:10]:
                prop_type = self._schema_to_string(prop, depth + 1)
                req_marker = "*" if name in required else ""
                parts.append(f"{name}{req_marker}: {prop_type}")

            if len(properties) > 10:
                parts.append("...")

            return "{" + ", ".join(parts) + "}"

        # Primitive types
        if "enum" in schema:
            enum_values = schema["enum"][:5]
            enum_str = " | ".join(repr(v) for v in enum_values)
            if len(schema["enum"]) > 5:
                enum_str += " | ..."
            return enum_str

        return schema_type

    def _resolve_ref(self, ref: str) -> dict[str, Any]:
        """Resolve a JSON reference to its target."""
        if not ref.startswith("#/"):
            return {}

        parts = ref[2:].split("/")
        current = self.spec

        for part in parts:
            # Handle URL-encoded characters
            part = part.replace("~1", "/").replace("~0", "~")
            if isinstance(current, dict) and part in current:
                current = current[part]
            else:
                return {}

        return current if isinstance(current, dict) else {}

    def test_connection(self) -> bool:
        """Test if the spec is valid.

        Returns:
            True if spec has paths, False otherwise
        """
        return bool(self.spec.get("paths"))
