# Query Schema

Semantic search service for schemas.

![Claude using the schema-search MCP tool](docs/claude.png)

Extracts and indexes tables and columns from a PostgreSQL databases and search them using natural language queries.

This can be extended to add other sources such as other databases, or OpenAPI/GraphQL specs.

Search is available through the API or an MCP.

## Quick Start

Required: [uv](https://docs.astral.sh/uv/), [Tilt](https://tilt.dev), Docker.

```bash
# Create a .env file with your Chroma Cloud and OpenAI credentials.
cat .env.template | nvim .env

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
# You can see the indexed tables in the Chroma dashboard

# Add the MCP server to Claude
claude mcp add query-schema --transport http http://127.0.0.1:8000/mcp
```

Now, your agent can search your Schemas!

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

## Evals

BIRD and Spider are text-to-sql benchmarks from Yale and the NIPS conference respectively. They measure how good an AI is at finding and composing SQL queries given a database. This relatively simple RAG setup achieves 97%+ Recall@10 on these datasets.
