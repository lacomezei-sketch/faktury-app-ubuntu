#!/usr/bin/env python3
"""
Test script pre import CSV súboru oracle_partners.csv

Tento skript:
1. Vytvorí dočasnú tabuľku oracle_partners
2. Naimportuje CSV súbor
3. Vypíše štatistiky a vzorové záznamy
4. Overí správnosť importu

Použitie:
    cd ~/faktury-app
    source venv/bin/activate
    python backend/db/test_csv_import.py
"""

import sqlite3
import csv
import os
from datetime import datetime

# Cesty
CSV_PATH = '/home/posam/faktury-app/oracle_partners.csv'
TEST_DB_PATH = '/home/posam/faktury-app/database/test_oracle_import.db'

def create_test_table(conn):
    """Vytvorí testovaciu tabuľku oracle_partners."""
    cursor = conn.cursor()

    # Drop ak existuje
    cursor.execute('DROP TABLE IF EXISTS oracle_partners')

    # Vytvor novú tabuľku
    cursor.execute('''
        CREATE TABLE oracle_partners (
            oracle_id INTEGER PRIMARY KEY,
            ico TEXT,
            dic TEXT,
            ic_dph TEXT,
            name TEXT NOT NULL,
            ulica TEXT,
            psc TEXT,
            mesto TEXT,
            mena TEXT,
            krajina TEXT
        )
    ''')

    conn.commit()
    print("✅ Tabuľka oracle_partners vytvorená")

def normalize(value):
    """Konvertuje prázdne stringy alebo '0' na None."""
    if not value or value.strip() in ['', '0']:
        return None
    return value.strip()

