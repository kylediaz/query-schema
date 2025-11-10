# API

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/sources` | Create source, auto-extract schema, index in Chroma |
| GET | `/sources` | List all sources with metadata |
| PATCH | `/sources/{id}/sync` | Re-sync source (re-extract + re-index) |
| GET | `/search?q=<query>&source_id=<optional>` | Semantic search across schemas |
| GET | `/health` | Health check |
