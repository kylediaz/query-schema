curl -X POST http://localhost:8080/sources \
  -H "Content-Type: application/json" \
  -d '{
    "type": "postgres",
    "name": "Local Test DB",
    "connection_string": "postgresql://postgres:postgres@localhost:5432/testdb"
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