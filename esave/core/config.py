"""
ESAVE Configuration Management

Handles loading and validation of configuration from YAML files and environment variables.
"""

import os
from pathlib import Path
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings
import yaml
from loguru import logger


class LLMConfig(BaseModel):
    """LLM configuration settings."""
    provider: str = "ollama"
    model: str = "mistral:7b-instruct-v0.3-q4_K_M"
    fallback_model: str = "phi3:mini"
    temperature: float = 0.2
    max_tokens: int = 4096
    top_p: float = 0.9


class OllamaConfig(BaseModel):
    """Ollama-specific configuration."""
    base_url: str = "http://localhost:11434"
    timeout: int = 300
    num_ctx: int = 8192
    num_thread: int = 8


class EmbeddingConfig(BaseModel):
    """Embedding model configuration."""
    provider: str = "ollama"
    model: str = "nomic-embed-text"
    dimensions: int = 768
    batch_size: int = 32


class VectorDBConfig(BaseModel):
    """Vector database configuration."""
    provider: str = "chromadb"
    persist_directory: str = "./data/chromadb"
    collection_prefix: str = "esave"


class ChunkingConfig(BaseModel):
    """Document chunking configuration."""
    method: str = "semantic"
    chunk_size: int = 1024
    chunk_overlap: int = 128


class AgentConfig(BaseModel):
    """Individual agent configuration."""
    enabled: bool = True
    focus_areas: List[str] = Field(default_factory=list)
    frameworks: Dict[str, Any] = Field(default_factory=dict)
    checks: List[str] = Field(default_factory=list)


class AgentsConfig(BaseModel):
    """All agents configuration."""
    max_concurrent: int = 2
    timeout: int = 180
    supervisor: AgentConfig = Field(default_factory=AgentConfig)
    technical_writer: AgentConfig = Field(default_factory=AgentConfig)
    compliance_validator: AgentConfig = Field(default_factory=AgentConfig)
    flow_validator: AgentConfig = Field(default_factory=AgentConfig)
    design_validator: AgentConfig = Field(default_factory=AgentConfig)


class QualityGatesConfig(BaseModel):
    """Quality gates configuration."""
    enabled: bool = True
    auto_approve_threshold: float = 0.85
    human_review_threshold: float = 0.70
    auto_reject_threshold: float = 0.50
    blocking_severities: List[str] = Field(default_factory=lambda: ["critical", "major"])


class RAGConfig(BaseModel):
    """RAG pipeline configuration."""
    hybrid_search_enabled: bool = True
    keyword_weight: float = 0.3
    semantic_weight: float = 0.7
    multi_hop_enabled: bool = True
    max_hops: int = 3
    reranking_enabled: bool = True
    top_k: int = 5


class UIConfig(BaseModel):
    """UI configuration."""
    server_name: str = "127.0.0.1"
    server_port: int = 7860
    share: bool = False
    theme: str = "soft"


class PerformanceConfig(BaseModel):
    """Performance tuning configuration."""
    max_memory_mb: int = 8192
    batch_size: int = 4
    max_workers: int = 2
    lazy_load: bool = True


