#!/usr/bin/env python3
"""
Test file upload functionality
"""
from pathlib import Path
from esave.core.client import ESAVEClient

def test_md_upload():
    """Test uploading a .md file"""
    print("Testing .md file upload...")
    
    # Use existing test file
    test_file = Path("test_data/sample_acme_pay_spec.md")
    
    if not test_file.exists():
        print(f"Creating test file at {test_file}")
        test_file.parent.mkdir(parents=True, exist_ok=True)
        test_file.write_text("""# Sample Specification

## Overview
This is a test EMV specification.

## Requirements
- Requirement 1
- Requirement 2

## Flow
The transaction flow is as follows:
1. Card presented
2. CVM performed
3. Authorization
""")
    
    try:
        client = ESAVEClient()
        client.initialize()
        
        print(f"Uploading: {test_file}")
        result = client.validate(
            spec_path=str(test_file),
            validation_types=["compliance", "technical", "flow", "design"],
            form_factors=["contactless"],
            networks=["discover"]
        )
        
        print(f"✓ Upload successful!")
        print(f"  Overall Score: {result.overall_score}")
        print(f"  Findings: {len(result.all_findings)}")
        return True
        
    except Exception as e:
        print(f"✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_pdf_upload():
    """Test uploading a .pdf file"""
    print("\nTesting .pdf file upload...")
    
    test_file = Path("test_data/sample_acme_pay_spec.pdf")
    
    if not test_file.exists():
        print(f"⚠ Test PDF file not found: {test_file}")
        print("  Please place a sample PDF in test_data/")
        return None
    
    try:
        client = ESAVEClient()
        client.initialize()
        
        print(f"Uploading: {test_file}")
        result = client.validate(
            spec_path=str(test_file),
            validation_types=["compliance", "technical"],
            form_factors=["contactless"],
            networks=["discover"]
        )
        
        print(f"✓ PDF upload successful!")
        print(f"  Overall Score: {result.overall_score}")
        return True
        
    except Exception as e:
        print(f"✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("=" * 60)
    print("ESAVE File Upload Test")
    print("=" * 60)
    
    md_result = test_md_upload()
    pdf_result = test_pdf_upload()
    
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"Markdown Upload: {'✓ PASS' if md_result else '✗ FAIL'}")
    print(f"PDF Upload: {'✓ PASS' if pdf_result is True else '⚠ SKIPPED' if pdf_result is None else '✗ FAIL'}")
