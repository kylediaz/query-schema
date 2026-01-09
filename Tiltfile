# Tiltfile for Query Schema local development

# Load docker-compose
docker_compose('./docker-compose.yaml')

# Wait for services to be healthy
dc_resource('postgres', labels=['databases'])
dc_resource('trino', labels=['databases'])
dc_resource('clickhouse', labels=['databases'])

# Build and run the API server
# Uses 'uv run' to execute in the uv-managed environment
local_resource(
    'api-server',
    serve_cmd='PYTHONPATH=src uv run uvicorn api.main:app --reload --host 0.0.0.0 --port 8080',
    deps=['src/api', 'src/query_schema'],
    labels=['api'],
    links=[
        link('http://localhost:8080/docs', 'API Docs (Swagger)'),
        link('http://localhost:8080', 'API Root'),
    ],
    resource_deps=['postgres'],
)

# Build and run the MCP server
local_resource(
    'mcp-server',
    serve_cmd='uv run python src/mcp/schema_search_server.py',
    deps=['src/mcp'],
    labels=['mcp'],
)

print("""
========================================
Query Schema Development Environment
========================================

Services:
  - PostgreSQL:    localhost:5432 (user: postgres, password: postgres, db: testdb)
  - Trino:         localhost:8085 (user: any, no password, catalog: memory)
  - ClickHouse:    localhost:8123 (user: default, password: clickhouse, db: default)
  - API Server:    http://localhost:8080
  - API Docs:      http://localhost:8080/docs
  - MCP Server:    Running on STDIO (for Claude Desktop integration)

Sample Data:
  - PostgreSQL:    ecommerce, analytics, auth schemas
  - Trino:         memory.ecommerce, memory.analytics, memory.warehouse schemas
  - ClickHouse:    events, metrics, user_sessions tables
""")

