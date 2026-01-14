"""
ESAVE Test Suite

Basic tests for POC verification.
"""

import pytest
from pathlib import Path


class TestConfiguration:
    """Test configuration loading."""
    
    def test_config_loading(self):
        """Test that configuration loads correctly."""
        from esave.core.config import get_settings
        
        settings = get_settings()
        
        assert settings is not None
        assert settings.llm is not None
        assert settings.vector_db is not None
    
    def test_config_directories(self):
        """Test that directories are created."""
        from esave.core.config import get_settings
        
        settings = get_settings()
        settings.ensure_directories()
        
        assert settings.data_dir.exists()
        assert settings.vector_db.persist_directory.exists()


class TestModels:
    """Test data models."""
    
    def test_finding_creation(self):
        """Test Finding model creation."""
        from esave.core.models import Finding, Severity, AgentType
        
        finding = Finding(
            title="Test Finding",
            description="This is a test finding",
            severity=Severity.MINOR,
            category="test",
            agent=AgentType.TECHNICAL_WRITER
        )
        
        assert finding.title == "Test Finding"
        assert finding.severity == Severity.MINOR
        assert finding.id is not None
    
    def test_validation_result_scoring(self):
        """Test ValidationResult score calculation."""
        from esave.core.models import (
            ValidationResult, AgentResult, Finding,
            Severity, AgentType, ValidationStatus
        )
        
        # Create findings
        findings = [
            Finding(
                title="Critical Issue",
                description="Test",
                severity=Severity.CRITICAL,
                category="test",
                agent=AgentType.COMPLIANCE_VALIDATOR
            ),
            Finding(
                title="Minor Issue",
                description="Test",
                severity=Severity.MINOR,
                category="test",
                agent=AgentType.TECHNICAL_WRITER
            )
        ]
        
        # Create agent results
        agent_results = [
            AgentResult(
                agent=AgentType.TECHNICAL_WRITER,
                status=ValidationStatus.COMPLETED,
                findings=[findings[1]],
                score=0.9
            ),
            AgentResult(
                agent=AgentType.COMPLIANCE_VALIDATOR,
                status=ValidationStatus.COMPLETED,
                findings=[findings[0]],
                score=0.6
            )
        ]
        
        # Create validation result
        result = ValidationResult(
            document_id="test-doc",
            document_title="Test Document",
            agent_results=agent_results
        )
        
        # Add findings and calculate score
        for f in findings:
            result.add_finding(f)
        
        result.calculate_overall_score()
        
        assert result.overall_score > 0
        assert result.overall_score <= 1.0
        assert len(result.all_findings) == 2


class TestDocumentProcessor:
    """Test document processing."""
    
    def test_processor_initialization(self):
        """Test processor can be initialized."""
        from esave.ingestion.processor import DocumentProcessor
        
        processor = DocumentProcessor(
            chunk_size=512,
            chunk_overlap=64
        )
        
        assert processor.chunk_size == 512
        assert processor.chunk_overlap == 64
    
    def test_text_chunking(self):
        """Test text chunking."""
        from esave.ingestion.processor import DocumentProcessor
        
        processor = DocumentProcessor(chunk_size=100, chunk_overlap=20)
        
        # Long text
        text = "This is a test sentence. " * 20
        chunks = processor._chunk_text(text)
        
        assert len(chunks) > 1
        assert all(len(c) <= 150 for c in chunks)  # Allow some overflow


class TestVectorStore:
    """Test vector store operations."""
    
    def test_vector_store_initialization(self):
        """Test vector store can be initialized."""
        from esave.rag.vector_store import VectorStore
        from esave.core.config import get_settings
        
        settings = get_settings()
        
        store = VectorStore(
            persist_directory=settings.data_dir / "test_chromadb",
            collection_names=["test_collection"]
        )
        
        assert store is not None
        assert "test_collection" in store.collections


class TestGraphStore:
    """Test graph store operations."""
    
    def test_inmemory_graph(self):
        """Test in-memory graph store."""
        from esave.rag.graph_store import InMemoryGraphStore, RequirementNode, Relationship
        
        graph = InMemoryGraphStore()
        
        # Add nodes
        node1 = RequirementNode(
            id="req-001",
            title="Authentication Required",
            content="Users must authenticate",
            source_document="spec-001",
            requirement_type="mandatory"
        )
        
        node2 = RequirementNode(
            id="req-002",
            title="Encryption Required",
            content="Data must be encrypted",
            source_document="spec-001",
            requirement_type="mandatory"
        )
        
        graph.add_node(node1)
        graph.add_node(node2)
        
        # Add relationship
        rel = Relationship(
            source_id="req-001",
            target_id="req-002",
            relationship_type="depends_on"
        )
        graph.add_relationship(rel)
        
        # Test retrieval
        retrieved = graph.get_node("req-001")
        assert retrieved is not None
        assert retrieved.title == "Authentication Required"
        
        # Test relationships
        related = graph.get_related_nodes("req-001", "depends_on")
        assert len(related) == 1
        assert related[0][0].id == "req-002"
        
        # Test statistics
        stats = graph.get_statistics()
        assert stats["total_nodes"] == 2
        assert stats["total_relationships"] == 1


class TestAgents:
    """Test agent components."""
    
    def test_supervisor_import(self):
        """Test supervisor agent can be imported."""
        from esave.agents import SupervisorAgent
        assert SupervisorAgent is not None
    
    def test_technical_writer_import(self):
        """Test technical writer agent can be imported."""
        from esave.agents import TechnicalWriterAgent
        assert TechnicalWriterAgent is not None
    
    def test_compliance_validator_import(self):
        """Test compliance validator agent can be imported."""
        from esave.agents import ComplianceValidatorAgent
        assert ComplianceValidatorAgent is not None
    
    def test_flow_validator_import(self):
        """Test flow validator agent can be imported."""
        from esave.agents import FlowValidatorAgent
        assert FlowValidatorAgent is not None
    
    def test_design_validator_import(self):
        """Test design validator agent can be imported."""
        from esave.agents import DesignValidatorAgent
        assert DesignValidatorAgent is not None


class TestStubSpecifications:
    """Test that stub specifications exist."""
    
    def test_hce_stub_exists(self):
        """Test HCE stub specification exists."""
        spec_path = Path("data/specifications/stub_dpas_hce_contactless_v1.md")
        assert spec_path.exists()
    
    def test_se_stub_exists(self):
        """Test SE stub specification exists."""
        spec_path = Path("data/specifications/stub_dpas_se_contactless_v1.md")
        assert spec_path.exists()
    
    def test_hce_stub_content(self):
        """Test HCE stub has expected content."""
        spec_path = Path("data/specifications/stub_dpas_hce_contactless_v1.md")
        content = spec_path.read_text()
        
        # Check for key sections
        assert "HCE" in content
        assert "D-PAS" in content
        assert "Transaction Flow" in content
        assert "Security" in content


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
