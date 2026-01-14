"""
ESAVE Gradio UI Application

Comprehensive interface for payment SMEs to validate specifications.
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import gradio as gr
from loguru import logger

# Check Gradio version for compatibility
GRADIO_VERSION = tuple(map(int, gr.__version__.split('.')[:2]))
IS_GRADIO_5 = GRADIO_VERSION[0] >= 5

# Global client instance
_client = None


def get_client():
    """Get or create the ESAVE client."""
    global _client
    
    if _client is None:
        from esave.core.client import ESAVEClient
        _client = ESAVEClient()
        _client.initialize()
    
    return _client


def create_app() -> gr.Blocks:
    """
    Create the Gradio application.
    
    Returns:
        Gradio Blocks application
    """
    
    # Custom CSS for payment-industry professional look
    custom_css = """
    .gradio-container {
        font-family: 'Segoe UI', system-ui, sans-serif;
    }
    
    .main-header {
        background: linear-gradient(135deg, #1a365d 0%, #2d3748 100%);
        padding: 20px 30px;
        border-radius: 10px;
        margin-bottom: 20px;
        display: flex;
        justify-content: space-between;
        align-items: center;
    }
    
    .main-header .header-content {
        flex: 1;
    }
    
    .main-header h1 {
        margin: 0;
        font-size: 28px;
        font-weight: 600;
        color: #FFFFFF !important;
    }
    
    .main-header p {
        margin: 5px 0 0 0;
        opacity: 0.9;
        font-size: 14px;
        color: #FFFFFF !important;
    }
    
    .main-header .logos {
        display: flex;
        align-items: center;
        gap: 20px;
    }
    
    .main-header .logo-container {
        background: white;
        padding: 8px 15px;
        border-radius: 8px;
        display: flex;
        align-items: center;
        justify-content: center;
    }
    
    .main-header .logo-text {
        font-weight: bold;
        font-size: 14px;
    }
    
    .discover-logo {
        color: #FF6600;
        font-family: Arial, sans-serif;
    }
    
    .capital-one-logo {
        color: #004977;
        font-family: Arial, sans-serif;
    }
    
    .finding-critical {
        border-left: 4px solid #e53e3e;
        background-color: #fff5f5;
        padding: 10px;
        margin: 5px 0;
        border-radius: 4px;
    }
    
    .finding-major {
        border-left: 4px solid #ed8936;
        background-color: #fffaf0;
        padding: 10px;
        margin: 5px 0;
        border-radius: 4px;
    }
    
    .finding-minor {
        border-left: 4px solid #ecc94b;
        background-color: #fffff0;
        padding: 10px;
        margin: 5px 0;
        border-radius: 4px;
    }
    
    .finding-info {
        border-left: 4px solid #4299e1;
        background-color: #ebf8ff;
        padding: 10px;
        margin: 5px 0;
        border-radius: 4px;
    }
    
    .score-excellent {
        color: #38a169;
        font-weight: bold;
        font-size: 24px;
    }
    
    .score-good {
        color: #68d391;
        font-weight: bold;
        font-size: 24px;
    }
    
    .score-fair {
        color: #ecc94b;
        font-weight: bold;
        font-size: 24px;
    }
    
    .score-poor {
        color: #e53e3e;
        font-weight: bold;
        font-size: 24px;
    }
    
    .status-badge {
        display: inline-block;
        padding: 4px 12px;
        border-radius: 20px;
        font-size: 12px;
        font-weight: 600;
        text-transform: uppercase;
    }
    
    .status-passed {
        background-color: #c6f6d5;
        color: #22543d;
    }
    
    .status-failed {
        background-color: #fed7d7;
        color: #822727;
    }
    
    .status-review {
        background-color: #fefcbf;
        color: #744210;
    }
    """
    
    # Build Blocks arguments based on Gradio version
    blocks_kwargs = {
        "title": "ESAVE - EMV Specification Validator",
        "css": custom_css
    }
    
    # Theme handling differs between Gradio 4.x and 5.x
    if not IS_GRADIO_5:
        # Gradio 4.x syntax
        blocks_kwargs["theme"] = gr.themes.Soft(
            primary_hue="blue",
            secondary_hue="slate",
        )
    
    with gr.Blocks(**blocks_kwargs) as app:
        
        # Header with clean white ESAVE text and logos
        gr.HTML("""
        <div class="main-header">
            <div class="header-content">
                <!-- Bank/Temple icon -->
                <svg width="40" height="40" viewBox="0 0 50 50" xmlns="http://www.w3.org/2000/svg" style="vertical-align: middle; margin-right: 12px;">
                    <defs>
                        <linearGradient id="templeGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                            <stop offset="0%" style="stop-color:#A0AEC0;stop-opacity:1" />
                            <stop offset="100%" style="stop-color:#718096;stop-opacity:1" />
                        </linearGradient>
                    </defs>
                    <!-- Temple Base -->
                    <rect x="5" y="40" width="40" height="5" fill="url(#templeGrad)"/>
                    <!-- Columns -->
                    <rect x="8" y="18" width="5" height="22" fill="url(#templeGrad)"/>
                    <rect x="18" y="18" width="5" height="22" fill="url(#templeGrad)"/>
                    <rect x="27" y="18" width="5" height="22" fill="url(#templeGrad)"/>
                    <rect x="37" y="18" width="5" height="22" fill="url(#templeGrad)"/>
                    <!-- Roof -->
                    <polygon points="25,2 2,18 48,18" fill="url(#templeGrad)"/>
                    <rect x="2" y="15" width="46" height="4" fill="url(#templeGrad)"/>
                </svg>
                <div>
                    <h1 style="margin: 0; font-size: 28px; font-weight: 600; color: #FFFFFF !important; letter-spacing: 2px;">ESAVE</h1>
                    <p style="margin: 3px 0 0 0; font-size: 13px; color: #CBD5E0 !important;">EMV Specification Agentic Validation Ecosystem</p>
                </div>
            </div>
            <div class="logos">
                <!-- Discover Logo -->
                <div class="logo-container">
                    <svg width="100" height="32" viewBox="0 0 100 32" xmlns="http://www.w3.org/2000/svg">
                        <rect x="0" y="0" width="100" height="32" rx="4" fill="#FFFFFF"/>
                        <text x="8" y="22" font-family="Arial Black, Arial, sans-serif" font-size="14" font-weight="900" fill="#1A1F36">DISC</text>
                        <circle cx="55" cy="16" r="9" fill="#FF6600"/>
                        <text x="50" y="20" font-family="Arial Black, Arial, sans-serif" font-size="9" font-weight="900" fill="#FFFFFF">O</text>
                        <text x="64" y="22" font-family="Arial Black, Arial, sans-serif" font-size="14" font-weight="900" fill="#FF6600">VER</text>
                    </svg>
                </div>
                <!-- Capital One Logo -->
                <div class="logo-container">
                    <svg width="100" height="32" viewBox="0 0 100 32" xmlns="http://www.w3.org/2000/svg">
                        <rect x="0" y="0" width="100" height="32" rx="4" fill="#FFFFFF" stroke="#E2E8F0" stroke-width="1"/>
                        <text x="8" y="21" font-family="Georgia, serif" font-size="13" font-style="italic" fill="#004977">Capital</text>
                        <text x="52" y="21" font-family="Georgia, serif" font-size="13" font-style="italic" font-weight="bold" fill="#D03027">One</text>
                        <!-- Swoosh -->
                        <path d="M 75 22 Q 85 17, 95 22" stroke="#D03027" stroke-width="2.5" fill="none" stroke-linecap="round"/>
                    </svg>
                </div>
            </div>
        </div>
        """)
        
        # Main tabs
        with gr.Tabs() as tabs:
            
            # ================================================================
            # TAB 1: Validation
            # ================================================================
            with gr.TabItem("📋 Validate Specification", id=0):
                with gr.Row():
                    with gr.Column(scale=1):
                        # File upload
                        file_input = gr.File(
                            label="Upload Specification",
                            file_types=[".pdf", ".docx", ".txt", ".md"],
                            file_count="single"
                        )
                        
                        # Validation options
                        gr.Markdown("### Validation Options")
                        
                        validation_types = gr.CheckboxGroup(
                            choices=[
                                ("Technical Writing", "technical"),
                                ("Compliance", "compliance"),
                                ("Transaction Flow", "flow"),
                                ("Design Review", "design")
                            ],
                            value=["technical", "compliance", "flow", "design"],
                            label="Validation Types"
                        )
                        
                        form_factors = gr.CheckboxGroup(
                            choices=[
                                ("Contact", "contact"),
                                ("Contactless", "contactless"),
                                ("HCE", "hce"),
                                ("Secure Element", "secure_element")
                            ],
                            value=["contactless"],
                            label="Form Factors"
                        )
                        
                        networks = gr.CheckboxGroup(
                            choices=[
                                ("Discover", "discover"),
                                ("Visa", "visa"),
                                ("Mastercard", "mastercard"),
                                ("Amex", "amex")
                            ],
                            value=["discover"],
                            label="Payment Networks"
                        )
                        
                        validate_btn = gr.Button(
                            "🔍 Validate Specification",
                            variant="primary",
                            size="lg"
                        )
                    
                    with gr.Column(scale=2):
                        # Results display
                        gr.Markdown("### Validation Results")
                        
                        # Summary metrics
                        with gr.Row():
                            score_display = gr.HTML(
                                label="Overall Score",
                                value="<div style='text-align:center; padding:20px;'>"
                                      "<span style='font-size:48px; color:#718096;'>--</span>"
                                      "<br><span style='color:#718096;'>Upload a specification to validate</span></div>"
                            )
                        
                        with gr.Row():
                            critical_count = gr.Number(label="Critical", value=0, interactive=False)
                            major_count = gr.Number(label="Major", value=0, interactive=False)
                            minor_count = gr.Number(label="Minor", value=0, interactive=False)
                            info_count = gr.Number(label="Info", value=0, interactive=False)
                        
                        # Quality gate status
                        quality_gate_status = gr.HTML(
                            label="Quality Gate",
                            value="<div style='text-align:center; padding:10px;'>"
                                  "<span class='status-badge' style='background:#e2e8f0;color:#4a5568;'>PENDING</span></div>"
                        )
                        
                        # Detailed findings
                        findings_output = gr.Markdown(
                            label="Detailed Findings",
                            value="*Findings will appear here after validation*"
                        )
                
                # Store validation result
                validation_state = gr.State(value=None)
                
                # Validation function
                def run_validation(file, val_types, form_facts, nets):
                    if file is None:
                        return (
                            "<div style='text-align:center; padding:20px;'>"
                            "<span style='color:#e53e3e;'>Please upload a specification file</span></div>",
                            0, 0, 0, 0,
                            "<div style='text-align:center;'><span class='status-badge' style='background:#fed7d7;color:#822727;'>NO FILE</span></div>",
                            "*Please upload a file to validate*",
                            None
                        )
                    
                    try:
                        client = get_client()
                        
                        # Run validation
                        result = client.validate(
                            spec_path=file.name,
                            validation_types=list(val_types),
                            form_factors=form_facts,
                            networks=nets
                        )
                        
                        # Calculate metrics
                        score = result.overall_score
                        
                        # Score display with color coding
                        if score >= 0.85:
                            score_class = "score-excellent"
                            score_emoji = "✅"
                        elif score >= 0.70:
                            score_class = "score-good"
                            score_emoji = "👍"
                        elif score >= 0.50:
                            score_class = "score-fair"
                            score_emoji = "⚠️"
                        else:
                            score_class = "score-poor"
                            score_emoji = "❌"
                        
                        score_html = f"""
                        <div style='text-align:center; padding:20px;'>
                            <span class='{score_class}'>{score_emoji} {score:.0%}</span>
                            <br><span style='color:#718096;'>Overall Validation Score</span>
                        </div>
                        """
                        
                        # Count by severity
                        from esave.core.models import Severity
                        severity_counts = {
                            "critical": 0,
                            "major": 0,
                            "high": 0,
                            "minor": 0,
                            "medium": 0,
                            "low": 0,
                            "informational": 0,
                            "info": 0
                        }
                        
                        for finding in result.all_findings:
                            # Handle both enum and string severity
                            if hasattr(finding.severity, 'value'):
                                sev = finding.severity.value.lower()
                            else:
                                sev = str(finding.severity).lower()
                            
                            if sev in severity_counts:
                                severity_counts[sev] += 1
                        
                        # Map to display categories
                        critical_total = severity_counts["critical"]
                        major_total = severity_counts["major"] + severity_counts["high"]
                        minor_total = severity_counts["minor"] + severity_counts["medium"] + severity_counts["low"]
                        info_total = severity_counts["informational"] + severity_counts["info"]
                        
                        # Quality gate status
                        if result.quality_gate_passed:
                            qg_html = "<div style='text-align:center;'><span class='status-badge status-passed'>✅ PASSED</span></div>"
                        elif result.requires_human_review:
                            qg_html = "<div style='text-align:center;'><span class='status-badge status-review'>👁️ REVIEW REQUIRED</span></div>"
                        else:
                            qg_html = "<div style='text-align:center;'><span class='status-badge status-failed'>❌ FAILED</span></div>"
                        
                        # Format findings
                        findings_md = format_findings_markdown(result.all_findings)
                        
                        return (
                            score_html,
                            critical_total,
                            major_total,
                            minor_total,
                            info_total,
                            qg_html,
                            findings_md,
                            result
                        )
                        
                    except Exception as e:
                        logger.error(f"Validation error: {e}")
                        return (
                            f"<div style='text-align:center; color:#e53e3e;'>Error: {str(e)}</div>",
                            0, 0, 0, 0,
                            "<div style='text-align:center;'><span class='status-badge status-failed'>ERROR</span></div>",
                            f"**Error during validation:**\n\n```\n{str(e)}\n```",
                            None
                        )
                
                validate_btn.click(
                    fn=run_validation,
                    inputs=[file_input, validation_types, form_factors, networks],
                    outputs=[
                        score_display,
                        critical_count, major_count, minor_count, info_count,
                        quality_gate_status,
                        findings_output,
                        validation_state
                    ]
                )
            
            # ================================================================
            # TAB 2: Chat Interface
            # ================================================================
            with gr.TabItem("💬 Ask Questions", id=1):
                gr.Markdown("""
                ### Interactive Q&A
                
                Ask questions about EMV specifications, payment standards, or your uploaded documents.
                
                🌐 **Web Search Enabled**: For questions about recent industry news (like Apple's EEA NFC announcement, 
                regulatory changes, etc.), ESAVE will automatically search the web for current information.
                """)
                
                chatbot = gr.Chatbot(
                    label="ESAVE Assistant",
                    height=400,
                    type="messages"
                )
                
                with gr.Row():
                    chat_input = gr.Textbox(
                        label="Your Question",
                        placeholder="Ask about EMV specs, compliance, or current industry news (e.g., Apple EEA NFC)...",
                        scale=4
                    )
                    chat_btn = gr.Button("Send", variant="primary", scale=1)
                
                # Example questions - including current events
                gr.Examples(
                    examples=[
                        "What are the key differences between contact and contactless EMV transactions?",
                        "How should a payment network design their HCE solution for Apple's EEA NFC opening?",
                        "What is the Digital Markets Act and how does it affect mobile payments in Europe?",
                        "Explain the ARQC generation process for contactless transactions",
                        "What CVM methods are supported for contactless payments under $50?",
                        "What are the PCI DSS requirements for tokenization?",
                        "How does HCE differ from Secure Element implementations for iOS?",
                        "What is Apple's CardSession API and how does it enable third-party wallets?"
                    ],
                    inputs=chat_input,
                    label="Example Questions (includes current events)"
                )
                
                def chat_response(message, history):
                    if not message.strip():
                        return history, ""
                    
                    try:
                        client = get_client()
                        response = client.chat(message)
                        
                        history = history or []
                        history.append({"role": "user", "content": message})
                        history.append({"role": "assistant", "content": response})
                        
                        return history, ""
                        
                    except Exception as e:
                        history = history or []
                        history.append({"role": "user", "content": message})
                        history.append({"role": "assistant", "content": f"I apologize, but I encountered an error: {str(e)}"})
                        return history, ""
                
                chat_btn.click(
                    fn=chat_response,
                    inputs=[chat_input, chatbot],
                    outputs=[chatbot, chat_input]
                )
                
                chat_input.submit(
                    fn=chat_response,
                    inputs=[chat_input, chatbot],
                    outputs=[chatbot, chat_input]
                )
            
            # ================================================================
            # TAB 3: Compare Specifications
            # ================================================================
            with gr.TabItem("🔄 Compare Versions", id=2):
                gr.Markdown("""
                ### Specification Comparison
                
                Compare two versions of a specification to identify changes, additions, and removals.
                """)
                
                with gr.Row():
                    file1 = gr.File(label="Version 1 (Older)", file_types=[".pdf", ".docx", ".txt", ".md"])
                    file2 = gr.File(label="Version 2 (Newer)", file_types=[".pdf", ".docx", ".txt", ".md"])
                
                compare_btn = gr.Button("🔍 Compare Specifications", variant="primary")
                
                diff_output = gr.Markdown(label="Comparison Results")
                
                def compare_specs(f1, f2):
                    if f1 is None or f2 is None:
                        return "**Please upload both specification versions to compare.**"
                    
                    try:
                        client = get_client()
                        result = client.compare_specs(f1.name, f2.name)
                        
                        # Handle ComparisonResult object or dict
                        if hasattr(result, 'summary'):
                            # It's a ComparisonResult object
                            md = result.summary + "\n\n"
                            
                            if result.additions:
                                md += "### ➕ Additions\n"
                                for change in result.additions[:10]:
                                    emoji = {"critical": "🔴", "major": "🟠", "minor": "🟡"}.get(change.severity, "🔵")
                                    md += f"- {emoji} **{change.section}**: {change.description}\n"
                                md += "\n"
                            
                            if result.removals:
                                md += "### ➖ Removals\n"
                                for change in result.removals[:10]:
                                    emoji = {"critical": "🔴", "major": "🟠", "minor": "🟡"}.get(change.severity, "🔵")
                                    md += f"- {emoji} **{change.section}**: {change.description}\n"
                                md += "\n"
                            
                            if result.modifications:
                                md += "### ✏️ Modifications\n"
                                for change in result.modifications[:10]:
                                    emoji = {"critical": "🔴", "major": "🟠", "minor": "🟡"}.get(change.severity, "🔵")
                                    md += f"- {emoji} **{change.section}**: {change.description}\n"
                            
                            return md if len(md) > 50 else "No significant differences detected."
                        else:
                            # Legacy dict format
                            md = "## Comparison Results\n\n"
                            
                            if result.get("breaking_changes"):
                                md += "### ⚠️ Breaking Changes\n"
                                for change in result["breaking_changes"]:
                                    md += f"- {change}\n"
                                md += "\n"
                            
                            if result.get("additions"):
                                md += "### ➕ Additions\n"
                                for add in result["additions"][:10]:
                                    md += f"- {add}\n"
                                md += "\n"
                            
                            if result.get("removals"):
                                md += "### ➖ Removals\n"
                                for rem in result["removals"][:10]:
                                    md += f"- {rem}\n"
                                md += "\n"
                            
                            if result.get("modifications"):
                                md += "### 📝 Modifications\n"
                                for mod in result["modifications"][:10]:
                                    md += f"- {mod}\n"
                            
                            return md if len(md) > 50 else "No significant differences detected."
                        
                    except Exception as e:
                        logger.error(f"Comparison error: {e}")
                        return f"**Error during comparison:** {str(e)}"
                
                compare_btn.click(
                    fn=compare_specs,
                    inputs=[file1, file2],
                    outputs=[diff_output]
                )
            
            # ================================================================
            # TAB 4: Knowledge Base
            # ================================================================
            with gr.TabItem("📚 Knowledge Base", id=3):
                gr.Markdown("""
                ### Document Library
                
                Manage the knowledge base of EMV specifications and reference documents.
                """)
                
                with gr.Row():
                    with gr.Column(scale=1):
                        gr.Markdown("#### Upload Reference Documents")
                        
                        kb_file = gr.File(
                            label="Upload Document",
                            file_types=[".pdf", ".docx", ".txt", ".md"]
                        )
                        
                        doc_type = gr.Dropdown(
                            choices=[
                                ("EMV Book", "emv_book"),
                                ("Network Specification", "network_spec"),
                                ("Security Standard", "security_standard"),
                                ("Reference Document", "reference")
                            ],
                            value="reference",
                            label="Document Type"
                        )
                        
                        ingest_btn = gr.Button("📥 Add to Knowledge Base", variant="primary")
                        ingest_status = gr.Textbox(label="Status", interactive=False)
                    
                    with gr.Column(scale=2):
                        gr.Markdown("#### Current Documents")
                        
                        refresh_btn = gr.Button("🔄 Refresh List")
                        doc_list = gr.Dataframe(
                            headers=["Title", "Type", "Collection"],
                            label="Documents",
                            interactive=False
                        )
                
                def ingest_document(file, dtype):
                    if file is None:
                        return "Please select a file to upload."
                    
                    try:
                        client = get_client()
                        from esave.core.models import DocumentType
                        
                        type_map = {
                            "emv_book": DocumentType.EMV_BOOK,
                            "network_spec": DocumentType.NETWORK_SPEC,
                            "security_standard": DocumentType.SECURITY_STANDARD,
                            "reference": DocumentType.REFERENCE
                        }
                        
                        doc = client.ingest_document(
                            file.name,
                            document_type=type_map.get(dtype, DocumentType.REFERENCE)
                        )
                        
                        return f"✅ Successfully added: {doc.metadata.title} ({len(doc.chunks)} chunks)"
                        
                    except Exception as e:
                        return f"❌ Error: {str(e)}"
                
                def list_documents():
                    try:
                        client = get_client()
                        docs = client.list_documents()
                        
                        data = [[d.get("title", ""), d.get("type", ""), d.get("collection", "")] for d in docs]
                        return data if data else [["No documents found", "", ""]]
                        
                    except Exception as e:
                        return [[f"Error: {str(e)}", "", ""]]
                
                ingest_btn.click(
                    fn=ingest_document,
                    inputs=[kb_file, doc_type],
                    outputs=[ingest_status]
                )
                
                refresh_btn.click(
                    fn=list_documents,
                    outputs=[doc_list]
                )
            
            # ================================================================
            # TAB 5: Reports
            # ================================================================
            with gr.TabItem("📊 Reports", id=4):
                gr.Markdown("""
                ### Generate Reports
                
                Export validation results in various formats for stakeholder review.
                """)
                
                gr.Markdown("*Report generation from the last validation run.*")
                
                with gr.Row():
                    report_format = gr.Dropdown(
                        choices=[
                            ("HTML Report", "html"),
                            ("PDF Report", "pdf"),
                            ("JSON Data", "json"),
                            ("Markdown", "markdown")
                        ],
                        value="html",
                        label="Report Format"
                    )
                    
                    generate_btn = gr.Button("📄 Generate Report", variant="primary")
                
                report_download = gr.File(label="Download Report")
                report_preview = gr.HTML(label="Report Preview")
                
                def generate_report(format_choice, last_result):
                    """Generate report from last validation result."""
                    if last_result is None:
                        return None, "<div style='color:#e53e3e; padding:20px;'>⚠️ No validation results available. Please run a validation first.</div>"
                    
                    try:
                        from pathlib import Path
                        from esave.reports.generator import ReportGenerator, ExportFormat
                        
                        # Map format choice to ExportFormat enum
                        format_map = {
                            "html": ExportFormat.HTML,
                            "json": ExportFormat.JSON,
                            "markdown": ExportFormat.MARKDOWN,
                            "pdf": ExportFormat.PDF
                        }
                        
                        export_format = format_map.get(format_choice, ExportFormat.HTML)
                        
                        # Generate report
                        generator = ReportGenerator()
                        report_path = generator.generate_report(
                            validation_result=last_result,
                            format=export_format
                        )
                        
                        # Read generated file for preview
                        if report_path and report_path.exists():
                            content = report_path.read_text(encoding='utf-8')
                            
                            if format_choice == "html":
                                preview = f"<div style='max-height:400px; overflow:auto; border:1px solid #ddd; padding:10px;'>{content[:8000]}</div>"
                            elif format_choice == "json":
                                preview = f"<pre style='max-height:400px; overflow:auto; background:#f5f5f5; padding:10px;'>{content[:5000]}...</pre>"
                            else:
                                preview = f"<pre style='max-height:400px; overflow:auto; background:#f5f5f5; padding:10px;'>{content[:5000]}...</pre>"
                            
                            return str(report_path), preview
                        else:
                            return None, "<div style='color:#e53e3e;'>Failed to generate report file.</div>"
                        
                    except Exception as e:
                        logger.error(f"Report generation error: {e}")
                        import traceback
                        traceback.print_exc()
                        return None, f"<div style='color:#e53e3e; padding:20px;'>❌ Error generating report: {str(e)}</div>"
                
                generate_btn.click(
                    fn=generate_report,
                    inputs=[report_format, validation_state],
                    outputs=[report_download, report_preview]
                )
            
            # ================================================================
            # TAB 6: Settings
            # ================================================================
            with gr.TabItem("⚙️ Settings", id=5):
                gr.Markdown("""
                ### Configuration
                
                Adjust validation settings and thresholds.
                """)
                
                with gr.Row():
                    with gr.Column():
                        gr.Markdown("#### Quality Gate Thresholds")
                        
                        auto_approve = gr.Slider(
                            minimum=0.5, maximum=1.0, value=0.85, step=0.05,
                            label="Auto-Approve Threshold"
                        )
                        
                        human_review = gr.Slider(
                            minimum=0.3, maximum=0.9, value=0.70, step=0.05,
                            label="Human Review Threshold"
                        )
                    
                    with gr.Column():
                        gr.Markdown("#### LLM Settings")
                        
                        temperature = gr.Slider(
                            minimum=0.0, maximum=1.0, value=0.2, step=0.1,
                            label="Temperature"
                        )
                        
                        model_select = gr.Dropdown(
                            choices=[
                                "mistral:7b-instruct-v0.3-q4_K_M",
                                "phi3:mini",
                                "llama3.1:8b"
                            ],
                            value="mistral:7b-instruct-v0.3-q4_K_M",
                            label="Model"
                        )
                
                save_settings_btn = gr.Button("💾 Save Settings", variant="primary")
                settings_status = gr.Textbox(label="Status", interactive=False)
        
        # Footer
        gr.HTML("""
        <div style='text-align:center; padding:20px; color:#718096; font-size:12px;'>
            ESAVE v1.0.0-poc | Enterprise EMV Specification Validation Platform<br>
            For internal use only - Confidential
        </div>
        """)
    
    return app


def format_findings_markdown(findings: List) -> str:
    """Format findings as markdown."""
    if not findings:
        return "✅ **No findings detected.** The specification passed all validation checks."
    
    md = f"## Findings Summary ({len(findings)} total)\n\n"
    
    # Severity mapping for both string and enum
    severity_order = ["critical", "high", "major", "medium", "minor", "low", "informational", "info"]
    severity_emojis = {
        "critical": "🔴",
        "high": "🟠",
        "major": "🟠",
        "medium": "🟡",
        "minor": "🟡",
        "low": "🔵",
        "informational": "🔵",
        "info": "🔵"
    }
    severity_display = {
        "critical": "Critical",
        "high": "High",
        "major": "Major",
        "medium": "Medium",
        "minor": "Minor",
        "low": "Low",
        "informational": "Informational",
        "info": "Info"
    }
    
    grouped = {}
    for finding in findings:
        # Handle both enum and string severity
        if hasattr(finding.severity, 'value'):
            sev = finding.severity.value.lower()
        else:
            sev = str(finding.severity).lower()
        
        if sev not in grouped:
            grouped[sev] = []
        grouped[sev].append(finding)
    
    for severity in severity_order:
        if severity in grouped:
            emoji = severity_emojis.get(severity, "⚪")
            display_name = severity_display.get(severity, severity.title())
            md += f"### {emoji} {display_name} ({len(grouped[severity])})\n\n"
            
            for finding in grouped[severity]:
                # Get title - handle different attribute names
                title = getattr(finding, 'title', None) or getattr(finding, 'category', 'Finding')
                md += f"**{title}**\n\n"
                
                description = getattr(finding, 'description', str(finding))
                md += f"{description}\n\n"
                
                location = getattr(finding, 'location', None)
                if location:
                    md += f"📍 *Location:* {location}\n\n"
                
                recommendation = getattr(finding, 'recommendation', None)
                if recommendation:
                    md += f"💡 *Recommendation:* {recommendation}\n\n"
                
                reference = getattr(finding, 'reference', None)
                if reference:
                    md += f"📚 *Reference:* {reference}\n\n"
                
                md += "---\n\n"
    
    return md


def launch_app(
    server_name: str = "127.0.0.1",
    server_port: int = 7860,
    share: bool = False
):
    """
    Launch the Gradio application.
    
    Args:
        server_name: Server hostname
        server_port: Server port
        share: Whether to create public URL
    """
    app = create_app()
    
    logger.info(f"Launching ESAVE UI on {server_name}:{server_port}")
    
    app.launch(
        server_name=server_name,
        server_port=server_port,
        share=share,
        show_error=True
    )


if __name__ == "__main__":
    launch_app()
