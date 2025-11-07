#!/usr/bin/env python3
"""
Test blacklistu vlastnej firmy pri parsovaní faktúry.
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from extraction.parser import parse_invoice_data

# Simulovaný text z Aston faktúry (obsahuje obe firmy)
test_text = """
Aston ITM, spol. s r.o.
Námestie SNP 3
811 06 Bratislava 1

IČO: 35691531
DIČ: 2020309676
IČ DPH: SK2020309676

FAKTÚRA č. 250100096

Odberateľ:
PosAm, spol. s r.o.
Pribinova 40
811 09 Bratislava

IČO: 31365078
DIČ: 2020315440
IČ DPH: SK2020315440
"""

print("=" * 60)
print("TEST BLACKLISTU VLASTNEJ FIRMY")
print("=" * 60)
print("\nText obsahuje:")
print("  Dodávateľ (Aston): IČO 35691531, DIČ 2020309676, IČ DPH SK2020309676")
print("  Odberateľ (PosAm): IČO 31365078, DIČ 2020315440, IČ DPH SK2020315440")
print("\nBlacklist (z company_settings): IČO 31365078, DIČ 2020315440, IČ DPH SK2020315440")
print("\n" + "=" * 60)

# Parsuj údaje
result = parse_invoice_data(test_text)

print("\nVÝSLEDOK PARSOVANIA:")
print("-" * 60)
print(f"IČO:     {result['supplier']['ico']}")
print(f"DIČ:     {result['supplier']['dic']}")
print(f"IČ DPH:  {result['supplier']['ic_dph']}")
print("-" * 60)

# Kontrola
expected_ico = '35691531'
expected_dic = '2020309676'
expected_ic_dph = 'SK2020309676'

errors = []

if result['supplier']['ico'] != expected_ico:
    errors.append(f"❌ IČO: očakávané '{expected_ico}', získané '{result['supplier']['ico']}'")
else:
    print(f"✅ IČO správne: {result['supplier']['ico']}")

if result['supplier']['dic'] != expected_dic:
    errors.append(f"❌ DIČ: očakávané '{expected_dic}', získané '{result['supplier']['dic']}'")
else:
    print(f"✅ DIČ správne: {result['supplier']['dic']}")

if result['supplier']['ic_dph'] != expected_ic_dph:
    errors.append(f"❌ IČ DPH: očakávané '{expected_ic_dph}', získané '{result['supplier']['ic_dph']}'")
else:
    print(f"✅ IČ DPH správne: {result['supplier']['ic_dph']}")

print("\n" + "=" * 60)

if errors:
    print("VÝSLEDOK: ❌ TEST ZLYHAL")
    for error in errors:
        print(error)
    sys.exit(1)
else:
    print("VÝSLEDOK: ✅ TEST PREŠIEL")
    print("\nBlacklist funguje správne! Parser preskočil údaje vlastnej firmy")
    print("a extrahoval údaje dodávateľa (Aston).")
    sys.exit(0)
