"""
Base Agent Class

Abstract base class for all validation agents.
"""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, List, Optional
from loguru import logger

from esave.core.models import (
    AgentResult,
    AgentType,
    Document,
    Finding,
    Severity,
    ValidationStatus,
    WorkflowState
)


class BaseAgent(ABC):
    """
    Abstract base class for validation agents.
    
    All agents must implement:
    - validate(): Main validation logic
    - get_agent_type(): Return agent type enum
    """
    
    def __init__(
        self,
        llm,
        vector_store=None,
        retriever=None,
        settings=None
    ):
        """
        Initialize the agent.
        
        Args:
            llm: LLM instance for reasoning
            vector_store: Vector store for document retrieval
            retriever: Hybrid retriever instance
            settings: Application settings
        """
        self.llm = llm
        self.vector_store = vector_store
        self.retriever = retriever
        self.settings = settings
        
        self._name = self.__class__.__name__
        logger.debug(f"Initialized agent: {self._name}")
    
    @abstractmethod
    def get_agent_type(self) -> AgentType:
        """Return the agent type."""
        pass
    
    @abstractmethod
    def validate(
        self,
        document: Document,
        context: Dict[str, Any]
    ) -> AgentResult:
        """
        Perform validation on a document.
        
        Args:
            document: Document to validate
            context: Validation context and parameters
            
        Returns:
            AgentResult with findings
        """
        pass
    
    def run(self, state: WorkflowState) -> AgentResult:
        """
        Run the agent as part of the workflow.
        
        Args:
            state: Current workflow state
            
        Returns:
            AgentResult
        """
        start_time = datetime.now()
        
        try:
            logger.info(f"{self._name} starting validation")
            
            result = self.validate(
                document=state.document,
                context=state.context
            )
            
            # Calculate execution time
            end_time = datetime.now()
            result.execution_time_seconds = (end_time - start_time).total_seconds()
            
            logger.info(
                f"{self._name} completed: {len(result.findings)} findings, "
                f"score: {result.score:.2f}"
            )
            
            return result
            
        except Exception as e:
            logger.error(f"{self._name} failed: {e}")
            
            return AgentResult(
                agent=self.get_agent_type(),
                status=ValidationStatus.FAILED,
                findings=[],
                score=0.0,
                error_message=str(e)
            )
    
    def create_finding(
        self,
        title: str,
        description: str,
        severity: Severity,
        category: str,
        location: Optional[str] = None,
        recommendation: Optional[str] = None,
        confidence: float = 0.8,
        sources: Optional[List[Dict]] = None
    ) -> Finding:
        """
        Create a standardized finding.
        
        Args:
            title: Finding title
            description: Detailed description
            severity: Severity level
            category: Finding category
            location: Location in document
            recommendation: Suggested fix
            confidence: Confidence score
            sources: Source references
            
        Returns:
            Finding object
        """
        from esave.core.models import SourceReference
        
        source_refs = []
        if sources:
            for src in sources:
                source_refs.append(SourceReference(
                    document_id=src.get("document_id", ""),
                    document_title=src.get("document_title", ""),
                    section=src.get("section"),
                    page=src.get("page"),
                    quote=src.get("quote")
                ))
        
        return Finding(
            title=title,
            description=description,
            severity=severity,
            category=category,
            agent=self.get_agent_type(),
            location=location,
            recommendation=recommendation,
            sources=source_refs,
            confidence_score=confidence
        )
    
    def retrieve_context(
        self,
        query: str,
        top_k: int = 5,
        collections: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        Retrieve relevant context from the knowledge base.
        
        Args:
            query: Search query
            top_k: Number of results
            collections: Collections to search
            
        Returns:
            List of relevant documents
        """
        if self.retriever:
            return self.retriever.retrieve(
                query=query,
                top_k=top_k,
                collections=collections
            )
        elif self.vector_store:
            if collections:
                results = []
                for coll in collections:
                    results.extend(
                        self.vector_store.search(query, coll, top_k)
                    )
                return results[:top_k]
            return self.vector_store.search_all_collections(query, top_k)
        
        return []
    
    def llm_analyze(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        json_mode: bool = False,
        task_description: Optional[str] = None
    ) -> str:
        """
        Use LLM for analysis.
        
        Args:
            prompt: Analysis prompt
            system_prompt: Optional system prompt
            json_mode: Whether to expect JSON output
            task_description: Description for busy status (defaults to agent name)
            
        Returns:
            LLM response content
        """
        if task_description is None:
            task_description = f"{self._name} analysis"
        
        response = self.llm.generate(
            prompt=prompt,
            system_prompt=system_prompt,
            json_mode=json_mode,
            task_description=task_description
        )
        return response.content
    
    def calculate_score(self, findings: List[Finding]) -> float:
        """
        Calculate overall score based on findings using diminishing returns.
        
        Uses exponential decay so many minor issues don't tank the score,
        but critical issues still have significant impact.
        
        Args:
            findings: List of findings
            
        Returns:
            Score from 0 to 1
        """
        if not findings:
            return 1.0  # No findings = perfect score
        
        # Severity weights - impact per finding
        weights_enum = {
            Severity.CRITICAL: 0.15,  # Reduced from 0.4
            Severity.MAJOR: 0.08,     # Reduced from 0.25
            Severity.MINOR: 0.03,     # Reduced from 0.1
            Severity.INFORMATIONAL: 0.01  # Reduced from 0.05
        }
        weights_str = {
            "critical": 0.15,
            "high": 0.10,
            "major": 0.08,
            "medium": 0.05,
            "minor": 0.03,
            "low": 0.02,
            "informational": 0.01,
            "info": 0.01
        }
        
        def get_weight(severity):
            """Get weight for a severity (enum or string)."""
            if severity in weights_enum:
                return weights_enum[severity]
            sev_str = severity.value.lower() if hasattr(severity, 'value') else str(severity).lower()
            return weights_str.get(sev_str, 0.03)
        
        # Calculate weighted penalty with diminishing returns
        # Each additional finding of same severity has less impact
        severity_counts = {}
        for f in findings:
            sev_str = f.severity.value.lower() if hasattr(f.severity, 'value') else str(f.severity).lower()
            severity_counts[sev_str] = severity_counts.get(sev_str, 0) + 1
        
        total_penalty = 0.0
        for f in findings:
            base_weight = get_weight(f.severity)
            sev_str = f.severity.value.lower() if hasattr(f.severity, 'value') else str(f.severity).lower()
            count = severity_counts.get(sev_str, 1)
            
            # Diminishing returns: sqrt(count) instead of count
            # So 4 critical findings = 2x penalty of 1, not 4x
            diminishing_factor = 1.0 / (1 + 0.1 * (count - 1))
            total_penalty += base_weight * diminishing_factor
        
        # Use exponential decay: score = e^(-penalty)
        # This ensures score is always between 0 and 1
        # and degrades gracefully with more findings
        import math
        score = math.exp(-total_penalty)
        
        # Apply floor for very poor specs (never below 5%)
        score = max(score, 0.05)
        
        # Round to avoid floating point display issues
        return round(score, 3)
