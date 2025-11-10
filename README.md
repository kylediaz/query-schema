# Query Schema

Semantic search service for schemas.

Extracts schema information from PostgreSQL databases and search them using natural language queries.
Search is available through the API or an MCP.

## Quick Start

```bash
# Start dev environment
tilt up

# Add local Postgres server as a source
curl -X POST http://localhost:8080/sources \
  -H "Content-Type: application/json" \
  -d '{
    "type": "postgres",
    "name": "Local Test DB",
    "connection_string": "postgresql://postgres:postgres@localhost:5432/testdb"
  }'

# Add the MCP server to Claude
claude mcp add query-schema --transport http http://127.0.0.1:8000/mcp
```
