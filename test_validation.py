"""
ESAVE Validation Test Script

This script tests the validation workflow with the sample ACME Pay specification.
It demonstrates:
1. Document ingestion
2. Validation by all three agents (Compliance, Flow, Design)
3. Report generation

Run with: python test_validation.py
"""

import asyncio
from pathlib import Path
from loguru import logger

# Configure logging
logger.add("validation_test.log", rotation="10 MB")


def test_validation():
    """Test the full validation workflow."""
    
    print("=" * 60)
    print("ESAVE VALIDATION TEST")
    print("=" * 60)
    
    # Import ESAVE components
    from esave.core.client import ESAVEClient
    from esave.core.models import DocumentType, FormFactor, PaymentNetwork
    
    # Initialize client
    print("\n1. Initializing ESAVE client...")
    client = ESAVEClient()
    client.initialize()
    print("   ✓ Client initialized")
    
    # Path to test specification
    spec_path = Path("test_data/sample_acme_pay_spec.md")
    
    if not spec_path.exists():
        print(f"   ✗ Test file not found: {spec_path}")
        print("   Creating test directory...")
        spec_path.parent.mkdir(parents=True, exist_ok=True)
        print(f"   Please place sample_acme_pay_spec.md in {spec_path.parent}")
        return None
    
    # Run validation (this ingests and validates in one step)
    print("\n2. Running validation...")
    print("   This may take 2-5 minutes depending on your hardware...")
    print("   The LLM will analyze the document for compliance issues...")
    
    try:
        # Validate the specification document
        result = client.validate(
            spec_path=spec_path,
            validation_types=["compliance", "flow", "design"],
            form_factors=[FormFactor.MOBILE],
            networks=[PaymentNetwork.DISCOVER]
        )
        
        print(f"\n   ✓ Validation complete")
        print(f"   ✓ Status: {result.status.value}")
        print(f"   ✓ Overall Score: {result.overall_score:.2f}/100")
        print(f"   ✓ Total Findings: {len(result.all_findings)}")
        
    except Exception as e:
        print(f"\n   ✗ Validation error: {e}")
        print("\n   Attempting simpler validation...")
        result = test_simple_validation(client, spec_path)
        if result is None:
            return None
    
    # Display findings summary
    print("\n3. Validation Findings Summary:")
    print("-" * 50)
    
    # Group by severity
    findings = result.all_findings if hasattr(result, 'all_findings') else []
    
    critical = [f for f in findings if getattr(f, 'severity', '') == "critical"]
    high = [f for f in findings if getattr(f, 'severity', '') == "high"]
    medium = [f for f in findings if getattr(f, 'severity', '') == "medium"]
    low = [f for f in findings if getattr(f, 'severity', '') == "low"]
    info = [f for f in findings if getattr(f, 'severity', '') == "info"]
    
    print(f"   🔴 Critical: {len(critical)}")
    print(f"   🟠 High:     {len(high)}")
    print(f"   🟡 Medium:   {len(medium)}")
    print(f"   🔵 Low:      {len(low)}")
    print(f"   ⚪ Info:     {len(info)}")
    
    # Show critical/high findings
    if critical or high:
        print("\n4. Critical and High Severity Findings:")
        print("-" * 50)
        
        for finding in (critical + high)[:5]:  # Show first 5
            severity = getattr(finding, 'severity', 'unknown').upper()
            category = getattr(finding, 'category', 'Unknown')
            description = getattr(finding, 'description', str(finding))
            recommendation = getattr(finding, 'recommendation', '')
            
            print(f"\n   [{severity}] {category}")
            print(f"   Issue: {description[:100]}...")
            if recommendation:
                print(f"   Fix: {recommendation[:100]}...")
    
    # Generate report
    print("\n5. Generating report...")
    try:
        # Create reports directory
        reports_dir = Path("./reports")
        reports_dir.mkdir(exist_ok=True)
        
        report = client.generate_report(
            validation_result=result,
            output_path=reports_dir / "validation_report.html",
            format="html"
        )
        print(f"   ✓ Report saved to: ./reports/")
    except Exception as e:
        print(f"   ✗ Report generation error: {e}")
        print("   Generating simple text report instead...")
        generate_simple_report(result)
    
    print("\n" + "=" * 60)
    print("VALIDATION TEST COMPLETE")
    print("=" * 60)
    
    return result


