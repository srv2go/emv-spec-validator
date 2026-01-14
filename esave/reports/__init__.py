"""
ESAVE Reports Module

Provides report generation in multiple formats:
- HTML: Professional web-viewable reports
- DOCX: Editable Word documents
- PDF: Print-ready reports
- JSON: Machine-readable structured data
- Markdown: Simple text-based reports
"""

from esave.reports.generator import (
    ReportGenerator,
    DiffComparator,
    ExportFormat,
)

__all__ = [
    "ReportGenerator",
    "DiffComparator",
    "ExportFormat",
]