class Settings(BaseSettings):
    """
    Main settings class that loads configuration from YAML and environment variables.
    """
    
    # Application
    app_name: str = "ESAVE"
    app_version: str = "1.0.0-poc"
    debug: bool = False
    log_level: str = "INFO"
    
    # LLM
    llm: LLMConfig = Field(default_factory=LLMConfig)
    ollama: OllamaConfig = Field(default_factory=OllamaConfig)
    
    # Embedding
    embedding: EmbeddingConfig = Field(default_factory=EmbeddingConfig)
    
    # Vector DB
    vector_db: VectorDBConfig = Field(default_factory=VectorDBConfig)
    
    # Chunking
    chunking: ChunkingConfig = Field(default_factory=ChunkingConfig)
    
    # Agents
    agents: AgentsConfig = Field(default_factory=AgentsConfig)
    
    # Quality Gates
    quality_gates: QualityGatesConfig = Field(default_factory=QualityGatesConfig)
    
    # RAG
    rag: RAGConfig = Field(default_factory=RAGConfig)
    
    # UI
    ui: UIConfig = Field(default_factory=UIConfig)
    
    # Performance
    performance: PerformanceConfig = Field(default_factory=PerformanceConfig)
    
    # Paths
    data_dir: Path = Path("./data")
    specs_dir: Path = Path("./data/specifications")
    reports_dir: Path = Path("./data/reports")
    cache_dir: Path = Path("./data/cache")
    logs_dir: Path = Path("./logs")
    
    class Config:
        env_prefix = "ESAVE_"
        env_file = ".env"
        extra = "ignore"
    
    @classmethod
    def from_yaml(cls, config_path: str = "config/settings.yaml") -> "Settings":
        """
        Load settings from a YAML configuration file.
        
        Args:
            config_path: Path to the YAML configuration file
            
        Returns:
            Settings instance with loaded configuration
        """
        config_path = Path(config_path)
        
        if not config_path.exists():
            logger.warning(f"Config file not found at {config_path}, using defaults")
            return cls()
        
        with open(config_path, "r") as f:
            yaml_config = yaml.safe_load(f)
        
        # Flatten nested config for pydantic
        flat_config = cls._flatten_config(yaml_config)
        
        return cls(**flat_config)
    
    @staticmethod
    def _flatten_config(yaml_config: Dict[str, Any]) -> Dict[str, Any]:
        """Flatten nested YAML config to match Settings structure."""
        flat = {}
        
        # App settings
        if "app" in yaml_config:
            app = yaml_config["app"]
            flat["app_name"] = app.get("name", "ESAVE")
            flat["app_version"] = app.get("version", "1.0.0-poc")
            flat["debug"] = app.get("debug", False)
            flat["log_level"] = app.get("log_level", "INFO")
        
        # LLM settings
        if "llm" in yaml_config:
            flat["llm"] = LLMConfig(**yaml_config["llm"])
            if "ollama" in yaml_config["llm"]:
                flat["ollama"] = OllamaConfig(**yaml_config["llm"]["ollama"])
        
        # Embedding settings
        if "embedding" in yaml_config:
            flat["embedding"] = EmbeddingConfig(**yaml_config["embedding"])
        
        # Vector DB settings
        if "vector_db" in yaml_config:
            flat["vector_db"] = VectorDBConfig(**yaml_config["vector_db"])
        
        # Chunking settings
        if "document_processing" in yaml_config:
            dp = yaml_config["document_processing"]
            if "chunking" in dp:
                flat["chunking"] = ChunkingConfig(**dp["chunking"])
        
        # Agents settings
        if "agents" in yaml_config:
            flat["agents"] = AgentsConfig(**yaml_config["agents"])
        
        # Quality gates
        if "quality_gates" in yaml_config:
            qg = yaml_config["quality_gates"]
            flat["quality_gates"] = QualityGatesConfig(
                enabled=qg.get("enabled", True),
                auto_approve_threshold=qg.get("thresholds", {}).get("auto_approve", 0.85),
                human_review_threshold=qg.get("thresholds", {}).get("human_review", 0.70),
                auto_reject_threshold=qg.get("thresholds", {}).get("auto_reject", 0.50),
                blocking_severities=qg.get("blocking_severities", ["critical", "major"])
            )
        
        # RAG settings
        if "rag" in yaml_config:
            rag = yaml_config["rag"]
            flat["rag"] = RAGConfig(
                hybrid_search_enabled=rag.get("hybrid_search", {}).get("enabled", True),
                keyword_weight=rag.get("hybrid_search", {}).get("keyword_weight", 0.3),
                semantic_weight=rag.get("hybrid_search", {}).get("semantic_weight", 0.7),
                multi_hop_enabled=rag.get("multi_hop", {}).get("enabled", True),
                max_hops=rag.get("multi_hop", {}).get("max_hops", 3),
                reranking_enabled=rag.get("reranking", {}).get("enabled", True),
                top_k=rag.get("reranking", {}).get("top_k", 5)
            )
        
        # UI settings
        if "ui" in yaml_config:
            ui = yaml_config["ui"]
            gradio = ui.get("gradio", {})
            flat["ui"] = UIConfig(
                server_name=gradio.get("server_name", "127.0.0.1"),
                server_port=gradio.get("server_port", 7860),
                share=gradio.get("share", False),
                theme=ui.get("theme", "soft")
            )
        
        # Performance settings
        if "performance" in yaml_config:
            perf = yaml_config["performance"]
            flat["performance"] = PerformanceConfig(
                max_memory_mb=perf.get("memory", {}).get("max_memory_mb", 8192),
                batch_size=perf.get("batch_processing", {}).get("batch_size", 4),
                max_workers=perf.get("batch_processing", {}).get("max_workers", 2),
                lazy_load=perf.get("model_loading", {}).get("lazy_load", True)
            )
        
        # Paths
        if "paths" in yaml_config:
            paths = yaml_config["paths"]
            flat["data_dir"] = Path(paths.get("data", "./data"))
            flat["specs_dir"] = Path(paths.get("specifications", "./data/specifications"))
            flat["reports_dir"] = Path(paths.get("reports", "./data/reports"))
            flat["cache_dir"] = Path(paths.get("cache", "./data/cache"))
            flat["logs_dir"] = Path(paths.get("logs", "./logs"))
        
        return flat
    
    def ensure_directories(self):
        """Create all required directories if they don't exist."""
        directories = [
            self.data_dir,
            self.specs_dir,
            self.reports_dir,
            self.cache_dir,
            self.logs_dir,
            Path(self.vector_db.persist_directory)
        ]
        
        for directory in directories:
            directory.mkdir(parents=True, exist_ok=True)
            logger.debug(f"Ensured directory exists: {directory}")


# Global settings instance
_settings: Optional[Settings] = None


def get_settings(config_path: str = "config/settings.yaml") -> Settings:
    """
    Get the global settings instance, loading from config if not already loaded.
    
    Args:
        config_path: Path to configuration file
        
    Returns:
        Settings instance
    """
    global _settings
    
    if _settings is None:
        _settings = Settings.from_yaml(config_path)
        _settings.ensure_directories()
        logger.info(f"Loaded settings from {config_path}")
    
    return _settings


def reload_settings(config_path: str = "config/settings.yaml") -> Settings:
    """
    Force reload settings from configuration file.
    
    Args:
        config_path: Path to configuration file
        
    Returns:
        Fresh Settings instance
    """
    global _settings
    _settings = Settings.from_yaml(config_path)
    _settings.ensure_directories()
    logger.info(f"Reloaded settings from {config_path}")
    return _settings
