#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Reset faktur do cisteho pociatocneho stavu.

Tento skript:
1. Vymaze vsetky PDF subory z uploads
2. Vymaze zaznamy: faktury, dph_rozpis, log, partners
3. PONECHA: oracle_partners (tabulka Oracle ERP partnerov)
4. PONECHA: oracle_partners.csv (zdroj Oracle dat)
"""

import os
import sys
import sqlite3
from pathlib import Path

# Pridaj root projektového adresára do sys.path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

# Cesty
DATABASE_PATH = project_root / 'database' / 'faktury.db'
UPLOAD_FOLDER = project_root / 'backend' / 'uploads'

def count_records():
    """Spocitaj zaznamy v databaze."""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()

    counts = {}
    tables = ['faktury', 'partners', 'dph_rozpis', 'log', 'oracle_partners']

    for table in tables:
        cursor.execute(f'SELECT COUNT(*) FROM {table}')
        counts[table] = cursor.fetchone()[0]

    conn.close()
    return counts

def count_files():
    """Spocitaj PDF subory v uploads."""
    if not UPLOAD_FOLDER.exists():
        return 0
    return len(list(UPLOAD_FOLDER.glob('*.pdf')))

def delete_upload_files():
    """Vymaze vsetky PDF subory z uploads priecinku."""
    if not UPLOAD_FOLDER.exists():
        print("  [!] Upload priecinok neexistuje")
        return 0

    pdf_files = list(UPLOAD_FOLDER.glob('*.pdf'))
    count = len(pdf_files)

    for pdf_file in pdf_files:
        pdf_file.unlink()
        print(f"    [OK] Vymazany: {pdf_file.name}")

    return count

def reset_faktury_data():
    """Vymaze faktury, DPH rozpisy, logy a partners."""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()

    # Vypni foreign key constraints docasne
    cursor.execute('PRAGMA foreign_keys = OFF')

    # Vymaz zaznamy z tychto tabuliek (v spravnom poradi)
    # NIE oracle_partners - ta sa PONECHAVA!
    tables_to_clear = ['log', 'dph_rozpis', 'faktury', 'partners']

    deleted_counts = {}
    for table in tables_to_clear:
        cursor.execute(f'SELECT COUNT(*) FROM {table}')
        count = cursor.fetchone()[0]
        deleted_counts[table] = count

        cursor.execute(f'DELETE FROM {table}')
        print(f"    [OK] Vymazane z {table}: {count} zaznamov")

    # Resetuj autoincrement pre vymazane tabulky (nie oracle_partners!)
    cursor.execute("DELETE FROM sqlite_sequence WHERE name IN ('faktury', 'dph_rozpis', 'log', 'partners')")
    print(f"    [OK] Resetovane autoincrement pre vymazane tabulky")

    # Zapni foreign key constraints spat
    cursor.execute('PRAGMA foreign_keys = ON')

    conn.commit()
    conn.close()

    return deleted_counts

def main():
    """Hlavna funkcia pre reset faktur."""
    print("\n" + "="*60)
    print("[RESET] RESET FAKTUR DO CISTEHO STAVU")
    print("="*60)

    # 1. Spocitaj aktualny stav
    print("\n[STATS] Aktualny stav:")
    counts_before = count_records()
    files_before = count_files()

    print(f"  Faktury: {counts_before['faktury']}")
    print(f"  Partneri (lokalni): {counts_before['partners']}")
    print(f"  DPH rozpisy: {counts_before['dph_rozpis']}")
    print(f"  Logy: {counts_before['log']}")
    print(f"  Oracle partneri: {counts_before['oracle_partners']} (PONECHA SA)")
    print(f"  PDF subory: {files_before}")

    # Kontrola ci je co mazat
    total_to_delete = counts_before['faktury'] + counts_before['dph_rozpis'] + counts_before['log'] + counts_before['partners']
    if total_to_delete == 0 and files_before == 0:
        print("\n[OK] Faktury su uz vymazane, nic na mazanie.")
        return

    # Potvrdenie
    print("\n[!] VAROVANIE: Tato operacia vymaze:")
    print("   [X] Vsetky faktury")
    print("   [X] Lokalnych partnerov (tabulka partners)")
    print("   [X] Vsetky DPH rozpisy")
    print("   [X] Vsetky logy")
    print("   [X] Vsetky PDF subory")
    print("\n   [OK] PONECHA:")
    print(f"   [OK] oracle_partners: {counts_before['oracle_partners']} zaznamov (Oracle ERP)")
    print("   [OK] oracle_partners.csv (zdrojovy subor)")

    response = input("\n[?] Naozaj pokracovat? (ano/nie): ").strip().lower()

    if response not in ['ano', 'yes', 'y']:
        print("\n[X] Reset zruseny.")
        return

    # 2. Vymaz PDF subory
    print("\n[FILES] Mazem PDF subory...")
    deleted_files = delete_upload_files()

    # 3. Vymaz databazove zaznamy
    print("\n[DB] Mazem databazove zaznamy...")
    deleted_counts = reset_faktury_data()

    # 4. Overenie
    print("\n[CHECK] Overujem cisty stav...")
    counts_after = count_records()
    files_after = count_files()

    print(f"  Faktury: {counts_after['faktury']}")
    print(f"  Partneri (lokalni): {counts_after['partners']}")
    print(f"  DPH rozpisy: {counts_after['dph_rozpis']}")
    print(f"  Logy: {counts_after['log']}")
    print(f"  Oracle partneri: {counts_after['oracle_partners']} [OK] (ZACHOVANI)")
    print(f"  PDF subory: {files_after}")

    # Suhrn
    print("\n" + "="*60)
    print("[OK] RESET DOKONCENY!")
    print("="*60)
    print(f"\n[STATS] Vymazane:")
    print(f"  Faktury: {deleted_counts['faktury']}")
    print(f"  Partneri (lokalni): {deleted_counts['partners']}")
    print(f"  DPH rozpisy: {deleted_counts['dph_rozpis']}")
    print(f"  Logy: {deleted_counts['log']}")
    print(f"  PDF subory: {deleted_files}")
    print(f"\n  CELKOM: {sum(deleted_counts.values())} DB zaznamov + {deleted_files} suborov")

    print(f"\n[OK] Ponechane:")
    print(f"  oracle_partners: {counts_after['oracle_partners']} zaznamov (Oracle ERP)")
    print(f"  oracle_partners.csv (zdrojovy subor)")

    print("\n[INFO] Aplikacia je teraz v cistom stave pre nove faktury.")
    print("   Oracle ERP partneri su stale dostupni v databaze.\n")

if __name__ == '__main__':
    main()
