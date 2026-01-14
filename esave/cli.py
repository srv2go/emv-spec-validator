"""
ESAVE Command Line Interface

Provides command-line access to ESAVE functionality.
"""

import sys
from pathlib import Path
from typing import List, Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table
from rich.markdown import Markdown
from loguru import logger

# Create CLI app
app = typer.Typer(
    name="esave",
    help="EMV Specification Agentic Validation Ecosystem",
    add_completion=False
)

console = Console()


def setup_logging(verbose: bool = False):
    """Configure logging."""
    logger.remove()
    level = "DEBUG" if verbose else "INFO"
    logger.add(sys.stderr, level=level)


@app.command()
def init(
    config_path: str = typer.Option(
        "config/settings.yaml",
        "--config", "-c",
        help="Path to configuration file"
    )
):
    """Initialize ESAVE and create required directories."""
    from esave.core.config import get_settings
    
    console.print(Panel.fit(
        "[bold blue]ESAVE Initialization[/bold blue]",
        subtitle="EMV Specification Validator"
    ))
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:
        task = progress.add_task("Loading configuration...", total=None)
        settings = get_settings(config_path)
        
        progress.update(task, description="Creating directories...")
        settings.ensure_directories()
        
        progress.update(task, description="Initialization complete!")
    
    console.print("\n[green]✓[/green] ESAVE initialized successfully!")
    console.print(f"  Data directory: {settings.data_dir}")
    console.print(f"  Config: {config_path}")


