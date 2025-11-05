#!/usr/bin/env python3
"""Test is_invoice function with OCR variations."""

import sys
sys.path.insert(0, '/home/posam/faktury-app/backend')

from extraction.regex_patterns import is_invoice

# Test cases
test_cases = [
    ("This is a FAKTURA document", True, "Standard FAKTURA"),
    ("This is a FAKTORA document", True, "OCR error: FAKTORA"),
    ("This is a FAKTÚRA document", True, "Standard FAKTÚRA"),
    ("This is an INVOICE document", True, "English INVOICE"),
    ("This is a FAKTNRA document", True, "OCR error: FAKTNRA"),
    ("This is a FAKIURA document", True, "OCR error: FAKIURA"),
    ("This is a FAKT0RA document", True, "OCR error: FAKT0RA"),
    ("This is a FAKTUR4 document", True, "OCR error: FAKTUR4"),
    ("This is a F4KTURA document", True, "OCR error: F4KTURA"),
    ("This is a random document", False, "Not an invoice"),
]

print("Testing is_invoice() function with OCR variations")
print("=" * 60)

passed = 0
failed = 0

for text, expected, description in test_cases:
    result = is_invoice(text)
    status = "✓" if result == expected else "✗"

    if result == expected:
        passed += 1
    else:
        failed += 1

    print(f"{status} {description}: {text} -> {result} (expected {expected})")

print("=" * 60)
print(f"Results: {passed} passed, {failed} failed")
