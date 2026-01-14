"""
Supervisor Agent

Orchestrates validation workflow and resolves conflicts between agents.
"""

from typing import Any, Dict, List, Optional
from loguru import logger

from esave.core.config import Settings
from esave.core.models import (
    AgentResult,
    AgentType,
    Finding,
    Severity,
    ValidationStatus
)


class SupervisorAgent:
    """
    Supervisor agent that:
    - Decides which agents to invoke
    - Resolves conflicts between agent findings
    - Applies quality gates
    - Generates final recommendations
    """
    
    def __init__(self, llm, settings: Settings):
        """
        Initialize supervisor agent.
        
        Args:
            llm: LLM instance
            settings: Application settings
        """
        self.llm = llm
        self.settings = settings
        
        logger.debug("Supervisor agent initialized")
    
    def decide_next_agent(
        self,
        completed_agents: List[str],
        validation_types: List[str],
        findings_so_far: List[Finding]
    ) -> Optional[AgentType]:
        """
        Decide which agent should run next.
        
        Args:
            completed_agents: List of completed agent types
            validation_types: Requested validation types
            findings_so_far: Findings collected so far
            
        Returns:
            Next agent to run, or None if complete
        """
        # Map validation types to agents
        type_to_agent = {
            "technical": AgentType.TECHNICAL_WRITER,
            "compliance": AgentType.COMPLIANCE_VALIDATOR,
            "flow": AgentType.FLOW_VALIDATOR,
            "design": AgentType.DESIGN_VALIDATOR
        }
        
        # Priority order
        priority = ["compliance", "flow", "technical", "design"]
        
        for val_type in priority:
            if val_type in validation_types:
                agent_type = type_to_agent.get(val_type)
                if agent_type and agent_type.value not in completed_agents:
                    return agent_type
        
        return None
    
    def resolve_conflicts(
        self,
        findings: List[Finding]
    ) -> List[Finding]:
        """
        Resolve conflicting findings from different agents.
        
        Args:
            findings: All findings from all agents
            
        Returns:
            Resolved findings list
        """
        # Group findings by location/topic
        grouped = {}
        
        for finding in findings:
            key = (finding.location or "", finding.category)
            if key not in grouped:
                grouped[key] = []
            grouped[key].append(finding)
        
        resolved = []
        
        for key, group in grouped.items():
            if len(group) == 1:
                resolved.append(group[0])
            else:
                # Multiple findings for same location - resolve
                resolved_finding = self._resolve_finding_group(group)
                resolved.append(resolved_finding)
        
        return resolved
    
    def _resolve_finding_group(
        self,
        findings: List[Finding]
    ) -> Finding:
        """
        Resolve a group of potentially conflicting findings.
        
        Strategy:
        1. If severities differ, use highest
        2. Merge descriptions
        3. Combine recommendations
        """
        if not findings:
            raise ValueError("Empty finding group")
        
        if len(findings) == 1:
            return findings[0]
        
        # Sort by severity (highest first)
        severity_order = {
            Severity.CRITICAL: 0,
            Severity.MAJOR: 1,
            Severity.MINOR: 2,
            Severity.INFORMATIONAL: 3
        }
        
        findings.sort(key=lambda f: severity_order.get(f.severity, 4))
        
        # Use the highest severity finding as base
        base = findings[0]
        
        # Merge information from other findings
        all_descriptions = [f.description for f in findings]
        all_recommendations = [f.recommendation for f in findings if f.recommendation]
        all_sources = []
        for f in findings:
            all_sources.extend(f.sources)
        
        # Create merged finding
        merged = Finding(
            title=base.title,
            description="\n\n".join(set(all_descriptions)),
            severity=base.severity,
            category=base.category,
            agent=base.agent,
            location=base.location,
            recommendation="\n".join(set(all_recommendations)) if all_recommendations else None,
            sources=all_sources,
            related_findings=[f.id for f in findings[1:]],
            confidence_score=max(f.confidence_score for f in findings),
            metadata={"merged_from": [f.id for f in findings]}
        )
        
        return merged
    
    def apply_quality_gates(
        self,
        findings: List[Finding],
        agent_results: Dict[AgentType, AgentResult]
    ) -> Dict[str, Any]:
        """
        Apply quality gates to determine if validation passes.
        
        Args:
            findings: All findings
            agent_results: Results from each agent
            
        Returns:
            Quality gate result
        """
        gates = self.settings.quality_gates
        
        # Calculate overall score
        total_score = 0.0
        agent_count = 0
        
        for result in agent_results.values():
            if result.status == ValidationStatus.COMPLETED:
                total_score += result.score
                agent_count += 1
        
        overall_score = total_score / agent_count if agent_count > 0 else 0.0
        
        # Count findings by severity
        severity_counts = {
            Severity.CRITICAL: 0,
            Severity.MAJOR: 0,
            Severity.MINOR: 0,
            Severity.INFORMATIONAL: 0
        }
        
        for finding in findings:
            severity_counts[finding.severity] += 1
        
        # Determine outcome
        has_blocking = any(
            severity_counts.get(Severity(s), 0) > 0
            for s in gates.blocking_severities
        )
        
        if has_blocking:
            passed = False
            requires_review = True
            status = "BLOCKED"
        elif overall_score >= gates.auto_approve_threshold:
            passed = True
            requires_review = False
            status = "AUTO_APPROVED"
        elif overall_score >= gates.human_review_threshold:
            passed = False
            requires_review = True
            status = "NEEDS_REVIEW"
        else:
            passed = False
            requires_review = True
            status = "REJECTED"
        
        return {
            "passed": passed,
            "requires_human_review": requires_review,
            "status": status,
            "overall_score": overall_score,
            "severity_counts": {k.value: v for k, v in severity_counts.items()},
            "thresholds": {
                "auto_approve": gates.auto_approve_threshold,
                "human_review": gates.human_review_threshold,
                "auto_reject": gates.auto_reject_threshold
            }
        }
    
    def generate_executive_summary(
        self,
        findings: List[Finding],
        quality_result: Dict[str, Any]
    ) -> str:
        """
        Generate an executive summary using LLM.
        
        Args:
            findings: All findings
            quality_result: Quality gate results
            
        Returns:
            Executive summary text
        """
        # Create summary prompt
        findings_summary = []
        for finding in findings[:20]:  # Limit for context
            sev = finding.severity.value.upper() if hasattr(finding.severity, 'value') else str(finding.severity).upper()
            findings_summary.append(
                f"- [{sev}] {finding.title}: {finding.description[:200]}"
            )
        
        prompt = f"""Generate a concise executive summary for a payment specification validation report.

QUALITY GATE STATUS: {quality_result['status']}
OVERALL SCORE: {quality_result['overall_score']:.2%}

SEVERITY BREAKDOWN:
- Critical: {quality_result['severity_counts'].get('critical', 0)}
- Major: {quality_result['severity_counts'].get('major', 0)}
- Minor: {quality_result['severity_counts'].get('minor', 0)}
- Informational: {quality_result['severity_counts'].get('informational', 0)}

KEY FINDINGS:
{chr(10).join(findings_summary)}

Write a 3-4 paragraph executive summary covering:
1. Overall assessment and readiness level
2. Critical issues requiring immediate attention
3. Key recommendations
4. Next steps

Keep the tone professional and suitable for senior leadership."""

        try:
            response = self.llm.generate(prompt)
            return response.content
        except Exception as e:
            logger.error(f"Failed to generate summary: {e}")
            
            # Fallback summary
            return f"""## Executive Summary

**Status: {quality_result['status']}** | **Score: {quality_result['overall_score']:.1%}**

This specification validation identified {len(findings)} findings across all categories. 
{quality_result['severity_counts'].get('critical', 0)} critical and {quality_result['severity_counts'].get('major', 0)} major issues require attention before proceeding.

{"The specification requires revision to address blocking issues." if not quality_result['passed'] else "The specification meets quality thresholds for the next phase."}
"""
    
    def prioritize_findings(
        self,
        findings: List[Finding]
    ) -> List[Finding]:
        """
        Prioritize findings for remediation.
        
        Considers:
        - Severity
        - Compliance impact
        - Effort to fix
        - Dependencies
        """
        # Score each finding
        scored_findings = []
        
        for finding in findings:
            score = 0
            
            # Severity weight
            severity_scores = {
                Severity.CRITICAL: 100,
                Severity.MAJOR: 70,
                Severity.MINOR: 30,
                Severity.INFORMATIONAL: 10
            }
            score += severity_scores.get(finding.severity, 10)
            
            # Compliance category boost
            if "compliance" in finding.category.lower():
                score += 20
            if "security" in finding.category.lower():
                score += 15
            
            # High confidence boost
            score += finding.confidence_score * 10
            
            scored_findings.append((finding, score))
        
        # Sort by score descending
        scored_findings.sort(key=lambda x: x[1], reverse=True)
        
        return [f for f, _ in scored_findings]
