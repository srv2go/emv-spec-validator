"""
Technical Writer Agent

Validates specification documentation quality including:
- Clarity and readability
- Terminology consistency
- Structure and organization
- Cross-reference accuracy
"""

import re
from typing import Any, Dict, List, Optional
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


class TechnicalWriterAgent(BaseAgent):
    """
    Agent specialized in technical writing quality assessment.
    
    Validates:
    - Readability (Flesch-Kincaid, etc.)
    - Terminology consistency with EMV glossary
    - Document structure
    - Cross-references
    - Completeness of sections
    """
    
    # EMV Standard Terminology
    EMV_GLOSSARY = {
        "APDU": "Application Protocol Data Unit",
        "AID": "Application Identifier",
        "AFL": "Application File Locator",
        "AIP": "Application Interchange Profile",
        "ARC": "Authorisation Response Code",
        "ARQC": "Authorisation Request Cryptogram",
        "ARPC": "Authorisation Response Cryptogram",
        "ATC": "Application Transaction Counter",
        "AUC": "Application Usage Control",
        "CAM": "Cardholder Authentication Method",
        "CDA": "Combined DDA/Application Cryptogram Generation",
        "CDOL": "Card Risk Management Data Object List",
        "CID": "Cryptogram Information Data",
        "CRM": "Card Risk Management",
        "CVM": "Cardholder Verification Method",
        "CVR": "Card Verification Results",
        "DDA": "Dynamic Data Authentication",
        "DDOL": "Dynamic Data Authentication Data Object List",
        "DOL": "Data Object List",
        "IAC": "Issuer Action Code",
        "IAD": "Issuer Application Data",
        "ICC": "Integrated Circuit Card",
        "IFD": "Interface Device",
        "PDOL": "Processing Options Data Object List",
        "PIN": "Personal Identification Number",
        "POS": "Point of Sale",
        "PSE": "Payment System Environment",
        "PPSE": "Proximity Payment System Environment",
        "SDA": "Static Data Authentication",
        "TAC": "Terminal Action Code",
        "TC": "Transaction Certificate",
        "TLV": "Tag Length Value",
        "TRM": "Terminal Risk Management",
        "TVR": "Terminal Verification Results",
        "UN": "Unpredictable Number",
    }
    
    # Required sections for a complete specification
    REQUIRED_SECTIONS = [
        "Introduction",
        "Scope",
        "References",
        "Definitions",
        "Overview",
        "Requirements",
        "Security",
        "Error Handling",
    ]
    
    def get_agent_type(self) -> AgentType:
        return AgentType.TECHNICAL_WRITER
    
    def validate(
        self,
        document: Document,
        context: Dict[str, Any]
    ) -> AgentResult:
        """
        Validate technical writing quality.
        """
        findings = []
        
        # 1. Check readability
        readability_findings = self._check_readability(document)
        findings.extend(readability_findings)
        
        # 2. Check terminology consistency
        terminology_findings = self._check_terminology(document)
        findings.extend(terminology_findings)
        
        # 3. Check document structure
        structure_findings = self._check_structure(document)
        findings.extend(structure_findings)
        
        # 4. Check cross-references
        xref_findings = self._check_cross_references(document)
        findings.extend(xref_findings)
        
        # 5. Check completeness
        completeness_findings = self._check_completeness(document)
        findings.extend(completeness_findings)
        
        # 6. Use LLM for advanced analysis
        llm_findings = self._llm_analysis(document)
        findings.extend(llm_findings)
        
        # Calculate score
        score = self.calculate_score(findings)
        
        return AgentResult(
            agent=self.get_agent_type(),
            status=ValidationStatus.COMPLETED,
            findings=findings,
            score=score,
            metadata={
                "checks_performed": [
                    "readability",
                    "terminology",
                    "structure",
                    "cross_references",
                    "completeness",
                    "llm_analysis"
                ]
            }
        )
    
    def _check_readability(self, document: Document) -> List[Finding]:
        """Check document readability metrics."""
        findings = []
        content = document.content
        
        # Calculate Flesch-Kincaid metrics
        sentences = re.split(r'[.!?]+', content)
        sentences = [s.strip() for s in sentences if s.strip()]
        
        words = re.findall(r'\b\w+\b', content)
        
        if not sentences or not words:
            return findings
        
        # Simple syllable count (approximation)
        def count_syllables(word):
            word = word.lower()
            count = 0
            vowels = "aeiouy"
            prev_vowel = False
            for char in word:
                is_vowel = char in vowels
                if is_vowel and not prev_vowel:
                    count += 1
                prev_vowel = is_vowel
            return max(1, count)
        
        total_syllables = sum(count_syllables(w) for w in words)
        
        # Flesch Reading Ease
        words_per_sentence = len(words) / len(sentences)
        syllables_per_word = total_syllables / len(words)
        
        flesch_score = 206.835 - (1.015 * words_per_sentence) - (84.6 * syllables_per_word)
        
        # Check thresholds
        if flesch_score < 30:
            findings.append(self.create_finding(
                title="Very Low Readability Score",
                description=f"Document has a Flesch Reading Ease score of {flesch_score:.1f}, "
                           f"indicating very difficult reading level. Technical specifications "
                           f"should target 30-50 for accessibility.",
                severity=Severity.MAJOR,
                category="readability",
                recommendation="Simplify sentence structure. Break long sentences into shorter ones. "
                              "Use active voice where possible."
            ))
        elif flesch_score < 50:
            findings.append(self.create_finding(
                title="Below Target Readability",
                description=f"Document has a Flesch Reading Ease score of {flesch_score:.1f}. "
                           f"Consider improving readability for broader accessibility.",
                severity=Severity.MINOR,
                category="readability",
                recommendation="Review complex sentences and consider simplification."
            ))
        
        # Check for overly long sentences
        long_sentences = [s for s in sentences if len(s.split()) > 40]
        if long_sentences:
            findings.append(self.create_finding(
                title="Overly Long Sentences Detected",
                description=f"Found {len(long_sentences)} sentences with more than 40 words. "
                           f"Long sentences reduce comprehension.",
                severity=Severity.MINOR,
                category="readability",
                location=f"Multiple locations ({len(long_sentences)} instances)",
                recommendation="Break down sentences exceeding 40 words."
            ))
        
        return findings
    
    def _check_terminology(self, document: Document) -> List[Finding]:
        """Check terminology consistency with EMV glossary."""
        findings = []
        content = document.content.upper()
        
        # Check for undefined acronyms
        # Pattern: 2-5 uppercase letters that might be acronyms
        potential_acronyms = set(re.findall(r'\b[A-Z]{2,5}\b', content))
        
        undefined = []
        for acronym in potential_acronyms:
            if acronym not in self.EMV_GLOSSARY:
                # Check if it's defined in the document
                definition_patterns = [
                    rf'{acronym}\s*[-–:]\s*\w',
                    rf'\({acronym}\)',
                    rf'{acronym}\s+\(.*?\)',
                ]
                found_definition = any(
                    re.search(pattern, document.content, re.IGNORECASE)
                    for pattern in definition_patterns
                )
                if not found_definition:
                    undefined.append(acronym)
        
        # Filter common non-acronyms
        common_words = {"THE", "AND", "FOR", "NOT", "BUT", "ARE", "WAS", "ALL"}
        undefined = [a for a in undefined if a not in common_words]
        
        if undefined and len(undefined) <= 20:
            findings.append(self.create_finding(
                title="Potentially Undefined Acronyms",
                description=f"The following acronyms may not be defined: {', '.join(undefined[:10])}. "
                           f"All acronyms should be defined on first use.",
                severity=Severity.MINOR,
                category="terminology",
                recommendation="Add definitions for all acronyms in the Definitions section."
            ))
        
        # Check for terminology inconsistencies
        term_variants = {
            ("contactless", "contact-less", "contact less"): "contactless",
            ("cardholder", "card holder", "card-holder"): "cardholder",
            ("point of sale", "point-of-sale", "POS"): "Point of Sale (POS)",
            ("e-commerce", "ecommerce", "e commerce"): "e-commerce",
        }
        
        inconsistencies = []
        for variants, preferred in term_variants.items():
            found_variants = []
            for variant in variants:
                if variant.lower() in document.content.lower():
                    found_variants.append(variant)
            if len(found_variants) > 1:
                inconsistencies.append((found_variants, preferred))
        
        if inconsistencies:
            desc = "Inconsistent terminology usage found:\n"
            for variants, preferred in inconsistencies:
                desc += f"  - Multiple forms used: {', '.join(variants)} (prefer: {preferred})\n"
            
            findings.append(self.create_finding(
                title="Terminology Inconsistencies",
                description=desc,
                severity=Severity.MINOR,
                category="terminology",
                recommendation="Standardize terminology throughout the document."
            ))
        
        return findings
    
    def _check_structure(self, document: Document) -> List[Finding]:
        """Check document structure and organization."""
        findings = []
        content = document.content
        
        # Extract headers (simple pattern matching)
        headers = re.findall(r'^#+\s+(.+)$|^(\d+\.?\d*\.?\s+.+)$', content, re.MULTILINE)
        headers = [h[0] or h[1] for h in headers if h[0] or h[1]]
        
        if not headers:
            # Try alternative header patterns
            headers = re.findall(r'^[A-Z][A-Z\s]+$', content, re.MULTILINE)
        
        # Check for required sections
        missing_sections = []
        for required in self.REQUIRED_SECTIONS:
            found = any(
                required.lower() in h.lower()
                for h in headers
            )
            if not found:
                # Also check in content
                if required.lower() not in content.lower():
                    missing_sections.append(required)
        
        if missing_sections:
            findings.append(self.create_finding(
                title="Missing Standard Sections",
                description=f"The following standard sections appear to be missing: "
                           f"{', '.join(missing_sections)}",
                severity=Severity.MAJOR if "Requirements" in missing_sections else Severity.MINOR,
                category="structure",
                recommendation="Add missing sections per EMV documentation standards."
            ))
        
        # Check header hierarchy
        if headers:
            # Simple check: shouldn't jump more than one level
            # This is a simplified check
            pass
        
        return findings
    
    def _check_cross_references(self, document: Document) -> List[Finding]:
        """Check cross-reference validity."""
        findings = []
        content = document.content
        
        # Find cross-references
        xref_patterns = [
            r'[Ss]ee\s+[Ss]ection\s+([\d\.]+)',
            r'[Rr]efer\s+to\s+([\d\.]+)',
            r'[Aa]s\s+defined\s+in\s+([\d\.]+)',
            r'[Pp]er\s+[Ss]ection\s+([\d\.]+)',
        ]
        
        references = []
        for pattern in xref_patterns:
            matches = re.findall(pattern, content)
            references.extend(matches)
        
        # Check if referenced sections exist
        # This is a simplified check - in production, parse actual section numbers
        if references:
            # Log for informational purposes
            findings.append(self.create_finding(
                title="Cross-References Found",
                description=f"Document contains {len(references)} cross-references. "
                           f"Manual verification recommended.",
                severity=Severity.INFORMATIONAL,
                category="cross_references",
                recommendation="Verify all cross-references point to valid sections."
            ))
        
        # Check for broken external references
        url_pattern = r'https?://[^\s<>"{}|\\^`\[\]]+'
        urls = re.findall(url_pattern, content)
        
        if urls:
            findings.append(self.create_finding(
                title="External URLs Found",
                description=f"Document contains {len(urls)} external URLs. "
                           f"These should be verified for accessibility.",
                severity=Severity.INFORMATIONAL,
                category="cross_references",
                recommendation="Verify all external links are accessible and permanent."
            ))
        
        return findings
    
    def _check_completeness(self, document: Document) -> List[Finding]:
        """Check document completeness indicators."""
        findings = []
        content = document.content
        
        # Check for TODO/TBD markers
        incomplete_markers = re.findall(
            r'\b(TODO|TBD|TBC|FIXME|XXX|PLACEHOLDER)\b',
            content,
            re.IGNORECASE
        )
        
        if incomplete_markers:
            findings.append(self.create_finding(
                title="Incomplete Content Markers Found",
                description=f"Document contains {len(incomplete_markers)} incomplete content markers "
                           f"(TODO, TBD, etc.). These must be resolved before finalization.",
                severity=Severity.MAJOR,
                category="completeness",
                recommendation="Resolve all TODO/TBD items before publication."
            ))
        
        # Check for placeholder text
        placeholders = re.findall(
            r'\[.*?\]|<.*?>|\{.*?\}',
            content
        )
        
        suspicious_placeholders = [
            p for p in placeholders
            if any(x in p.lower() for x in ['insert', 'add', 'replace', 'xxx', 'placeholder'])
        ]
        
        if suspicious_placeholders:
            findings.append(self.create_finding(
                title="Placeholder Text Detected",
                description=f"Found {len(suspicious_placeholders)} potential placeholder texts "
                           f"that need to be replaced with actual content.",
                severity=Severity.MAJOR,
                category="completeness",
                recommendation="Replace all placeholder text with actual content."
            ))
        
        return findings
    
    def _llm_analysis(self, document: Document) -> List[Finding]:
        """Use LLM for advanced writing quality analysis."""
        findings = []
        
        # Take a sample of the document for analysis (to fit context window)
        sample = document.content[:4000]
        
        prompt = f"""Analyze this payment specification excerpt for technical writing quality:

{sample}

Identify issues in these categories:
1. Ambiguous requirements (e.g., "should", "may" without clear conditions)
2. Missing rationale for requirements
3. Unclear actor/action relationships
4. Passive voice overuse
5. Redundant or contradictory statements

Respond in JSON format:
{{
    "issues": [
        {{
            "category": "string",
            "description": "string",
            "severity": "minor|major|critical",
            "quote": "string (the problematic text)",
            "suggestion": "string"
        }}
    ]
}}

Only report clear issues. If the writing is acceptable, return {{"issues": []}}"""

        try:
            response = self.llm.generate(prompt, json_mode=True)
            
            import json
            result = json.loads(response.content)
            
            for issue in result.get("issues", [])[:5]:  # Limit to top 5
                severity_map = {
                    "minor": Severity.MINOR,
                    "major": Severity.MAJOR,
                    "critical": Severity.CRITICAL
                }
                
                findings.append(self.create_finding(
                    title=f"Writing Quality: {issue.get('category', 'General')}",
                    description=issue.get("description", ""),
                    severity=severity_map.get(issue.get("severity", "minor"), Severity.MINOR),
                    category="writing_quality",
                    location=issue.get("quote", "")[:100],
                    recommendation=issue.get("suggestion", ""),
                    confidence=0.75
                ))
                
        except Exception as e:
            logger.warning(f"LLM analysis failed: {e}")
        
        return findings
