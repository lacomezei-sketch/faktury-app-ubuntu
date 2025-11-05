#!/usr/bin/env python3
"""
Import CSV súboru oracle_partners.csv do hlavnej databázy faktury.db

Tento skript:
1. Načíta CSV súbor (oracle_partners.csv)
2. Importuje záznamy do tabuľky oracle_partners v faktury.db
3. Normalizuje identifikátory (odstráni medzery, leading zeros)
4. Vytvorí indexy pre rýchle vyhľadávanie

Použitie:
    cd ~/faktury-app
    source venv/bin/activate
    python backend/db/import_oracle_partners.py
"""

import sqlite3
import csv
import os
import sys
from datetime import datetime

# Pridaj backend do Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from db.models import DATABASE_PATH

# Cesta k CSV súboru
CSV_PATH = '/home/posam/faktury-app/oracle_partners.csv'


def normalize_identifier(value):
    """
    Normalizuj identifikátor (IČO, DIČ, IČ DPH) pre databázu.

    - Odstráni medzery, pomlčky
    - Uppercase pre IČ DPH (SK prefix)
    - Odstráni leading zeros (len pre číselné identifikátory)
    """
    if not value or value.strip() in ['', '0']:
        return None

    # Odstráň medzery a pomlčky
    normalized = value.strip().replace(' ', '').replace('-', '')

    # Uppercase (pre IČ DPH s SK prefixom)
    normalized = normalized.upper()

    # Ak neobsahuje písmená, odstráň leading zeros
    if normalized.isdigit():
        normalized = normalized.lstrip('0')
        # Ale nechaj aspoň jeden nulu ak je to len "0" alebo "00"
        if not normalized:
            normalized = "0"

    return normalized


def import_csv_to_db():
    """Importuje CSV do oracle_partners tabuľky v faktury.db."""

    print("=" * 80)
    print("IMPORT: oracle_partners.csv -> faktury.db")
    print("=" * 80)
    print(f"CSV súbor: {CSV_PATH}")
    print(f"Databáza: {DATABASE_PATH}")
    print(f"Čas: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()

    if not os.path.exists(CSV_PATH):
        print(f"[ERR] CSV súbor neexistuje: {CSV_PATH}")
        return False

    if not os.path.exists(DATABASE_PATH):
        print(f"[ERR] Databáza neexistuje: {DATABASE_PATH}")
        print("Spusti najprv: python backend/db/models.py")
        return False

    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()

    try:
        # 1. Vymaž staré dáta
        print("[1/4] Mazanie starých dát...")
        cursor.execute('DELETE FROM oracle_partners')
        conn.commit()
        print("      OK")

        # 2. Import CSV
        print("[2/4] Import CSV...")
        imported_count = 0
        errors = []

        with open(CSV_PATH, 'r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f, delimiter=';')

            for i, row in enumerate(reader, start=1):
                try:
                    # Normalizuj identifikátory
                    ico = normalize_identifier(row['IČO'])
                    dic = normalize_identifier(row['DIČ'])
                    ic_dph = normalize_identifier(row['IČ DPH'])

                    # Normalizuj ostatné polia
                    def norm(val):
                        if not val or val.strip() in ['', '0']:
                            return None
                        return val.strip()

                    cursor.execute('''
                        INSERT INTO oracle_partners (
                            oracle_id, ico, dic, ic_dph, name,
                            ulica, psc, mesto, mena, krajina
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        row['P.č.'].strip(),  # oracle_id ako TEXT
                        ico,
                        dic,
                        ic_dph,
                        row['Názov'].strip(),
                        norm(row['Ulica']),
                        norm(row['PSČ']),
                        norm(row['Mesto']),
                        norm(row['Mena']),
                        norm(row['Krajina'])
                    ))

                    imported_count += 1

                    # Progress každých 1000 záznamov
                    if imported_count % 1000 == 0:
                        print(f"      ... {imported_count} záznamov")
                        conn.commit()  # Commit po každých 1000 pre výkon

                except Exception as e:
                    errors.append(f"Riadok {i}: {str(e)}")
                    if len(errors) <= 5:  # Ukáž len prvých 5 chýb
                        print(f"      [WARN] Riadok {i}: {str(e)}")

        conn.commit()
        print(f"      OK - {imported_count} partnerov importovaných")

        if errors:
            print(f"      [WARN] Celkovo {len(errors)} chýb")

        # 3. Vytvor indexy (ak neexistujú)
        print("[3/4] Vytváranie indexov...")
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_oracle_ico ON oracle_partners(ico)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_oracle_dic ON oracle_partners(dic)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_oracle_ic_dph ON oracle_partners(ic_dph)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_oracle_name ON oracle_partners(name)')
        conn.commit()
        print("      OK")

        # 4. Štatistiky
        print("[4/4] Štatistiky...")
        cursor.execute('SELECT COUNT(*) FROM oracle_partners')
        total = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM oracle_partners WHERE ico IS NOT NULL')
        with_ico = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM oracle_partners WHERE dic IS NOT NULL')
        with_dic = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM oracle_partners WHERE ic_dph IS NOT NULL')
        with_ic_dph = cursor.fetchone()[0]

        print()
        print("=" * 80)
        print("VÝSLEDOK")
        print("=" * 80)
        print(f"Celkový počet partnerov: {total}")
        print(f"  - S IČO: {with_ico} ({with_ico/total*100:.1f}%)")
        print(f"  - S DIČ: {with_dic} ({with_dic/total*100:.1f}%)")
        print(f"  - S IČ DPH: {with_ic_dph} ({with_ic_dph/total*100:.1f}%)")
        print()
        print("[OK] Import úspešný!")
        print("=" * 80)

        return True

    except Exception as e:
        print(f"\n[ERR] Chyba pri importe: {str(e)}")
        import traceback
        traceback.print_exc()
        conn.rollback()
        return False

    finally:
        conn.close()


if __name__ == '__main__':
    success = import_csv_to_db()
    sys.exit(0 if success else 1)
