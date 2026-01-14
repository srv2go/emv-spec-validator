"""
Specification Comparator

Compares two versions of a specification to identify changes,
additions, and removals with EMV-aware analysis.
"""

import difflib
import json
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime
from loguru import logger


@dataclass
class Change:
    """Represents a single change between versions."""
    change_type: str  # "added", "removed", "modified"
    section: str
    old_content: Optional[str] = None
    new_content: Optional[str] = None
    severity: str = "info"  # "critical", "major", "minor", "info"
    category: str = "general"
    description: str = ""
    line_number: Optional[int] = None
    

@dataclass
class ComparisonResult:
    """Result of comparing two specification versions."""
    version_1: str
    version_2: str
    total_changes: int = 0
    additions: List[Change] = field(default_factory=list)
    removals: List[Change] = field(default_factory=list)
    modifications: List[Change] = field(default_factory=list)
    summary: str = ""
    change_categories: Dict[str, int] = field(default_factory=dict)
    severity_breakdown: Dict[str, int] = field(default_factory=dict)
    compared_at: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "version_1": self.version_1,
            "version_2": self.version_2,
            "total_changes": self.total_changes,
            "additions": [
                {
                    "change_type": c.change_type,
                    "section": c.section,
                    "new_content": c.new_content,
                    "severity": c.severity,
                    "category": c.category,
                    "description": c.description
                }
                for c in self.additions
            ],
            "removals": [
                {
                    "change_type": c.change_type,
                    "section": c.section,
                    "old_content": c.old_content,
                    "severity": c.severity,
                    "category": c.category,
                    "description": c.description
                }
                for c in self.removals
            ],
            "modifications": [
                {
                    "change_type": c.change_type,
                    "section": c.section,
                    "old_content": c.old_content,
                    "new_content": c.new_content,
                    "severity": c.severity,
                    "category": c.category,
                    "description": c.description
                }
                for c in self.modifications
            ],
            "summary": self.summary,
            "change_categories": self.change_categories,
            "severity_breakdown": self.severity_breakdown,
            "compared_at": self.compared_at.isoformat()
        }


