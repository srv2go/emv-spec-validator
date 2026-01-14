"""
ESAVE POC Demo Script

Quick demonstration of ESAVE capabilities.
Run this script to verify the installation and see the system in action.
"""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))


def check_dependencies():
    """Check if all required dependencies are installed."""
    print("\n" + "="*60)
    print("  ESAVE - Dependency Check")
    print("="*60 + "\n")
    
    dependencies = [
        ("pydantic", "Configuration"),
        ("yaml", "YAML support"),
        ("chromadb", "Vector database"),
        ("gradio", "Web UI"),
        ("typer", "CLI"),
        ("rich", "Terminal formatting"),
        ("httpx", "HTTP client"),
        ("loguru", "Logging"),
    ]
    
    all_ok = True
    for module, purpose in dependencies:
        try:
            __import__(module)
            print(f"  ✅ {module:20s} - {purpose}")
        except ImportError:
            print(f"  ❌ {module:20s} - {purpose} (MISSING)")
            all_ok = False
    
    return all_ok


def check_ollama():
    """Check Ollama connectivity."""
    print("\n" + "="*60)
    print("  Ollama Status Check")
    print("="*60 + "\n")
    
    try:
        import httpx
        
        response = httpx.get("http://localhost:11434/api/tags", timeout=5.0)
        
        if response.status_code == 200:
            data = response.json()
            models = data.get("models", [])
            print(f"  ✅ Ollama is running")
            print(f"  📦 Available models: {len(models)}")
            
            for model in models[:5]:
                name = model.get("name", "unknown")
                size = model.get("size", 0) / (1024**3)  # GB
                print(f"     - {name} ({size:.1f} GB)")
            
            if len(models) > 5:
                print(f"     ... and {len(models) - 5} more")
            
            # Check for required models
            model_names = [m.get("name", "") for m in models]
            
            required = ["mistral", "nomic-embed-text"]
            for req in required:
                found = any(req in name for name in model_names)
                if found:
                    print(f"  ✅ Required model '{req}' found")
                else:
                    print(f"  ⚠️  Required model '{req}' not found - run: ollama pull {req}")
            
            return True
        else:
            print(f"  ❌ Ollama returned status {response.status_code}")
            return False
            
    except Exception as e:
        print(f"  ❌ Cannot connect to Ollama: {e}")
        print(f"  💡 Start Ollama with: ollama serve")
        return False


def check_esave_modules():
    """Check ESAVE module imports."""
    print("\n" + "="*60)
    print("  ESAVE Module Check")
    print("="*60 + "\n")
    
    modules = [
        "esave.core.config",
        "esave.core.models",
        "esave.core.client",
        "esave.llm.ollama_client",
        "esave.llm.embeddings",
        "esave.rag.vector_store",
        "esave.rag.retriever",
        "esave.agents.orchestrator",
        "esave.agents.supervisor",
        "esave.agents.technical_writer",
        "esave.agents.compliance_validator",
        "esave.agents.flow_validator",
        "esave.agents.design_validator",
        "esave.ingestion.processor",
        "esave.ui.app",
    ]
    
    all_ok = True
    for module in modules:
        try:
            __import__(module)
            short_name = module.split(".")[-1]
            print(f"  ✅ {module}")
        except ImportError as e:
            print(f"  ❌ {module} - {e}")
            all_ok = False
    
    return all_ok


