"""
ESAVE Report Generator Module

Generates comprehensive validation reports in multiple formats:
- PDF: Professional formatted reports for stakeholders
- DOCX: Editable Word documents for collaboration
- HTML: Web-viewable reports with styling
- JSON: Machine-readable structured data
- Markdown: Simple text-based reports

Optimized for Windows laptop with 16GB RAM.
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, List
from enum import Enum
import html

from ..core.models import (
    ValidationResult,
    ValidationReport,
    ExecutiveSummary,
    ReportSection,
    Finding,
    Severity,
    ValidationStatus,
    AgentResult,
    AgentType,
    ComplianceMapping,
    BackwardCompatibilityResult,
    InteroperabilityResult,
)
from ..core.config import get_settings

logger = logging.getLogger(__name__)


class ExportFormat(str, Enum):
    """Supported export formats."""
    PDF = "pdf"
    DOCX = "docx"
    HTML = "html"
    JSON = "json"
    MARKDOWN = "markdown"


class ReportGenerator:
    """
    Generates validation reports in multiple formats.
    
    Features:
    - Executive summary generation
    - Detailed findings with severity breakdown
    - Compliance mapping tables
    - Interoperability matrix
    - Backward compatibility analysis
    - Implementation recommendations
    - Visual charts and graphs (for HTML/PDF)
    """
    
    def __init__(self, output_dir: Optional[Path] = None):
        """Initialize report generator."""
        self.settings = get_settings()
        self.output_dir = output_dir or Path("./reports")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Severity styling
        self.severity_colors = {
            Severity.CRITICAL: "#dc3545",  # Red
            Severity.MAJOR: "#fd7e14",      # Orange
            Severity.MINOR: "#ffc107",      # Yellow
            Severity.INFORMATIONAL: "#17a2b8",  # Blue
        }
        
        self.severity_icons = {
            Severity.CRITICAL: "🔴",
            Severity.MAJOR: "🟠",
            Severity.MINOR: "🟡",
            Severity.INFORMATIONAL: "🔵",
        }
        
        # Also support string keys for severities
        self.severity_icons_str = {
            "critical": "🔴",
            "high": "🟠",
            "major": "🟠",
            "medium": "🟡",
            "minor": "🟡",
            "low": "🔵",
            "informational": "🔵",
            "info": "🔵",
        }
    
    def _get_severity_icon(self, severity) -> str:
        """Get icon for severity, handling both enum and string."""
        if severity in self.severity_icons:
            return self.severity_icons[severity]
        # Try string lookup
        sev_str = severity.value.lower() if hasattr(severity, 'value') else str(severity).lower()
        return self.severity_icons_str.get(sev_str, "⚪")
    
    def generate_report(
        self,
        validation_result: ValidationResult,
        format: ExportFormat = ExportFormat.HTML,
        include_executive_summary: bool = True,
        include_detailed_findings: bool = True,
        include_compliance_mapping: bool = True,
        include_recommendations: bool = True,
    ) -> Path:
        """
        Generate a validation report.
        
        Args:
            validation_result: The validation result to report on
            format: Output format
            include_executive_summary: Include executive summary section
            include_detailed_findings: Include detailed findings
            include_compliance_mapping: Include compliance mapping table
            include_recommendations: Include implementation recommendations
            
        Returns:
            Path to the generated report file
        """
        # Generate executive summary
        executive_summary = self._generate_executive_summary(validation_result)
        
        # Build report sections
        sections = []
        
        if include_executive_summary:
            sections.append(self._create_summary_section(executive_summary, validation_result))
        
        if include_detailed_findings:
            sections.append(self._create_findings_section(validation_result))
        
        if include_compliance_mapping and validation_result.compliance_mappings:
            sections.append(self._create_compliance_section(validation_result))
        
        if validation_result.interoperability_matrix:
            sections.append(self._create_interoperability_section(validation_result))
        
        if validation_result.backward_compatibility:
            sections.append(self._create_compatibility_section(validation_result))
        
        if include_recommendations:
            sections.append(self._create_recommendations_section(validation_result))
        
        # Create report object
        report = ValidationReport(
            title=f"ESAVE Validation Report - {validation_result.document_title}",
            validation_result=validation_result,
            executive_summary=executive_summary,
            sections=sections,
            export_formats=[format.value],
        )
        
        # Generate in requested format
        if format == ExportFormat.HTML:
            return self._generate_html(report)
        elif format == ExportFormat.MARKDOWN:
            return self._generate_markdown(report)
        elif format == ExportFormat.JSON:
            return self._generate_json(report)
        elif format == ExportFormat.DOCX:
            return self._generate_docx(report)
        elif format == ExportFormat.PDF:
            return self._generate_pdf(report)
        else:
            raise ValueError(f"Unsupported format: {format}")
    
    def _generate_executive_summary(
        self,
        result: ValidationResult
    ) -> ExecutiveSummary:
        """Generate executive summary from validation results."""
        
        # Helper to get findings count by severity (handles both enum and string keys)
        def get_severity_count(severity_enum, severity_str):
            count = len(result.findings_by_severity.get(severity_enum, []))
            if count == 0:
                # Try string key
                count = len(result.findings_by_severity.get(severity_str, []))
            return count
        
        # Count findings by severity
        critical_count = get_severity_count(Severity.CRITICAL, "critical")
        major_count = get_severity_count(Severity.MAJOR, "major") + get_severity_count(Severity.MAJOR, "high")
        minor_count = get_severity_count(Severity.MINOR, "minor") + get_severity_count(Severity.MINOR, "medium")
        info_count = get_severity_count(Severity.INFORMATIONAL, "informational") + get_severity_count(Severity.INFORMATIONAL, "info")
        
        # Determine overall assessment
        if critical_count > 0:
            overall_assessment = "CRITICAL ISSUES FOUND - Immediate attention required"
            readiness_level = "Not Ready"
        elif major_count > 3:
            overall_assessment = "SIGNIFICANT GAPS - Major revisions recommended"
            readiness_level = "Needs Work"
        elif major_count > 0:
            overall_assessment = "MINOR ISSUES - Revisions recommended before approval"
            readiness_level = "Nearly Ready"
        elif minor_count > 5:
            overall_assessment = "GOOD - Minor improvements suggested"
            readiness_level = "Ready with Conditions"
        else:
            overall_assessment = "EXCELLENT - Specification meets quality standards"
            readiness_level = "Ready"
        
        # Build key findings list
        key_findings = []
        for finding in result.all_findings[:5]:  # Top 5 findings
            icon = self._get_severity_icon(finding.severity)
            key_findings.append(f"{icon} {finding.title}")
        
        # Build recommendations summary
        recommendations = []
        if critical_count > 0:
            recommendations.append(f"Address {critical_count} critical issue(s) immediately")
        if major_count > 0:
            recommendations.append(f"Resolve {major_count} major finding(s) before approval")
        if minor_count > 0:
            recommendations.append(f"Review {minor_count} minor suggestion(s) for improvement")
        
        # Calculate compliance score
        # agent_results is a Dict[AgentType, AgentResult], so use .get() or .items()
        compliance_result = result.agent_results.get(AgentType.COMPLIANCE_VALIDATOR)
        compliance_score = compliance_result.score if compliance_result else result.overall_score
        
        return ExecutiveSummary(
            overall_assessment=overall_assessment,
            key_findings=key_findings,
            critical_issues_count=critical_count,
            recommendations_summary=recommendations,
            compliance_score=compliance_score,
            readiness_level=readiness_level,
        )
    
    def _create_summary_section(
        self,
        summary: ExecutiveSummary,
        result: ValidationResult,
    ) -> ReportSection:
        """Create executive summary section."""
        content = f"""
