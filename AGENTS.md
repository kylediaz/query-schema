# Query Schema - AI Agent Reference

Quick reference guide for AI agents working with the Query Schema codebase.

## Overview

Query Schema is a FastAPI service that enables semantic search over database schemas using OpenAI embeddings and ChromaDB. Users can connect PostgreSQL databases, automatically extract and index table schemas, then search using natural language queries.

## Architecture

```
FastAPI API (port 8080)
├── In-Memory Storage: Source metadata (not persisted)
├── PostgreSQL: Schema extraction via information_schema
└── ChromaDB Cloud: Vector storage with OpenAI embeddings (text-embedding-ada-002)
```

## Project Structure

```
query-schema/
├── src/
│   ├── query_schema/      # Shared library (models, schemas, HTTP client)
│   ├── api/               # FastAPI app
│   │   ├── routes/        # API endpoints
│   │   ├── services/      # Business logic (database, postgres, chromadb)
│   │   ├── utils/         # Utilities
│   │   ├── main.py        # Application entry point
│   │   └── config.py      # Settings management
│   ├── cli/               # TUI monitor (Textual-based)
│   ├── evals/             # TARGET benchmark evaluation tools
│   └── mcp/               # MCP server for Claude Desktop integration
├── tests/                 # Integration tests (pytest)
├── docker/                # Dockerfile + postgres init.sql
├── docker-compose.yaml    # PostgreSQL service
├── Tiltfile              # Development workflow
└── Makefile              # Common commands
```

## Technology Stack

- **API**: FastAPI 0.104+, Uvicorn
- **Storage**: In-memory (not persisted)
- **Database**: PostgreSQL (schema extraction)
- **Vector DB**: ChromaDB Cloud with OpenAI embeddings (text-embedding-ada-002)
- **Validation**: Pydantic 2.5+
- **Testing**: pytest, httpx
- **TUI**: Textual
- **Dev Tools**: Docker, Docker Compose, Tilt, uv

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/sources` | Create source, auto-extract schema, index in ChromaDB |
| GET | `/sources` | List all sources with metadata |
| PATCH | `/sources/{id}/sync` | Re-sync source (re-extract + re-index) |
| GET | `/search?q=<query>&source_id=<optional>` | Semantic search across schemas |
| GET | `/health` | Health check |

## Key Services

### Database Service (`src/api/services/database.py`)
- In-memory storage operations
- CRUD for Source model (id, type, name, connection_string, status, table_count, timestamps)
- **Note**: Sources are not persisted and will be lost on restart

### PostgreSQL Service (`src/api/services/postgres.py`)
- Extracts tables, columns, constraints from `information_schema`
- Generates rich text descriptions for embeddings
- Returns `TableInfo` objects with schema details

### ChromaDB Service (`src/api/services/chromadb.py`)
- Single collection: "database_schemas"
- Environment-aware embedding function (via `src/api/utils/embeddings.py`)
- Currently uses OpenAI text-embedding-ada-002 for all environments
- Metadata: source_id, source_name, schema_name, table_name, columns (JSON)
- Supports source filtering and batch operations

### MCP Server (`src/mcp/schema_search_server.py`)
- Model Context Protocol server for Claude Desktop integration
- Exposes `search` tool for semantic search over database schemas
- Uses STDIO transport for communication
- Returns JSON-formatted results with table details, columns, and relevance scores
- Automatically started with `tilt up`

## Quick Start

```bash
# Setup
# Create .env with required credentials:
# - OPENAI_API_KEY
# - CHROMA_API_KEY
# - CHROMA_TENANT
# - CHROMA_DATABASE

uv pip install -e ".[dev]"    # Install dependencies

# Development
make services                 # Start PostgreSQL (for schema extraction)
make api                      # Run API server (connects to Chroma Cloud)
make monitor                  # TUI dashboard (optional)

# Test
make test                     # Run pytest
```

## Common Commands

```bash
# Makefile targets
make help        # Show all commands
make services    # Start PostgreSQL
make api         # Run API locally (without Tilt)
make monitor     # Start TUI monitor
make test        # Run tests
make test-v      # Tests with verbose output
make clean       # Clean generated files
make down        # Stop all services

# Manual commands
uv run uvicorn api.main:app --reload --port 8080
uv run pytest -v
uv run python src/cli/monitor.py
uv run python src/mcp/schema_search_server.py  # Run MCP server standalone
```

## Environment Variables

Required:
- `OPENAI_API_KEY` - OpenAI API key for embeddings
- `CHROMA_API_KEY` - ChromaDB Cloud API key
- `CHROMA_TENANT` - ChromaDB Cloud tenant ID
- `CHROMA_DATABASE` - ChromaDB Cloud database name

Optional:
- `ENVIRONMENT` - development/testing/production (default: development)
- `API_PORT` - API port (default: 8080)

## Sample Data

Docker Compose includes PostgreSQL with 3 pre-seeded schemas (ecommerce, analytics, auth) with 15+ tables.

Connection: `postgresql://postgres:postgres@localhost:5432/testdb`

## Testing

```bash
docker-compose up -d    # Start services first
uv run pytest           # Run all tests
uv run pytest -v        # Verbose output
make test               # Via Makefile
```

## Evaluation (TARGET Benchmark)

Query Schema includes evaluation tools for running and analyzing TARGET benchmark datasets.

