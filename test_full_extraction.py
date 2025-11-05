#!/usr/bin/env python3
"""Test full extraction workflow."""

import sys
import json
sys.path.insert(0, '/home/posam/faktury-app/backend')

from extraction.extractor import extract_invoice_data

pdf_path = '/home/posam/faktury-app/backend/uploads/001250003629_.pdf'

print(f"Testing full extraction workflow for: {pdf_path}")
print("=" * 60)

result = extract_invoice_data(pdf_path)

print("\n" + json.dumps(result, indent=2, ensure_ascii=False))
print("\n" + "=" * 60)
