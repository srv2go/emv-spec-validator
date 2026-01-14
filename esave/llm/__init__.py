"""
ESAVE LLM Module

Provides LLM interfaces for Ollama and other providers.
"""

from esave.llm.ollama_client import OllamaLLM
from esave.llm.embeddings import EmbeddingModel

__all__ = ["OllamaLLM", "EmbeddingModel"]
