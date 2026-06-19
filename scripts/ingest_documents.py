#!/usr/bin/env python3
"""
Document ingestion script for PNHG AI Platform.
Reads text files from data/documents/, chunks them, generates embeddings,
and stores them in Weaviate for the RAG system.
"""
import os
import json
import time
from typing import List, Dict, Any
import numpy as np

import weaviate
from sentence_transformers import SentenceTransformer

# Configuration - should match rag_service.py
WEAVIATE_HOST = os.getenv('WEAVIATE_HOST', 'weaviate')
WEAVIATE_PORT = int(os.getenv('WEAVIATE_PORT', '8080'))
WEAVIATE_URL = f"http://{WEAVIATE_HOST}:{WEAVIATE_PORT}"
WEAVIATE_API_KEY = os.getenv('WEAVIATE_API_KEY', 'PNHG-WEAVIATE-KEY')

EMBEDDING_MODEL_NAME = os.getenv(
    'EMBEDDING_MODEL',
    'sentence-transformers/paraphrase-multilingual-mpnet-base-v2'
)

# Weaviate class names
DOCUMENT_CLASS = "Document"
CHUNK_CLASS = "Chunk"

def get_weaviate_client():
    """Create and return a Weaviate client."""
    auth_config = weaviate.AuthApiKey(api_key=WEAVIATE_API_KEY)
    client = weaviate.Client(
        url=WEAVIATE_URL,
        auth_client_secret=auth_config,
    )
    return client

def load_embedding_model():
    """Load the sentence transformer model for embeddings."""
    print(f"Loading embedding model: {EMBEDDING_MODEL_NAME}")
    model = SentenceTransformer(EMBEDDING_MODEL_NAME)
    return model

def chunk_text_semantically(text: str, chunk_size: int = 500, overlap: int = 50) -> List[Dict[str, Any]]:
    """
    Split text into chunks respecting semantic boundaries (paragraphs).
    Simple implementation: split by double newline, then further split if needed.

    Args:
        text: The text to chunk
        chunk_size: Target chunk size in characters
        overlap: Number of characters to overlap between chunks

    Returns:
        List of chunk dictionaries with content and metadata
    """
    # First split by paragraphs (double newline)
    paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]

    chunks = []
    current_chunk = ""
    current_length = 0

    for para in paragraphs:
        # If adding this paragraph would exceed chunk size and we already have content
        if current_length + len(para) > chunk_size and current_length > 0:
            # Save current chunk
            chunks.append({
                "content": current_chunk.strip(),
                "length": len(current_chunk)
            })

            # Start new chunk with overlap from end of previous chunk
            overlap_text = current_chunk[-overlap:] if len(current_chunk) > overlap else current_chunk
            current_chunk = overlap_text + "\n\n" + para
            current_length = len(current_chunk)
        else:
            # Add paragraph to current chunk
            if current_chunk:
                current_chunk += "\n\n" + para
            else:
                current_chunk = para
            current_length = len(current_chunk)

    # Don't forget the last chunk
    if current_chunk:
        chunks.append({
            "content": current_chunk.strip(),
            "length": len(current_chunk)
        })

    # Add position metadata
    for i, chunk in enumerate(chunks):
        chunk["position"] = i
        chunk["nb_tokens"] = len(chunk["content"].split())  # Approximate token count

    return chunks

def process_document(file_path: str, tenant: str = "default") -> Dict[str, Any]:
    """
    Process a single text file into document and chunks.

    Args:
        file_path: Path to the text file
        tenant: Tenant identifier for multi-tenancy

    Returns:
        Dictionary with document data and chunks
    """
    # Extract title from filename (without extension)
    filename = os.path.basename(file_path)
    title = os.path.splitext(filename)[0].replace('_', ' ').title()

    # Determine document type based on filename or content
    doc_type = "TXT"  # Default

    # Read the file content
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # Document metadata
    document_data = {
        "title": title,
        "doc_type": doc_type,
        "source_path": file_path,
        "date_creation": time.strftime("%Y-%m-%d"),  # Simplified
        "date_maj": time.strftime("%Y-%m-%d"),
        "niveau_confidentialite": "public",  # Most documents are public
        "tenant": tenant
    }

    # Create chunks
    chunks = chunk_text_semantically(content)

    # Prepare chunk data for Weaviate
    chunk_data_list = []
    for i, chunk in enumerate(chunks):
        chunk_data = {
            "content": chunk["content"],
            "position": chunk["position"],
            "nb_tokens": chunk["nb_tokens"],
            "metadata": {
                "source_file": filename,
                "chunk_length": chunk["length"]
            },
            "tenant": tenant
        }
        chunk_data_list.append(chunk_data)

    return {
        "document_data": document_data,
        "chunks": chunk_data_list
    }

