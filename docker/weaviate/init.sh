#!/bin/bash
# Wait for Weaviate to be ready
echo "Waiting for Weaviate to be ready..."
until curl -s http://weaviate:8080/v1/.well-known/ready; do
  sleep 5
done

echo "Weaviate is ready. Setting up schema..."

# Create schema for DocumentChunk
curl -X POST http://weaviate:8080/v1/schema \
  -H "Content-Type: application/json" \
  -d @/var/lib/weaviate/schema.json

echo "Schema created successfully."

# Set up API key authentication (if needed)
# Weaviate API key is set via environment variable in docker-compose.yml