### Running Evaluations

```bash
# Run evaluation on a dataset
make eval DATASET=fetaqa SPLIT=test RESULTS=results.json

# With custom parameters
make eval DATASET=ottqa TOP_K=20 WORKERS=8

# Direct command
cd src && PYTHONPATH=. uv run python evals/run_eval.py \
  --dataset fetaqa \
  --split test \
  --top-k 10 \
  --results-file ../results.json \
  --parallel-workers 4

# Available datasets: fetaqa, ottqa, tabfact, spider, bird-validation
```

### Analyzing Failures

After running an evaluation, analyze which queries failed:

```bash
# Analyze results.json (auto-detects if present in project root)
make analyze

# Specify results file
make analyze RESULTS=results.json

# Show only first 10 failures
make analyze RESULTS=results.json LIMIT=10

# Show partial failures (some but not all correct tables found)
make analyze RESULTS=results.json PARTIAL=1

# Show all retrieved tables (not just top 5)
make analyze RESULTS=results.json VERBOSE=1

# Show table schemas and sample data
make analyze RESULTS=results.json SCHEMAS=1

# Direct command
cd src && PYTHONPATH=. uv run python evals/analyze_failures.py \
  --results-file ../results.json \
  --limit 10 \
  --show-partial \
  --verbose \
  --show-schemas

# Save failures to JSON
cd src && PYTHONPATH=. uv run python evals/analyze_failures.py \
  --results-file ../results.json \
  --save-to ../failures.json
```

### Failure Analysis Output

The analyzer displays:
- Query text
- Expected tables (ground truth)
- Actually retrieved tables (with rankings)
- Recall and reciprocal rank metrics
- Success/failure status for each query

Example output:
```
Query #42 (FAILED - 0/2 correct tables)
Query: What is the population of Berlin?
Expected: [("db1", "cities"), ("db1", "populations")]
Retrieved: [("db2", "countries"), ("db3", "regions"), ...]
```

## Python Client Usage

```python
from query_schema.client import QuerySchemaClient
from query_schema.schemas import CreateSourceRequest

client = QuerySchemaClient(base_url="http://localhost:8080")

# Create source
source = client.create_source(CreateSourceRequest(
    type="postgres",
    name="My DB",
    connection_string="postgresql://user:pass@host:port/db"
))

# Search
results = client.search("user authentication tables")
for r in results.results:
    print(f"{r.schema_name}.{r.table_name} - {r.score}")
```

## cURL Examples

```bash
# Create source
curl -X POST http://localhost:8080/sources \
  -H "Content-Type: application/json" \
  -d '{"type":"postgres","name":"Test","connection_string":"postgresql://..."}'

# Search
curl "http://localhost:8080/search?q=user+tables"

# Re-sync
curl -X PATCH http://localhost:8080/sources/<id>/sync
```

## Key Design Decisions

1. **Hybrid structure** - Single repo with shared library, API, and CLI
2. **Auto-sync** - POST /sources automatically extracts and indexes
3. **In-memory storage** - Sources stored in memory (not persisted across restarts)
4. **OpenAI embeddings** - text-embedding-ada-002 for semantic search
5. **Rich descriptions** - Tables converted to detailed text for better embeddings
6. **Single ChromaDB collection** - All schemas with source metadata
7. **ChromaDB Cloud** - Uses managed ChromaDB Cloud for all environments
8. **Synchronous API** - Simple blocking (async can be added later)

## Troubleshooting

```bash
# ChromaDB Cloud connection issues
# Verify CHROMA_API_KEY, CHROMA_TENANT, and CHROMA_DATABASE in .env

# PostgreSQL connection issues
docker-compose ps postgres

# Port already in use
lsof -i :8080

# OpenAI errors - verify OPENAI_API_KEY in .env
```

## Development Workflow

1. `tilt up` - Start all services with auto-reload
2. Make code changes (API auto-reloads)
3. `make test` - Run tests
4. `make monitor` - View source status
5. API docs: http://localhost:8080/docs

## MCP Server (Claude Desktop Integration)

The MCP server enables Claude Desktop to search your database schemas directly.

### Configuration

Add to `~/Library/Application Support/Claude/claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "query-schema": {
      "command": "uv",
      "args": [
        "--directory",
        "/ABSOLUTE/PATH/TO/query-schema",
        "run",
        "python",
        "src/mcp/schema_search_server.py"
      ]
    }
  }
}
```

### Usage in Claude Desktop

After configuration, restart Claude Desktop. You can then ask:
- "Search for user authentication tables in my database schemas"
- "Find tables related to orders and payments"
- "What tables contain email information?"

The MCP server will return JSON results with table details, columns, and relevance scores.

## Extending the Service

**Add new source type:**
1. Update `CreateSourceRequest.type` in `src/query_schema/schemas.py`
2. Create extractor service in `src/api/services/`
3. Add handling in `src/api/routes/sources.py`

**Modify embeddings:**
- Edit `OpenAIEmbeddingFunction` in `src/api/services/chromadb.py`

**Add authentication:**
- Add auth dependency in `src/api/main.py`
- Protect routes with `Depends(auth_check)`

**Add MCP tools:**
- Add new `@mcp.tool()` decorated functions in `src/mcp/schema_search_server.py`
- Tools can access ChromaDB, database services, etc.

