"""
Vector Store

ChromaDB-based vector store for document storage and retrieval.
Optimized for local deployment with persistence.
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional
import chromadb
from chromadb.config import Settings as ChromaSettings
from loguru import logger

from esave.core.models import Chunk, Document


class VectorStore:
    """
    ChromaDB-based vector store for EMV specifications.
    
    Features:
    - Multiple collections for different document types
    - Persistent storage
    - Metadata filtering
    - Hybrid search support
    """
    
    def __init__(
        self,
        persist_directory: str = "./data/chromadb",
        embedding_model=None,
        collection_prefix: str = "esave"
    ):
        """
        Initialize the vector store.
        
        Args:
            persist_directory: Directory for persistent storage
            embedding_model: Embedding model instance
            collection_prefix: Prefix for collection names
        """
        self.persist_directory = Path(persist_directory)
        self.persist_directory.mkdir(parents=True, exist_ok=True)
        
        self.embedding_model = embedding_model
        self.collection_prefix = collection_prefix
        
        # Initialize ChromaDB client
        self._client = chromadb.PersistentClient(
            path=str(self.persist_directory),
            settings=ChromaSettings(
                anonymized_telemetry=False,
                allow_reset=True
            )
        )
        
        # Initialize collections
        self._collections = {}
        self._init_collections()
        
        logger.debug(f"Vector store initialized at {self.persist_directory}")
    
    def _init_collections(self):
        """Initialize standard collections."""
        collection_names = [
            "specifications",  # User-uploaded specifications
            "emv_books",       # EMV reference books
            "network_specs",   # Network-specific specs (D-PAS, VCPS, etc.)
            "security",        # PCI and security standards
            "decisions",       # Historical validation decisions
            "emv_reference"    # Authoritative EMV reference documents (auto-ingested)
        ]
        
        for name in collection_names:
            full_name = f"{self.collection_prefix}_{name}"
            self._collections[name] = self._client.get_or_create_collection(
                name=full_name,
                metadata={"hnsw:space": "cosine"}
            )
        
        logger.debug(f"Initialized {len(collection_names)} collections")
    
    def add_document(
        self,
        document: Document,
        collection_name: str = "specifications"
    ) -> str:
        """
        Add a document to the vector store.
        
        Args:
            document: Document object with chunks
            collection_name: Target collection
            
        Returns:
            Document ID
        """
        collection = self._get_collection(collection_name)
        
        # Prepare data for ChromaDB
        ids = []
        embeddings = []
        documents = []
        metadatas = []
        skipped_chunks = 0
        
        for chunk in document.chunks:
            # Try to get or generate embedding
            embedding = None
            
            if chunk.embedding:
                embedding = chunk.embedding
            elif self.embedding_model:
                try:
                    embedding = self.embedding_model.embed(chunk.content)
                    chunk.embedding = embedding
                except Exception as e:
                    logger.warning(f"Failed to embed chunk {chunk.chunk_index}: {str(e)[:50]}")
                    skipped_chunks += 1
                    continue  # Skip this chunk
            else:
                logger.warning(f"No embedding for chunk {chunk.chunk_index}, skipping")
                skipped_chunks += 1
                continue
            
            if not embedding:
                skipped_chunks += 1
                continue
            
            ids.append(chunk.id)
            documents.append(chunk.content)
            embeddings.append(embedding)
            
            # Prepare metadata
            metadata = {
                "document_id": document.id,
                "document_title": document.metadata.title,
                "chunk_index": chunk.chunk_index,
                "section_title": chunk.section_title or "",
                "document_type": document.metadata.document_type.value,
                "file_name": document.file_name,
            }
            
            # Add optional metadata
            if document.metadata.version:
                metadata["version"] = document.metadata.version
            if document.metadata.network:
                metadata["network"] = document.metadata.network.value
            if chunk.start_page:
                metadata["start_page"] = chunk.start_page
            
            metadatas.append(metadata)
        
        # Only add if we have chunks to add
        if not ids:
            logger.error(f"No chunks could be embedded for document {document.id}")
            raise ValueError("No chunks could be embedded - check Ollama connection")
        
        # Add to collection
        collection.add(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas
        )
        
        if skipped_chunks > 0:
            logger.warning(f"Skipped {skipped_chunks} chunks due to embedding failures")
        
        logger.info(f"Added document {document.id} with {len(ids)} chunks to {collection_name}")
        return document.id
    
    def search(
        self,
        query: str,
        collection_name: str = "specifications",
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
        include_embeddings: bool = False
    ) -> List[Dict[str, Any]]:
        """
        Search for similar documents.
        
        Args:
            query: Search query text
            collection_name: Collection to search
            top_k: Number of results
            filters: Metadata filters
            include_embeddings: Whether to include embeddings in results
            
        Returns:
            List of results with content, metadata, and scores
        """
        collection = self._get_collection(collection_name)
        
        # Generate query embedding
        if self.embedding_model:
            query_embedding = self.embedding_model.embed(query)
        else:
            raise ValueError("No embedding model available for search")
        
        # Build where clause for filters
        where = None
        if filters:
            where = self._build_where_clause(filters)
        
        # Perform search
        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=where,
            include=["documents", "metadatas", "distances"]
        )
        
        # Format results
        formatted_results = []
        
        if results["ids"] and results["ids"][0]:
            for i, chunk_id in enumerate(results["ids"][0]):
                result = {
                    "id": chunk_id,
                    "content": results["documents"][0][i] if results["documents"] else "",
                    "metadata": results["metadatas"][0][i] if results["metadatas"] else {},
                    "distance": results["distances"][0][i] if results["distances"] else 0,
                    "score": 1 - results["distances"][0][i] if results["distances"] else 1
                }
                formatted_results.append(result)
        
        return formatted_results
    
    def search_all_collections(
        self,
        query: str,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
        exclude_collections: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        Search across all collections.
        
        Args:
            query: Search query text
            top_k: Number of results per collection
            filters: Metadata filters
            exclude_collections: List of collection names to exclude
            
        Returns:
            Combined and sorted results from all collections
        """
        all_results = []
        exclude = set(exclude_collections or [])
        
        for collection_name in self._collections.keys():
            # Skip excluded collections
            if collection_name in exclude:
                continue
                
            try:
                results = self.search(
                    query=query,
                    collection_name=collection_name,
                    top_k=top_k,
                    filters=filters
                )
                
                # Add collection name to results
                for result in results:
                    result["collection"] = collection_name
                
                all_results.extend(results)
            except Exception as e:
                logger.warning(f"Search failed in {collection_name}: {e}")
        
        # Sort by score descending
        all_results.sort(key=lambda x: x.get("score", 0), reverse=True)
        
        return all_results[:top_k * 2]  # Return top results across collections
    
    def get_document_chunks(
        self,
        document_id: str,
        collection_name: str = "specifications"
    ) -> List[Dict[str, Any]]:
        """
        Get all chunks for a document.
        
        Args:
            document_id: Document ID
            collection_name: Collection name
            
        Returns:
            List of chunks for the document
        """
        collection = self._get_collection(collection_name)
        
        results = collection.get(
            where={"document_id": document_id},
            include=["documents", "metadatas"]
        )
        
        chunks = []
        if results["ids"]:
            for i, chunk_id in enumerate(results["ids"]):
                chunk = {
                    "id": chunk_id,
                    "content": results["documents"][i] if results["documents"] else "",
                    "metadata": results["metadatas"][i] if results["metadatas"] else {}
                }
                chunks.append(chunk)
        
        # Sort by chunk index
        chunks.sort(key=lambda x: x["metadata"].get("chunk_index", 0))
        
        return chunks
    
    def delete_document(
        self,
        document_id: str,
        collection_name: str = "specifications"
    ) -> bool:
        """
        Delete a document and all its chunks.
        
        Args:
            document_id: Document ID to delete
            collection_name: Collection name
            
        Returns:
            True if successful
        """
        collection = self._get_collection(collection_name)
        
        # Get chunk IDs for this document
        results = collection.get(
            where={"document_id": document_id}
        )
        
        if results["ids"]:
            collection.delete(ids=results["ids"])
            logger.info(f"Deleted document {document_id} ({len(results['ids'])} chunks)")
            return True
        
        return False
    
    def list_documents(
        self,
        collection_name: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        List all documents in the store.
        
        Args:
            collection_name: Optional collection to filter by
            
        Returns:
            List of document metadata
        """
        documents = {}
        
        collections_to_search = (
            [collection_name] if collection_name 
            else self._collections.keys()
        )
        
        for coll_name in collections_to_search:
            collection = self._get_collection(coll_name)
            results = collection.get(include=["metadatas"])
            
            if results["metadatas"]:
                for metadata in results["metadatas"]:
                    doc_id = metadata.get("document_id")
                    if doc_id and doc_id not in documents:
                        documents[doc_id] = {
                            "id": doc_id,
                            "title": metadata.get("document_title", "Unknown"),
                            "type": metadata.get("document_type", "unknown"),
                            "file_name": metadata.get("file_name", ""),
                            "collection": coll_name,
                            "version": metadata.get("version"),
                            "network": metadata.get("network")
                        }
        
        return list(documents.values())
    
    def get_collection_stats(self) -> Dict[str, Any]:
        """
        Get statistics for all collections.
        
        Returns:
            Statistics dictionary
        """
        stats = {}
        
        for name, collection in self._collections.items():
            count = collection.count()
            stats[name] = {
                "chunk_count": count,
                "collection_name": f"{self.collection_prefix}_{name}"
            }
        
        return stats
    
    def persist(self):
        """Persist the database to disk."""
        # ChromaDB PersistentClient auto-persists
        logger.debug("Vector store persisted")
    
    def reset(self, collection_name: Optional[str] = None):
        """
        Reset collections (delete all data).
        
        Args:
            collection_name: Optional specific collection to reset
        """
        if collection_name:
            collections = [collection_name]
        else:
            collections = list(self._collections.keys())
        
        for name in collections:
            full_name = f"{self.collection_prefix}_{name}"
            try:
                self._client.delete_collection(full_name)
                self._collections[name] = self._client.get_or_create_collection(
                    name=full_name,
                    metadata={"hnsw:space": "cosine"}
                )
                logger.info(f"Reset collection: {name}")
            except Exception as e:
                logger.error(f"Failed to reset {name}: {e}")
    
    def _get_collection(self, name: str):
        """Get a collection by name."""
        if name not in self._collections:
            raise ValueError(f"Unknown collection: {name}")
        return self._collections[name]
    
    def _build_where_clause(self, filters: Dict[str, Any]) -> Dict[str, Any]:
        """
        Build ChromaDB where clause from filters.
        
        Args:
            filters: Dictionary of field -> value filters
            
        Returns:
            ChromaDB where clause
        """
        if not filters:
            return None
        
        conditions = []
        
        for key, value in filters.items():
            if isinstance(value, list):
                conditions.append({key: {"$in": value}})
            else:
                conditions.append({key: value})
        
        if len(conditions) == 1:
            return conditions[0]
        
        return {"$and": conditions}
