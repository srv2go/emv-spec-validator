"""
ESAVE Data Models

Pydantic models for documents, findings, validation results, and reports.
"""

from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field
import uuid


# =============================================================================
# ENUMERATIONS
# =============================================================================

class Severity(str, Enum):
    """Finding severity levels."""
    CRITICAL = "critical"
    MAJOR = "major"
    MINOR = "minor"
    INFORMATIONAL = "informational"


class ValidationStatus(str, Enum):
    """Validation workflow status."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    REQUIRES_REVIEW = "requires_review"


class DocumentType(str, Enum):
    """Types of documents that can be processed."""
    SPECIFICATION = "specification"
    EMV_BOOK = "emv_book"
    NETWORK_SPEC = "network_spec"
    SECURITY_STANDARD = "security_standard"
    REGULATORY = "regulatory"
    REFERENCE = "reference"
    DRAFT = "draft"


class FormFactor(str, Enum):
    """Payment form factors."""
    CONTACT = "contact"
    CONTACTLESS = "contactless"
    HCE = "hce"
    SECURE_ELEMENT = "secure_element"
    DUAL_INTERFACE = "dual_interface"
    MOBILE = "mobile"


class PaymentNetwork(str, Enum):
    """Payment networks."""
    VISA = "visa"
    MASTERCARD = "mastercard"
    AMEX = "amex"
    DISCOVER = "discover"
    JCB = "jcb"
    UNIONPAY = "unionpay"
    INTERAC = "interac"
    GENERIC_EMV = "generic_emv"


class AgentType(str, Enum):
    """Types of validation agents."""
    SUPERVISOR = "supervisor"
    TECHNICAL_WRITER = "technical_writer"
    COMPLIANCE_VALIDATOR = "compliance_validator"
    FLOW_VALIDATOR = "flow_validator"
    DESIGN_VALIDATOR = "design_validator"


# =============================================================================
# DOCUMENT MODELS
# =============================================================================

class DocumentMetadata(BaseModel):
    """Metadata for a document."""
    title: str
    version: Optional[str] = None
    date: Optional[datetime] = None
    author: Optional[str] = None
    network: Optional[PaymentNetwork] = None
    form_factors: List[FormFactor] = Field(default_factory=list)
    document_type: DocumentType = DocumentType.SPECIFICATION
    page_count: int = 0
    word_count: int = 0
    language: str = "en"
    tags: List[str] = Field(default_factory=list)
    custom_metadata: Dict[str, Any] = Field(default_factory=dict)


class Chunk(BaseModel):
    """A chunk of document content for vector storage."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    document_id: str
    content: str
    chunk_index: int
    start_page: Optional[int] = None
    end_page: Optional[int] = None
    section_title: Optional[str] = None
    embedding: Optional[List[float]] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    
    class Config:
        json_encoders = {
            uuid.UUID: str
        }


class Document(BaseModel):
    """A processed document."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    file_path: Path
    file_name: str
    file_type: str
    content: str
    chunks: List[Chunk] = Field(default_factory=list)
    metadata: DocumentMetadata
    processed_at: datetime = Field(default_factory=datetime.now)
    checksum: Optional[str] = None
    
    class Config:
        arbitrary_types_allowed = True
        json_encoders = {
            Path: str,
            datetime: lambda v: v.isoformat()
        }


# =============================================================================
# FINDING MODELS
# =============================================================================

class SourceReference(BaseModel):
    """Reference to a source document for a finding."""
    document_id: str
    document_title: str
    section: Optional[str] = None
    page: Optional[int] = None
    line: Optional[int] = None
    quote: Optional[str] = None
    confidence: float = 1.0


class Finding(BaseModel):
    """A validation finding."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    description: str
    severity: Severity
    category: str
    agent: AgentType
    location: Optional[str] = None
    recommendation: Optional[str] = None
    sources: List[SourceReference] = Field(default_factory=list)
    related_findings: List[str] = Field(default_factory=list)  # Finding IDs
    confidence_score: float = Field(ge=0.0, le=1.0, default=0.8)
    auto_fixable: bool = False
    fix_suggestion: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.now)
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class FindingGroup(BaseModel):
    """A group of related findings."""
    category: str
    findings: List[Finding]
    total_count: int
    severity_breakdown: Dict[Severity, int]