## Executive Summary

**Document:** {result.document_title}
**Validation Date:** {result.completed_at.strftime('%Y-%m-%d %H:%M') if result.completed_at else 'N/A'}
**Overall Score:** {result.overall_score:.1%}
**Status:** {result.status.value}

### Assessment
{summary.overall_assessment}

**Readiness Level:** {summary.readiness_level}
**Compliance Score:** {summary.compliance_score:.1%}

### Key Findings
{chr(10).join(f'- {f}' for f in summary.key_findings)}

### Recommendations
{chr(10).join(f'- {r}' for r in summary.recommendations_summary)}
"""
        return ReportSection(
            title="Executive Summary",
            content=content,
            findings=[],
        )
    
    def _create_findings_section(self, result: ValidationResult) -> ReportSection:
        """Create detailed findings section."""
        content_parts = ["## Detailed Findings\n"]
        
        # Build severity order with both enum and string variants
        severity_order = [
            (Severity.CRITICAL, "critical", "CRITICAL"),
            (Severity.MAJOR, "major", "MAJOR"),
            (Severity.MINOR, "minor", "MINOR"),
            (Severity.INFORMATIONAL, "informational", "INFORMATIONAL"),
        ]
        
        # Also handle string keys that might be in findings_by_severity
        all_findings_by_sev = {}
        for finding in result.all_findings:
            sev_key = finding.severity.value.lower() if hasattr(finding.severity, 'value') else str(finding.severity).lower()
            if sev_key not in all_findings_by_sev:
                all_findings_by_sev[sev_key] = []
            all_findings_by_sev[sev_key].append(finding)
        
        # Group by severity
        for severity_enum, severity_str, severity_display in severity_order:
            # Try enum key first, then string key
            findings = result.findings_by_severity.get(severity_enum, [])
            if not findings:
                findings = result.findings_by_severity.get(severity_str, [])
            if not findings:
                findings = all_findings_by_sev.get(severity_str, [])
            
            if not findings:
                continue
            
            icon = self._get_severity_icon(severity_enum)
            content_parts.append(f"\n### {icon} {severity_display} ({len(findings)})\n")
            
            for finding in findings:
                # Handle agent value (enum or string)
                agent_str = finding.agent.value if hasattr(finding.agent, 'value') else str(finding.agent)
                
                content_parts.append(f"""
