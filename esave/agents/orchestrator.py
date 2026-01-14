"""
Agent Orchestrator

Manages the validation workflow using LangGraph.
Coordinates multiple specialized agents for comprehensive validation.
"""

from datetime import datetime
from typing import Any, Callable, Dict, List, Literal, Optional, TypedDict, Annotated
from loguru import logger

from esave.core.config import Settings
from esave.core.models import (
    AgentResult,
    AgentType,
    Document,
    Finding,
    Severity,
    ValidationResult,
    ValidationStatus,
    WorkflowState
)
from esave.rag.vector_store import VectorStore
from esave.rag.retriever import HybridRetriever


class GraphState(TypedDict):
    """State for the LangGraph workflow."""
    document: Optional[Document]
    context: Dict[str, Any]
    current_agent: Optional[str]
    completed_agents: List[str]
    agent_results: Dict[str, AgentResult]
    all_findings: List[Finding]
    iteration: int
    should_continue: bool
    error: Optional[str]
    final_result: Optional[ValidationResult]


class AgentOrchestrator:
    """
    Orchestrates the validation workflow.
    
    Uses a supervisor pattern to:
    1. Route tasks to appropriate agents
    2. Collect and consolidate findings
    3. Resolve conflicts between agents
    4. Apply quality gates
    """
    
    def __init__(
        self,
        llm,
        vector_store: VectorStore,
        settings: Settings
    ):
        """
        Initialize the orchestrator.
        
        Args:
            llm: LLM instance
            vector_store: Vector store instance
            settings: Application settings
        """
        self.llm = llm
        self.vector_store = vector_store
        self.settings = settings
        
        # Initialize retriever
        self.retriever = HybridRetriever(
            vector_store=vector_store,
            llm=llm,
            keyword_weight=settings.rag.keyword_weight,
            semantic_weight=settings.rag.semantic_weight,
            max_hops=settings.rag.max_hops,
            top_k=settings.rag.top_k
        )
        
        # Initialize agents
        self._agents = {}
        self._init_agents()
        
        # Build workflow graph
        self._graph = None
        self._build_graph()
        
        logger.info("Agent orchestrator initialized")
    
    def _init_agents(self):
        """Initialize all specialized agents."""
        from esave.agents.supervisor import SupervisorAgent
        from esave.agents.technical_writer import TechnicalWriterAgent
        from esave.agents.compliance_validator import ComplianceValidatorAgent
        from esave.agents.flow_validator import FlowValidatorAgent
        from esave.agents.design_validator import DesignValidatorAgent
        
        agent_configs = self.settings.agents
        
        # Supervisor
        self._supervisor = SupervisorAgent(
            llm=self.llm,
            settings=self.settings
        )
        
        # Technical Writer Agent
        if agent_configs.technical_writer.enabled:
            self._agents[AgentType.TECHNICAL_WRITER] = TechnicalWriterAgent(
                llm=self.llm,
                vector_store=self.vector_store,
                retriever=self.retriever,
                settings=self.settings
            )
        
        # Compliance Validator Agent
        if agent_configs.compliance_validator.enabled:
            self._agents[AgentType.COMPLIANCE_VALIDATOR] = ComplianceValidatorAgent(
                llm=self.llm,
                vector_store=self.vector_store,
                retriever=self.retriever,
                settings=self.settings
            )
        
        # Flow Validator Agent
        if agent_configs.flow_validator.enabled:
            self._agents[AgentType.FLOW_VALIDATOR] = FlowValidatorAgent(
                llm=self.llm,
                vector_store=self.vector_store,
                retriever=self.retriever,
                settings=self.settings
            )
        
        # Design Validator Agent
        if agent_configs.design_validator.enabled:
            self._agents[AgentType.DESIGN_VALIDATOR] = DesignValidatorAgent(
                llm=self.llm,
                vector_store=self.vector_store,
                retriever=self.retriever,
                settings=self.settings
            )
        
        logger.debug(f"Initialized {len(self._agents)} validation agents")
    
    def _build_graph(self):
        """Build the LangGraph workflow."""
        try:
            from langgraph.graph import StateGraph, END
            
            # Create graph
            workflow = StateGraph(GraphState)
            
            # Add nodes
            workflow.add_node("supervisor", self._supervisor_node)
            workflow.add_node("technical_writer", self._create_agent_node(AgentType.TECHNICAL_WRITER))
            workflow.add_node("compliance_validator", self._create_agent_node(AgentType.COMPLIANCE_VALIDATOR))
            workflow.add_node("flow_validator", self._create_agent_node(AgentType.FLOW_VALIDATOR))
            workflow.add_node("design_validator", self._create_agent_node(AgentType.DESIGN_VALIDATOR))
            workflow.add_node("consolidate", self._consolidate_node)
            
            # Set entry point
            workflow.set_entry_point("supervisor")
            
            # Add conditional edges from supervisor
            workflow.add_conditional_edges(
                "supervisor",
                self._route_from_supervisor,
                {
                    "technical_writer": "technical_writer",
                    "compliance_validator": "compliance_validator",
                    "flow_validator": "flow_validator",
                    "design_validator": "design_validator",
                    "consolidate": "consolidate",
                    "end": END
                }
            )
            
            # Add edges from agents back to supervisor
            for agent_name in ["technical_writer", "compliance_validator", "flow_validator", "design_validator"]:
                workflow.add_edge(agent_name, "supervisor")
            
            # Add edge from consolidate to end
            workflow.add_edge("consolidate", END)
            
            # Compile
            self._graph = workflow.compile()
            logger.debug("Workflow graph compiled successfully")
            
        except ImportError:
            logger.warning("LangGraph not available, using fallback orchestration")
            self._graph = None
    
    def _supervisor_node(self, state: GraphState) -> GraphState:
        """Supervisor node that decides next action."""
        logger.debug(f"Supervisor: iteration {state['iteration']}")
        
        # Check iteration limit
        if state["iteration"] >= 10:
            state["should_continue"] = False
            state["current_agent"] = None
            return state
        
        # Determine which agents still need to run
        validation_types = state["context"].get("validation_types", [])
        
        type_to_agent = {
            "technical": AgentType.TECHNICAL_WRITER,
            "compliance": AgentType.COMPLIANCE_VALIDATOR,
            "flow": AgentType.FLOW_VALIDATOR,
            "design": AgentType.DESIGN_VALIDATOR
        }
        
        # Find next agent to run
        for val_type, agent_type in type_to_agent.items():
            if val_type in validation_types:
                agent_key = agent_type.value
                if agent_key not in state["completed_agents"]:
                    if agent_type in self._agents:
                        state["current_agent"] = agent_key
                        state["iteration"] += 1
                        return state
        
        # All agents complete
        state["should_continue"] = False
        state["current_agent"] = None
        return state
    
    def _create_agent_node(self, agent_type: AgentType) -> Callable:
        """Create a node function for an agent."""
        def agent_node(state: GraphState) -> GraphState:
            agent = self._agents.get(agent_type)
            
            if not agent:
                logger.warning(f"Agent {agent_type} not available")
                state["completed_agents"].append(agent_type.value)
                return state
            
            # Create workflow state for agent
            workflow_state = WorkflowState(
                document=state["document"],
                context=state["context"]
            )
            
            # Run agent
            result = agent.run(workflow_state)
            
            # Store result
            state["agent_results"][agent_type.value] = result
            state["all_findings"].extend(result.findings)
            state["completed_agents"].append(agent_type.value)
            
            return state
        
        return agent_node
    
    def _consolidate_node(self, state: GraphState) -> GraphState:
        """Consolidate all findings and create final result."""
        logger.debug("Consolidating validation results")
        
        # Create validation result
        result = ValidationResult(
            document_id=state["document"].id if state["document"] else "",
            document_title=state["document"].metadata.title if state["document"] else "",
            status=ValidationStatus.COMPLETED,
            agent_results={
                AgentType(k): v for k, v in state["agent_results"].items()
            },
            all_findings=state["all_findings"]
        )
        
        # Group findings by severity
        for finding in result.all_findings:
            if finding.severity not in result.findings_by_severity:
                result.findings_by_severity[finding.severity] = []
            result.findings_by_severity[finding.severity].append(finding)
        
        # Calculate overall score
        result.calculate_overall_score()
        
        # Apply quality gates
        quality_gates = self.settings.quality_gates
        
        if quality_gates.enabled:
            if result.overall_score >= quality_gates.auto_approve_threshold:
                result.quality_gate_passed = True
                result.requires_human_review = False
            elif result.overall_score >= quality_gates.human_review_threshold:
                result.quality_gate_passed = False
                result.requires_human_review = True
            else:
                result.quality_gate_passed = False
                result.requires_human_review = True
        
        # Check for blocking severities
        blocking = quality_gates.blocking_severities
        
        def get_severity_value(severity):
            """Get severity string value, handling both enum and string."""
            if hasattr(severity, 'value'):
                return severity.value
            return str(severity).lower()
        
        has_blocking = any(
            get_severity_value(f.severity) in blocking for f in result.all_findings
        )
        
        if has_blocking:
            result.quality_gate_passed = False
            result.requires_human_review = True
        
        result.completed_at = datetime.now()
        result.execution_time_seconds = (
            result.completed_at - result.started_at
        ).total_seconds()
        
        state["final_result"] = result
        
        return state
    
    def _route_from_supervisor(self, state: GraphState) -> str:
        """Route to next node based on supervisor decision."""
        if not state["should_continue"] and not state["current_agent"]:
            # Check if any agents ran
            if state["completed_agents"]:
                return "consolidate"
            return "end"
        
        current = state["current_agent"]
        if current:
            return current
        
        return "consolidate"
    
    def run_validation(self, state: WorkflowState) -> ValidationResult:
        """
        Run the complete validation workflow.
        
        Args:
            state: Initial workflow state with document
            
        Returns:
            ValidationResult with all findings
        """
        logger.info(f"Starting validation for: {state.document.metadata.title}")
        start_time = datetime.now()
        
        # Initialize graph state
        graph_state: GraphState = {
            "document": state.document,
            "context": state.context,
            "current_agent": None,
            "completed_agents": [],
            "agent_results": {},
            "all_findings": [],
            "iteration": 0,
            "should_continue": True,
            "error": None,
            "final_result": None
        }
        
        if self._graph:
            # Use LangGraph
            try:
                final_state = self._graph.invoke(graph_state)
                
                if final_state.get("final_result"):
                    return final_state["final_result"]
                    
            except Exception as e:
                logger.error(f"Graph execution failed: {e}")
                # Fall through to manual execution
        
        # Fallback: Manual orchestration
        return self._manual_orchestration(graph_state)
    
    def _manual_orchestration(self, state: GraphState) -> ValidationResult:
        """
        Fallback orchestration without LangGraph.
        """
        logger.info("Using manual orchestration")
        
        validation_types = state["context"].get("validation_types", [])
        
        type_to_agent = {
            "technical": AgentType.TECHNICAL_WRITER,
            "compliance": AgentType.COMPLIANCE_VALIDATOR,
            "flow": AgentType.FLOW_VALIDATOR,
            "design": AgentType.DESIGN_VALIDATOR
        }
        
        # Run each requested validation
        for val_type in validation_types:
            agent_type = type_to_agent.get(val_type)
            if agent_type and agent_type in self._agents:
                agent = self._agents[agent_type]
                
                workflow_state = WorkflowState(
                    document=state["document"],
                    context=state["context"]
                )
                
                try:
                    result = agent.run(workflow_state)
                    state["agent_results"][agent_type.value] = result
                    state["all_findings"].extend(result.findings)
                    state["completed_agents"].append(agent_type.value)
                except Exception as e:
                    logger.error(f"Agent {agent_type} failed: {e}")
        
        # Consolidate
        state = self._consolidate_node(state)
        
        return state["final_result"]
    
    def get_agent_status(self) -> Dict[str, Any]:
        """Get status of all agents."""
        return {
            "agents": {
                agent_type.value: {
                    "enabled": True,
                    "type": agent_type.value
                }
                for agent_type in self._agents.keys()
            },
            "supervisor": {
                "enabled": True
            }
        }
