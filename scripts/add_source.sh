curl -X POST http://localhost:8080/sources \
  -H "Content-Type: application/json" \
  -d '{
    "type": "postgres",
    "name": "Local Test DB",
    "connection_string": "postgresql://postgres:postgres@localhost:5432/testdb"
  }'