def demo_validation():
    """Run a quick demo validation on stub specification."""
    print("\n" + "="*60)
    print("  Demo Validation")
    print("="*60 + "\n")
    
    spec_path = Path("data/specifications/stub_dpas_hce_contactless_v1.md")
    
    if not spec_path.exists():
        print(f"  ⚠️  Demo spec not found at {spec_path}")
        print(f"  💡 The demo validation will be skipped")
        return False
    
    print(f"  📄 Validating: {spec_path.name}")
    print(f"  ⏳ This may take 1-2 minutes...\n")
    
    try:
        from esave.core.client import ESAVEClient
        from esave.core.models import FormFactor
        
        # Initialize client
        client = ESAVEClient()
        print("  🔧 Initializing ESAVE client...")
        client.initialize()
        print("  ✅ Client initialized\n")
        
        # Run validation
        print("  🔍 Running validation agents...")
        result = client.validate(
            spec_path=spec_path,
            validation_types=["technical", "compliance"],
            form_factors=[FormFactor.CONTACTLESS, FormFactor.HCE]
        )
        
        # Display results
        print(f"\n  {'='*50}")
        print(f"  VALIDATION RESULTS")
        print(f"  {'='*50}")
        print(f"  📊 Overall Score: {result.overall_score:.0%}")
        print(f"  🚦 Quality Gate: {'PASSED ✅' if result.quality_gate_passed else ('REVIEW ⚠️' if result.requires_human_review else 'FAILED ❌')}")
        print(f"  ⏱️  Execution Time: {result.execution_time_seconds:.1f}s")
        print(f"  📋 Total Findings: {len(result.all_findings)}")
        
        # Findings summary
        from esave.core.models import Severity
        for sev in [Severity.CRITICAL, Severity.MAJOR, Severity.MINOR, Severity.INFORMATIONAL]:
            count = sum(1 for f in result.all_findings if f.severity == sev)
            if count > 0:
                emoji = {"critical": "🔴", "major": "🟠", "minor": "🟡", "informational": "🔵"}
                print(f"     {emoji.get(sev.value, '•')} {sev.value.title()}: {count}")
        
        # Show sample findings
        if result.all_findings:
            print(f"\n  📝 Sample Findings:")
            for finding in result.all_findings[:3]:
                print(f"     [{finding.severity.value.upper()}] {finding.title[:50]}...")
        
        return True
        
    except Exception as e:
        print(f"  ❌ Validation failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def demo_chat():
    """Run a quick chat demo."""
    print("\n" + "="*60)
    print("  Chat Demo")
    print("="*60 + "\n")
    
    try:
        from esave.core.client import ESAVEClient
        
        client = ESAVEClient()
        client.initialize()
        
        question = "What is the purpose of ARQC in EMV transactions?"
        print(f"  🗣️  Question: {question}")
        print(f"  ⏳ Getting response...\n")
        
        response = client.chat(question)
        
        # Truncate long responses for demo
        if len(response) > 500:
            response = response[:500] + "..."
        
        print(f"  🤖 ESAVE: {response}")
        
        return True
        
    except Exception as e:
        print(f"  ❌ Chat demo failed: {e}")
        return False


def main():
    """Run the POC demo."""
    print("\n" + "="*60)
    print("  🏦 ESAVE - EMV Specification Agentic Validation Ecosystem")
    print("  POC Demonstration v1.0.0")
    print("="*60)
    
    results = {}
    
    # Check dependencies
    results["dependencies"] = check_dependencies()
    
    # Check Ollama
    results["ollama"] = check_ollama()
    
    # Check ESAVE modules
    results["modules"] = check_esave_modules()
    
    # Run demo validation (only if Ollama is available)
    if results["ollama"] and results["modules"]:
        results["validation"] = demo_validation()
        
        # Optional: Run chat demo
        # results["chat"] = demo_chat()
    else:
        print("\n  ⚠️  Skipping demo validation (prerequisites not met)")
        results["validation"] = None
    
    # Summary
    print("\n" + "="*60)
    print("  Summary")
    print("="*60 + "\n")
    
    for check, passed in results.items():
        if passed is None:
            status = "⏭️  SKIPPED"
        elif passed:
            status = "✅ PASSED"
        else:
            status = "❌ FAILED"
        print(f"  {check:20s} {status}")
    
    # Final message
    if all(v for v in results.values() if v is not None):
        print("\n  🎉 All checks passed! ESAVE is ready to use.")
        print("\n  Next steps:")
        print("  1. Launch UI:  python -m esave.cli ui")
        print("  2. Use CLI:    python -m esave.cli validate <spec.pdf>")
        print("  3. Chat mode:  python -m esave.cli chat")
    else:
        print("\n  ⚠️  Some checks failed. Please review the errors above.")
        print("  📖 See README.md for troubleshooting guide.")
    
    print("\n" + "="*60 + "\n")


if __name__ == "__main__":
    main()
