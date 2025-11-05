#!/usr/bin/env python3
"""
Kompletný reset aplikácie do čistého počiatočného stavu.

Tento skript:
1. Vymaže všetky PDF súbory z uploads
2. Vymaže všetky záznamy z databázových tabuliek
3. Resetuje autoincrement sekvencie
4. Zachová štruktúru tabuliek (len vymaže dáta)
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
    """Spočítaj záznamy v databáze."""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()

    counts = {}
    tables = ['faktury', 'partners', 'dph_rozpis', 'log']

    for table in tables:
        cursor.execute(f'SELECT COUNT(*) FROM {table}')
        counts[table] = cursor.fetchone()[0]

    conn.close()
    return counts

def count_files():
    """Spočítaj PDF súbory v uploads."""
    if not UPLOAD_FOLDER.exists():
        return 0
    return len(list(UPLOAD_FOLDER.glob('*.pdf')))

def delete_upload_files():
    """Vymaže všetky PDF súbory z uploads priečinka."""
    if not UPLOAD_FOLDER.exists():
        print("  ⚠️  Upload priečinok neexistuje")
        return 0

    pdf_files = list(UPLOAD_FOLDER.glob('*.pdf'))
    count = len(pdf_files)

    for pdf_file in pdf_files:
        pdf_file.unlink()
        print(f"    ✓ Vymazaný: {pdf_file.name}")

    return count

def reset_database():
    """Vymaže všetky záznamy z databázy a resetuje autoincrement."""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()

    # Vypni foreign key constraints dočasne
    cursor.execute('PRAGMA foreign_keys = OFF')

    # Vymaž záznamy z tabuliek (v správnom poradí kvôli foreign keys)
    tables = ['log', 'dph_rozpis', 'faktury', 'partners']

    deleted_counts = {}
    for table in tables:
        cursor.execute(f'SELECT COUNT(*) FROM {table}')
        count = cursor.fetchone()[0]
        deleted_counts[table] = count

        cursor.execute(f'DELETE FROM {table}')
        print(f"    ✓ Vymazané z {table}: {count} záznamov")

    # Resetuj autoincrement sekvencie
    cursor.execute('DELETE FROM sqlite_sequence')
    print(f"    ✓ Resetované autoincrement sekvencie")

    # Zapni foreign key constraints späť
    cursor.execute('PRAGMA foreign_keys = ON')

    conn.commit()
    conn.close()

    return deleted_counts

def main():
    """Hlavná funkcia pre kompletný reset."""
    print("\n" + "="*60)
    print("🗑️  KOMPLETNÝ RESET APLIKÁCIE DO ČISTÉHO STAVU")
    print("="*60)

    # 1. Spočítaj aktuálny stav
    print("\n📊 Aktuálny stav:")
    counts_before = count_records()
    files_before = count_files()

    print(f"  Faktúry: {counts_before['faktury']}")
    print(f"  Partneri: {counts_before['partners']}")
    print(f"  DPH rozpisy: {counts_before['dph_rozpis']}")
    print(f"  Logy: {counts_before['log']}")
    print(f"  PDF súbory: {files_before}")

    # Kontrola či je čo mazať
    total_records = sum(counts_before.values())
    if total_records == 0 and files_before == 0:
        print("\n✅ Databáza je už prázdna, nič na mazanie.")
        return

    # Potvrdenie
    print("\n⚠️  VAROVANIE: Táto operácia vymaže VŠETKY dáta!")
    print("   - Všetky faktúry")
    print("   - Všetkých partnerov")
    print("   - Všetky DPH rozpisy")
    print("   - Všetky logy")
    print("   - Všetky PDF súbory")
    print("   - Všetky naučené šablóny (field_positions)")

    response = input("\n🤔 Naozaj pokračovať? (áno/nie): ").strip().lower()

    if response not in ['áno', 'ano', 'yes', 'y']:
        print("\n❌ Reset zrušený.")
        return

    # 2. Vymaž PDF súbory
    print("\n🗂️  Mažem PDF súbory...")
    deleted_files = delete_upload_files()

    # 3. Vymaž databázové záznamy
    print("\n🗄️  Mažem databázové záznamy...")
    deleted_counts = reset_database()

    # 4. Overenie
    print("\n🔍 Overujem čistý stav...")
    counts_after = count_records()
    files_after = count_files()

    print(f"  Faktúry: {counts_after['faktury']}")
    print(f"  Partneri: {counts_after['partners']}")
    print(f"  DPH rozpisy: {counts_after['dph_rozpis']}")
    print(f"  Logy: {counts_after['log']}")
    print(f"  PDF súbory: {files_after}")

    # Súhrn
    print("\n" + "="*60)
    print("✅ RESET DOKONČENÝ!")
    print("="*60)
    print(f"\n📊 Vymazané:")
    print(f"  Faktúry: {deleted_counts['faktury']}")
    print(f"  Partneri: {deleted_counts['partners']}")
    print(f"  DPH rozpisy: {deleted_counts['dph_rozpis']}")
    print(f"  Logy: {deleted_counts['log']}")
    print(f"  PDF súbory: {deleted_files}")
    print(f"\n  CELKOM: {sum(deleted_counts.values())} DB záznamov + {deleted_files} súborov")

    print("\n🎯 Aplikácia je teraz v čistom počiatočnom stave.")
    print("   Môžete začať nahrávať faktúry.\n")

if __name__ == '__main__':
    main()
