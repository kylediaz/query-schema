# Query Schema

Semantic search service for schemas.

![Claude using the schema-search MCP tool](docs/claude.png)

Extracts and indexes tables and columns from a PostgreSQL databases and search them using natural language queries.

Search is available through the API or an MCP.

## Quick Start

Create a [.env](.env.template) file with your Chroma Cloud and OpenAI credentials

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

## Project

```text
query-schema/
├── src/
│   ├── api/               # FastAPI app
│   ├── evals/             # TARGET benchmark evaluation tools
│   └── mcp/               # MCP server
├── tests/                 # run with `make test`
└── Makefile               # Common commands
```
