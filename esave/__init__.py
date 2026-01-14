"""
ESAVE - EMV Specification Agentic Validation Ecosystem

Enterprise-grade AI-powered payment specification validation platform.
"""

__version__ = "1.0.0-poc"
__author__ = "Enterprise Payment Technology Team"

from esave.core.client import ESAVEClient
from esave.core.config import Settings

__all__ = ["ESAVEClient", "Settings", "__version__"]
