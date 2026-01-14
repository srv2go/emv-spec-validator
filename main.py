"""
ESAVE - EMV Specification Agentic Validation Ecosystem

Main entry point for the application.
"""

import sys
from pathlib import Path

# Add project to path
sys.path.insert(0, str(Path(__file__).parent))


def main():
    """Main entry point."""
    from esave.cli import app
    app()


if __name__ == "__main__":
    main()