class SpecificationComparator:
    """
    Compares EMV/payment specifications to identify changes.
    
    Features:
    - Section-by-section comparison
    - EMV-aware change categorization
    - Severity assessment for changes
    - LLM-powered change impact analysis
    """
    
    # EMV-specific patterns for categorization
    EMV_PATTERNS = {
        "aid": r"A[0-9A-F]{14,32}",
        "tag": r"\b(9F[0-9A-F]{2}|5[0-9A-F]|8[0-9A-F]|9[0-9A-F])\b",
        "cryptogram": r"\b(ARQC|TC|AAC|ARPC)\b",
        "security": r"\b(encryption|AES|DES|3DES|key|PIN|CVV|CVC|HSM)\b",
        "timing": r"\b\d+\s*(ms|milliseconds?|seconds?)\b",
        "mandatory": r"\b(SHALL|MUST|REQUIRED)\b",
        "optional": r"\b(SHOULD|MAY|OPTIONAL)\b"
    }
    
    # Critical sections that warrant higher severity
    CRITICAL_SECTIONS = [
        "security", "cryptogram", "authentication", "key",
        "arqc", "encryption", "certification", "compliance"
    ]
    
    def __init__(self, llm=None):
        """
        Initialize comparator.
        
        Args:
            llm: Optional LLM for enhanced analysis
        """
        self.llm = llm
        logger.debug("SpecificationComparator initialized")
    
    def compare(
        self,
        doc1,
        doc2,
        detailed: bool = True
    ) -> ComparisonResult:
        """
        Compare two specification documents.
        
        Args:
            doc1: First (older) document
            doc2: Second (newer) document
            
        Returns:
            ComparisonResult with all changes
        """
        logger.info(f"Comparing: {doc1.metadata.title} vs {doc2.metadata.title}")
        
        # Extract content
        content1 = doc1.content
        content2 = doc2.content
        
        # Get version info
        v1 = doc1.metadata.version or "1.0"
        v2 = doc2.metadata.version or "2.0"
        
        # Initialize result
        result = ComparisonResult(
            version_1=v1,
            version_2=v2
        )
        
        # Parse into sections
        sections1 = self._parse_sections(content1)
        sections2 = self._parse_sections(content2)
        
        # Compare sections
        all_sections = set(sections1.keys()) | set(sections2.keys())
        
        for section in all_sections:
            old_content = sections1.get(section, "")
            new_content = sections2.get(section, "")
            
            if section not in sections1:
                # New section added
                change = self._create_change(
                    "added", section, None, new_content
                )
                result.additions.append(change)
                
            elif section not in sections2:
                # Section removed
                change = self._create_change(
                    "removed", section, old_content, None
                )
                result.removals.append(change)
                
            elif old_content.strip() != new_content.strip():
                # Section modified
                change = self._create_change(
                    "modified", section, old_content, new_content
                )
                result.modifications.append(change)
        
        # Calculate totals
        result.total_changes = (
            len(result.additions) + 
            len(result.removals) + 
            len(result.modifications)
        )
        
        # Categorize changes
        result.change_categories = self._categorize_changes(result)
        result.severity_breakdown = self._count_severities(result)
        
        # Generate summary
        result.summary = self._generate_summary(result, doc1, doc2)
        
        logger.info(f"Comparison complete: {result.total_changes} changes found")
        
        return result
    
    def _parse_sections(self, content: str) -> Dict[str, str]:
        """Parse document into sections based on headers."""
        sections = {}
        current_section = "Introduction"
        current_content = []
        
        lines = content.split("\n")
        
        for line in lines:
            # Check for markdown headers
            header_match = re.match(r'^(#{1,4})\s+(.+)$', line)
            if header_match:
                # Save previous section
                if current_content:
                    sections[current_section] = "\n".join(current_content)
                
                # Start new section
                current_section = header_match.group(2).strip()
                current_content = []
            else:
                current_content.append(line)
        
        # Save last section
        if current_content:
            sections[current_section] = "\n".join(current_content)
        
        return sections
    
    def _create_change(
        self,
        change_type: str,
        section: str,
        old_content: Optional[str],
        new_content: Optional[str]
    ) -> Change:
        """Create a Change object with severity and category."""
        # Determine category based on content
        category = self._categorize_content(section, old_content, new_content)
        
        # Determine severity
        severity = self._assess_severity(section, change_type, old_content, new_content)
        
        # Generate description
        description = self._describe_change(change_type, section, old_content, new_content)
        
        return Change(
            change_type=change_type,
            section=section,
            old_content=old_content[:500] if old_content else None,
            new_content=new_content[:500] if new_content else None,
            severity=severity,
            category=category,
            description=description
        )
    
    def _categorize_content(
        self,
        section: str,
        old_content: Optional[str],
        new_content: Optional[str]
    ) -> str:
        """Categorize the change based on EMV patterns."""
        content = (new_content or old_content or "").lower()
        section_lower = section.lower()
        
        if any(p in section_lower for p in ["security", "encryption", "key"]):
            return "security"
        elif any(p in section_lower for p in ["cryptogram", "arqc", "tc", "aac"]):
            return "cryptography"
        elif any(p in section_lower for p in ["transaction", "flow"]):
            return "transaction_flow"
        elif any(p in section_lower for p in ["data", "tag", "tlv"]):
            return "data_elements"
        elif any(p in section_lower for p in ["terminal", "reader"]):
            return "terminal"
        elif any(p in section_lower for p in ["certification", "compliance"]):
            return "compliance"
        elif re.search(self.EMV_PATTERNS["aid"], content):
            return "application_selection"
        elif re.search(self.EMV_PATTERNS["tag"], content):
            return "data_elements"
        else:
            return "general"
    
    def _assess_severity(
        self,
        section: str,
        change_type: str,
        old_content: Optional[str],
        new_content: Optional[str]
    ) -> str:
        """Assess the severity of a change."""
        section_lower = section.lower()
        content = (new_content or old_content or "")
        
        # Critical sections get higher severity
        is_critical_section = any(
            cs in section_lower for cs in self.CRITICAL_SECTIONS
        )
        
        # Check for mandatory requirement changes
        old_mandatory = len(re.findall(self.EMV_PATTERNS["mandatory"], old_content or ""))
        new_mandatory = len(re.findall(self.EMV_PATTERNS["mandatory"], new_content or ""))
        mandatory_changed = old_mandatory != new_mandatory
        
        # Check for security-related content
        has_security_content = bool(re.search(self.EMV_PATTERNS["security"], content, re.I))
        
        # Check for AID changes
        old_aids = set(re.findall(self.EMV_PATTERNS["aid"], old_content or ""))
        new_aids = set(re.findall(self.EMV_PATTERNS["aid"], new_content or ""))
        aid_changed = old_aids != new_aids
        
        # Determine severity
        if change_type == "removed" and is_critical_section:
            return "critical"
        elif aid_changed:
            return "critical"
        elif mandatory_changed and is_critical_section:
            return "critical"
        elif has_security_content or is_critical_section:
            return "major"
        elif mandatory_changed:
            return "major"
        elif change_type == "modified":
            return "minor"
        else:
            return "info"
    
    def _describe_change(
        self,
        change_type: str,
        section: str,
        old_content: Optional[str],
        new_content: Optional[str]
    ) -> str:
        """Generate a human-readable description of the change."""
        if change_type == "added":
            return f"New section '{section}' added to specification"
        elif change_type == "removed":
            return f"Section '{section}' removed from specification"
        else:
            # Check for specific changes
            old = old_content or ""
            new = new_content or ""
            
            # AID changes
            old_aids = set(re.findall(self.EMV_PATTERNS["aid"], old))
            new_aids = set(re.findall(self.EMV_PATTERNS["aid"], new))
            if old_aids != new_aids:
                removed_aids = old_aids - new_aids
                added_aids = new_aids - old_aids
                parts = []
                if removed_aids:
                    parts.append(f"AID(s) removed: {', '.join(removed_aids)}")
                if added_aids:
                    parts.append(f"AID(s) added: {', '.join(added_aids)}")
                return "; ".join(parts)
            
            # Timing changes
            old_times = re.findall(self.EMV_PATTERNS["timing"], old)
            new_times = re.findall(self.EMV_PATTERNS["timing"], new)
            if old_times != new_times:
                return f"Timing requirements changed in section '{section}'"
            
            # Default
            return f"Section '{section}' modified"
    
    def _categorize_changes(self, result: ComparisonResult) -> Dict[str, int]:
        """Count changes by category."""
        categories = {}
        
        for change in result.additions + result.removals + result.modifications:
            cat = change.category
            categories[cat] = categories.get(cat, 0) + 1
        
        return categories
    
    def _count_severities(self, result: ComparisonResult) -> Dict[str, int]:
        """Count changes by severity."""
        severities = {"critical": 0, "major": 0, "minor": 0, "info": 0}
        
        for change in result.additions + result.removals + result.modifications:
            sev = change.severity
            if sev in severities:
                severities[sev] += 1
        
        return severities
    
    def _generate_summary(
        self,
        result: ComparisonResult,
        doc1,
        doc2
    ) -> str:
        """Generate a summary of all changes."""
        lines = [
            f"## Specification Comparison Summary",
            f"",
            f"**Comparing:** {doc1.metadata.title} → {doc2.metadata.title}",
            f"**Versions:** {result.version_1} → {result.version_2}",
            f"",
            f"### Overview",
            f"- **Total Changes:** {result.total_changes}",
            f"- **Additions:** {len(result.additions)} sections",
            f"- **Removals:** {len(result.removals)} sections",
            f"- **Modifications:** {len(result.modifications)} sections",
            f"",
            f"### Severity Breakdown",
        ]
        
        for sev, count in result.severity_breakdown.items():
            if count > 0:
                emoji = {"critical": "🔴", "major": "🟠", "minor": "🟡", "info": "🔵"}.get(sev, "⚪")
                lines.append(f"- {emoji} **{sev.title()}:** {count}")
        
        lines.extend([
            f"",
            f"### Categories Affected",
        ])
        
        for cat, count in sorted(result.change_categories.items(), key=lambda x: -x[1]):
            lines.append(f"- {cat.replace('_', ' ').title()}: {count} changes")
        
        # Highlight critical changes
        critical_changes = [
            c for c in (result.additions + result.removals + result.modifications)
            if c.severity == "critical"
        ]
        
        if critical_changes:
            lines.extend([
                f"",
                f"### ⚠️ Critical Changes",
            ])
            for c in critical_changes[:5]:  # Top 5
                lines.append(f"- **{c.section}**: {c.description}")
        
        return "\n".join(lines)
    
    def generate_diff_html(self, result: ComparisonResult) -> str:
        """Generate HTML diff visualization."""
        html = [
            "<div class='comparison-result'>",
            f"<h2>Specification Comparison</h2>",
            f"<p><strong>Version {result.version_1}</strong> → <strong>Version {result.version_2}</strong></p>",
            f"<p>Total changes: {result.total_changes}</p>",
            "",
            "<div class='severity-summary'>",
        ]
        
        for sev, count in result.severity_breakdown.items():
            if count > 0:
                html.append(f"<span class='badge {sev}'>{sev.title()}: {count}</span>")
        
        html.append("</div>")
        
        # Additions
        if result.additions:
            html.append("<h3>➕ Additions</h3>")
            html.append("<ul class='changes additions'>")
            for change in result.additions:
                html.append(f"<li class='{change.severity}'><strong>{change.section}</strong>: {change.description}</li>")
            html.append("</ul>")
        
        # Removals
        if result.removals:
            html.append("<h3>➖ Removals</h3>")
            html.append("<ul class='changes removals'>")
            for change in result.removals:
                html.append(f"<li class='{change.severity}'><strong>{change.section}</strong>: {change.description}</li>")
            html.append("</ul>")
        
        # Modifications
        if result.modifications:
            html.append("<h3>✏️ Modifications</h3>")
            html.append("<ul class='changes modifications'>")
            for change in result.modifications:
                html.append(f"<li class='{change.severity}'><strong>{change.section}</strong>: {change.description}</li>")
            html.append("</ul>")
        
        html.append("</div>")
        
        return "\n".join(html)