def test_simple_validation(client, spec_path):
    """Simplified validation using direct agent calls."""
    
    print("\n   Using simplified validation approach...")
    
    from esave.core.models import Finding, ValidationResult, ValidationStatus
    
    # First, ingest the document
    print("   - Ingesting document...")
    document = client._document_processor.process(spec_path)
    
    # Get document content
    content = document.content
    
    findings = []
    
    # Test Compliance Validator
    print("   - Running Compliance Validator...")
    try:
        from esave.agents import ComplianceValidator
        
        compliance = ComplianceValidator(
            llm=client._llm,
            vector_store=client._vector_store
        )
        
        compliance_result = compliance.analyze(content[:8000])  # Limit content size
        
        if compliance_result and 'findings' in compliance_result:
            for f in compliance_result['findings']:
                findings.append(Finding(
                    category=f.get('category', 'Compliance'),
                    severity=f.get('severity', 'medium'),
                    description=f.get('description', str(f)),
                    recommendation=f.get('recommendation', ''),
                    reference=f.get('reference', '')
                ))
            print(f"      Found {len(compliance_result['findings'])} compliance issues")
    except Exception as e:
        print(f"      Error: {e}")
    
    # Test Flow Validator
    print("   - Running Flow Validator...")
    try:
        from esave.agents import FlowValidator
        
        flow = FlowValidator(
            llm=client._llm,
            vector_store=client._vector_store
        )
        
        flow_result = flow.analyze(content[:8000])
        
        if flow_result and 'findings' in flow_result:
            for f in flow_result['findings']:
                findings.append(Finding(
                    category=f.get('category', 'Flow'),
                    severity=f.get('severity', 'medium'),
                    description=f.get('description', str(f)),
                    recommendation=f.get('recommendation', '')
                ))
            print(f"      Found {len(flow_result['findings'])} flow issues")
    except Exception as e:
        print(f"      Error: {e}")
    
    # Test Design Validator  
    print("   - Running Design Validator...")
    try:
        from esave.agents import DesignValidator
        
        design = DesignValidator(
            llm=client._llm,
            vector_store=client._vector_store
        )
        
        design_result = design.analyze(content[:8000])
        
        if design_result and 'findings' in design_result:
            for f in design_result['findings']:
                findings.append(Finding(
                    category=f.get('category', 'Design'),
                    severity=f.get('severity', 'medium'),
                    description=f.get('description', str(f)),
                    recommendation=f.get('recommendation', '')
                ))
            print(f"      Found {len(design_result['findings'])} design issues")
    except Exception as e:
        print(f"      Error: {e}")
    
    # Create result object
    if findings:
        status = ValidationStatus.PASSED_WITH_WARNINGS if len([f for f in findings if f.severity in ['critical', 'high']]) == 0 else ValidationStatus.FAILED
    else:
        status = ValidationStatus.PASSED
    
    result = ValidationResult(
        status=status,
        overall_score=max(0, 100 - len(findings) * 5),  # Simple scoring
        all_findings=findings
    )
    
    return result


def generate_simple_report(result):
    """Generate a simple text report."""
    
    report_path = Path("./reports/validation_report.txt")
    report_path.parent.mkdir(exist_ok=True)
    
    with open(report_path, 'w') as f:
        f.write("ESAVE VALIDATION REPORT\n")
        f.write("=" * 60 + "\n\n")
        
        f.write(f"Status: {result.status.value}\n")
        f.write(f"Score: {result.overall_score:.2f}/100\n")
        f.write(f"Total Findings: {len(result.all_findings)}\n\n")
        
        f.write("FINDINGS\n")
        f.write("-" * 60 + "\n\n")
        
        for i, finding in enumerate(result.all_findings, 1):
            f.write(f"{i}. [{finding.severity.upper()}] {finding.category}\n")
            f.write(f"   {finding.description}\n")
            if finding.recommendation:
                f.write(f"   Recommendation: {finding.recommendation}\n")
            f.write("\n")
    
    print(f"   ✓ Simple report saved to: {report_path}")


def test_chat_about_spec():
    """Test asking questions about the uploaded specification."""
    
    print("\n" + "=" * 60)
    print("CHAT TEST - Questions about ACME Pay Spec")
    print("=" * 60)
    
    from esave.core.client import ESAVEClient
    
    client = ESAVEClient()
    client.initialize()
    
    questions = [
        "What cryptogram types does ACME Pay support?",
        "What is wrong with how ARQC is generated in this spec?",
        "What CVM methods are supported?",
        "What is the transaction time limit?",
    ]
    
    for q in questions:
        print(f"\n❓ {q}")
        try:
            response = client.chat(q)
            print(f"💬 {response[:300]}...")
        except Exception as e:
            print(f"❌ Error: {e}")


if __name__ == "__main__":
    # Run validation test
    result = test_validation()
    
    # Optionally test chat
    # test_chat_about_spec()