# =============================================================================
# VALIDATION MODELS
# =============================================================================

class AgentResult(BaseModel):
    """Result from a single agent's validation."""
    agent: AgentType
    status: ValidationStatus
    findings: List[Finding] = Field(default_factory=list)
    score: float = Field(ge=0.0, le=1.0, default=0.0)
    execution_time_seconds: float = 0.0
    error_message: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ComplianceMapping(BaseModel):
    """Mapping of specification requirements to compliance frameworks."""
    requirement_id: str
    requirement_text: str
    framework: str  # e.g., "EMV Book 3", "PCI DSS 4.0"
    framework_section: str
    compliance_status: str  # "compliant", "non_compliant", "partial", "not_applicable"
    evidence: List[str] = Field(default_factory=list)
    gaps: List[str] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)


class InteroperabilityResult(BaseModel):
    """Interoperability analysis result."""
    source_form_factor: FormFactor
    target_form_factor: FormFactor
    compatible: bool
    compatibility_score: float = Field(ge=0.0, le=1.0)
    issues: List[str] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)


class BackwardCompatibilityResult(BaseModel):
    """Backward compatibility analysis result."""
    previous_version: str
    current_version: str
    breaking_changes: List[Dict[str, str]] = Field(default_factory=list)
    deprecations: List[Dict[str, str]] = Field(default_factory=list)
    new_features: List[Dict[str, str]] = Field(default_factory=list)
    migration_guide: Optional[str] = None


class ValidationResult(BaseModel):
    """Complete validation result."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    document_id: str
    document_title: str
    status: ValidationStatus
    overall_score: float = Field(default=0.0, ge=0.0, le=1.0)  # Default to 0, calculated later
    agent_results: Dict[AgentType, AgentResult] = Field(default_factory=dict)
    all_findings: List[Finding] = Field(default_factory=list)
    findings_by_severity: Dict[Severity, List[Finding]] = Field(default_factory=dict)
    compliance_mappings: List[ComplianceMapping] = Field(default_factory=list)
    interoperability_matrix: List[InteroperabilityResult] = Field(default_factory=list)
    backward_compatibility: Optional[BackwardCompatibilityResult] = None
    quality_gate_passed: bool = False
    requires_human_review: bool = False
    started_at: datetime = Field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    execution_time_seconds: float = 0.0
    
    def add_finding(self, finding: Finding):
        """Add a finding and update severity breakdown."""
        self.all_findings.append(finding)
        if finding.severity not in self.findings_by_severity:
            self.findings_by_severity[finding.severity] = []
        self.findings_by_severity[finding.severity].append(finding)
    
    def calculate_overall_score(self):
        """Calculate overall score from agent results."""
        if not self.agent_results:
            return 0.0
        
        # Weighted average of agent scores
        weights = {
            AgentType.COMPLIANCE_VALIDATOR: 0.35,
            AgentType.FLOW_VALIDATOR: 0.25,
            AgentType.TECHNICAL_WRITER: 0.20,
            AgentType.DESIGN_VALIDATOR: 0.20
        }
        
        total_weight = 0.0
        weighted_score = 0.0
        
        for agent_type, result in self.agent_results.items():
            weight = weights.get(agent_type, 0.1)
            weighted_score += result.score * weight
            total_weight += weight
        
        self.overall_score = weighted_score / total_weight if total_weight > 0 else 0.0
        return self.overall_score
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat() if v else None
        }


# =============================================================================
# REPORT MODELS
# =============================================================================

class ExecutiveSummary(BaseModel):
    """Executive summary section of a report."""
    overall_assessment: str
    key_findings: List[str]
    critical_issues_count: int
    recommendations_summary: List[str]
    compliance_score: float
    readiness_level: str  # "production_ready", "needs_revision", "major_rework"


class ReportSection(BaseModel):
    """A section of the validation report."""
    title: str
    content: str
    findings: List[Finding] = Field(default_factory=list)
    charts_data: Dict[str, Any] = Field(default_factory=dict)
    tables_data: List[Dict[str, Any]] = Field(default_factory=list)


class ValidationReport(BaseModel):
    """Complete validation report."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    generated_at: datetime = Field(default_factory=datetime.now)
    validation_result: ValidationResult
    executive_summary: ExecutiveSummary
    sections: List[ReportSection] = Field(default_factory=list)
    appendices: Dict[str, Any] = Field(default_factory=dict)
    export_formats: List[str] = Field(default_factory=lambda: ["html", "pdf", "json"])
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