#### {finding.title}

**Category:** {finding.category}
**Agent:** {agent_str}
**Confidence:** {finding.confidence_score:.1%}

{finding.description}

**Location:** {finding.location or 'N/A'}

**Recommendation:** {finding.recommendation or 'N/A'}
""")
                
                if finding.sources:
                    content_parts.append("\n**Sources:**\n")
                    for source in finding.sources:
                        content_parts.append(f"- {source.document_title}, Section {source.section or 'N/A'}, Page {source.page or 'N/A'}\n")
                
                if finding.auto_fixable and finding.fix_suggestion:
                    content_parts.append(f"\n**Auto-Fix Available:** {finding.fix_suggestion}\n")
                
                content_parts.append("\n---\n")
        
        return ReportSection(
            title="Detailed Findings",
            content="".join(content_parts),
            findings=result.all_findings,
        )
    
    def _create_compliance_section(self, result: ValidationResult) -> ReportSection:
        """Create compliance mapping section."""
        content_parts = ["## Compliance Mapping\n"]
        
        # Group by framework
        frameworks: Dict[str, List[ComplianceMapping]] = {}
        for mapping in result.compliance_mappings:
            if mapping.framework not in frameworks:
                frameworks[mapping.framework] = []
            frameworks[mapping.framework].append(mapping)
        
        for framework, mappings in frameworks.items():
            content_parts.append(f"\n### {framework}\n")
            content_parts.append("\n| Requirement | Section | Status | Evidence |\n")
            content_parts.append("|-------------|---------|--------|----------|\n")
            
            for mapping in mappings:
                status_icon = "✅" if mapping.compliance_status == "compliant" else "❌" if mapping.compliance_status == "non-compliant" else "⚠️"
                evidence = mapping.evidence[:50] + "..." if len(mapping.evidence) > 50 else mapping.evidence
                content_parts.append(
                    f"| {mapping.requirement_id} | {mapping.framework_section} | {status_icon} {mapping.compliance_status} | {evidence} |\n"
                )
            
            # Summary statistics
            compliant = sum(1 for m in mappings if m.compliance_status == "compliant")
            total = len(mappings)
            content_parts.append(f"\n**Compliance Rate:** {compliant}/{total} ({compliant/total:.1%})\n")
        
        return ReportSection(
            title="Compliance Mapping",
            content="".join(content_parts),
            findings=[],
        )
    
    def _create_interoperability_section(self, result: ValidationResult) -> ReportSection:
        """Create interoperability matrix section."""
        content_parts = ["## Interoperability Analysis\n"]
        
        content_parts.append("\n### Cross-Platform Compatibility Matrix\n")
        content_parts.append("\n| Source | Target | Compatible | Score | Issues |\n")
        content_parts.append("|--------|--------|------------|-------|--------|\n")
        
        for interop in result.interoperability_matrix:
            compat_icon = "✅" if interop.compatible else "❌"
            issues_summary = f"{len(interop.issues)} issue(s)" if interop.issues else "None"
            content_parts.append(
                f"| {interop.source_form_factor.value} | {interop.target_form_factor.value} | "
                f"{compat_icon} | {interop.compatibility_score:.1%} | {issues_summary} |\n"
            )
        
        # Add detailed issues if any
        issues_found = [i for i in result.interoperability_matrix if i.issues]
        if issues_found:
            content_parts.append("\n### Interoperability Issues\n")
            for interop in issues_found:
                content_parts.append(f"\n**{interop.source_form_factor.value} → {interop.target_form_factor.value}:**\n")
                for issue in interop.issues:
                    content_parts.append(f"- {issue}\n")
                if interop.recommendations:
                    content_parts.append("\n*Recommendations:*\n")
                    for rec in interop.recommendations:
                        content_parts.append(f"  - {rec}\n")
        
        return ReportSection(
            title="Interoperability Analysis",
            content="".join(content_parts),
            findings=[],
        )
    
    def _create_compatibility_section(self, result: ValidationResult) -> ReportSection:
        """Create backward compatibility section."""
        compat = result.backward_compatibility
        if not compat:
            return ReportSection(
                title="Backward Compatibility",
                content="## Backward Compatibility\n\nNo backward compatibility analysis available.",
                findings=[],
            )
        
        content_parts = [f"""## Backward Compatibility Analysis

