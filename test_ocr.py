#!/usr/bin/env python3
"""Test OCR extraction for the problematic PDF file."""

import sys
sys.path.insert(0, '/home/posam/faktury-app/backend')

from extraction import tesseract_handler as ocr

pdf_path = '/home/posam/faktury-app/backend/uploads/001250003629_.pdf'

print(f"Testing OCR extraction for: {pdf_path}")
print("=" * 60)

# Test OCR availability
print("\n1. OCR Available:")
print(f"   Result: {ocr.OCR_AVAILABLE}")

# Test OCR extraction from scanned PDF
print("\n2. Extracting text with OCR (this may take 20-30 seconds)...")
text = ocr.extract_text_from_scanned_pdf(pdf_path)

if text:
    print(f"   Text length: {len(text)} chars")
    print(f"   First 500 chars:\n{text[:500]}")
    print(f"\n   Last 500 chars:\n{text[-500:]}")
else:
    print("   ERROR: No text extracted via OCR!")

print("\n" + "=" * 60)