def import_csv(conn):
    """Importuje CSV do tabuľky."""
    cursor = conn.cursor()

    if not os.path.exists(CSV_PATH):
        print(f"❌ CSV súbor neexistuje: {CSV_PATH}")
        return 0

    print(f"📂 Načítavam CSV: {CSV_PATH}")

    imported_count = 0
    errors = []

    try:
        with open(CSV_PATH, 'r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f, delimiter=';')

            for i, row in enumerate(reader, start=1):
                try:
                    cursor.execute('''
                        INSERT INTO oracle_partners (
                            oracle_id, ico, dic, ic_dph, name,
                            ulica, psc, mesto, mena, krajina
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        int(row['P.č.']),
                        normalize(row['IČO']),
                        normalize(row['DIČ']),
                        normalize(row['IČ DPH']),
                        row['Názov'].strip(),
                        normalize(row['Ulica']),
                        normalize(row['PSČ']),
                        normalize(row['Mesto']),
                        normalize(row['Mena']),
                        normalize(row['Krajina'])
                    ))
                    imported_count += 1

                    # Progress každých 1000 záznamov
                    if imported_count % 1000 == 0:
                        print(f"  ... {imported_count} záznamov importovaných")

                except Exception as e:
                    errors.append(f"Riadok {i}: {str(e)}")
                    if len(errors) <= 5:  # Ukáž len prvých 5 chýb
                        print(f"⚠️  Riadok {i}: {str(e)}")

        conn.commit()
        print(f"✅ Import dokončený: {imported_count} partnerov")

        if errors:
            print(f"⚠️  Celkovo {len(errors)} chýb")

        return imported_count

    except Exception as e:
        print(f"❌ Chyba pri importe: {str(e)}")
        conn.rollback()
        return 0

def show_statistics(conn):
    """Zobrazí štatistiky importovaných dát."""
    cursor = conn.cursor()

    print("\n" + "="*60)
    print("📊 ŠTATISTIKY")
    print("="*60)

    # Celkový počet
    cursor.execute('SELECT COUNT(*) FROM oracle_partners')
    total = cursor.fetchone()[0]
    print(f"\n📦 Celkový počet partnerov: {total}")

    # Partneri s IČO
    cursor.execute('SELECT COUNT(*) FROM oracle_partners WHERE ico IS NOT NULL')
    with_ico = cursor.fetchone()[0]
    print(f"   S IČO: {with_ico} ({with_ico/total*100:.1f}%)")

    # Partneri bez IČO
    cursor.execute('SELECT COUNT(*) FROM oracle_partners WHERE ico IS NULL')
    without_ico = cursor.fetchone()[0]
    print(f"   Bez IČO: {without_ico} ({without_ico/total*100:.1f}%)")

    # Partneri s DIČ
    cursor.execute('SELECT COUNT(*) FROM oracle_partners WHERE dic IS NOT NULL')
    with_dic = cursor.fetchone()[0]
    print(f"   S DIČ: {with_dic} ({with_dic/total*100:.1f}%)")

    # Partneri s IČ DPH
    cursor.execute('SELECT COUNT(*) FROM oracle_partners WHERE ic_dph IS NOT NULL')
    with_icdph = cursor.fetchone()[0]
    print(f"   S IČ DPH: {with_icdph} ({with_icdph/total*100:.1f}%)")

    # Rozdelenie podľa krajín
    print("\n🌍 Rozdelenie podľa krajín (top 10):")
    cursor.execute('''
        SELECT krajina, COUNT(*) as count
        FROM oracle_partners
        WHERE krajina IS NOT NULL
        GROUP BY krajina
        ORDER BY count DESC
        LIMIT 10
    ''')
    for row in cursor.fetchall():
        print(f"   {row[0]}: {row[1]}")

    # Rozdelenie podľa mien
    print("\n💰 Rozdelenie podľa mien:")
    cursor.execute('''
        SELECT mena, COUNT(*) as count
        FROM oracle_partners
        WHERE mena IS NOT NULL
        GROUP BY mena
        ORDER BY count DESC
    ''')
    for row in cursor.fetchall():
        print(f"   {row[0]}: {row[1]}")

def show_sample_records(conn):
    """Zobrazí vzorové záznamy."""
    cursor = conn.cursor()

    print("\n" + "="*60)
    print("📄 VZOROVÉ ZÁZNAMY")
    print("="*60)

    # Slovenský partner s kompletným IČO/DIČ/IČ DPH
    print("\n1️⃣ Slovenský partner (s kompletným IČO/DIČ/IČ DPH):")
    cursor.execute('''
        SELECT * FROM oracle_partners
        WHERE ico IS NOT NULL
        AND dic IS NOT NULL
        AND ic_dph IS NOT NULL
        AND krajina = 'Slovenská Republika'
        LIMIT 1
    ''')
    show_record(cursor.fetchone())

    # Slovenský partner bez niektorých údajov
    print("\n2️⃣ Slovenský partner (neúplné údaje):")
    cursor.execute('''
        SELECT * FROM oracle_partners
        WHERE (ico IS NULL OR dic IS NULL OR ic_dph IS NULL)
        AND krajina = 'Slovenská Republika'
        LIMIT 1
    ''')
    show_record(cursor.fetchone())

    # Zahraničný partner (UK)
    print("\n3️⃣ Zahraničný partner (UK):")
    cursor.execute('''
        SELECT * FROM oracle_partners
        WHERE krajina LIKE '%Brit%'
        LIMIT 1
    ''')
    show_record(cursor.fetchone())

    # Zahraničný partner (USA)
    print("\n4️⃣ Zahraničný partner (USA):")
    cursor.execute('''
        SELECT * FROM oracle_partners
        WHERE krajina = 'USA'
        LIMIT 1
    ''')
    show_record(cursor.fetchone())

def show_record(row):
    """Zobrazí jeden záznam prehľadne."""
    if not row:
        print("   (žiadny záznam)")
        return

    columns = ['oracle_id', 'ico', 'dic', 'ic_dph', 'name', 'ulica', 'psc', 'mesto', 'mena', 'krajina']
    print("   " + "-"*56)
    for i, col in enumerate(columns):
        value = row[i] if row[i] is not None else "(NULL)"
        print(f"   {col:12}: {value}")

def test_search(conn):
    """Otestuje vyhľadávanie partnerov."""
    cursor = conn.cursor()

    print("\n" + "="*60)
    print("🔍 TEST VYHĽADÁVANIA")
    print("="*60)

    # Test 1: Vyhľadanie podľa IČO
    print("\n1️⃣ Vyhľadanie podľa IČO (35950544):")
    cursor.execute('SELECT oracle_id, name, ico, krajina FROM oracle_partners WHERE ico = ?', ('35950544',))
    result = cursor.fetchone()
    if result:
        print(f"   ✅ Nájdené: {result[1]} (ID: {result[0]}, Krajina: {result[3]})")
    else:
        print("   ❌ Nenájdené")

    # Test 2: Vyhľadanie podľa DIČ
    print("\n2️⃣ Vyhľadanie podľa DIČ (2022044431):")
    cursor.execute('SELECT oracle_id, name, dic, krajina FROM oracle_partners WHERE dic = ?', ('2022044431',))
    result = cursor.fetchone()
    if result:
        print(f"   ✅ Nájdené: {result[1]} (ID: {result[0]}, Krajina: {result[3]})")
    else:
        print("   ❌ Nenájdené")

    # Test 3: Vyhľadanie podľa IČ DPH
    print("\n3️⃣ Vyhľadanie podľa IČ DPH (SK2022044431):")
    cursor.execute('SELECT oracle_id, name, ic_dph, krajina FROM oracle_partners WHERE ic_dph = ?', ('SK2022044431',))
    result = cursor.fetchone()
    if result:
        print(f"   ✅ Nájdené: {result[1]} (ID: {result[0]}, Krajina: {result[3]})")
    else:
        print("   ❌ Nenájdené")

    # Test 4: Vyhľadanie podľa časti názvu (case-insensitive)
    print("\n4️⃣ Vyhľadanie podľa názvu (LIKE '%szabó%'):")
    cursor.execute("SELECT oracle_id, name, ico, krajina FROM oracle_partners WHERE LOWER(name) LIKE LOWER(?)", ('%szabó%',))
    results = cursor.fetchall()
    if results:
        print(f"   ✅ Nájdených {len(results)} záznamov:")
        for r in results[:3]:  # Ukáž max 3
            print(f"      - {r[1]} (ID: {r[0]}, IČO: {r[2]}, Krajina: {r[3]})")
    else:
        print("   ❌ Nenájdené")

def main():
    """Hlavná funkcia."""
    print("\n" + "="*60)
    print("🧪 TEST IMPORTU CSV - oracle_partners.csv")
    print("="*60)
    print(f"CSV súbor: {CSV_PATH}")
    print(f"Test DB: {TEST_DB_PATH}")
    print(f"Čas: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()

    # Vytvor/otvor databázu
    conn = sqlite3.connect(TEST_DB_PATH)

    try:
        # 1. Vytvor tabuľku
        create_test_table(conn)

        # 2. Importuj CSV
        imported = import_csv(conn)

        if imported == 0:
            print("\n❌ Import zlyhal, ukončujem")
            return

        # 3. Zobraz štatistiky
        show_statistics(conn)

        # 4. Zobraz vzorové záznamy
        show_sample_records(conn)

        # 5. Test vyhľadávania
        test_search(conn)

        print("\n" + "="*60)
        print("✅ TEST DOKONČENÝ ÚSPEŠNE!")
        print("="*60)
        print(f"\nTest databáza: {TEST_DB_PATH}")
        print("Môžeš ju preskúmať pomocou:")
        print(f"  sqlite3 {TEST_DB_PATH}")
        print()

    except Exception as e:
        print(f"\n❌ Chyba: {str(e)}")
        import traceback
        traceback.print_exc()

    finally:
        conn.close()

if __name__ == '__main__':
    main()
