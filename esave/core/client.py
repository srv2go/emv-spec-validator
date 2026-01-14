"""
ESAVE Client

Main interface for interacting with the EMV Specification Validation Ecosystem.
"""

import asyncio
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
from loguru import logger

from esave.core.config import Settings, get_settings
from esave.core.models import (
    Document,
    DocumentType,
    Finding,
    FormFactor,
    PaymentNetwork,
    ValidationReport,
    ValidationResult,
    ValidationStatus,
    WorkflowState
)


class ESAVEClient:
    """
    Main client for the ESAVE system.
    
    Provides a simple interface for:
    - Document ingestion
    - Specification validation
    - Report generation
    - Interactive chat
    """
    
    def __init__(
        self,
        config_path: str = "config/settings.yaml",
        settings: Optional[Settings] = None
    ):
        """
        Initialize the ESAVE client.
        
        Args:
            config_path: Path to configuration file
            settings: Optional pre-loaded settings
        """
        self.settings = settings or get_settings(config_path)
        self._initialized = False
        
        # Components (lazy loaded)
        self._document_processor = None
        self._vector_store = None
        self._llm = None
        self._embedding_model = None
        self._orchestrator = None
        
        logger.info(f"ESAVE Client initialized (version {self.settings.app_version})")
    
    def initialize(self):
        """
        Initialize all components.
        
        Call this before using the client for the first time.
        """
        if self._initialized:
            logger.debug("Client already initialized")
            return
        
        logger.info("Initializing ESAVE components...")
        
        # Initialize components in order
        self._init_llm()
        self._init_embedding()
        self._init_vector_store()
        self._init_document_processor()
        self._init_orchestrator()
        
        # Auto-ingest reference documents for grounding
        self._init_reference_documents()
        
        self._initialized = True
        logger.info("ESAVE initialization complete")
    
    def _init_reference_documents(self):
        """
        Auto-ingest EMV reference documents for grounding.
        
        These documents prevent hallucination by providing authoritative sources.
        """
        reference_dir = Path("data/reference")
        
        if not reference_dir.exists():
            logger.debug("No reference directory found, skipping auto-ingestion")
            return
        
        reference_files = list(reference_dir.glob("*.md")) + list(reference_dir.glob("*.txt"))
        
        if not reference_files:
            logger.debug("No reference files found")
            return
        
        logger.info(f"Auto-ingesting {len(reference_files)} reference documents...")
        
        for ref_file in reference_files:
            try:
                # Check if already ingested (by filename)
                existing = self._vector_store.search(
                    query=ref_file.stem,
                    collection_name="emv_reference",
                    top_k=1
                )
                
                # Skip if already exists with same name
                if existing and ref_file.stem in str(existing):
                    logger.debug(f"Reference already ingested: {ref_file.name}")
                    continue
                
                # Process and ingest
                document = self._document_processor.process(
                    file_path=ref_file,
                    document_type=DocumentType.REFERENCE,
                    metadata={
                        "source": "esave_reference",
                        "authoritative": True,
                        "auto_ingested": True
                    }
                )
                
                self._vector_store.add_document(
                    document, 
                    collection_name="emv_reference"
                )
                
                logger.info(f"Reference ingested: {ref_file.name} ({len(document.chunks)} chunks)")
                
            except Exception as e:
                logger.warning(f"Failed to ingest reference {ref_file.name}: {e}")
    
    def _init_llm(self):
        """Initialize the LLM."""
        from esave.llm.ollama_client import OllamaLLM
        
        self._llm = OllamaLLM(
            model=self.settings.llm.model,
            base_url=self.settings.ollama.base_url,
            temperature=self.settings.llm.temperature,
            max_tokens=self.settings.llm.max_tokens
        )
        logger.debug(f"LLM initialized: {self.settings.llm.model}")
    
    def _init_embedding(self):
        """Initialize the embedding model."""
        from esave.llm.embeddings import EmbeddingModel
        
        self._embedding_model = EmbeddingModel(
            provider=self.settings.embedding.provider,
            model=self.settings.embedding.model,
            dimensions=self.settings.embedding.dimensions
        )
        logger.debug(f"Embedding model initialized: {self.settings.embedding.model}")
    
    def _init_vector_store(self):
        """Initialize the vector store."""
        from esave.rag.vector_store import VectorStore
        
        self._vector_store = VectorStore(
            persist_directory=self.settings.vector_db.persist_directory,
            embedding_model=self._embedding_model,
            collection_prefix=self.settings.vector_db.collection_prefix
        )
        logger.debug("Vector store initialized")
    
    def _init_document_processor(self):
        """Initialize the document processor."""
        from esave.ingestion.processor import DocumentProcessor
        
        self._document_processor = DocumentProcessor(
            chunk_size=self.settings.chunking.chunk_size,
            chunk_overlap=self.settings.chunking.chunk_overlap,
            embedding_model=self._embedding_model
        )
        logger.debug("Document processor initialized")
    
    def _init_orchestrator(self):
        """Initialize the agent orchestrator."""
        from esave.agents.orchestrator import AgentOrchestrator
        
        self._orchestrator = AgentOrchestrator(
            llm=self._llm,
            vector_store=self._vector_store,
            settings=self.settings
        )
        logger.debug("Agent orchestrator initialized")
    
    # =========================================================================
    # DOCUMENT INGESTION
    # =========================================================================
    
    def ingest_document(
        self,
        file_path: Union[str, Path],
        document_type: DocumentType = DocumentType.SPECIFICATION,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Document:
        """
        Ingest a document into the knowledge base.
        
        Args:
            file_path: Path to the document
            document_type: Type of document
            metadata: Optional additional metadata
            
        Returns:
            Processed Document object
        """
        if not self._initialized:
            self.initialize()
        
        file_path = Path(file_path)
        logger.info(f"Ingesting document: {file_path.name}")
        
        # Process document
        document = self._document_processor.process(
            file_path=file_path,
            document_type=document_type,
            metadata=metadata
        )
        
        # Store in vector database
        self._vector_store.add_document(document)
        
        logger.info(f"Document ingested: {document.id} ({len(document.chunks)} chunks)")
        return document
    
    def ingest_directory(
        self,
        directory_path: Union[str, Path],
        document_type: DocumentType = DocumentType.SPECIFICATION,
        recursive: bool = True
    ) -> List[Document]:
        """
        Ingest all documents from a directory.
        
        Args:
            directory_path: Path to the directory
            document_type: Type of documents
            recursive: Whether to process subdirectories
            
        Returns:
            List of processed Document objects
        """
        if not self._initialized:
            self.initialize()
        
        directory_path = Path(directory_path)
        documents = []
        
        # Get all supported files
        patterns = ["*.pdf", "*.docx", "*.txt", "*.md", "*.xml"]
        files = []
        
        for pattern in patterns:
            if recursive:
                files.extend(directory_path.rglob(pattern))
            else:
                files.extend(directory_path.glob(pattern))
        
        logger.info(f"Found {len(files)} documents in {directory_path}")
        
        for file_path in files:
            try:
                doc = self.ingest_document(file_path, document_type)
                documents.append(doc)
            except Exception as e:
                logger.error(f"Failed to ingest {file_path}: {e}")
        
        return documents
    
    # =========================================================================
    # VALIDATION
    # =========================================================================
    
    def validate(
        self,
        spec_path: Union[str, Path],
        validation_types: Optional[List[str]] = None,
        reference_specs: Optional[List[str]] = None,
        form_factors: Optional[List[Union[FormFactor, str]]] = None,
        networks: Optional[List[Union[PaymentNetwork, str]]] = None
    ) -> ValidationResult:
        """
        Validate a specification document.
        
        Args:
            spec_path: Path to the specification to validate
            validation_types: Types of validation to perform
                Options: "compliance", "flow", "technical", "design"
            reference_specs: IDs or names of reference specifications
            form_factors: Form factors to validate for (enum or string)
            networks: Payment networks to validate against (enum or string)
            
        Returns:
            ValidationResult with all findings
        """
        if not self._initialized:
            self.initialize()
        
        spec_path = Path(spec_path)
        logger.info(f"Starting validation: {spec_path.name}")
        
        # Default validation types
        if validation_types is None:
            validation_types = ["compliance", "flow", "technical", "design"]
        
        # Process the specification
        document = self._document_processor.process(spec_path)
        
        # IMPORTANT: Also add to vector store so it's searchable via chat
        # This was missing in previous versions - documents validated but not indexed
        try:
            self._vector_store.add_document(document, collection_name="specifications")
            logger.info(f"Document indexed for chat: {document.id}")
        except Exception as e:
            logger.warning(f"Failed to index document for chat: {e}")
        
        # Convert form_factors to strings (handle both enum and string inputs)
        ff_values = []
        for ff in (form_factors or []):
            if hasattr(ff, 'value'):
                ff_values.append(ff.value)
            else:
                ff_values.append(str(ff).lower())
        
        # Convert networks to strings (handle both enum and string inputs)
        net_values = []
        for n in (networks or []):
            if hasattr(n, 'value'):
                net_values.append(n.value)
            else:
                net_values.append(str(n).lower())
        
        # Create workflow state
        state = WorkflowState(
            document=document,
            context={
                "validation_types": validation_types,
                "reference_specs": reference_specs or [],
                "form_factors": ff_values,
                "networks": net_values
            }
        )
        
        # Run validation workflow
        result = self._orchestrator.run_validation(state)
        
        # Log result - handle both enum and string status
        status_str = result.status.value if hasattr(result.status, 'value') else str(result.status)
        logger.info(
            f"Validation complete: {status_str} "
            f"(score: {result.overall_score:.2f}, "
            f"findings: {len(result.all_findings)})"
        )
        
        return result
    
    async def validate_async(
        self,
        spec_path: Union[str, Path],
        **kwargs
    ) -> ValidationResult:
        """
        Async version of validate.
        """
        return await asyncio.to_thread(self.validate, spec_path, **kwargs)
    
    # =========================================================================
    # COMPARISON
    # =========================================================================
    
    def compare_specs(
        self,
        spec_path_1: Union[str, Path],
        spec_path_2: Union[str, Path],
        detailed: bool = True
    ) -> Dict[str, Any]:
        """
        Compare two specification versions.
        
        Args:
            spec_path_1: Path to first (older) specification
            spec_path_2: Path to second (newer) specification
            detailed: Whether to include detailed diff
            
        Returns:
            Comparison result with changes, additions, removals
        """
        if not self._initialized:
            self.initialize()
        
        from esave.analysis.comparator import SpecificationComparator
        
        comparator = SpecificationComparator(self._llm)
        
        doc1 = self._document_processor.process(Path(spec_path_1))
        doc2 = self._document_processor.process(Path(spec_path_2))
        
        return comparator.compare(doc1, doc2, detailed=detailed)
    
    # =========================================================================
    # REPORTING
    # =========================================================================
    
    def generate_report(
        self,
        validation_result: ValidationResult,
        output_path: Optional[Union[str, Path]] = None,
        format: str = "html"
    ) -> ValidationReport:
        """
        Generate a validation report.
        
        Args:
            validation_result: The validation result to report on
            output_path: Where to save the report (optional)
            format: Report format (html, pdf, docx, json, markdown)
            
        Returns:
            ValidationReport object
        """
        from esave.reports.generator import ReportGenerator
        
        generator = ReportGenerator(self.settings)
        report = generator.generate(validation_result)
        
        if output_path:
            output_path = Path(output_path)
            generator.export(report, output_path, format)
            logger.info(f"Report exported to {output_path}")
        
        return report
    
    # =========================================================================
    # INTERACTIVE CHAT
    # =========================================================================
    
    def chat(
        self,
        message: str,
        session_id: Optional[str] = None
    ) -> str:
        """
        Send a message to the interactive chat.
        
        Args:
            message: User message
            session_id: Optional session ID for conversation continuity
            
        Returns:
            Assistant response
        """
        if not self._initialized:
            self.initialize()
        
        from esave.chat.handler import ChatHandler
        
        handler = ChatHandler(
            llm=self._llm,
            vector_store=self._vector_store
        )
        
        return handler.handle_message(message, session_id)
    
    # =========================================================================
    # UTILITY METHODS
    # =========================================================================
    
    def list_documents(self) -> List[Dict[str, Any]]:
        """List all ingested documents."""
        if not self._initialized:
            self.initialize()
        
        return self._vector_store.list_documents()
    
    def search(
        self,
        query: str,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Search the knowledge base.
        
        Args:
            query: Search query
            top_k: Number of results to return
            filters: Optional metadata filters
            
        Returns:
            List of matching chunks with scores
        """
        if not self._initialized:
            self.initialize()
        
        return self._vector_store.search(query, top_k=top_k, filters=filters)
    
    def get_health_status(self) -> Dict[str, Any]:
        """Get the health status of all components."""
        status = {
            "initialized": self._initialized,
            "version": self.settings.app_version,
            "components": {}
        }
        
        if self._initialized:
            # Check LLM
            try:
                self._llm.health_check()
                status["components"]["llm"] = {"status": "healthy", "model": self.settings.llm.model}
            except Exception as e:
                status["components"]["llm"] = {"status": "unhealthy", "error": str(e)}
            
            # Check vector store
            try:
                doc_count = len(self._vector_store.list_documents())
                status["components"]["vector_store"] = {"status": "healthy", "documents": doc_count}
            except Exception as e:
                status["components"]["vector_store"] = {"status": "unhealthy", "error": str(e)}
        
        return status
    
    def shutdown(self):
        """Gracefully shutdown the client."""
        logger.info("Shutting down ESAVE client...")
        
        if self._vector_store:
            self._vector_store.persist()
        
        self._initialized = False
        logger.info("ESAVE client shutdown complete")
