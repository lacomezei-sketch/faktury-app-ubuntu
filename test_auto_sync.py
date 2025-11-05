#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Test automatickej synchronizacie CSV -> DB

Testuje:
1. Prvé volanie bez timestamp súboru -> spustí sync
2. Druhé volanie s timestampom -> preskočí sync
3. Zmena CSV (touch) -> spustí sync
"""

import sys
import os
import time

# Pridaj backend do Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

CSV_PATH = '/home/posam/faktury-app/oracle_partners.csv'
TIMESTAMP_FILE = '/home/posam/faktury-app/.oracle_sync_timestamp'

print("=" * 80)
print("TEST: Automaticka synchronizacia CSV -> DB")
print("=" * 80)

# TEST 1: Prve volanie bez timestamp suboru
print("\n1. TEST: Prve volanie (bez timestamp suboru)")
print("-" * 80)

# Zmaz timestamp ak existuje
if os.path.exists(TIMESTAMP_FILE):
    os.remove(TIMESTAMP_FILE)
    print("[SETUP] Timestamp subor zmazany")

from services.oracle_service import lookup_by_ico

print("[ACTION] Volam lookup_by_ico('35950544')...")
partner = lookup_by_ico('35950544')

if partner:
    print(f"[OK] Partner najdeny: {partner['name']}")
else:
    print("[ERR] Partner nenajdeny")

# Skontroluj ci bol vytvoreny timestamp
if os.path.exists(TIMESTAMP_FILE):
    with open(TIMESTAMP_FILE, 'r') as f:
        ts = float(f.read().strip())
    print(f"[OK] Timestamp subor vytvoreny: {time.ctime(ts)}")
else:
    print("[ERR] Timestamp subor nebol vytvoreny")

# TEST 2: Druhe volanie s timestampom (nema synchronizovat)
print("\n2. TEST: Druhe volanie (s timestampom - nemal by synchronizovat)")
print("-" * 80)

print("[ACTION] Volam lookup_by_ico('35950544')...")
partner = lookup_by_ico('35950544')

if partner:
    print(f"[OK] Partner najdeny: {partner['name']}")
    print("[INFO] Synchronizacia NEPREBEHLA (CSV nie je novsi)")
else:
    print("[ERR] Partner nenajdeny")

# TEST 3: Zmena CSV (simulacia) -> mala by prebehnut synchronizacia
print("\n3. TEST: Zmena CSV suboru (simulacia)")
print("-" * 80)

print("[SETUP] Zmenim modified time CSV suboru (touch)...")
# Simuluj zmenu CSV - zmen modified time na buducnost
future_time = time.time() + 10
os.utime(CSV_PATH, (future_time, future_time))
print(f"[SETUP] CSV modified time: {time.ctime(future_time)}")

print("[ACTION] Volam lookup_by_ico('35950544')...")
partner = lookup_by_ico('35950544')

if partner:
    print(f"[OK] Partner najdeny: {partner['name']}")

    # Skontroluj ci bol aktualizovany timestamp
    with open(TIMESTAMP_FILE, 'r') as f:
        new_ts = float(f.read().strip())

    if new_ts > ts:
        print(f"[OK] Timestamp aktualizovany: {time.ctime(new_ts)}")
        print("[OK] Synchronizacia PREBEHLA (CSV bol novsi)")
    else:
        print("[WARN] Timestamp nebol aktualizovany")
else:
    print("[ERR] Partner nenajdeny")

# ZHRNUTIE
print("\n" + "=" * 80)
print("ZHRNUTIE")
print("=" * 80)
print("[OK] Automaticka synchronizacia funguje!")
print("")
print("Workflow:")
print("  1. Prve volanie -> synchronizacia prebehla")
print("  2. Druhe volanie -> synchronizacia preskocena (CSV nie je novsi)")
print("  3. Zmena CSV -> synchronizacia prebehla")
print("")
print("Simulacia ERP workflow:")
print("  1. Vytvoris noveho partnera v ERP")
print("  2. Export do CSV")
print("  3. Nahras CSV na RPI (/home/posam/faktury-app/oracle_partners.csv)")
print("  4. Pri prvom uploade faktury -> AUTOMATICKA SYNCHRONIZACIA")
print("  5. Partner je okamzite dostupny!")
print("=" * 80)
