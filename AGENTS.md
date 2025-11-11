# Query Schema - AI Agent Reference

FastAPI service for semantic search over database schemas using OpenAI embeddings and ChromaDB.

## Architecture

```text
FastAPI API (port 8080)
├── In-Memory Storage: Source metadata (not persisted)
├── PostgreSQL: Schema extraction via information_schema
└── Chroma Cloud: Vector storage with OpenAI embeddings (text-embedding-ada-002)
```

## Project Structure

```text
src/
├── query_schema/      # Shared library (models, schemas, HTTP client)
├── api/               # FastAPI app
│   ├── routes/        # API endpoints
│   ├── services/      # Business logic (database, postgres, chromadb, rewriter)
│   └── utils/         # Utilities
├── evals/             # TARGET benchmark evaluation tools
└── mcp/               # MCP server for Claude Desktop integration
tests/                 # pytest (unit + integration)
Makefile               # Run `make help` for all commands
```

## Quick Reference

```bash
# Setup
tilt up                          # Start all services with auto-reload

# Testing
make test

# Code Quality
make lint                        # Ruff linter
make format                      # Ruff formatter
make check                       # lint + format + test

# Evaluation (TARGET benchmark)
make eval DATASET=spider         # Run evaluation
make analyze RESULTS=results.json LIMIT=10  # Analyze failures
make inspect DATASET=spider      # Inspect dataset
```

## Environment Variables

Required: `OPENAI_API_KEY`, `CHROMA_API_KEY`, `CHROMA_TENANT`, `CHROMA_DATABASE`

Optional: `ENVIRONMENT` (development/testing/production), `API_PORT` (default: 8080)

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/sources` | Create source, auto-extract schema, index in ChromaDB |
| GET | `/sources` | List all sources |
| PATCH | `/sources/{id}/sync` | Re-sync source (re-extract + re-index) |
| GET | `/search?q=<query>&source_id=<optional>` | Semantic search |
| GET | `/health` | Health check |

## Extending the Service

**Add new source type:**
1. Update `CreateSourceRequest.type` in `src/query_schema/schemas.py`
2. Create extractor service in `src/api/services/`
3. Add handling in `src/api/routes/sources.py`

## Sample Data

Docker Compose includes PostgreSQL with 3 pre-seeded schemas (ecommerce, analytics, auth).

Connection: `postgresql://postgres:postgres@localhost:5432/testdb`