**Previous Version:** {compat.previous_version}
**Current Version:** {compat.current_version}
"""]
        
        if compat.breaking_changes:
            content_parts.append("\n### ⚠️ Breaking Changes\n")
            for change in compat.breaking_changes:
                content_parts.append(f"- {change}\n")
        else:
            content_parts.append("\n### ✅ No Breaking Changes\n")
        
        if compat.deprecations:
            content_parts.append("\n### Deprecations\n")
            for dep in compat.deprecations:
                content_parts.append(f"- {dep}\n")
        
        if compat.new_features:
            content_parts.append("\n### New Features\n")
            for feature in compat.new_features:
                content_parts.append(f"- {feature}\n")
        
        if compat.migration_guide:
            content_parts.append(f"\n### Migration Guide\n\n{compat.migration_guide}\n")
        
        return ReportSection(
            title="Backward Compatibility",
            content="".join(content_parts),
            findings=[],
        )
    
    def _create_recommendations_section(self, result: ValidationResult) -> ReportSection:
        """Create implementation recommendations section."""
        content_parts = ["## Implementation Recommendations\n"]
        
        # Prioritize recommendations based on findings
        priority_actions = []
        improvement_suggestions = []
        best_practices = []
        
        for finding in result.all_findings:
            if finding.severity in [Severity.CRITICAL, Severity.MAJOR]:
                priority_actions.append(finding)
            elif finding.severity == Severity.MINOR:
                improvement_suggestions.append(finding)
            else:
                best_practices.append(finding)
        
        if priority_actions:
            content_parts.append("\n### 🔴 Priority Actions (Must Address)\n")
            for i, finding in enumerate(priority_actions, 1):
                content_parts.append(f"\n**{i}. {finding.title}**\n")
                content_parts.append(f"- {finding.recommendation}\n")
                if finding.fix_suggestion:
                    content_parts.append(f"- Suggested fix: {finding.fix_suggestion}\n")
        
        if improvement_suggestions:
            content_parts.append("\n### 🟡 Improvement Suggestions\n")
            for finding in improvement_suggestions[:10]:  # Limit to top 10
                content_parts.append(f"- **{finding.title}:** {finding.recommendation}\n")
        
        if best_practices:
            content_parts.append("\n### 🔵 Best Practice Recommendations\n")
            for finding in best_practices[:5]:  # Limit to top 5
                content_parts.append(f"- {finding.recommendation}\n")
        
        # Add general recommendations based on validation status
        content_parts.append("\n### Next Steps\n")
        if result.requires_human_review:
            content_parts.append("1. **Human Review Required:** This specification requires manual review before approval.\n")
        if not result.quality_gate_passed:
            content_parts.append("2. **Quality Gate Failed:** Address critical and major findings before proceeding.\n")
        if result.overall_score >= 0.85:
            content_parts.append("3. **Ready for Approval:** Specification meets quality thresholds.\n")
        
        return ReportSection(
            title="Implementation Recommendations",
            content="".join(content_parts),
            findings=[],
        )
    
    def _generate_html(self, report: ValidationReport) -> Path:
        """Generate HTML report."""
        result = report.validation_result
        summary = report.executive_summary
        
        # Build HTML content
        html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{html.escape(report.title)}</title>
    <style>
        :root {{
            --primary-color: #2563eb;
            --success-color: #16a34a;
            --warning-color: #d97706;
            --danger-color: #dc2626;
            --info-color: #0891b2;
            --bg-color: #f8fafc;
            --card-bg: #ffffff;
            --text-color: #1e293b;
            --border-color: #e2e8f0;
        }}
        
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        
        body {{
            font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
            background-color: var(--bg-color);
            color: var(--text-color);
            line-height: 1.6;
        }}
        
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            padding: 2rem;
        }}
        
        .header {{
            background: linear-gradient(135deg, var(--primary-color), #1d4ed8);
            color: white;
            padding: 2rem;
            border-radius: 12px;
            margin-bottom: 2rem;
            box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
        }}
        
        .header h1 {{
            font-size: 1.75rem;
            margin-bottom: 0.5rem;
        }}
        
        .header .meta {{
            opacity: 0.9;
            font-size: 0.9rem;
        }}
        
        .score-cards {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 1rem;
            margin-bottom: 2rem;
        }}
        
        .score-card {{
            background: var(--card-bg);
            padding: 1.5rem;
            border-radius: 8px;
            box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
            text-align: center;
        }}
        
        .score-card .value {{
            font-size: 2rem;
            font-weight: bold;
            color: var(--primary-color);
        }}
        
        .score-card .label {{
            color: #64748b;
            font-size: 0.85rem;
            text-transform: uppercase;
            letter-spacing: 0.05em;
        }}
        
        .score-card.critical .value {{ color: var(--danger-color); }}
        .score-card.major .value {{ color: var(--warning-color); }}
        .score-card.success .value {{ color: var(--success-color); }}
        
        .section {{
            background: var(--card-bg);
            border-radius: 8px;
            padding: 1.5rem;
            margin-bottom: 1.5rem;
            box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
        }}
        
        .section h2 {{
            color: var(--primary-color);
            border-bottom: 2px solid var(--border-color);
            padding-bottom: 0.5rem;
            margin-bottom: 1rem;
        }}
        
        .section h3 {{
            margin-top: 1.5rem;
            margin-bottom: 0.75rem;
        }}
        
        .finding {{
            border-left: 4px solid var(--border-color);
            padding: 1rem;
            margin: 1rem 0;
            background: var(--bg-color);
            border-radius: 0 8px 8px 0;
        }}
        
        .finding.critical {{ border-left-color: var(--danger-color); }}
        .finding.major {{ border-left-color: var(--warning-color); }}
        .finding.minor {{ border-left-color: #eab308; }}
        .finding.informational {{ border-left-color: var(--info-color); }}
        
        .finding h4 {{
            margin-bottom: 0.5rem;
        }}
        
        .finding .meta {{
            font-size: 0.85rem;
            color: #64748b;
            margin-bottom: 0.5rem;
        }}
        
        .badge {{
            display: inline-block;
            padding: 0.25rem 0.5rem;
            border-radius: 4px;
            font-size: 0.75rem;
            font-weight: 600;
            text-transform: uppercase;
        }}
        
        .badge.critical {{ background: #fef2f2; color: var(--danger-color); }}
        .badge.major {{ background: #fff7ed; color: var(--warning-color); }}
        .badge.minor {{ background: #fefce8; color: #ca8a04; }}
        .badge.informational {{ background: #ecfeff; color: var(--info-color); }}
        
        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 1rem 0;
        }}
        
        th, td {{
            padding: 0.75rem;
            text-align: left;
            border-bottom: 1px solid var(--border-color);
        }}
        
        th {{
            background: var(--bg-color);
            font-weight: 600;
        }}
        
        .progress-bar {{
            width: 100%;
            height: 8px;
            background: var(--border-color);
            border-radius: 4px;
            overflow: hidden;
        }}
        
        .progress-fill {{
            height: 100%;
            background: var(--primary-color);
            border-radius: 4px;
            transition: width 0.3s ease;
        }}
        
        .recommendation {{
            background: #eff6ff;
            border: 1px solid #bfdbfe;
            padding: 1rem;
            border-radius: 8px;
            margin: 0.5rem 0;
        }}
        
        .footer {{
            text-align: center;
            padding: 2rem;
            color: #64748b;
            font-size: 0.85rem;
        }}
        
        @media print {{
            .container {{ max-width: 100%; }}
            .section {{ break-inside: avoid; }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🔍 {html.escape(report.title)}</h1>
            <div class="meta">
                Generated: {report.generated_at.strftime('%Y-%m-%d %H:%M:%S')} | 
                Document: {html.escape(result.document_title)} |
                Version: {result.document_id[:8]}
            </div>
        </div>
        
        <div class="score-cards">
            <div class="score-card {'success' if result.overall_score >= 0.85 else 'critical' if result.overall_score < 0.7 else ''}">
                <div class="value">{result.overall_score:.0%}</div>
                <div class="label">Overall Score</div>
            </div>
            <div class="score-card {'critical' if summary.critical_issues_count > 0 else 'success'}">
                <div class="value">{summary.critical_issues_count}</div>
                <div class="label">Critical Issues</div>
            </div>
            <div class="score-card">
                <div class="value">{len(result.all_findings)}</div>
                <div class="label">Total Findings</div>
            </div>
            <div class="score-card">
                <div class="value">{summary.compliance_score:.0%}</div>
                <div class="label">Compliance Score</div>
            </div>
        </div>
        
        <div class="section">
            <h2>📋 Executive Summary</h2>
            <p><strong>Assessment:</strong> {html.escape(summary.overall_assessment)}</p>
            <p><strong>Readiness Level:</strong> {html.escape(summary.readiness_level)}</p>
            
            <h3>Key Findings</h3>
            <ul>
                {''.join(f'<li>{html.escape(f)}</li>' for f in summary.key_findings)}
            </ul>
            
            <h3>Recommendations</h3>
            <ul>
                {''.join(f'<li>{html.escape(r)}</li>' for r in summary.recommendations_summary)}
            </ul>
        </div>
"""
        
        # Add findings by severity
        html_content += """
        <div class="section">
            <h2>🔎 Detailed Findings</h2>
"""
        
        # Build severity display order and styles
        severity_order = [
            ("critical", "CRITICAL", "🔴"),
            ("high", "HIGH", "🟠"),
            ("major", "MAJOR", "🟠"),
            ("medium", "MEDIUM", "🟡"),
            ("minor", "MINOR", "🟡"),
            ("low", "LOW", "🔵"),
            ("informational", "INFORMATIONAL", "🔵"),
            ("info", "INFO", "🔵")
        ]
        
        # Collect findings by severity string
        findings_by_sev_str = {}
        for finding in result.all_findings:
            if hasattr(finding.severity, 'value'):
                sev_str = finding.severity.value.lower()
            else:
                sev_str = str(finding.severity).lower()
            
            if sev_str not in findings_by_sev_str:
                findings_by_sev_str[sev_str] = []
            findings_by_sev_str[sev_str].append(finding)
        
        for sev_key, sev_display, sev_icon in severity_order:
            findings = findings_by_sev_str.get(sev_key, [])
            if findings:
                html_content += f"""
            <h3>{sev_icon} {sev_display} ({len(findings)})</h3>
"""
                for finding in findings:
                    agent_str = finding.agent.value if hasattr(finding.agent, 'value') else str(finding.agent)
                    html_content += f"""
            <div class="finding {sev_key}">
                <h4>{html.escape(finding.title)}</h4>
                <div class="meta">
                    <span class="badge {sev_key}">{sev_display}</span>
                    Category: {html.escape(finding.category)} | 
                    Agent: {agent_str} |
                    Confidence: {finding.confidence_score:.0%}
                </div>
                <p>{html.escape(finding.description)}</p>
                <p><strong>Recommendation:</strong> {html.escape(finding.recommendation or 'N/A')}</p>
            </div>
"""
        
        html_content += """
        </div>
"""
        
        # Close HTML
        html_content += f"""
        <div class="footer">
            <p>Generated by ESAVE - EMV Specification Agentic Validation Ecosystem</p>
            <p>© {datetime.now().year} | Validation ID: {report.id}</p>
        </div>
    </div>
</body>
</html>
"""
        
        # Write file
        filename = f"validation_report_{result.document_id[:8]}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
        filepath = self.output_dir / filename
        filepath.write_text(html_content, encoding='utf-8')
        
        logger.info(f"Generated HTML report: {filepath}")
        return filepath
    
    def _generate_markdown(self, report: ValidationReport) -> Path:
        """Generate Markdown report."""
        content_parts = [f"# {report.title}\n"]
        content_parts.append(f"*Generated: {report.generated_at.strftime('%Y-%m-%d %H:%M:%S')}*\n\n")
        
        # Add all sections
        for section in report.sections:
            content_parts.append(section.content)
            content_parts.append("\n")
        
        # Write file
        filename = f"validation_report_{report.validation_result.document_id[:8]}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
        filepath = self.output_dir / filename
        filepath.write_text("".join(content_parts), encoding='utf-8')
        
        logger.info(f"Generated Markdown report: {filepath}")
        return filepath
    
    def _generate_json(self, report: ValidationReport) -> Path:
        """Generate JSON report."""
        # Convert to dict with proper serialization
        report_dict = {
            "id": report.id,
            "title": report.title,
            "generated_at": report.generated_at.isoformat(),
            "executive_summary": {
                "overall_assessment": report.executive_summary.overall_assessment,
                "key_findings": report.executive_summary.key_findings,
                "critical_issues_count": report.executive_summary.critical_issues_count,
                "recommendations_summary": report.executive_summary.recommendations_summary,
                "compliance_score": report.executive_summary.compliance_score,
                "readiness_level": report.executive_summary.readiness_level,
            },
            "validation_result": {
                "document_id": report.validation_result.document_id,
                "document_title": report.validation_result.document_title,
                "status": report.validation_result.status.value,
                "overall_score": report.validation_result.overall_score,
                "quality_gate_passed": report.validation_result.quality_gate_passed,
                "requires_human_review": report.validation_result.requires_human_review,
                "findings_summary": {
                    (severity.value if hasattr(severity, 'value') else str(severity)): len(findings)
                    for severity, findings in report.validation_result.findings_by_severity.items()
                },
                "total_findings": len(report.validation_result.all_findings),
            },
            "findings": [
                {
                    "id": f.id,
                    "title": f.title,
                    "description": f.description,
                    "severity": f.severity.value if hasattr(f.severity, 'value') else str(f.severity),
                    "category": f.category,
                    "agent": f.agent.value if hasattr(f.agent, 'value') else str(f.agent),
                    "recommendation": f.recommendation,
                    "confidence_score": f.confidence_score,
                    "auto_fixable": f.auto_fixable,
                }
                for f in report.validation_result.all_findings
            ],
        }
        
        # Write file
        filename = f"validation_report_{report.validation_result.document_id[:8]}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        filepath = self.output_dir / filename
        filepath.write_text(json.dumps(report_dict, indent=2), encoding='utf-8')
        
        logger.info(f"Generated JSON report: {filepath}")
        return filepath
    
    def _generate_docx(self, report: ValidationReport) -> Path:
        """Generate DOCX report."""
        try:
            from docx import Document as DocxDocument
            from docx.shared import Inches, Pt, RGBColor
            from docx.enum.text import WD_ALIGN_PARAGRAPH
            from docx.enum.table import WD_TABLE_ALIGNMENT
        except ImportError:
            logger.warning("python-docx not installed. Falling back to Markdown.")
            return self._generate_markdown(report)
        
        doc = DocxDocument()
        result = report.validation_result
        summary = report.executive_summary
        
        # Title
        title = doc.add_heading(report.title, 0)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        
        # Metadata
        meta = doc.add_paragraph()
        meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
        meta.add_run(f"Generated: {report.generated_at.strftime('%Y-%m-%d %H:%M:%S')}\n").italic = True
        meta.add_run(f"Document: {result.document_title}").italic = True
        
        # Executive Summary
        doc.add_heading("Executive Summary", 1)
        doc.add_paragraph(f"Overall Score: {result.overall_score:.0%}")
        doc.add_paragraph(f"Assessment: {summary.overall_assessment}")
        doc.add_paragraph(f"Readiness Level: {summary.readiness_level}")
        
        # Key Findings
        doc.add_heading("Key Findings", 2)
        for finding in summary.key_findings:
            doc.add_paragraph(finding, style='List Bullet')
        
        # Recommendations
        doc.add_heading("Recommendations", 2)
        for rec in summary.recommendations_summary:
            doc.add_paragraph(rec, style='List Bullet')
        
        # Findings Summary Table
        doc.add_heading("Findings Summary", 1)
        table = doc.add_table(rows=1, cols=3)
        table.style = 'Table Grid'
        hdr_cells = table.rows[0].cells
        hdr_cells[0].text = 'Severity'
        hdr_cells[1].text = 'Count'
        hdr_cells[2].text = 'Status'
        
        # Helper to get count with both enum and string keys
        def get_count(sev_enum, sev_str):
            count = len(result.findings_by_severity.get(sev_enum, []))
            if count == 0:
                count = len(result.findings_by_severity.get(sev_str, []))
            return count
        
        severity_info = [
            (Severity.CRITICAL, "critical", "CRITICAL"),
            (Severity.MAJOR, "major", "MAJOR"),
            (Severity.MINOR, "minor", "MINOR"),
            (Severity.INFORMATIONAL, "informational", "INFORMATIONAL"),
        ]
        
        for severity_enum, severity_str, severity_display in severity_info:
            count = get_count(severity_enum, severity_str)
            row_cells = table.add_row().cells
            row_cells[0].text = severity_display
            row_cells[1].text = str(count)
            row_cells[2].text = "🔴" if severity_enum == Severity.CRITICAL and count > 0 else "✅"
        
        # Detailed Findings
        doc.add_heading("Detailed Findings", 1)
        for severity_enum, severity_str, severity_display in severity_info:
            # Try enum key first, then string key
            findings = result.findings_by_severity.get(severity_enum, [])
            if not findings:
                findings = result.findings_by_severity.get(severity_str, [])
            
            if findings:
                doc.add_heading(f"{severity_display} ({len(findings)})", 2)
                for finding in findings:
                    doc.add_heading(finding.title, 3)
                    doc.add_paragraph(finding.description)
                    doc.add_paragraph(f"Recommendation: {finding.recommendation or 'N/A'}").bold = True
        
        # Save document
        filename = f"validation_report_{result.document_id[:8]}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.docx"
        filepath = self.output_dir / filename
        doc.save(str(filepath))
        
        logger.info(f"Generated DOCX report: {filepath}")
        return filepath
    
    def _generate_pdf(self, report: ValidationReport) -> Path:
        """Generate PDF report using HTML conversion."""
        try:
            from weasyprint import HTML
            
            # First generate HTML
            html_path = self._generate_html(report)
            
            # Convert to PDF
            filename = html_path.stem + ".pdf"
            pdf_path = self.output_dir / filename
            
            HTML(filename=str(html_path)).write_pdf(str(pdf_path))
            
            logger.info(f"Generated PDF report: {pdf_path}")
            return pdf_path
            
        except ImportError:
            logger.warning("weasyprint not installed. Falling back to HTML.")
            return self._generate_html(report)
        except Exception as e:
            logger.error(f"PDF generation failed: {e}. Falling back to HTML.")
            return self._generate_html(report)