def ensure_weaviate_schema(client: weaviate.Client):
    """Ensure the Weaviate schema exists for Document and Chunk classes."""
    # Check and create Document class if needed
    try:
        client.schema.get(DOCUMENT_CLASS)
        print(f"Weaviate class '{DOCUMENT_CLASS}' already exists.")
    except weaviate.exceptions.UnexpectedStatusCodeException:
        doc_class = {
            "class": DOCUMENT_CLASS,
            "description": "Document metadata",
            "properties": [
                {"name": "title", "dataType": ["string"]},
                {"name": "doc_type", "dataType": ["string"]},
                {"name": "source_path", "dataType": ["string"]},
                {"name": "date_creation", "dataType": ["date"]},
                {"name": "date_maj", "dataType": ["date"]},
                {"name": "niveau_confidentialite", "dataType": ["string"]},
                {"name": "tenant", "dataType": ["string"]}
            ]
        }
        client.schema.create_class(doc_class)
        print(f"Weaviate class '{DOCUMENT_CLASS}' created.")

    # Check and create Chunk class if needed
    try:
        client.schema.get(CHUNK_CLASS)
        print(f"Weaviate class '{CHUNK_CLASS}' already exists.")
    except weaviate.exceptions.UnexpectedStatusCodeException:
        chunk_class = {
            "class": CHUNK_CLASS,
            "description": "Text chunk with embedding",
            "properties": [
                {"name": "content", "dataType": ["text"]},
                {"name": "position", "dataType": ["int"]},
                {"name": "nb_tokens", "dataType": ["int"]},
                {"name": "metadata", "dataType": ["object"]},
                {"name": "document", "dataType": [DOCUMENT_CLASS]},
                {"name": "tenant", "dataType": ["string"]}
            ],
            "vectorizer": "text2vec-transformers",
            "moduleConfig": {
                "text2vec-transformers": {
                    "vectorizeClassName": False
                }
            }
        }
        client.schema.create_class(chunk_class)
        print(f"Weaviate class '{CHUNK_CLASS}' created.")

def main():
    """Main ingestion function."""
    print("Starting document ingestion for PNHG AI Platform...")

    # Initialize Weaviate client
    print(f"Connecting to Weaviate at {WEAVIATE_URL}")
    client = get_weaviate_client()

    # Test connection
    try:
        client.get_meta()
        print("Connected to Weaviate successfully.")
    except Exception as e:
        print(f"Failed to connect to Weaviate: {e}")
        print("Make sure Weaviate is running (docker-compose up weaviate)")
        return

    # Ensure schema exists
    ensure_weaviate_schema(client)

    # Load embedding model
    embedding_model = load_embedding_model()

    # Process documents
    documents_dir = "./data/documents"
    if not os.path.exists(documents_dir):
        print(f"Documents directory {documents_dir} not found!")
        return

    # Get all text files
    txt_files = [f for f in os.listdir(documents_dir) if f.endswith('.txt')]
    print(f"Found {len(txt_files)} text files to process.")

    if len(txt_files) == 0:
        print("No text files found to ingest.")
        return

    # Process each file
    total_chunks = 0
    start_time = time.time()

    for filename in txt_files:
        file_path = os.path.join(documents_dir, filename)
        print(f"\nProcessing: {filename}")

        try:
            # Process document
            result = process_document(file_path, tenant="default")
            document_data = result["document_data"]
            chunks = result["chunks"]

            # Add to Weaviate in batch
            with client.batch as batch:
                batch.batch_size = 50

                # Add document
                doc_uuid = client.data_object.create(
                    data_object=document_data,
                    class_name=DOCUMENT_CLASS
                )

                # Add chunks with embeddings
                for chunk_data in chunks:
                    # Generate embedding
                    embedding = embedding_model.encode(chunk_data["content"]).tolist()

                    # Add chunk object
                    batch.add_data_object(
                        data_object=chunk_data,
                        class_name=CHUNK_CLASS,
                        vector=embedding
                    )

            print(f"  → Added document with {len(chunks)} chunks")
            total_chunks += len(chunks)

        except Exception as e:
            print(f"  → Error processing {filename}: {e}")

    # Report results
    elapsed_time = time.time() - start_time
    print(f"\nIngestion completed!")
    print(f"Processed {len(txt_files)} documents")
    print(f"Created {total_chunks} chunks")
    print(f"Time elapsed: {elapsed_time:.2f} seconds")

    # Verify by querying
    try:
        result = client.query.aggregate(DOCUMENT_CLASS).with_meta_count().do()
        doc_count = result['data']['Aggregate'][DOCUMENT_CLASS][0]['meta']['count']
        print(f"Total documents in Weaviate: {doc_count}")

        result = client.query.aggregate(CHUNK_CLASS).with_meta_count().do()
        chunk_count = result['data']['Aggregate'][CHUNK_CLASS][0]['meta']['count']
        print(f"Total chunks in Weaviate: {chunk_count}")
    except Exception as e:
        print(f"Error verifying ingestion: {e}")

if __name__ == "__main__":
    main()