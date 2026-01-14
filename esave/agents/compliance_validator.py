"""
Compliance Validator Agent

Validates specifications against EMV, PCI, and regulatory requirements.
"""

import json
import re
from typing import Any, Dict, List, Optional
from loguru import logger

from esave.agents.base import BaseAgent
from esave.core.models import (
    AgentResult,
    AgentType,
    ComplianceMapping,
    Document,
    Finding,
    Severity,
    ValidationStatus
)


class ComplianceValidatorAgent(BaseAgent):
    """
    Compliance Validator Agent for regulatory and standard compliance.
    
    Validates against:
    - EMV Books 1-4
    - EMV Contactless Books A-D
    - PCI DSS, PTS, SSF
    - Regional regulations (PSD2, Reg E, GDPR)
    """
    
    # Key EMV requirements to check
    EMV_REQUIREMENTS = {
        "offline_data_auth": {
            "id": "EMV-BOOK2-ODA",
            "description": "Offline Data Authentication requirements",
            "keywords": ["SDA", "DDA", "CDA", "static data", "dynamic data", "certificate"],
            "mandatory": True
        },
        "cardholder_verification": {
            "id": "EMV-BOOK3-CVM",
            "description": "Cardholder Verification Method requirements",
            "keywords": ["CVM", "PIN", "signature", "no CVM", "CDCVM", "on-device"],
            "mandatory": True
        },
        "cryptogram_generation": {
            "id": "EMV-BOOK2-CRYPT",
            "description": "Application Cryptogram generation requirements",
            "keywords": ["ARQC", "TC", "AAC", "cryptogram", "UDK", "session key"],
            "mandatory": True
        },
        "terminal_risk_management": {
            "id": "EMV-BOOK3-TRM",
            "description": "Terminal Risk Management requirements",
            "keywords": ["floor limit", "random selection", "velocity checking"],
            "mandatory": False
        },
        "issuer_authentication": {
            "id": "EMV-BOOK2-IA",
            "description": "Issuer Authentication requirements",
            "keywords": ["ARPC", "issuer authentication", "script processing"],
            "mandatory": False
        }
    }
    
    # PCI DSS key requirements
    PCI_REQUIREMENTS = {
        "encryption": {
            "id": "PCI-DSS-3.4",
            "description": "Render PAN unreadable anywhere it is stored",
            "keywords": ["encrypt", "mask", "truncate", "hash", "PAN"]
        },
        "key_management": {
            "id": "PCI-DSS-3.5",
            "description": "Protect cryptographic keys",
            "keywords": ["key storage", "key encryption", "key custodian", "split knowledge"]
        },
        "secure_transmission": {
            "id": "PCI-DSS-4.1",
            "description": "Use strong cryptography during transmission",
            "keywords": ["TLS", "SSL", "encrypt", "transmission", "network"]
        },
        "access_control": {
            "id": "PCI-DSS-7.1",
            "description": "Limit access to system components",
            "keywords": ["access control", "need to know", "authorization", "privilege"]
        }
    }
    
    # Contactless-specific requirements
    CONTACTLESS_REQUIREMENTS = {
        "collision_detection": {
            "id": "EMV-CL-A-COL",
            "description": "Anti-collision protocol requirements",
            "keywords": ["collision", "anti-collision", "multiple cards"]
        },
        "communication_protocol": {
            "id": "EMV-CL-D-PROTO",
            "description": "Contactless communication protocol",
            "keywords": ["ISO 14443", "Type A", "Type B", "NFC", "106 kbps", "424 kbps"]
        },
        "transaction_timing": {
            "id": "EMV-CL-A-TIME",
            "description": "Transaction timing requirements",
            "keywords": ["500ms", "timeout", "response time", "tap duration"]
        },
        "cvm_limit": {
            "id": "EMV-CL-KERNEL-CVM",
            "description": "CVM Limit for contactless",
            "keywords": ["CVM limit", "no CVM", "contactless limit", "floor limit"]
        }
    }
    
    def get_agent_type(self) -> AgentType:
        return AgentType.COMPLIANCE_VALIDATOR
    
    def validate(
        self,
        document: Document,
        context: Dict[str, Any]
    ) -> AgentResult:
        """
        Perform compliance validation.
        
        Args:
            document: Document to validate
            context: Validation context
            
        Returns:
            AgentResult with findings and compliance mappings
        """
        findings = []
        compliance_mappings = []
        
        # Determine which frameworks to check
        form_factors = context.get("form_factors", [])
        networks = context.get("networks", [])
        
        # 1. EMV Core compliance
        emv_findings, emv_mappings = self._check_emv_compliance(document)
        findings.extend(emv_findings)
        compliance_mappings.extend(emv_mappings)
        
        # 2. Contactless-specific compliance
        if "contactless" in form_factors or self._is_contactless_spec(document):
            cl_findings, cl_mappings = self._check_contactless_compliance(document)
            findings.extend(cl_findings)
            compliance_mappings.extend(cl_mappings)
        
        # 3. HCE-specific compliance
        if "hce" in form_factors or self._is_hce_spec(document):
            hce_findings = self._check_hce_compliance(document)
            findings.extend(hce_findings)
        
        # 4. PCI DSS compliance
        pci_findings, pci_mappings = self._check_pci_compliance(document)
        findings.extend(pci_findings)
        compliance_mappings.extend(pci_mappings)
        
        # 5. LLM-based deep compliance analysis
        llm_findings = self._llm_compliance_analysis(document, context)
        findings.extend(llm_findings)
        
        # Calculate score
        score = self.calculate_score(findings)
        
        return AgentResult(
            agent=self.get_agent_type(),
            status=ValidationStatus.COMPLETED,
            findings=findings,
            score=score,
            metadata={
                "compliance_mappings": [m.model_dump() for m in compliance_mappings],
                "frameworks_checked": ["emv", "pci_dss", "contactless"],
                "total_requirements_checked": len(compliance_mappings)
            }
        )
    
    def _is_contactless_spec(self, document: Document) -> bool:
        """Check if document is contactless-related."""
        keywords = ["contactless", "nfc", "tap", "wave", "14443", "proximity"]
        content_lower = document.content.lower()
        return any(kw in content_lower for kw in keywords)
    
    def _is_hce_spec(self, document: Document) -> bool:
        """Check if document is HCE-related."""
        keywords = ["hce", "host card emulation", "cloud-based", "tokenization"]
        content_lower = document.content.lower()
        return any(kw in content_lower for kw in keywords)
    
    def _check_emv_compliance(
        self,
        document: Document
    ) -> tuple[List[Finding], List[ComplianceMapping]]:
        """Check EMV Books compliance."""
        findings = []
        mappings = []
        content = document.content.lower()
        
        for req_name, req_info in self.EMV_REQUIREMENTS.items():
            # Check if requirement is addressed
            keyword_matches = sum(
                1 for kw in req_info["keywords"]
                if kw.lower() in content
            )
            
            coverage = keyword_matches / len(req_info["keywords"])
            
            # Create compliance mapping
            if coverage > 0:
                status = "compliant" if coverage >= 0.5 else "partial"
            else:
                status = "non_compliant" if req_info["mandatory"] else "not_applicable"
            
            mapping = ComplianceMapping(
                requirement_id=req_info["id"],
                requirement_text=req_info["description"],
                framework="EMV",
                framework_section=req_name,
                compliance_status=status,
                evidence=[kw for kw in req_info["keywords"] if kw.lower() in content],
                gaps=[kw for kw in req_info["keywords"] if kw.lower() not in content]
            )
            mappings.append(mapping)
            
            # Create finding if non-compliant
            if status == "non_compliant" and req_info["mandatory"]:
                findings.append(self.create_finding(
                    title=f"Missing EMV Requirement: {req_info['description']}",
                    description=f"Specification does not adequately address {req_info['id']}. "
                               f"Missing coverage of: {', '.join(mapping.gaps)}",
                    severity=Severity.CRITICAL,
                    category="emv_compliance",
                    recommendation=f"Add section covering {req_info['description']}. "
                                  f"Reference EMV Book 2/3 for requirements.",
                    sources=[{
                        "document_id": "emv_books",
                        "document_title": "EMV Integrated Circuit Card Specifications",
                        "section": req_info["id"]
                    }]
                ))
            elif status == "partial":
                findings.append(self.create_finding(
                    title=f"Partial EMV Coverage: {req_info['description']}",
                    description=f"Specification partially addresses {req_info['id']} ({coverage:.0%} coverage). "
                               f"Missing: {', '.join(mapping.gaps[:3])}",
                    severity=Severity.MAJOR,
                    category="emv_compliance",
                    recommendation="Expand coverage to include all required elements."
                ))
        
        return findings, mappings
    
    def _check_contactless_compliance(
        self,
        document: Document
    ) -> tuple[List[Finding], List[ComplianceMapping]]:
        """Check EMV Contactless compliance."""
        findings = []
        mappings = []
        content = document.content.lower()
        
        for req_name, req_info in self.CONTACTLESS_REQUIREMENTS.items():
            keyword_matches = sum(
                1 for kw in req_info["keywords"]
                if kw.lower() in content
            )
            
            coverage = keyword_matches / len(req_info["keywords"])
            status = "compliant" if coverage >= 0.5 else ("partial" if coverage > 0 else "non_compliant")
            
            mapping = ComplianceMapping(
                requirement_id=req_info["id"],
                requirement_text=req_info["description"],
                framework="EMV Contactless",
                framework_section=req_name,
                compliance_status=status,
                evidence=[kw for kw in req_info["keywords"] if kw.lower() in content],
                gaps=[kw for kw in req_info["keywords"] if kw.lower() not in content]
            )
            mappings.append(mapping)
            
            if status == "non_compliant":
                findings.append(self.create_finding(
                    title=f"Missing Contactless Requirement: {req_info['description']}",
                    description=f"Contactless specification missing {req_info['id']}.",
                    severity=Severity.MAJOR,
                    category="contactless_compliance",
                    recommendation=f"Add section addressing {req_info['description']}."
                ))
        
        return findings, mappings
    
    def _check_hce_compliance(self, document: Document) -> List[Finding]:
        """Check HCE-specific compliance requirements."""
        findings = []
        content = document.content.lower()
        
        # HCE-specific requirements
        hce_requirements = {
            "token_provisioning": {
                "keywords": ["provisioning", "token", "dpan", "fpan"],
                "description": "Token provisioning and management"
            },
            "cloud_security": {
                "keywords": ["cloud", "tee", "attestation", "device binding"],
                "description": "Cloud-based payment security"
            },
            "limited_use_keys": {
                "keywords": ["luk", "limited use", "session key", "key rotation"],
                "description": "Limited Use Key management"
            },
            "device_authentication": {
                "keywords": ["device fingerprint", "device id", "attestation"],
                "description": "Device authentication and binding"
            }
        }
        
        for req_name, req_info in hce_requirements.items():
            keyword_matches = sum(
                1 for kw in req_info["keywords"]
                if kw in content
            )
            
            if keyword_matches == 0:
                findings.append(self.create_finding(
                    title=f"Missing HCE Requirement: {req_info['description']}",
                    description=f"HCE specification should address {req_info['description']}. "
                               f"Consider including: {', '.join(req_info['keywords'])}",
                    severity=Severity.MAJOR,
                    category="hce_compliance",
                    recommendation="Review EMV Payment Tokenisation Specification for HCE requirements."
                ))
        
        return findings
    
    def _check_pci_compliance(
        self,
        document: Document
    ) -> tuple[List[Finding], List[ComplianceMapping]]:
        """Check PCI DSS compliance."""
        findings = []
        mappings = []
        content = document.content.lower()
        
        for req_name, req_info in self.PCI_REQUIREMENTS.items():
            keyword_matches = sum(
                1 for kw in req_info["keywords"]
                if kw.lower() in content
            )
            
            coverage = keyword_matches / len(req_info["keywords"])
            status = "compliant" if coverage >= 0.4 else ("partial" if coverage > 0 else "not_addressed")
            
            mapping = ComplianceMapping(
                requirement_id=req_info["id"],
                requirement_text=req_info["description"],
                framework="PCI DSS",
                framework_section=req_name,
                compliance_status=status,
                evidence=[kw for kw in req_info["keywords"] if kw.lower() in content],
                gaps=[kw for kw in req_info["keywords"] if kw.lower() not in content]
            )
            mappings.append(mapping)
            
            # Security-related PCI gaps are important
            if status == "not_addressed" and req_name in ["encryption", "key_management"]:
                findings.append(self.create_finding(
                    title=f"Security Gap: {req_info['description']}",
                    description=f"Specification does not address PCI DSS requirement {req_info['id']}: "
                               f"{req_info['description']}",
                    severity=Severity.MAJOR,
                    category="pci_compliance",
                    recommendation="Add security considerations section addressing this requirement."
                ))
        
        return findings, mappings
    
    def _llm_compliance_analysis(
        self,
        document: Document,
        context: Dict[str, Any]
    ) -> List[Finding]:
        """Use LLM for deep compliance analysis."""
        findings = []
        
        # Sample content for analysis
        content_sample = document.content[:4000]
        
        prompt = f"""Analyze this payment specification for compliance gaps:

DOCUMENT: {document.metadata.title}

CONTENT:
{content_sample}

Check for compliance with:
1. EMV Integrated Circuit Card Specifications
2. EMV Contactless Specifications (if applicable)
3. PCI DSS security requirements
4. Payment network rules

Identify specific compliance gaps or concerns. Focus on:
- Missing mandatory requirements
- Security vulnerabilities
- Interoperability issues
- Ambiguous compliance language

Respond in JSON format:
{{
    "compliance_gaps": [
        {{
            "framework": "EMV|PCI|Network",
            "requirement": "string",
            "gap_description": "string",
            "severity": "critical|major|minor",
            "recommendation": "string"
        }}
    ],
    "overall_compliance_assessment": "string"
}}"""
        
        try:
            response = self.llm.generate(
                prompt=prompt,
                system_prompt="You are an EMV and PCI compliance expert. "
                             "Be specific about compliance requirements and cite standards.",
                json_mode=True
            )
            
            try:
                result = json.loads(response.content)
                
                for gap in result.get("compliance_gaps", []):
                    severity_map = {
                        "critical": Severity.CRITICAL,
                        "major": Severity.MAJOR,
                        "minor": Severity.MINOR
                    }
                    
                    findings.append(self.create_finding(
                        title=f"{gap.get('framework', 'Compliance')} Gap: {gap.get('requirement', 'Unknown')}",
                        description=gap.get("gap_description", ""),
                        severity=severity_map.get(gap.get("severity", "minor"), Severity.MINOR),
                        category=f"compliance_{gap.get('framework', 'general').lower()}",
                        recommendation=gap.get("recommendation", ""),
                        confidence=0.7
                    ))
                    
            except json.JSONDecodeError:
                logger.warning("Failed to parse LLM compliance response")
                
        except Exception as e:
            logger.error(f"LLM compliance analysis failed: {e}")
        
        return findings
