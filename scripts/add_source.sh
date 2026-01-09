curl -X POST http://localhost:8080/sources \
  -H "Content-Type: application/json" \
  -d '{
    "type": "postgres",
    "name": "Local Test DB",
    "config": {
      "connection_string": "postgresql://postgres:postgres@localhost:5432/testdb"
    }
  }'

curl -X POST http://localhost:8080/sources \
  -H "Content-Type: application/json" \
  -d '{
    "type": "trino",
    "name": "Data Lake",
    "config": {
      "host": "localhost",
      "port": 8085,
      "user": "analyst",
      "catalog": "memory"
    }
  }'

curl -X POST http://localhost:8080/sources \
  -H "Content-Type: application/json" \
  -d '{
    "type": "openapi",
    "name": "Chroma API",
    "config": {"url": "https://sync.trychroma.com/openapi.json"}
  }'

curl -X POST http://localhost:8080/sources \
  -H "Content-Type: application/json" \
  -d '{
    "type": "clickhouse",
    "name": "Local Analytics",
    "config": {
      "host": "localhost",
      "port": 8123,
      "user": "default",
      "password": "",
      "database": "default"
    }
  }'