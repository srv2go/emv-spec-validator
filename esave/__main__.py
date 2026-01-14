"""
ESAVE Package Entry Point

Allows running ESAVE directly with:
    python -m esave
    python -m esave ui
    python -m esave validate <file>
    python -m esave health
"""

import sys


def main():
    """Main entry point."""
    from esave.cli import app
    app()


if __name__ == "__main__":
    main()
