#!/usr/bin/env python3
"""
Migrácia: Pridanie field_positions do tabuľky partners

Účel:
- Ukladanie OCR šablón per partner (nie per faktúra)
- Umožnenie automatického použitia šablóny pre nové faktúry od známeho dodávateľa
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
        cursor.execute("PRAGMA table_info(partners)")
        columns = [col[1] for col in cursor.fetchall()]

        if 'field_positions' in columns:
            print("⚠️  Stĺpec 'field_positions' už existuje v tabuľke partners")
            conn.close()
            return

        # Pridať stĺpec field_positions
        print("📝 Pridávam stĺpec 'field_positions' do tabuľky partners...")
        cursor.execute("""
            ALTER TABLE partners
            ADD COLUMN field_positions TEXT DEFAULT NULL
        """)

        conn.commit()
        print("✅ Migrácia úspešne dokončená!")

        # Verifikácia
        cursor.execute("PRAGMA table_info(partners)")
        columns = cursor.fetchall()
        print("\n📋 Aktuálna štruktúra tabuľky 'partners':")
        for col in columns:
            print(f"   {col[1]:30s} {col[2]:15s}")

        conn.close()

    except Exception as e:
        print(f"❌ Chyba pri migrácii: {str(e)}")
        sys.exit(1)

if __name__ == '__main__':
    migrate()
