#!/usr/bin/env python3
"""
Migrácia: Pridanie variabilny_symbol do tabuľky faktury

Účel:
- Ukladanie variabilného symbolu pre faktúru
"""

import sqlite3
import os
import sys

# Pridaj backend do PYTHONPATH
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

def migrate():
    """Vykoná databázovú migráciu."""

    db_path = os.path.join(
        os.path.dirname(__file__),
        '..',
        '..',
        'database',
        'faktury.db'
    )

    print(f"Migrácia databázy: {db_path}")

    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()

        # Overiť, či stĺpec už existuje
        cursor.execute("PRAGMA table_info(faktury)")
        columns = [col[1] for col in cursor.fetchall()]

        if 'variabilny_symbol' in columns:
            print("Stlpec 'variabilny_symbol' uz existuje v tabulke faktury")
            conn.close()
            return

        # Pridať stĺpec variabilny_symbol
        print("Pridavam stlpec 'variabilny_symbol' do tabulky faktury...")
        cursor.execute("""
            ALTER TABLE faktury
            ADD COLUMN variabilny_symbol TEXT DEFAULT NULL
        """)

        conn.commit()
        print("Migracia uspesne dokoncena!")

        # Verifikácia
        cursor.execute("PRAGMA table_info(faktury)")
        columns = cursor.fetchall()
        print("\nAktualna struktura tabulky 'faktury':")
        for col in columns:
            print(f"   {col[1]:30s} {col[2]:15s}")

        conn.close()

    except Exception as e:
        print(f"Chyba pri migracii: {str(e)}")
        sys.exit(1)

if __name__ == '__main__':
    migrate()