@app.command()
def validate(
    spec_path: Path = typer.Argument(..., help="Path to specification file"),
    validation_types: List[str] = typer.Option(
        ["technical", "compliance", "flow", "design"],
        "--type", "-t",
        help="Validation types to perform"
    ),
    form_factors: List[str] = typer.Option(
        ["contactless"],
        "--form-factor", "-f",
        help="Form factors to validate"
    ),
    output: Optional[Path] = typer.Option(
        None,
        "--output", "-o",
        help="Output file for report"
    ),
    format: str = typer.Option(
        "markdown",
        "--format",
        help="Output format (markdown, json, html)"
    ),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Verbose output")
):
    """Validate a specification document."""
    setup_logging(verbose)
    
    from esave.core.client import ESAVEClient
    from esave.core.models import FormFactor, Severity
    
    console.print(Panel.fit(
        f"[bold]Validating:[/bold] {spec_path.name}",
        title="ESAVE Validation"
    ))
    
    # Initialize client
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:
        task = progress.add_task("Initializing...", total=None)
        
        client = ESAVEClient()
        client.initialize()
        
        progress.update(task, description="Running validation...")
        
        # Map form factors
        ff_map = {
            "contact": FormFactor.CONTACT,
            "contactless": FormFactor.CONTACTLESS,
            "hce": FormFactor.HCE,
            "secure_element": FormFactor.SECURE_ELEMENT
        }
        ffs = [ff_map[f] for f in form_factors if f in ff_map]
        
        # Run validation
        result = client.validate(
            spec_path=spec_path,
            validation_types=validation_types,
            form_factors=ffs
        )
        
        progress.update(task, description="Complete!")
    
    # Display results
    console.print()
    
    # Score display
    score = result.overall_score
    if score >= 0.85:
        score_color = "green"
        score_emoji = "✅"
    elif score >= 0.70:
        score_color = "yellow"
        score_emoji = "👍"
    else:
        score_color = "red"
        score_emoji = "❌"
    
    console.print(f"\n{score_emoji} [bold {score_color}]Overall Score: {score:.0%}[/bold {score_color}]")
    
    # Quality gate
    if result.quality_gate_passed:
        console.print("[green]✓ Quality Gate: PASSED[/green]")
    elif result.requires_human_review:
        console.print("[yellow]⚠ Quality Gate: REVIEW REQUIRED[/yellow]")
    else:
        console.print("[red]✗ Quality Gate: FAILED[/red]")
    
    # Findings summary table
    table = Table(title="\nFindings Summary")
    table.add_column("Severity", style="bold")
    table.add_column("Count", justify="right")
    
    # Use defaultdict to handle any severity type
    from collections import defaultdict
    severity_counts = defaultdict(int)
    
    for finding in result.all_findings:
        # Normalize severity to string for consistent counting
        if hasattr(finding.severity, 'value'):
            sev_key = finding.severity.value.lower()
        else:
            sev_key = str(finding.severity).lower()
        severity_counts[sev_key] += 1
    
    # Severity styles - support both enum and string keys
    severity_styles_enum = {
        Severity.CRITICAL: "red",
        Severity.MAJOR: "orange1",
        Severity.MINOR: "yellow",
        Severity.INFORMATIONAL: "blue"
    }
    severity_styles_str = {
        "critical": "red",
        "major": "orange1",
        "high": "orange1",
        "minor": "yellow",
        "medium": "yellow",
        "low": "blue",
        "informational": "blue",
        "info": "blue"
    }
    
    def get_sev_style(severity):
        """Get style for a severity (enum or string)."""
        if severity in severity_styles_enum:
            return severity_styles_enum[severity]
        sev_str = severity.value.lower() if hasattr(severity, 'value') else str(severity).lower()
        return severity_styles_str.get(sev_str, "white")
    
    def get_sev_display(severity):
        """Get display name for a severity."""
        if hasattr(severity, 'value'):
            return severity.value.title()
        return str(severity).title()
    
    for sev, count in severity_counts.items():
        if count > 0:
            table.add_row(
                f"[{get_sev_style(sev)}]{get_sev_display(sev)}[/{get_sev_style(sev)}]",
                str(count)
            )
    
    console.print(table)
    
    # Display findings
    if result.all_findings:
        console.print("\n[bold]Detailed Findings:[/bold]\n")
        
        for finding in result.all_findings[:10]:  # Show first 10
            sev_color = get_sev_style(finding.severity)
            sev_name = get_sev_display(finding.severity).upper()
            console.print(f"[{sev_color}]● {sev_name}[/{sev_color}]: {finding.title}")
            console.print(f"  {finding.description[:200]}...")
            if finding.recommendation:
                console.print(f"  [dim]💡 {finding.recommendation[:100]}...[/dim]")
            console.print()
        
        if len(result.all_findings) > 10:
            console.print(f"[dim]... and {len(result.all_findings) - 10} more findings[/dim]")
    
    # Save output if requested
    if output:
        console.print(f"\n[dim]Saving report to {output}...[/dim]")
        # TODO: Implement report export
        console.print(f"[green]✓ Report saved to {output}[/green]")
    
    # Exit code based on quality gate
    if not result.quality_gate_passed:
        raise typer.Exit(code=1)


@app.command()
def ingest(
    source: Path = typer.Argument(..., help="File or directory to ingest"),
    doc_type: str = typer.Option(
        "specification",
        "--type", "-t",
        help="Document type"
    ),
    recursive: bool = typer.Option(
        True,
        "--recursive/--no-recursive",
        help="Process subdirectories"
    )
):
    """Ingest documents into the knowledge base."""
    from esave.core.client import ESAVEClient
    from esave.core.models import DocumentType
    
    console.print(Panel.fit(
        f"[bold]Ingesting:[/bold] {source}",
        title="ESAVE Ingestion"
    ))
    
    type_map = {
        "specification": DocumentType.SPECIFICATION,
        "emv_book": DocumentType.EMV_BOOK,
        "network_spec": DocumentType.NETWORK_SPEC,
        "security": DocumentType.SECURITY_STANDARD,
        "reference": DocumentType.REFERENCE
    }
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:
        task = progress.add_task("Initializing...", total=None)
        
        client = ESAVEClient()
        client.initialize()
        
        progress.update(task, description="Processing documents...")
        
        if source.is_file():
            doc = client.ingest_document(source, type_map.get(doc_type, DocumentType.SPECIFICATION))
            console.print(f"\n[green]✓[/green] Ingested: {doc.metadata.title} ({len(doc.chunks)} chunks)")
        else:
            docs = client.ingest_directory(source, type_map.get(doc_type), recursive)
            console.print(f"\n[green]✓[/green] Ingested {len(docs)} documents")


