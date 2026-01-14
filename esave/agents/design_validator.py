"""
Design Validator Agent

Validates technical design quality, security, and feasibility.
"""

import json
import re
from typing import Any, Dict, List, Optional
from loguru import logger

from esave.agents.base import BaseAgent
from esave.core.models import (
    AgentResult,
    AgentType,
    BackwardCompatibilityResult,
    Document,
    Finding,
    FormFactor,
    InteroperabilityResult,
    Severity,
    ValidationStatus
)


class DesignValidatorAgent(BaseAgent):
    """
    Design Validator Agent for technical design assessment.
    
    Validates:
    - Technical feasibility
    - Security design
    - Performance implications
    - Interoperability
    - Backward compatibility
    """
    
    # Security design checkpoints
    SECURITY_CHECKPOINTS = {
        "authentication": {
            "keywords": ["authentication", "authenticate", "verify identity"],
            "critical": True
        },
        "encryption": {
            "keywords": ["encryption", "encrypt", "AES", "3DES", "RSA"],
            "critical": True
        },
        "key_protection": {
            "keywords": ["key protection", "secure storage", "HSM", "TEE", "secure element"],
            "critical": True
        },
        "data_protection": {
            "keywords": ["data protection", "PAN protection", "masking", "tokenization"],
            "critical": True
        },
        "anti_replay": {
            "keywords": ["anti-replay", "replay protection", "ATC", "counter"],
            "critical": True
        },
        "secure_messaging": {
            "keywords": ["secure messaging", "secure channel", "MAC", "integrity"],
            "critical": False
        },
        "audit_logging": {
            "keywords": ["audit", "logging", "audit trail", "transaction log"],
            "critical": False
        }
    }
    
    # Interoperability requirements
    INTEROP_REQUIREMENTS = {
        "contact_contactless": {
            "description": "Contact and Contactless interoperability",
            "keywords": ["dual interface", "contact and contactless", "both interfaces"]
        },
        "multi_network": {
            "description": "Multi-network support",
            "keywords": ["visa", "mastercard", "amex", "discover", "multi-network", "co-badge"]
        },
        "legacy_support": {
            "description": "Legacy system compatibility",
            "keywords": ["backward compatible", "legacy", "existing terminal", "migration"]
        },
        "international": {
            "description": "International acceptance",
            "keywords": ["international", "cross-border", "regional", "global"]
        }
    }
    
    def get_agent_type(self) -> AgentType:
        return AgentType.DESIGN_VALIDATOR
    
    def validate(
        self,
        document: Document,
        context: Dict[str, Any]
    ) -> AgentResult:
        """
        Perform design validation.
        
        Args:
            document: Document to validate
            context: Validation context
            
        Returns:
            AgentResult with findings
        """
        findings = []
        
        # 1. Technical feasibility assessment
        feasibility_findings = self._assess_feasibility(document)
        findings.extend(feasibility_findings)
        
        # 2. Security design review
        security_findings = self._review_security_design(document)
        findings.extend(security_findings)
        
        # 3. Performance analysis
        performance_findings = self._analyze_performance(document)
        findings.extend(performance_findings)
        
        # 4. Interoperability assessment
        interop_findings, interop_results = self._assess_interoperability(document, context)
        findings.extend(interop_findings)
        
        # 5. Backward compatibility check
        compat_findings, compat_result = self._check_backward_compatibility(document)
        findings.extend(compat_findings)
        
        # 6. LLM-based design review
        llm_findings = self._llm_design_review(document, context)
        findings.extend(llm_findings)
        
        # Calculate score
        score = self.calculate_score(findings)
        
        return AgentResult(
            agent=self.get_agent_type(),
            status=ValidationStatus.COMPLETED,
            findings=findings,
            score=score,
            metadata={
                "security_checkpoints_passed": self._count_security_passes(document),
                "interoperability_results": [r.model_dump() for r in interop_results],
                "backward_compatibility": compat_result.model_dump() if compat_result else None,
                "areas_reviewed": [
                    "feasibility",
                    "security",
                    "performance",
                    "interoperability",
                    "backward_compatibility"
                ]
            }
        )
    
    def _assess_feasibility(self, document: Document) -> List[Finding]:
        """Assess technical feasibility of the design."""
        findings = []
        content = document.content.lower()
        
        # Check for implementation guidance
        implementation_keywords = [
            "implementation", "implement", "developer", "sdk",
            "api", "interface", "integration"
        ]
        
        impl_coverage = sum(
            content.count(kw) for kw in implementation_keywords
        )
        
        if impl_coverage < 5:
            findings.append(self.create_finding(
                title="Limited Implementation Guidance",
                description="The specification provides limited implementation guidance. "
                           "Developers may struggle to implement correctly.",
                severity=Severity.MAJOR,
                category="feasibility",
                recommendation="Add implementation guidance section with API definitions, "
                              "code examples, and integration patterns."
            ))
        
        # Check for hardware requirements
        hardware_keywords = ["terminal", "reader", "hardware", "device", "nfc", "antenna"]
        hardware_coverage = sum(
            content.count(kw) for kw in hardware_keywords
        )
        
        if hardware_coverage < 3:
            findings.append(self.create_finding(
                title="Missing Hardware Requirements",
                description="Hardware requirements are not adequately documented.",
                severity=Severity.MINOR,
                category="feasibility",
                recommendation="Document hardware requirements including terminal capabilities, "
                              "NFC antenna specifications, and processing requirements."
            ))
        
        # Check for complexity indicators
        complexity_indicators = {
            "high": ["complex", "complicated", "advanced", "sophisticated"],
            "risky": ["experimental", "untested", "novel", "new approach"]
        }
        
        for level, keywords in complexity_indicators.items():
            matches = [kw for kw in keywords if kw in content]
            if matches:
                findings.append(self.create_finding(
                    title=f"Design Complexity: {level.title()}",
                    description=f"Specification contains {level} complexity indicators: "
                               f"{', '.join(matches)}. This may impact implementation timeline.",
                    severity=Severity.INFORMATIONAL,
                    category="feasibility",
                    recommendation="Ensure adequate testing and piloting for complex features."
                ))
        
        return findings
    
    def _review_security_design(self, document: Document) -> List[Finding]:
        """Review security design aspects."""
        findings = []
        content = document.content.lower()
        
        missing_critical = []
        missing_recommended = []
        
        for checkpoint, info in self.SECURITY_CHECKPOINTS.items():
            covered = any(kw in content for kw in info["keywords"])
            
            if not covered:
                if info["critical"]:
                    missing_critical.append(checkpoint)
                else:
                    missing_recommended.append(checkpoint)
        
        if missing_critical:
            findings.append(self.create_finding(
                title="Critical Security Design Gaps",
                description=f"Specification missing critical security design elements: "
                           f"{', '.join(missing_critical)}",
                severity=Severity.CRITICAL,
                category="security_design",
                recommendation="Add security design sections for all critical elements. "
                              "Reference PCI PTS and EMV Book 2 for requirements."
            ))
        
        if missing_recommended:
            findings.append(self.create_finding(
                title="Recommended Security Elements Missing",
                description=f"Specification could benefit from additional security coverage: "
                           f"{', '.join(missing_recommended)}",
                severity=Severity.MINOR,
                category="security_design",
                recommendation="Consider adding documentation for recommended security elements."
            ))
        
        # Check for security threat modeling
        threat_keywords = ["threat", "attack", "vulnerability", "risk", "mitigation"]
        threat_coverage = sum(content.count(kw) for kw in threat_keywords)
        
        if threat_coverage < 3:
            findings.append(self.create_finding(
                title="Missing Threat Analysis",
                description="Specification lacks explicit threat analysis or security risk assessment.",
                severity=Severity.MAJOR,
                category="security_design",
                recommendation="Add threat model section covering potential attack vectors and mitigations."
            ))
        
        # Check for specific vulnerabilities
        vulnerability_patterns = {
            "man_in_middle": ["man-in-the-middle", "mitm", "relay", "replay"],
            "key_exposure": ["key exposure", "key compromise", "key leakage"],
            "side_channel": ["side channel", "power analysis", "timing attack"]
        }
        
        for vuln_type, patterns in vulnerability_patterns.items():
            if not any(p in content for p in patterns):
                findings.append(self.create_finding(
                    title=f"No {vuln_type.replace('_', ' ').title()} Protection Documented",
                    description=f"Specification does not address {vuln_type.replace('_', ' ')} attacks.",
                    severity=Severity.MINOR,
                    category="security_design",
                    recommendation=f"Document protection mechanisms against {vuln_type.replace('_', ' ')} attacks."
                ))
        
        return findings
    
    def _count_security_passes(self, document: Document) -> int:
        """Count how many security checkpoints pass."""
        content = document.content.lower()
        return sum(
            1 for info in self.SECURITY_CHECKPOINTS.values()
            if any(kw in content for kw in info["keywords"])
        )
    
    def _analyze_performance(self, document: Document) -> List[Finding]:
        """Analyze performance implications."""
        findings = []
        content = document.content.lower()
        
        # Check for performance considerations
        perf_keywords = ["performance", "latency", "throughput", "response time", "optimization"]
        perf_coverage = sum(content.count(kw) for kw in perf_keywords)
        
        if perf_coverage < 2:
            findings.append(self.create_finding(
                title="Missing Performance Considerations",
                description="Specification lacks performance analysis and requirements.",
                severity=Severity.MINOR,
                category="performance",
                recommendation="Add performance requirements section with expected latencies and throughput."
            ))
        
        # Check for scalability
        scale_keywords = ["scalability", "scale", "capacity", "load", "concurrent"]
        has_scalability = any(kw in content for kw in scale_keywords)
        
        if not has_scalability:
            findings.append(self.create_finding(
                title="Scalability Not Addressed",
                description="Specification does not address scalability requirements.",
                severity=Severity.MINOR,
                category="performance",
                recommendation="Document scalability considerations for high-volume deployments."
            ))
        
        # Check for resource requirements
        resource_keywords = ["memory", "cpu", "storage", "bandwidth", "battery"]
        has_resources = any(kw in content for kw in resource_keywords)
        
        if not has_resources:
            findings.append(self.create_finding(
                title="Resource Requirements Not Specified",
                description="Hardware/software resource requirements not documented.",
                severity=Severity.INFORMATIONAL,
                category="performance",
                recommendation="Add resource requirements section (memory, CPU, storage)."
            ))
        
        return findings
    
    def _assess_interoperability(
        self,
        document: Document,
        context: Dict[str, Any]
    ) -> tuple[List[Finding], List[InteroperabilityResult]]:
        """Assess interoperability with other systems."""
        findings = []
        results = []
        content = document.content.lower()
        form_factors = context.get("form_factors", [])
        
        # Check interoperability requirements
        for req_name, req_info in self.INTEROP_REQUIREMENTS.items():
            coverage = sum(
                1 for kw in req_info["keywords"]
                if kw in content
            ) / len(req_info["keywords"])
            
            result = InteroperabilityResult(
                source_form_factor=FormFactor.CONTACTLESS,  # Default
                target_form_factor=FormFactor.CONTACT,
                compatible=coverage >= 0.3,
                compatibility_score=coverage,
                issues=[] if coverage >= 0.3 else [f"Missing {req_info['description']} coverage"],
                recommendations=[f"Add {req_info['description']} section"] if coverage < 0.3 else []
            )
            results.append(result)
            
            if coverage < 0.2:
                findings.append(self.create_finding(
                    title=f"Interoperability Gap: {req_info['description']}",
                    description=f"Specification lacks coverage of {req_info['description']}. "
                               f"Only {coverage:.0%} of expected keywords found.",
                    severity=Severity.MAJOR if "legacy" in req_name else Severity.MINOR,
                    category="interoperability",
                    recommendation=f"Add section addressing {req_info['description']}."
                ))
        
        return findings, results
    
    def _check_backward_compatibility(
        self,
        document: Document
    ) -> tuple[List[Finding], Optional[BackwardCompatibilityResult]]:
        """Check backward compatibility considerations."""
        findings = []
        content = document.content.lower()
        
        # Look for version/compatibility information
        compat_keywords = [
            "backward compatible", "backwards compatible",
            "migration", "upgrade", "version",
            "deprecated", "legacy support"
        ]
        
        compat_coverage = sum(
            1 for kw in compat_keywords if kw in content
        )
        
        breaking_keywords = ["breaking change", "not compatible", "incompatible", "requires update"]
        has_breaking = any(kw in content for kw in breaking_keywords)
        
        result = BackwardCompatibilityResult(
            previous_version="Unknown",
            current_version=document.metadata.version or "Draft",
            breaking_changes=[{"description": "Potential breaking changes detected"}] if has_breaking else [],
            deprecations=[],
            new_features=[],
            migration_guide="Not provided" if compat_coverage < 2 else "Partially documented"
        )
        
        if compat_coverage < 2:
            findings.append(self.create_finding(
                title="Backward Compatibility Not Addressed",
                description="Specification does not adequately address backward compatibility "
                           "with existing implementations.",
                severity=Severity.MAJOR,
                category="backward_compatibility",
                recommendation="Add backward compatibility section documenting: "
                              "1) Changes from previous versions "
                              "2) Migration guide "
                              "3) Deprecation timeline"
            ))
        
        if has_breaking:
            findings.append(self.create_finding(
                title="Breaking Changes Detected",
                description="Specification contains references to breaking changes or incompatibilities.",
                severity=Severity.CRITICAL,
                category="backward_compatibility",
                recommendation="Clearly document all breaking changes and provide migration path."
            ))
        
        return findings, result
    
    def _llm_design_review(
        self,
        document: Document,
        context: Dict[str, Any]
    ) -> List[Finding]:
        """Use LLM for comprehensive design review."""
        findings = []
        
        content_sample = document.content[:4000]
        
        prompt = f"""Review this EMV payment specification design:

DOCUMENT: {document.metadata.title}

CONTENT:
{content_sample}

Assess:
1. Technical design quality
2. Security architecture soundness
3. Implementation feasibility
4. Industry best practices alignment
5. Innovation vs. risk balance

Provide specific design concerns. Respond in JSON:
{{
    "design_concerns": [
        {{
            "area": "architecture|security|implementation|standards|innovation",
            "concern": "string",
            "severity": "critical|major|minor",
            "impact": "string",
            "recommendation": "string"
        }}
    ],
    "design_strengths": ["list of strengths"],
    "overall_design_score": 0.0-1.0
}}"""
        
        try:
            response = self.llm.generate(
                prompt=prompt,
                system_prompt="You are a payment system architect with expertise in EMV, "
                             "security, and large-scale payment infrastructure.",
                json_mode=True
            )
            
            try:
                result = json.loads(response.content)
                
                for concern in result.get("design_concerns", []):
                    severity_map = {
                        "critical": Severity.CRITICAL,
                        "major": Severity.MAJOR,
                        "minor": Severity.MINOR
                    }
                    
                    findings.append(self.create_finding(
                        title=f"Design Concern: {concern.get('area', 'General').title()}",
                        description=f"{concern.get('concern', '')} Impact: {concern.get('impact', '')}",
                        severity=severity_map.get(concern.get("severity", "minor"), Severity.MINOR),
                        category=f"design_{concern.get('area', 'general')}",
                        recommendation=concern.get("recommendation", ""),
                        confidence=0.7
                    ))
                    
            except json.JSONDecodeError:
                logger.warning("Failed to parse LLM design response")
                
        except Exception as e:
            logger.error(f"LLM design review failed: {e}")
        
        return findings
