"""
Flow Validator Agent

Validates transaction flows, state machines, and process sequences.
"""

import json
import re
from typing import Any, Dict, List, Optional, Set, Tuple
from loguru import logger

from esave.agents.base import BaseAgent
from esave.core.models import (
    AgentResult,
    AgentType,
    Document,
    Finding,
    Severity,
    ValidationStatus
)


class FlowValidatorAgent(BaseAgent):
    """
    Flow Validator Agent for transaction and process flow validation.
    
    Validates:
    - Transaction sequences
    - State machine correctness
    - Error handling completeness
    - Timing requirements
    - Cryptographic operation sequences
    """
    
    # Standard EMV contact transaction states
    EMV_CONTACT_STATES = [
        "application_selection",
        "initiate_application_processing",
        "read_application_data",
        "offline_data_authentication",
        "processing_restrictions",
        "cardholder_verification",
        "terminal_risk_management",
        "terminal_action_analysis",
        "first_generate_ac",
        "issuer_authentication",
        "second_generate_ac",
        "issuer_script_processing"
    ]
    
    # Standard EMV contactless transaction states
    EMV_CONTACTLESS_STATES = [
        "collision_detection",
        "ppse_selection",
        "application_selection",
        "get_processing_options",
        "read_records",
        "offline_data_authentication",
        "cardholder_verification",
        "generate_ac",
        "field_off"
    ]
    
    # HCE-specific transaction states
    HCE_STATES = [
        "app_activation",
        "credential_check",
        "token_retrieval",
        "payment_initiation",
        "get_processing_options",
        "generate_cryptogram",
        "transaction_complete",
        "cloud_notification"
    ]
    
    # Required error handling scenarios
    ERROR_SCENARIOS = [
        "card_blocked",
        "application_blocked",
        "pin_blocked",
        "pin_try_limit_exceeded",
        "offline_declined",
        "online_declined",
        "issuer_authentication_failed",
        "timeout",
        "communication_error",
        "cryptogram_verification_failed"
    ]
    
    def get_agent_type(self) -> AgentType:
        return AgentType.FLOW_VALIDATOR
    
    def validate(
        self,
        document: Document,
        context: Dict[str, Any]
    ) -> AgentResult:
        """
        Perform flow validation.
        
        Args:
            document: Document to validate
            context: Validation context
            
        Returns:
            AgentResult with findings
        """
        findings = []
        
        # Determine flow type
        form_factors = context.get("form_factors", [])
        
        # 1. Validate transaction sequence
        sequence_findings = self._validate_sequence(document, form_factors)
        findings.extend(sequence_findings)
        
        # 2. Validate state machine
        state_findings = self._validate_state_machine(document, form_factors)
        findings.extend(state_findings)
        
        # 3. Validate error handling
        error_findings = self._validate_error_handling(document)
        findings.extend(error_findings)
        
        # 4. Validate timing requirements
        timing_findings = self._validate_timing(document, form_factors)
        findings.extend(timing_findings)
        
        # 5. Validate cryptographic flow
        crypto_findings = self._validate_crypto_flow(document)
        findings.extend(crypto_findings)
        
        # 6. LLM-based deep flow analysis
        llm_findings = self._llm_flow_analysis(document, context)
        findings.extend(llm_findings)
        
        # Calculate score
        score = self.calculate_score(findings)
        
        return AgentResult(
            agent=self.get_agent_type(),
            status=ValidationStatus.COMPLETED,
            findings=findings,
            score=score,
            metadata={
                "flow_types_validated": form_factors or ["generic"],
                "states_checked": len(self.EMV_CONTACT_STATES) + len(self.EMV_CONTACTLESS_STATES),
                "error_scenarios_checked": len(self.ERROR_SCENARIOS)
            }
        )
    
    def _validate_sequence(
        self,
        document: Document,
        form_factors: List[str]
    ) -> List[Finding]:
        """Validate transaction sequence completeness and correctness."""
        findings = []
        content = document.content.lower()
        
        # Determine which state sequence to check
        if "contactless" in form_factors or "contactless" in content:
            states_to_check = self.EMV_CONTACTLESS_STATES
            flow_type = "contactless"
        elif "hce" in form_factors or "hce" in content or "host card emulation" in content:
            states_to_check = self.HCE_STATES
            flow_type = "HCE"
        else:
            states_to_check = self.EMV_CONTACT_STATES
            flow_type = "contact"
        
        # Check for state coverage
        missing_states = []
        partial_states = []
        
        for state in states_to_check:
            # Convert state to searchable patterns
            state_patterns = [
                state.replace("_", " "),
                state.replace("_", "-"),
                state
            ]
            
            found = any(pattern in content for pattern in state_patterns)
            
            if not found:
                # Check for related terms
                related_terms = self._get_related_terms(state)
                partial_found = any(term in content for term in related_terms)
                
                if partial_found:
                    partial_states.append(state)
                else:
                    missing_states.append(state)
        
        if missing_states:
            findings.append(self.create_finding(
                title=f"Missing {flow_type.title()} Transaction States",
                description=f"The specification is missing coverage of {len(missing_states)} "
                           f"standard EMV {flow_type} transaction states: "
                           f"{', '.join(missing_states[:5])}{'...' if len(missing_states) > 5 else ''}",
                severity=Severity.CRITICAL if len(missing_states) > 3 else Severity.MAJOR,
                category="transaction_sequence",
                recommendation=f"Add sections covering the missing {flow_type} transaction states. "
                              f"Reference EMV {'Contactless ' if flow_type == 'contactless' else ''}Book 3 for flow requirements."
            ))
        
        if partial_states:
            findings.append(self.create_finding(
                title=f"Incomplete {flow_type.title()} State Coverage",
                description=f"Some transaction states have incomplete coverage: "
                           f"{', '.join(partial_states[:3])}",
                severity=Severity.MINOR,
                category="transaction_sequence",
                recommendation="Ensure complete documentation of each transaction state including "
                              "entry conditions, processing steps, and exit conditions."
            ))
        
        return findings
    
    def _get_related_terms(self, state: str) -> List[str]:
        """Get related terms for a state."""
        related_terms = {
            "application_selection": ["aid", "select", "pse", "ppse"],
            "get_processing_options": ["gpo", "pdol", "aip", "afl"],
            "read_application_data": ["read record", "afl", "sfi"],
            "offline_data_authentication": ["oda", "sda", "dda", "cda"],
            "cardholder_verification": ["cvm", "pin", "signature", "cdcvm"],
            "terminal_risk_management": ["floor limit", "velocity", "random"],
            "generate_ac": ["arqc", "tc", "aac", "cryptogram"],
            "generate_cryptogram": ["arqc", "tc", "cryptogram", "luk"]
        }
        return related_terms.get(state, [])
    
    def _validate_state_machine(
        self,
        document: Document,
        form_factors: List[str]
    ) -> List[Finding]:
        """Validate state machine correctness."""
        findings = []
        content = document.content.lower()
        
        # Look for state transition indicators
        transition_patterns = [
            r"if.*then.*go to",
            r"transition.*to",
            r"proceed.*to",
            r"move.*to.*state",
            r"when.*then"
        ]
        
        transitions_found = sum(
            len(re.findall(pattern, content, re.IGNORECASE))
            for pattern in transition_patterns
        )
        
        if transitions_found < 5:
            findings.append(self.create_finding(
                title="Limited State Transition Documentation",
                description="The specification has limited explicit state transition documentation. "
                           f"Only {transitions_found} transition patterns found.",
                severity=Severity.MAJOR,
                category="state_machine",
                recommendation="Document explicit state transitions with conditions. "
                              "Use format: 'IF [condition] THEN [transition to state]'"
            ))
        
        # Check for decision points
        decision_keywords = ["if", "when", "else", "otherwise", "shall", "may", "should"]
        decision_count = sum(
            content.count(kw) for kw in decision_keywords
        )
        
        if decision_count < 10:
            findings.append(self.create_finding(
                title="Insufficient Decision Logic",
                description="The specification may lack sufficient decision point documentation. "
                           "Clear decision logic is essential for implementation.",
                severity=Severity.MINOR,
                category="state_machine",
                recommendation="Add explicit decision points using SHALL/SHOULD/MAY terminology."
            ))
        
        # Check for invalid/terminal states
        terminal_keywords = ["end", "complete", "finish", "terminate", "final"]
        has_terminal_states = any(kw in content for kw in terminal_keywords)
        
        if not has_terminal_states:
            findings.append(self.create_finding(
                title="Missing Terminal States",
                description="No explicit terminal/completion states found in the specification.",
                severity=Severity.MINOR,
                category="state_machine",
                recommendation="Document transaction completion and terminal states explicitly."
            ))
        
        return findings
    
    def _validate_error_handling(self, document: Document) -> List[Finding]:
        """Validate error handling completeness."""
        findings = []
        content = document.content.lower()
        
        missing_errors = []
        
        for error_scenario in self.ERROR_SCENARIOS:
            # Convert to searchable pattern
            error_pattern = error_scenario.replace("_", " ")
            
            # Also check for related terms
            related = {
                "card_blocked": ["blocked card", "card is blocked"],
                "pin_try_limit_exceeded": ["pin try", "try counter", "try limit"],
                "offline_declined": ["offline decline", "decline offline"],
                "online_declined": ["online decline", "decline online", "issuer decline"],
                "timeout": ["timeout", "time out", "timed out"],
                "communication_error": ["communication error", "comm error", "link error"]
            }
            
            patterns = [error_pattern] + related.get(error_scenario, [])
            
            if not any(p in content for p in patterns):
                missing_errors.append(error_scenario)
        
        if missing_errors:
            severity = Severity.CRITICAL if len(missing_errors) > 5 else Severity.MAJOR
            
            findings.append(self.create_finding(
                title="Missing Error Handling Scenarios",
                description=f"The specification is missing documentation for {len(missing_errors)} "
                           f"error scenarios: {', '.join(missing_errors[:5])}"
                           f"{'...' if len(missing_errors) > 5 else ''}",
                severity=severity,
                category="error_handling",
                recommendation="Add error handling procedures for all scenarios. "
                              "Include recovery procedures and user messaging."
            ))
        
        # Check for generic error handling
        generic_error_keywords = ["error", "exception", "failure", "invalid"]
        error_sections = sum(
            len(re.findall(rf'\b{kw}\b', content, re.IGNORECASE))
            for kw in generic_error_keywords
        )
        
        if error_sections < 10:
            findings.append(self.create_finding(
                title="Limited Error Documentation",
                description="The specification has limited error-related documentation. "
                           "Comprehensive error handling is critical for robustness.",
                severity=Severity.MINOR,
                category="error_handling",
                recommendation="Add dedicated error handling section with all possible error conditions."
            ))
        
        return findings
    
    def _validate_timing(
        self,
        document: Document,
        form_factors: List[str]
    ) -> List[Finding]:
        """Validate timing requirements."""
        findings = []
        content = document.content.lower()
        
        # Check for timing specifications
        timing_patterns = [
            r'\d+\s*ms',
            r'\d+\s*millisecond',
            r'\d+\s*second',
            r'timeout',
            r'response time',
            r'processing time'
        ]
        
        timing_specs = sum(
            len(re.findall(pattern, content, re.IGNORECASE))
            for pattern in timing_patterns
        )
        
        is_contactless = "contactless" in form_factors or "contactless" in content
        
        if timing_specs < 3:
            findings.append(self.create_finding(
                title="Missing Timing Requirements",
                description="The specification lacks explicit timing requirements. "
                           f"{'Contactless transactions have strict timing requirements.' if is_contactless else ''}",
                severity=Severity.MAJOR if is_contactless else Severity.MINOR,
                category="timing",
                recommendation="Add explicit timing requirements for each operation. "
                              f"{'Contactless transactions must complete within 500ms.' if is_contactless else ''}"
            ))
        
        # Contactless-specific timing check
        if is_contactless:
            # Check for 500ms requirement
            if "500" not in content and "half second" not in content:
                findings.append(self.create_finding(
                    title="Missing Contactless Transaction Time Limit",
                    description="Contactless specification should reference the 500ms "
                               "transaction time limit per EMV Contactless requirements.",
                    severity=Severity.MAJOR,
                    category="timing",
                    recommendation="Add 500ms transaction time requirement and design to achieve it."
                ))
        
        return findings
    
    def _validate_crypto_flow(self, document: Document) -> List[Finding]:
        """Validate cryptographic operation sequence."""
        findings = []
        content = document.content.lower()
        
        # Key cryptographic operations in order
        crypto_operations = [
            ("key_derivation", ["key derivation", "udk", "session key", "derive"]),
            ("data_preparation", ["cdol", "pdol", "data element", "dol"]),
            ("cryptogram_input", ["cryptogram input", "arqc input", "mac input"]),
            ("cryptogram_generation", ["generate ac", "arqc", "cryptogram", "mac"]),
            ("cryptogram_verification", ["verify", "validation", "check cryptogram"])
        ]
        
        found_operations = []
        missing_operations = []
        
        for op_name, keywords in crypto_operations:
            if any(kw in content for kw in keywords):
                found_operations.append(op_name)
            else:
                missing_operations.append(op_name)
        
        if missing_operations:
            findings.append(self.create_finding(
                title="Incomplete Cryptographic Flow",
                description=f"Cryptographic operation flow is incomplete. "
                           f"Missing: {', '.join(missing_operations)}",
                severity=Severity.MAJOR,
                category="cryptographic_flow",
                recommendation="Document complete cryptographic operation sequence from "
                              "key derivation through cryptogram verification."
            ))
        
        # Check for key management
        key_mgmt_keywords = ["key management", "key storage", "key rotation", "key protection"]
        has_key_mgmt = any(kw in content for kw in key_mgmt_keywords)
        
        if not has_key_mgmt:
            findings.append(self.create_finding(
                title="Missing Key Management Documentation",
                description="No key management procedures documented.",
                severity=Severity.MAJOR,
                category="cryptographic_flow",
                recommendation="Add key management section covering storage, rotation, and protection."
            ))
        
        return findings
    
    def _llm_flow_analysis(
        self,
        document: Document,
        context: Dict[str, Any]
    ) -> List[Finding]:
        """Use LLM for deep flow analysis."""
        findings = []
        
        content_sample = document.content[:4000]
        
        prompt = f"""Analyze this EMV payment specification for transaction flow issues:

DOCUMENT: {document.metadata.title}

CONTENT:
{content_sample}

Analyze:
1. Transaction flow completeness
2. State transition correctness
3. Error handling coverage
4. Edge cases and exception flows
5. Timing and sequence issues

Identify specific flow issues. Respond in JSON:
{{
    "flow_issues": [
        {{
            "issue_type": "sequence|state|error|timing|edge_case",
            "description": "string",
            "severity": "critical|major|minor",
            "affected_state": "string or null",
            "recommendation": "string"
        }}
    ],
    "flow_completeness_score": 0.0-1.0
}}"""
        
        try:
            response = self.llm.generate(
                prompt=prompt,
                system_prompt="You are an EMV transaction flow expert. "
                             "Focus on practical implementation issues.",
                json_mode=True
            )
            
            try:
                result = json.loads(response.content)
                
                for issue in result.get("flow_issues", []):
                    severity_map = {
                        "critical": Severity.CRITICAL,
                        "major": Severity.MAJOR,
                        "minor": Severity.MINOR
                    }
                    
                    findings.append(self.create_finding(
                        title=f"Flow Issue: {issue.get('issue_type', 'General').title()}",
                        description=issue.get("description", ""),
                        severity=severity_map.get(issue.get("severity", "minor"), Severity.MINOR),
                        category=f"flow_{issue.get('issue_type', 'general')}",
                        location=issue.get("affected_state"),
                        recommendation=issue.get("recommendation", ""),
                        confidence=0.7
                    ))
                    
            except json.JSONDecodeError:
                logger.warning("Failed to parse LLM flow response")
                
        except Exception as e:
            logger.error(f"LLM flow analysis failed: {e}")
        
        return findings