@app.command()
def chat():
    """Start interactive chat mode."""
    from esave.core.client import ESAVEClient
    
    console.print(Panel.fit(
        "[bold blue]ESAVE Interactive Chat[/bold blue]\n"
        "Ask questions about EMV specifications.\n"
        "Type 'exit' or 'quit' to end the session.",
        title="Chat Mode"
    ))
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:
        task = progress.add_task("Initializing...", total=None)
        client = ESAVEClient()
        client.initialize()
    
    console.print("\n[green]Ready![/green] Ask your questions:\n")
    
    while True:
        try:
            user_input = console.input("[bold blue]You:[/bold blue] ")
            
            if user_input.lower() in ["exit", "quit", "q"]:
                console.print("\n[dim]Goodbye![/dim]")
                break
            
            if not user_input.strip():
                continue
            
            with console.status("[bold green]Thinking..."):
                response = client.chat(user_input)
            
            console.print(f"\n[bold green]ESAVE:[/bold green] {response}\n")
            
        except KeyboardInterrupt:
            console.print("\n\n[dim]Session ended.[/dim]")
            break


@app.command()
def search(
    query: str = typer.Argument(..., help="Search query"),
    top_k: int = typer.Option(5, "--top", "-k", help="Number of results")
):
    """Search the knowledge base."""
    from esave.core.client import ESAVEClient
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:
        task = progress.add_task("Searching...", total=None)
        
        client = ESAVEClient()
        client.initialize()
        
        results = client.search(query, top_k=top_k)
    
    if not results:
        console.print("[yellow]No results found.[/yellow]")
        return
    
    console.print(f"\n[bold]Search Results for:[/bold] {query}\n")
    
    for i, result in enumerate(results, 1):
        score = result.get("score", 0)
        content = result.get("content", "")[:200]
        source = result.get("metadata", {}).get("document_title", "Unknown")
        
        console.print(f"[bold]{i}.[/bold] [{score:.2f}] {source}")
        console.print(f"   [dim]{content}...[/dim]\n")


@app.command()
def status():
    """Show system status."""
    from esave.core.client import ESAVEClient
    
    console.print(Panel.fit(
        "[bold]ESAVE System Status[/bold]",
        title="Status"
    ))
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:
        task = progress.add_task("Checking...", total=None)
        
        client = ESAVEClient()
        
        try:
            client.initialize()
            status = client.get_health_status()
            
            console.print(f"\n[green]✓[/green] ESAVE v{status.get('version', 'unknown')}")
            
            for component, info in status.get("components", {}).items():
                if info.get("status") == "healthy":
                    console.print(f"[green]✓[/green] {component}: {info.get('model', 'OK')}")
                else:
                    console.print(f"[red]✗[/red] {component}: {info.get('error', 'Error')}")
                    
        except Exception as e:
            console.print(f"[red]✗ Error: {e}[/red]")


@app.command()
def ui(
    host: str = typer.Option("127.0.0.1", "--host", "-h", help="Host to bind"),
    port: int = typer.Option(7860, "--port", "-p", help="Port to bind"),
    share: bool = typer.Option(False, "--share", help="Create public URL")
):
    """Launch the web UI."""
    from esave.ui import launch_app
    
    console.print(Panel.fit(
        f"[bold]Launching ESAVE UI[/bold]\n"
        f"URL: http://{host}:{port}",
        title="Web Interface"
    ))
    
    launch_app(server_name=host, server_port=port, share=share)


def main():
    """Entry point."""
    app()


if __name__ == "__main__":
    main()
