"""
ESAVE Quick Start Demo

This script demonstrates the core capabilities of ESAVE.
Run this after setup to verify everything is working.

Usage:
    python quick_start.py
    python quick_start.py --demo
    python quick_start.py --validate <file>
"""

import sys
from pathlib import Path
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

console = Console()


def check_ollama() -> bool:
    """Check if Ollama is running."""
    import httpx
    try:
        response = httpx.get("http://localhost:11434/api/tags", timeout=5)
        return response.status_code == 200
    except Exception:
        return False


def run_health_check():
    """Run comprehensive health check."""
    console.print(Panel.fit(
        "[bold blue]ESAVE Health Check[/bold blue]",
        subtitle="Verifying system components"
    ))
    
    results = []
    
    # Check Python version
    py_version = sys.version_info
    py_ok = py_version.major == 3 and py_version.minor >= 10
    results.append(("Python", f"{py_version.major}.{py_version.minor}", py_ok))
    
    # Check Ollama
    ollama_ok = check_ollama()
    results.append(("Ollama Service", "Running" if ollama_ok else "Not Running", ollama_ok))
    
    # Check required packages
    packages = [
        ("langchain", "LangChain"),
        ("chromadb", "ChromaDB"),
        ("gradio", "Gradio UI"),
        ("typer", "CLI Framework"),
    ]
    
    for pkg, name in packages:
        try:
            __import__(pkg)
            results.append((name, "Installed", True))
        except ImportError:
            results.append((name, "Missing", False))
    
    # Check directories
    dirs = [
        "data/chromadb",
        "data/specifications",
        "config",
        "reports"
    ]
    
    for d in dirs:
        exists = Path(d).exists()
        results.append((f"Dir: {d}", "Exists" if exists else "Missing", exists))
    
    # Display results
    table = Table(title="System Status")
    table.add_column("Component", style="cyan")
    table.add_column("Status", style="white")
    table.add_column("Result", style="white")
    
    all_ok = True
    for name, status, ok in results:
        result = "[green]✓[/green]" if ok else "[red]✗[/red]"
        if not ok:
            all_ok = False
        table.add_row(name, status, result)
    
    console.print(table)
    
    if all_ok:
        console.print("\n[green]✓ All checks passed![/green] ESAVE is ready to use.")
    else:
        console.print("\n[yellow]⚠ Some checks failed.[/yellow] Please review and fix issues above.")
        if not ollama_ok:
            console.print("  [dim]Tip: Start Ollama with 'ollama serve'[/dim]")
    
    return all_ok


def run_demo():
    """Run a demonstration of ESAVE capabilities."""
    console.print(Panel.fit(
        "[bold blue]ESAVE Demonstration[/bold blue]",
        subtitle="Showing key capabilities"
    ))
    
    # Check if Ollama is running first
    if not check_ollama():
        console.print("[red]Error:[/red] Ollama is not running.")
        console.print("Please start Ollama first: [yellow]ollama serve[/yellow]")
        return
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:
        
        # Initialize client
        task = progress.add_task("Initializing ESAVE...", total=None)
        
        try:
            from esave import ESAVEClient
            client = ESAVEClient()
            client.initialize()
            progress.update(task, description="[green]Client initialized!")
        except Exception as e:
            progress.update(task, description=f"[red]Failed: {e}")
            return
        
        # Check for demo spec
        progress.update(task, description="Looking for demo specification...")
        
        demo_specs = list(Path("data/specifications").glob("*.md"))
        
        if demo_specs:
            spec_path = demo_specs[0]
            progress.update(task, description=f"Found: {spec_path.name}")
            
            # Run validation
            progress.update(task, description="Running validation...")
            
            try:
                result = client.validate(str(spec_path))
                progress.update(task, description="[green]Validation complete!")
                
                # Display results
                console.print("\n[bold]Validation Results[/bold]\n")
                
                results_table = Table()
                results_table.add_column("Metric", style="cyan")
                results_table.add_column("Value", style="white")
                
                results_table.add_row("Document", result.document_title)
                results_table.add_row("Overall Score", f"{result.overall_score:.1%}")
                results_table.add_row("Status", result.status.value)
                results_table.add_row("Quality Gate", "PASSED" if result.quality_gate_passed else "FAILED")
                results_table.add_row("Total Findings", str(len(result.all_findings)))
                
                console.print(results_table)
                
                if result.all_findings:
                    console.print("\n[bold]Top Findings:[/bold]")
                    for i, finding in enumerate(result.all_findings[:3], 1):
                        severity_color = {
                            "critical": "red",
                            "major": "yellow",
                            "minor": "cyan",
                            "informational": "blue"
                        }.get(finding.severity.value, "white")
                        
                        console.print(f"  {i}. [{severity_color}]{finding.severity.value.upper()}[/{severity_color}] {finding.title}")
                
            except Exception as e:
                progress.update(task, description=f"[red]Validation failed: {e}")
        else:
            progress.update(task, description="[yellow]No demo specifications found")
            console.print("\n[dim]Add specifications to data/specifications/ to test validation.[/dim]")
        
        # Test chat
        console.print("\n[bold]Testing Chat Interface...[/bold]")
        
        try:
            response = client.chat("What are the CVM requirements for contactless payments?")
            console.print(f"\n[dim]Q: What are the CVM requirements for contactless payments?[/dim]")
            console.print(f"A: {response[:500]}..." if len(response) > 500 else f"A: {response}")
        except Exception as e:
            console.print(f"[yellow]Chat test skipped: {e}[/yellow]")
    
    console.print("\n[green]Demo complete![/green]")
    console.print("\nNext steps:")
    console.print("  1. Launch UI: [yellow]python -m esave ui[/yellow]")
    console.print("  2. Validate spec: [yellow]python -m esave validate <file.pdf>[/yellow]")
    console.print("  3. Interactive chat: [yellow]python -m esave chat[/yellow]")


