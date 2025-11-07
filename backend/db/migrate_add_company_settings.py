#!/usr/bin/env python3
"""
Migrácia: Pridanie tabuľky company_settings pre údaje vlastnej firmy.

Táto tabuľka slúži na:
- Uloženie údajov vlastnej firmy (odberateľa)
- Blacklist pri automatickej extrakcii (vylúčenie vlastných údajov pri hľadaní dodávateľa)

Spustenie:
    python backend/db/migrate_add_company_settings.py
"""

import sqlite3
import os
import sys

# Pridaj backend do PYTHONPATH
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

def migrate():
    """Vykoná migráciu databázy."""
    # Použiť rovnakú cestu ako backend (z .env alebo default)
    from dotenv import load_dotenv
    load_dotenv()
    db_path = os.getenv('DATABASE_PATH', '/home/posam/faktury-app/database/faktury.db')

    if not os.path.exists(db_path):
        print(f"❌ Databáza neexistuje: {db_path}")
        return False

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    try:
        # Skontroluj, či tabuľka už existuje
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='company_settings'")
        if cursor.fetchone():
            print("⚠️  Tabuľka company_settings už existuje, preskakujem...")
            return True

        print("📋 Vytváram tabuľku company_settings...")

        cursor.execute('''
            CREATE TABLE company_settings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                company_name TEXT,
                ico TEXT,
                dic TEXT,
                ic_dph TEXT,
                address TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Vlož defaultné nastavenie (prázdne)
        cursor.execute('''
            INSERT INTO company_settings (company_name, ico, dic, ic_dph, address)
            VALUES (?, ?, ?, ?, ?)
        ''', ('', '', '', '', ''))

        conn.commit()
        print("✅ Tabuľka company_settings úspešne vytvorená")

        # Zobraz štruktúru tabuľky
        cursor.execute("PRAGMA table_info(company_settings)")
        columns = cursor.fetchall()
        print("\n📊 Štruktúra tabuľky company_settings:")
        for col in columns:
            print(f"   {col[1]} ({col[2]})")

        return True

    except Exception as e:
        print(f"❌ Chyba pri migrácii: {str(e)}")
        conn.rollback()
        return False
    finally:
        conn.close()

if __name__ == '__main__':
    print("=" * 60)
    print("MIGRÁCIA: Pridanie tabuľky company_settings")
    print("=" * 60)

    success = migrate()

    if success:
        print("\n✅ Migrácia dokončená úspešne!")
    else:
        print("\n❌ Migrácia zlyhala!")
        sys.exit(1)
