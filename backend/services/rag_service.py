"""
RAG (Retrieval-Augmented Generation) service for the PNHG AI Platform.
Handles interactions with Weaviate (vector store), Ollama (LLM), and sentence-transformers (embeddings).
"""
import os
import json
import time
import logging
from typing import List, Dict, Any, Tuple, Optional
import numpy as np

import weaviate
import ollama
from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)

class RAGService:
    def __init__(self):
        # Weaviate connection
        self.weaviate_host = os.getenv('WEAVIATE_HOST', 'weaviate')
        self.weaviate_port = int(os.getenv('WEAVIATE_PORT', '8080'))
        self.weaviate_url = f"http://{self.weaviate_host}:{self.weaviate_port}"
        self.weaviate_api_key = os.getenv('WEAVIATE_API_KEY', 'PNHG-WEAVIATE-KEY')

        # Initialize Weaviate client
        self.client = weaviate.Client(
            url=self.weaviate_url,
            auth_client_secret=weaviate.AuthApiKey(self.weaviate_api_key),
        )

        # Ollama connection
        self.ollama_host = os.getenv('OLLAMA_HOST', 'ollama')
        self.ollama_port = int(os.getenv('OLLAMA_PORT', '11434'))
        self.ollama_url = f"http://{self.ollama_host}:{self.ollama_port}"
        self.llama_model = os.getenv('LLAMA_MODEL', 'llama3.2:8b')

        # Embedding model
        self.embedding_model_name = os.getenv(
            'EMBEDDING_MODEL',
            'sentence-transformers/paraphrase-multilingual-mpnet-base-v2'
        )
        self.embedding_model = SentenceTransformer(self.embedding_model_name)

        # Class names in Weaviate for multi-tenancy
        # We'll use a class per tenant (project) but for Phase 1 we can use a single class with tenant property
        # According to specs, Weaviate is multi-tenant with RBAC. We'll use a single class and filter by tenant.
        self.document_class = "Document"
        self.chunk_class = "Chunk"

        # Ensure schema exists
        self._ensure_schema()

    def _ensure_schema(self):
        """Ensure the Weaviate schema exists for Document and Chunk classes."""
        # Check if Document class exists
        try:
            self.client.schema.get(self.document_class)
        except weaviate.exceptions.UnexpectedStatusCodeException:
            # Create Document class
            doc_class = {
                "class": self.document_class,
                "description": "Document metadata",
                "properties": [
                    {
                        "name": "title",
                        "dataType": ["string"],
                        "description": "Title of the document"
                    },
                    {
                        "name": "doc_type",
                        "dataType": ["string"],
                        "description": "Type of document (PDF, TXT, etc.)"
                    },
                    {
                        "name": "source_path",
                        "dataType": ["string"],
                        "description": "Path to the original document"
                    },
                    {
                        "name": "date_creation",
                        "dataType": ["date"],
                        "description": "Creation date of the document"
                    },
                    {
                        "name": "date_maj",
                        "dataType": ["date"],
                        "description": "Last modified date"
                    },
                    {
                        "name": "niveau_confidentialite",
                        "dataType": ["string"],
                        "description": "Confidentiality level (public, interne, confidentiel, secret)"
                    },
                    {
                        "name": "tenant",
                        "dataType": ["string"],
                        "description": "Tenant/project identifier for multi-tenancy"
                    }
                ]
            }
            self.client.schema.create_class(doc_class)
            logger.info(f"Weaviate class '{self.document_class}' created.")

        # Check if Chunk class exists
        try:
            self.client.schema.get(self.chunk_class)
        except weaviate.exceptions.UnexpectedStatusCodeException:
            # Create Chunk class
            chunk_class = {
                "class": self.chunk_class,
                "description": "Text chunk with embedding",
                "properties": [
                    {
                        "name": "content",
                        "dataType": ["text"],
                        "description": "Text content of the chunk"
                    },
                    {
                        "name": "position",
                        "dataType": ["int"],
                        "description": "Position of the chunk in the document"
                    },
                    {
                        "name": "nb_tokens",
                        "dataType": ["int"],
                        "description": "Number of tokens in the chunk"
                    },
                    {
                        "name": "metadata",
                        "dataType": ["object"],
                        "description": "Additional metadata as JSON"
                    },
                    {
                        "name": "document",
                        "dataType": ["Document"],
                        "description": "Reference to the parent document"
                    },
                    {
                        "name": "tenant",
                        "dataType": ["string"],
                        "description": "Tenant/project identifier for multi-tenancy"
                    }
                ],
                # Weaviate will automatically create a vector field for the embedding
                # We need to specify the vectorizer module
                "vectorizer": "text2vec-transformers",  # Use the transformers module
                "moduleConfig": {
                    "text2vec-transformers": {
                        "vectorizeClassName": False
                    }
                }
            }
            self.client.schema.create_class(chunk_class)
            logger.info(f"Weaviate class '{self.chunk_class}' created.")

    def embed_text(self, text: str) -> List[float]:
        """Generate embedding for a given text."""
        embedding = self.embedding_model.encode(text)
        return embedding.tolist()

    def add_document(self, document_data: Dict[str, Any], chunks: List[Dict[str, Any]]) -> str:
        """
        Add a document and its chunks to Weaviate.

        Args:
            document_data: Dictionary containing document metadata
                - title, doc_type, source_path, date_creation, date_maj, niveau_confidentialite, tenant
            chunks: List of dictionaries for each chunk
                - content, position, nb_tokens, metadata (optional), tenant

        Returns:
            The Weaviate ID of the created document
        """
        # Start a batch process
        with self.client.batch as batch:
            batch.batch_size = 100

            # Add document
            doc_props = {
                "title": document_data.get("title"),
                "doc_type": document_data.get("doc_type"),
                "source_path": document_data.get("source_path"),
                "date_creation": document_data.get("date_creation"),
                "date_maj": document_data.get("date_maj"),
                "niveau_confidentialite": document_data.get("niveau_confidentialite"),
                "tenant": document_data.get("tenant", "default")
            }
            # Remove None values
            doc_props = {k: v for k, v in doc_props.items() if v is not None}

            doc_uuid = self.client.data_object.create(
                data_object=doc_props,
                class_name=self.document_class
            )

            # Add chunks
            for chunk_data in chunks:
                chunk_props = {
                    "content": chunk_data.get("content"),
                    "position": chunk_data.get("position"),
                    "nb_tokens": chunk_data.get("nb_tokens"),
                    "metadata": chunk_data.get("metadata", {}),
                    "tenant": chunk_data.get("tenant", "default"),
                    "document": {
                        "id": doc_uuid
                    }
                }
                # Remove None values
                chunk_props = {k: v for k, v in chunk_props.items() if v is not None}

                # Generate embedding for the chunk content
                embedding = self.embed_text(chunk_data.get("content", ""))

                # Add object with embedding
                batch.add_data_object(
                    data_object=chunk_props,
                    class_name=self.chunk_class,
                    vector=embedding
                )

        logger.info(f"Added document {doc_uuid} with {len(chunks)} chunks to Weaviate.")
        return doc_uuid

    def search_similar_chunks(self, query: str, tenant: str = "default", limit: int = 5) -> List[Dict[str, Any]]:
        """
        Search for similar chunks in Weaviate based on the query.

        Args:
            query: The search query text
            tenant: The tenant to search within (for multi-tenancy)
            limit: Maximum number of results to return

        Returns:
            List of dictionaries containing chunk data and metadata
        """
        # Generate embedding for the query
        query_embedding = self.embed_text(query)

        # Build GraphQL query
        result = (
            self.client.query
            .get(self.chunk_class, ["content", "position", "nb_tokens", "metadata", "_additional { distance }"])
            .with_where({
                "path": ["tenant"],
                "operator": "Equal",
                "valueString": tenant
            })
            .with_near_vector({
                "vector": query_embedding
            })
            .with_limit(limit)
            .do()
        )

        # Extract results
        chunks = []
        if result.get("data", {}).get("Get", {}).get(self.chunk_class):
            for chunk in result["data"]["Get"][self.chunk_class]:
                chunk_data = {
                    "content": chunk["content"],
                    "position": chunk["position"],
                    "nb_tokens": chunk["nb_tokens"],
                    "metadata": chunk["metadata"],
                    "distance": chunk["_additional"]["distance"]  # Lower distance means more similar
                }
                chunks.append(chunk_data)

        return chunks

    def generate_response(self, prompt: str, context_chunks: List[Dict[str, Any]], stream: bool = False) -> str:
        """
        Generate a response using Ollama (LLaMA 3.2) with the given prompt and context.

        Args:
            prompt: The user's question or prompt
            context_chunks: List of relevant chunks retrieved from Weaviate
            stream: Whether to stream the response or return the full text

        Returns:
            The generated response text
        """
        # Build the augmented prompt
        context_text = "\n\n".join([chunk["content"] for chunk in context_chunks])

        augmented_prompt = f"""Vous êtes un assistant IA expert en projet de construction sociale au Bénin.
Utilisez uniquement les informations fournies dans le contexte ci-dessous pour répondre à la question.
Si le contexte ne contient pas suffisamment d'informations, indiquez clairement les limites de vos connaissances.

Contexte:
{context_text}

Question: {prompt}

Réponse en français:"""

        # Generate response via Ollama
        try:
            response = ollama.generate(
                model=self.llama_model,
                prompt=augmented_prompt,
                stream=stream
            )

            if stream:
                # Return the response object for streaming
                return response
            else:
                return response['response']
        except Exception as e:
            logger.error(f"Error generating response from Ollama: {e}")
            return "Désolé, une erreur est survenue lors de la génération de la réponse."

    def calculate_confidence_score(self, chunks: List[Dict[str, Any]]) -> float:
        """
        Calculate a confidence score based on the search results.
        Weaviate returns distance (lower is better). We'll convert to a confidence score.

        Args:
            chunks: List of chunk dictionaries with 'distance' field

        Returns:
            Confidence score between 0 and 1
        """
        if not chunks:
            return 0.0

        # Weaviate distance: cosine distance (0 to 2, where 0 is identical)
        # We'll use average distance and convert to similarity: similarity = 1 - (distance / 2)
        # But note: distance might not be cosine; we'll assume it's normalized.
        # For simplicity, we'll use inverse of average distance, clamped.
        avg_distance = np.mean([chunk["distance"] for chunk in chunks])
        # Convert distance to similarity score (0 to 1)
        # Assuming distance range [0, 2] for cosine distance
        similarity = max(0.0, min(1.0, 1.0 - (avg_distance / 2.0)))
        return similarity

# Singleton instance
rag_service = RAGService()