def validate_file(filepath: str):
    """Validate a specific file."""
    path = Path(filepath)
    
    if not path.exists():
        console.print(f"[red]Error:[/red] File not found: {filepath}")
        return
    
    console.print(Panel.fit(
        f"[bold blue]Validating: {path.name}[/bold blue]"
    ))
    
    if not check_ollama():
        console.print("[red]Error:[/red] Ollama is not running.")
        console.print("Please start Ollama first: [yellow]ollama serve[/yellow]")
        return
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:
        task = progress.add_task("Initializing...", total=None)
        
        from esave import ESAVEClient
        client = ESAVEClient()
        client.initialize()
        
        progress.update(task, description="Running validation...")
        
        result = client.validate(str(path))
        
        progress.update(task, description="[green]Complete!")
    
    # Display results
    console.print("\n")
    
    score_color = "green" if result.overall_score >= 0.85 else "yellow" if result.overall_score >= 0.7 else "red"
    console.print(f"[bold]Overall Score:[/bold] [{score_color}]{result.overall_score:.1%}[/{score_color}]")
    console.print(f"[bold]Status:[/bold] {result.status.value}")
    console.print(f"[bold]Quality Gate:[/bold] {'✓ PASSED' if result.quality_gate_passed else '✗ FAILED'}")
    
    # Findings summary
    console.print(f"\n[bold]Findings Summary:[/bold]")
    
    from esave.core.models import Severity
    for severity in [Severity.CRITICAL, Severity.MAJOR, Severity.MINOR, Severity.INFORMATIONAL]:
        count = len(result.findings_by_severity.get(severity, []))
        if count > 0:
            color = {"critical": "red", "major": "yellow", "minor": "cyan", "informational": "blue"}[severity.value]
            console.print(f"  [{color}]●[/{color}] {severity.value.upper()}: {count}")
    
    # Generate report
    console.print("\n[dim]Generating HTML report...[/dim]")
    
    from esave.reports import ReportGenerator, ExportFormat
    generator = ReportGenerator()
    report_path = generator.generate_report(result, format=ExportFormat.HTML)
    
    console.print(f"[green]✓[/green] Report saved to: {report_path}")


def main():
    """Main entry point."""
    import argparse
    
    parser = argparse.ArgumentParser(
        description="ESAVE Quick Start",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python quick_start.py              # Run health check
  python quick_start.py --demo       # Run demonstration
  python quick_start.py --validate spec.pdf  # Validate a file
        """
    )
    
    parser.add_argument("--demo", action="store_true", help="Run demonstration")
    parser.add_argument("--validate", type=str, help="Validate a specification file")
    parser.add_argument("--health", action="store_true", help="Run health check (default)")
    
    args = parser.parse_args()
    
    console.print("\n[bold blue]═══════════════════════════════════════════════════════════════[/bold blue]")
    console.print("[bold blue]  ESAVE - EMV Specification Agentic Validation Ecosystem       [/bold blue]")
    console.print("[bold blue]═══════════════════════════════════════════════════════════════[/bold blue]\n")
    
    if args.demo:
        run_demo()
    elif args.validate:
        validate_file(args.validate)
    else:
        run_health_check()


if __name__ == "__main__":
    main()
