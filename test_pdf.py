#!/usr/bin/env python3
"""Test PDF extraction for the problematic file."""

import sys
sys.path.insert(0, '/home/posam/faktury-app/backend')

from extraction import pdf_handler

pdf_path = '/home/posam/faktury-app/backend/uploads/001250003629_.pdf'

print(f"Testing PDF extraction for: {pdf_path}")
print("=" * 60)

# Test 1: Get PDF info
print("\n1. PDF Info:")
info = pdf_handler.get_pdf_info(pdf_path)
print(f"   Pages: {info.get('pages')}")
print(f"   Has text: {info.get('has_text')}")
print(f"   Metadata: {info.get('metadata')}")

# Test 2: Check if text PDF
print("\n2. Is text PDF:")
is_text = pdf_handler.is_text_pdf(pdf_path)
print(f"   Result: {is_text}")

# Test 3: Extract text
print("\n3. Extract text:")
text = pdf_handler.extract_text_from_pdf(pdf_path)
if text:
    print(f"   Text length: {len(text)} chars")
    print(f"   First 500 chars:\n{text[:500]}")
else:
    print("   ERROR: No text extracted!")

print("\n" + "=" * 60)
