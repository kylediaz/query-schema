"""OpenAPI specification extraction service."""

from typing import Any

import httpx

from api.services.documents import EndpointDocument, IndexableDocument
from api.services.extractors.base import SchemaExtractor
from api.services.models import EndpointInfo, ParameterInfo


class OpenAPIExtractor(SchemaExtractor):
    """Extracts endpoint information from OpenAPI specifications."""

    def __init__(self, spec: dict[str, Any]):
        self.spec = spec
        self.openapi_version = spec.get("openapi", spec.get("swagger", "unknown"))

    @classmethod
    def required_config_fields(cls) -> list[str]:
        return []  # Either 'url' or 'spec' is required, validated in from_config

    @classmethod
    def from_config(cls, config: dict[str, Any]) -> "OpenAPIExtractor":
        if "url" in config:
            return cls.from_url(config["url"])
        elif "spec" in config:
            return cls.from_spec(config["spec"])
        else:
            raise ValueError("OpenAPI config must include 'url' or 'spec'")

    @classmethod
    def from_url(cls, url: str) -> "OpenAPIExtractor":
        """Load an OpenAPI spec from a URL."""
        response = httpx.get(url, timeout=30.0, follow_redirects=True)
        response.raise_for_status()
        spec = response.json()
        return cls(spec)

    @classmethod
    def from_spec(cls, spec: dict[str, Any]) -> "OpenAPIExtractor":
        """Create extractor from an inline spec."""
        return cls(spec)

    def test_connection(self) -> bool:
        return bool(self.spec.get("paths"))

    def extract(self) -> list[IndexableDocument]:
        """Extract endpoints and return as IndexableDocuments.

        Note: source_id and source_name must be set by the caller via EndpointDocument.from_endpoint_info()
        """
        raise NotImplementedError("Use extract_endpoints() and convert with EndpointDocument.from_endpoint_info()")

    def extract_endpoints(self) -> list[EndpointInfo]:
        """Extract all endpoints from the OpenAPI spec."""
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

    def extract_to_documents(self, source_id: str, source_name: str) -> list[EndpointDocument]:
        """Extract endpoints and convert to EndpointDocuments."""
        endpoints = self.extract_endpoints()
        return [
            EndpointDocument.from_endpoint_info(endpoint, source_id, source_name)
            for endpoint in endpoints
        ]

    def _extract_endpoint(
        self,
        path: str,
        method: str,
        operation: dict[str, Any],
        path_item: dict[str, Any],
    ) -> EndpointInfo:
        """Extract information for a single endpoint."""
        path_params = path_item.get("parameters", [])
        op_params = operation.get("parameters", [])
        all_params = path_params + op_params

        parameters = [self._extract_parameter(p) for p in all_params if isinstance(p, dict)]

        request_body_schema = None
        if "requestBody" in operation:
            request_body_schema = self._extract_request_body(operation["requestBody"])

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

        if content:
            first_content = next(iter(content.values()))
            schema = first_content.get("schema", {})
            return self._schema_to_string(schema)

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
            part = part.replace("~1", "/").replace("~0", "~")
            if isinstance(current, dict) and part in current:
                current = current[part]
            else:
                return {}

        return current if isinstance(current, dict) else {}
