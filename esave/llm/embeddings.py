"""
Embedding Model

Provides text embeddings for vector storage and semantic search.
Supports multiple providers: Ollama, Sentence-Transformers.
"""

from typing import List, Optional, Union
import httpx
from loguru import logger
import numpy as np


class EmbeddingModel:
    """
    Embedding model interface supporting multiple providers.
    
    Providers:
    - ollama: Uses Ollama's embedding endpoint (nomic-embed-text)
    - sentence-transformers: Uses sentence-transformers library (CPU-friendly)
    """
    
    def __init__(
        self,
        provider: str = "ollama",
        model: str = "nomic-embed-text",
        dimensions: int = 768,
        base_url: str = "http://localhost:11434",
        batch_size: int = 32
    ):
        """
        Initialize the embedding model.
        
        Args:
            provider: Embedding provider (ollama or sentence-transformers)
            model: Model name
            dimensions: Embedding dimensions
            base_url: API base URL for Ollama
            batch_size: Batch size for processing multiple texts
        """
        self.provider = provider
        self.model = model
        self.dimensions = dimensions
        self.base_url = base_url.rstrip("/")
        self.batch_size = batch_size
        
        self._client = None
        self._st_model = None
        
        self._initialize()
    
    def _initialize(self):
        """Initialize the embedding provider."""
        if self.provider == "ollama":
            self._client = httpx.Client(timeout=120)
            logger.debug(f"Initialized Ollama embedding with model: {self.model}")
            
            # Warm up the model to ensure it's loaded
            self._warmup_ollama()
            
        elif self.provider == "sentence-transformers":
            try:
                from sentence_transformers import SentenceTransformer
                self._st_model = SentenceTransformer(self.model)
                self.dimensions = self._st_model.get_sentence_embedding_dimension()
                logger.debug(f"Initialized sentence-transformers with model: {self.model}")
            except ImportError:
                raise ImportError(
                    "sentence-transformers not installed. "
                    "Install with: pip install sentence-transformers"
                )
        else:
            raise ValueError(f"Unknown embedding provider: {self.provider}")
    
    def _warmup_ollama(self):
        """Warm up Ollama embedding model to ensure it's loaded."""
        try:
            # First try the model name as-is
            response = self._client.post(
                f"{self.base_url}/api/embeddings",
                json={"model": self.model, "prompt": "warmup test"},
                timeout=60.0
            )
            
            if response.status_code == 200:
                result = response.json()
                if result.get("embedding"):
                    actual_dims = len(result["embedding"])
                    if actual_dims != self.dimensions:
                        logger.warning(
                            f"Embedding dimensions mismatch: config={self.dimensions}, "
                            f"actual={actual_dims}. Updating to actual."
                        )
                        self.dimensions = actual_dims
                    logger.info(f"Ollama embedding model '{self.model}' ready ({actual_dims} dims)")
                    return
            
            # If failed, try with :latest tag
            if ":" not in self.model:
                model_with_tag = f"{self.model}:latest"
                response = self._client.post(
                    f"{self.base_url}/api/embeddings",
                    json={"model": model_with_tag, "prompt": "warmup test"},
                    timeout=60.0
                )
                
                if response.status_code == 200:
                    result = response.json()
                    if result.get("embedding"):
                        self.model = model_with_tag
                        self.dimensions = len(result["embedding"])
                        logger.info(f"Ollama embedding model '{self.model}' ready ({self.dimensions} dims)")
                        return
            
            # Still failing - show helpful error
            logger.error(
                f"Failed to warm up embedding model '{self.model}'. "
                f"Please ensure the model is installed: ollama pull {self.model}"
            )
            
        except httpx.ConnectError:
            logger.error(
                "Cannot connect to Ollama for embedding warmup. "
                "Ensure Ollama is running: ollama serve"
            )
        except Exception as e:
            logger.warning(f"Embedding warmup failed: {e}. Will retry on first use.")
    
    def embed(self, text: str) -> List[float]:
        """
        Generate embedding for a single text.
        
        Args:
            text: Text to embed
            
        Returns:
            List of floats representing the embedding
        """
        if self.provider == "ollama":
            return self._embed_ollama(text)
        elif self.provider == "sentence-transformers":
            return self._embed_st(text)
    
    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for multiple texts.
        
        Args:
            texts: List of texts to embed
            
        Returns:
            List of embeddings
        """
        if self.provider == "ollama":
            return self._embed_batch_ollama(texts)
        elif self.provider == "sentence-transformers":
            return self._embed_batch_st(texts)
    
    def _embed_ollama(self, text: str) -> List[float]:
        """Generate embedding using Ollama with retry logic."""
        import time
        
        # Handle edge cases that cause 500 errors
        if not text or not text.strip():
            logger.warning("Empty text provided for embedding, using placeholder")
            text = "[empty]"
        
        # Truncate very long text (Ollama has context limits)
        max_chars = 6000  # Reduced for safety
        if len(text) > max_chars:
            logger.debug(f"Truncating text from {len(text)} to {max_chars} chars")
            text = text[:max_chars]
        
        # Clean text - remove problematic characters
        text = text.replace('\x00', '')
        text = ''.join(char for char in text if ord(char) >= 32 or char in '\n\t')
        
        # Remove any remaining weird unicode that might cause issues
        text = text.encode('utf-8', errors='ignore').decode('utf-8')
        
        # Ensure we have something to embed
        if not text.strip():
            text = "[empty]"
        
        # Retry logic with exponential backoff
        max_retries = 3
        base_delay = 1.0
        
        last_error = None
        for attempt in range(max_retries):
            try:
                # Use the model name (with :latest if needed)
                model_name = self.model
                
                response = self._client.post(
                    f"{self.base_url}/api/embeddings",
                    json={
                        "model": model_name,
                        "prompt": text
                    },
                    timeout=120.0
                )
                response.raise_for_status()
                
                embedding = response.json().get("embedding", [])
                
                if not embedding:
                    raise ValueError("Empty embedding received from Ollama")
                
                return embedding
                
            except httpx.HTTPStatusError as e:
                last_error = e
                if e.response.status_code == 500:
                    if attempt < max_retries - 1:
                        delay = base_delay * (2 ** attempt)
                        logger.debug(f"Embedding attempt {attempt + 1} failed, retrying in {delay}s...")
                        time.sleep(delay)
                        continue
                    
                    # Final attempt failed - log helpful error
                    logger.error(
                        f"Ollama 500 error after {max_retries} attempts. Text length: {len(text)}\n"
                        f"First 100 chars: {repr(text[:100])}"
                    )
                raise
                
            except httpx.ConnectError:
                raise RuntimeError(
                    "Cannot connect to Ollama. Please ensure Ollama is running:\n"
                    "  1. Run: ollama serve\n"
                    f"  2. Pull model: ollama pull {self.model}"
                )
            except Exception as e:
                last_error = e
                if attempt < max_retries - 1:
                    delay = base_delay * (2 ** attempt)
                    logger.debug(f"Embedding attempt {attempt + 1} failed ({e}), retrying in {delay}s...")
                    time.sleep(delay)
                    continue
                raise
        
        # Should not reach here, but just in case
        if last_error:
            raise last_error
        raise RuntimeError("Embedding failed after retries")
    
    def _embed_batch_ollama(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for batch using Ollama (sequential)."""
        embeddings = []
        
        for text in texts:
            embedding = self._embed_ollama(text)
            embeddings.append(embedding)
        
        return embeddings
    
    def _embed_st(self, text: str) -> List[float]:
        """Generate embedding using sentence-transformers."""
        embedding = self._st_model.encode(text, convert_to_numpy=True)
        return embedding.tolist()
    
    def _embed_batch_st(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for batch using sentence-transformers."""
        embeddings = self._st_model.encode(
            texts,
            convert_to_numpy=True,
            batch_size=self.batch_size,
            show_progress_bar=False
        )
        return embeddings.tolist()
    
    def similarity(
        self,
        embedding1: List[float],
        embedding2: List[float]
    ) -> float:
        """
        Calculate cosine similarity between two embeddings.
        
        Args:
            embedding1: First embedding
            embedding2: Second embedding
            
        Returns:
            Cosine similarity score (0-1)
        """
        vec1 = np.array(embedding1)
        vec2 = np.array(embedding2)
        
        dot_product = np.dot(vec1, vec2)
        norm1 = np.linalg.norm(vec1)
        norm2 = np.linalg.norm(vec2)
        
        if norm1 == 0 or norm2 == 0:
            return 0.0
        
        return float(dot_product / (norm1 * norm2))
    
    def find_most_similar(
        self,
        query_embedding: List[float],
        embeddings: List[List[float]],
        top_k: int = 5
    ) -> List[tuple]:
        """
        Find most similar embeddings to query.
        
        Args:
            query_embedding: Query embedding
            embeddings: List of embeddings to search
            top_k: Number of results to return
            
        Returns:
            List of (index, similarity_score) tuples
        """
        similarities = []
        
        for i, embedding in enumerate(embeddings):
            score = self.similarity(query_embedding, embedding)
            similarities.append((i, score))
        
        # Sort by similarity descending
        similarities.sort(key=lambda x: x[1], reverse=True)
        
        return similarities[:top_k]
    
    def health_check(self) -> bool:
        """
        Check if embedding model is available.
        
        Returns:
            True if healthy
        """
        try:
            test_embedding = self.embed("test")
            return len(test_embedding) == self.dimensions
        except Exception as e:
            logger.error(f"Embedding health check failed: {e}")
            return False
    
    def __del__(self):
        """Cleanup resources."""
        if self._client:
            self._client.close()


class CachedEmbeddingModel:
    """
    Wrapper that adds caching to an embedding model.
    
    Useful for avoiding redundant API calls during development.
    """
    
    def __init__(
        self,
        embedding_model: EmbeddingModel,
        cache_dir: str = "./data/cache/embeddings"
    ):
        """
        Initialize cached embedding model.
        
        Args:
            embedding_model: Underlying embedding model
            cache_dir: Directory for cache files
        """
        self.model = embedding_model
        self.cache_dir = cache_dir
        self._cache = {}
        
        # Create cache directory
        import os
        os.makedirs(cache_dir, exist_ok=True)
    
    def embed(self, text: str) -> List[float]:
        """Generate embedding with caching."""
        import hashlib
        
        # Create cache key
        cache_key = hashlib.md5(text.encode()).hexdigest()
        
        # Check memory cache
        if cache_key in self._cache:
            return self._cache[cache_key]
        
        # Check file cache
        cache_file = f"{self.cache_dir}/{cache_key}.npy"
        import os
        if os.path.exists(cache_file):
            embedding = np.load(cache_file).tolist()
            self._cache[cache_key] = embedding
            return embedding
        
        # Generate and cache
        embedding = self.model.embed(text)
        self._cache[cache_key] = embedding
        np.save(cache_file, np.array(embedding))
        
        return embedding
    
    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for batch with caching."""
        return [self.embed(text) for text in texts]
    
    def clear_cache(self):
        """Clear all cached embeddings."""
        import shutil
        shutil.rmtree(self.cache_dir, ignore_errors=True)
        self._cache.clear()