# =============================================================================
# WORKFLOW MODELS
# =============================================================================

class WorkflowState(BaseModel):
    """State of the validation workflow for LangGraph."""
    document: Optional[Document] = None
    current_agent: Optional[AgentType] = None
    completed_agents: List[AgentType] = Field(default_factory=list)
    agent_results: Dict[str, AgentResult] = Field(default_factory=dict)
    all_findings: List[Finding] = Field(default_factory=list)
    context: Dict[str, Any] = Field(default_factory=dict)
    iteration: int = 0
    max_iterations: int = 10
    should_continue: bool = True
    error: Optional[str] = None
    
    class Config:
        arbitrary_types_allowed = True


class ChatMessage(BaseModel):
    """A message in the chat interface."""
    role: str  # "user", "assistant", "system"
    content: str
    timestamp: datetime = Field(default_factory=datetime.now)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ConversationHistory(BaseModel):
    """History of a conversation session."""
    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    messages: List[ChatMessage] = Field(default_factory=list)
    context: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)


# =============================================================================
# FEEDBACK MODELS
# =============================================================================

class FeedbackType(str, Enum):
    """Types of user feedback."""
    CORRECT = "correct"
    INCORRECT = "incorrect"
    PARTIAL = "partial"
    MISSING = "missing"
    SUGGESTION = "suggestion"


class UserFeedback(BaseModel):
    """User feedback on a finding."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    finding_id: str
    feedback_type: FeedbackType
    comment: Optional[str] = None
    corrected_value: Optional[str] = None
    user_id: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.now)


# =============================================================================
# PRODUCT CATALOG MODELS (for market-specific implementations)
# =============================================================================

class ProductFeature(BaseModel):
    """A feature for a payment product."""
    name: str
    description: str
    form_factors: List[FormFactor]
    networks: List[PaymentNetwork]
    mandatory: bool = False
    implementation_complexity: str  # "low", "medium", "high"


class ProductCatalogEntry(BaseModel):
    """An entry in the product catalog."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    description: str
    target_market: str
    form_factors: List[FormFactor]
    networks: List[PaymentNetwork]
    features: List[ProductFeature]
    estimated_time_to_market: str
    dependencies: List[str] = Field(default_factory=list)
    regulatory_requirements: List[str] = Field(default_factory=list)


# =============================================================================
# ROADMAP MODELS
# =============================================================================

class RoadmapItem(BaseModel):
    """An item on the implementation roadmap."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    description: str
    priority: str  # "critical", "high", "medium", "low"
    estimated_effort: str  # "small", "medium", "large", "epic"
    dependencies: List[str] = Field(default_factory=list)
    target_quarter: Optional[str] = None
    status: str = "planned"  # "planned", "in_progress", "completed", "blocked"
    related_findings: List[str] = Field(default_factory=list)


class ImplementationRoadmap(BaseModel):
    """Complete implementation roadmap."""
    title: str
    version: str
    generated_at: datetime = Field(default_factory=datetime.now)
    items: List[RoadmapItem] = Field(default_factory=list)
    phases: Dict[str, List[str]] = Field(default_factory=dict)  # phase -> item IDs
    critical_path: List[str] = Field(default_factory=list)  # item IDs