class DiffComparator:
    """
    Compare two specification versions and generate diff reports.
    
    Features:
    - Section-by-section comparison
    - Semantic diff (not just text diff)
    - Breaking changes detection
    - Impact analysis
    """
    
    def __init__(self):
        """Initialize diff comparator."""
        self.settings = get_settings()
    
    def compare_specifications(
        self,
        old_spec: Dict[str, Any],
        new_spec: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Compare two specifications and identify changes.
        
        Args:
            old_spec: Previous specification version
            new_spec: New specification version
            
        Returns:
            Comparison result with changes categorized
        """
        comparison = {
            "added_sections": [],
            "removed_sections": [],
            "modified_sections": [],
            "breaking_changes": [],
            "deprecations": [],
            "new_features": [],
            "impact_assessment": "",
        }
        
        old_sections = set(old_spec.get("sections", {}).keys())
        new_sections = set(new_spec.get("sections", {}).keys())
        
        # Find added/removed sections
        comparison["added_sections"] = list(new_sections - old_sections)
        comparison["removed_sections"] = list(old_sections - new_sections)
        
        # Find modified sections
        common_sections = old_sections & new_sections
        for section in common_sections:
            old_content = old_spec["sections"].get(section, "")
            new_content = new_spec["sections"].get(section, "")
            
            if old_content != new_content:
                comparison["modified_sections"].append({
                    "section": section,
                    "change_type": self._classify_change(old_content, new_content),
                })
        
        # Assess impact
        if comparison["removed_sections"] or any(
            m["change_type"] == "breaking" for m in comparison["modified_sections"]
        ):
            comparison["impact_assessment"] = "HIGH - Breaking changes detected"
        elif comparison["modified_sections"]:
            comparison["impact_assessment"] = "MEDIUM - Modifications require review"
        else:
            comparison["impact_assessment"] = "LOW - Minor or no changes"
        
        return comparison
    
    def _classify_change(self, old_content: str, new_content: str) -> str:
        """Classify the type of change between content versions."""
        # Simple heuristic - can be enhanced with LLM analysis
        old_len = len(old_content)
        new_len = len(new_content)
        
        if new_len < old_len * 0.5:
            return "breaking"  # Significant content removal
        elif "DEPRECATED" in new_content.upper() or "REMOVED" in new_content.upper():
            return "deprecation"
        elif new_len > old_len * 1.5:
            return "enhancement"
        else:
            return "modification"
    
    def generate_diff_report(
        self,
        comparison: Dict[str, Any],
        output_format: ExportFormat = ExportFormat.HTML,
    ) -> Path:
        """Generate a diff report from comparison results."""
        # Implementation would generate visual diff report
        # For brevity, creating a simple markdown version
        
        content = "# Specification Comparison Report\n\n"
        content += f"**Impact Assessment:** {comparison['impact_assessment']}\n\n"
        
        if comparison["added_sections"]:
            content += "## Added Sections\n"
            for section in comparison["added_sections"]:
                content += f"- ✅ {section}\n"
        
        if comparison["removed_sections"]:
            content += "\n## Removed Sections\n"
            for section in comparison["removed_sections"]:
                content += f"- ❌ {section}\n"
        
        if comparison["modified_sections"]:
            content += "\n## Modified Sections\n"
            for mod in comparison["modified_sections"]:
                icon = "⚠️" if mod["change_type"] == "breaking" else "📝"
                content += f"- {icon} {mod['section']} ({mod['change_type']})\n"
        
        output_dir = Path("./reports")
        output_dir.mkdir(exist_ok=True)
        
        filepath = output_dir / f"diff_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
        filepath.write_text(content, encoding='utf-8')
        
        return filepath
