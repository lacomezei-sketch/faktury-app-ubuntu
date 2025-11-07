#!/usr/bin/env python3
"""Test blacklist with real PDF 00125000785_Aston.pdf"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from extraction.pdf_handler import extract_text_from_pdf
from extraction.parser import parse_invoice_data, get_company_blacklist
from extraction import regex_patterns as rp

# Test s reálnym PDF
pdf_path = '/home/posam/faktury-app/backend/uploads/00125000785_Aston.pdf'

print("=" * 60)
print("TEST BLACKLIST - Real PDF: 00125000785_Aston.pdf")
print("=" * 60)

# 1. Načítaj blacklist
print("\n1. BLACKLIST NASTAVENIA:")
blacklist = get_company_blacklist()
print(f"   ICO blacklist: {blacklist['ico']}")
print(f"   DIČ blacklist: {blacklist['dic']}")
print(f"   IČ DPH blacklist: {blacklist['ic_dph']}")

# 2. Extrahuj text z PDF
print("\n2. EXTRAKCIA TEXTU Z PDF...")
text = extract_text_from_pdf(pdf_path)
print(f"   Text length: {len(text)} characters")

# 3. Testuj ICO extrakciu BEZ blacklistu
print("\n3. EXTRAKCIA IČO BEZ BLACKLISTU:")
ico_without = rp.extract_ico(text, blacklist=[])
print(f"   Výsledok: {ico_without}")

# 4. Testuj ICO extrakciu S blacklistom
print("\n4. EXTRAKCIA IČO S BLACKLISTOM:")
ico_with = rp.extract_ico(text, blacklist=blacklist['ico'])
print(f"   Výsledok: {ico_with}")

# 5. Testuj celý parser
print("\n5. CELÝ PARSER (s blacklistom):")
parsed_data = parse_invoice_data(text)
print(f"   ICO: {parsed_data['supplier']['ico']}")
print(f"   DIČ: {parsed_data['supplier']['dic']}")
print(f"   IČ DPH: {parsed_data['supplier']['ic_dph']}")
print(f"   Názov: {parsed_data['supplier']['name']}")

# 6. Očakávané hodnoty pre Aston
print("\n6. OČAKÁVANÉ HODNOTY PRE ASTON:")
print("   ICO: 35691531")
print("   DIČ: 2020309676")
print("   IČ DPH: SK2020309676")

# 7. Výsledok
print("\n" + "=" * 60)
if parsed_data['supplier']['ico'] == '35691531':
    print("✅ TEST PASSED - Blacklist funguje správne!")
else:
    print(f"❌ TEST FAILED - ICO je {parsed_data['supplier']['ico']} namiesto 35691531")
print("=" * 60)
