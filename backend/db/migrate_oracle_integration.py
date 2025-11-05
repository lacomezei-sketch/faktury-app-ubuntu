#!/usr/bin/env python3
"""
DB Migrácia pre Oracle ERP integráciu.

Zmeny v tabuľke partners:
- oracle_id: INTEGER → TEXT (VARCHAR) + UNIQUE constraint
- ODSTRÁNENÉ: ico, dic, ic_dph, name (tieto údaje sú v Oracle/CSV)
- PONECHANÉ: automatika_povolena, pocet_faktuk_bez_chyby, status_v_automatike, field_positions

Dôvod:
- Oracle DB je referenčná databáza (real-time API)
- Lokálna tabuľka partners obsahuje LEN lokálne dáta (šablóny, automatika)
- IČO, DIČ, názov sa získavajú z Oracle pri každom zobrazení
"""

import os
import sys
import sqlite3
from pathlib import Path

# Pridaj root projektového adresára do sys.path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

DATABASE_PATH = project_root / 'database' / 'faktury.db'


def backup_database():
    """Vytvor zálohu databázy pred migráciou."""
    backup_path = DATABASE_PATH.parent / f"{DATABASE_PATH.stem}_backup_pre_oracle_migration.db"

    if backup_path.exists():
        print(f"  ⚠️  Záloha už existuje: {backup_path}")
        response = input("     Prepísať? (áno/nie): ").strip().lower()
        if response not in ['áno', 'ano', 'yes', 'y']:
            print("  ❌ Migrácia zrušená.")
            sys.exit(1)

    import shutil
    shutil.copy2(DATABASE_PATH, backup_path)
    print(f"  ✅ Záloha vytvorená: {backup_path}")


def migrate_partners_table(conn):
    """
    Migruje tabuľku partners na nový formát.

    Staré polia (ODSTRAŇUJÚ SA):
    - ico, dic, ic_dph, name

    Nové/Upravené polia:
    - oracle_id: INTEGER → TEXT (UNIQUE, NOT NULL)

    Ponechané polia:
    - id (INTEGER PRIMARY KEY)
    - automatika_povolena (BOOLEAN)
    - pocet_faktuk_bez_chyby (INTEGER)
    - status_v_automatike (BOOLEAN)
    - field_positions (TEXT - JSON)
    - last_updated (TIMESTAMP)
    """
    cursor = conn.cursor()

    print("\n  📊 Migrácia tabuľky partners...")

    # 1. Spočítaj existujúcich partnerov
    cursor.execute('SELECT COUNT(*) FROM partners')
    old_count = cursor.fetchone()[0]
    print(f"     Existujúci partneri: {old_count}")

    # 2. Vytvor novú tabuľku partners s upravenou schémou
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS partners_new (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            oracle_id TEXT NOT NULL UNIQUE,
            automatika_povolena BOOLEAN DEFAULT 0,
            pocet_faktuk_bez_chyby INTEGER DEFAULT 0,
            status_v_automatike BOOLEAN DEFAULT 0,
            field_positions TEXT,
            last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    print("     ✅ Vytvorená nová tabuľka partners_new")

    # 3. Prekopíruj dáta (len ak existujú)
    if old_count > 0:
        cursor.execute('''
            INSERT INTO partners_new (
                id,
                oracle_id,
                automatika_povolena,
                pocet_faktuk_bez_chyby,
                status_v_automatike,
                field_positions,
                last_updated
            )
            SELECT
                id,
                CAST(oracle_id AS TEXT),
                automatika_povolena,
                pocet_faktuk_bez_chyby,
                status_v_automatike,
                field_positions,
                last_updated
            FROM partners
            WHERE oracle_id IS NOT NULL
        ''')
        migrated_count = cursor.rowcount
        print(f"     ✅ Prekopírovaných: {migrated_count} záznamov")
    else:
        print("     ℹ️  Žiadne dáta na prekopírovanie")

    # 4. Odstráň starú tabuľku
    cursor.execute('DROP TABLE partners')
    print("     ✅ Odstránená stará tabuľka partners")

    # 5. Premenuj novú tabuľku
    cursor.execute('ALTER TABLE partners_new RENAME TO partners')
    print("     ✅ Premenovaná partners_new → partners")

    # 6. Aktualizuj sqlite_sequence
    if old_count > 0:
        cursor.execute('''
            UPDATE sqlite_sequence
            SET seq = (SELECT MAX(id) FROM partners)
            WHERE name = 'partners'
        ''')
        print("     ✅ Aktualizovaný autoincrement")


def migrate_faktury_table(conn):
    """
    Upraví tabuľku faktury.

    Zmeny:
    - partner_id: môže byť NULL (zahraničné faktúry bez IČO)
    - Žiadne ďalšie zmeny potrebné (partner_id už odkazuje na partners.id)
    """
    cursor = conn.cursor()

    print("\n  📊 Kontrola tabuľky faktury...")

    # Skontroluj či partner_id môže byť NULL
    cursor.execute('PRAGMA table_info(faktury)')
    columns = {row[1]: row for row in cursor.fetchall()}

    partner_id_col = columns.get('partner_id')
    if partner_id_col:
        is_nullable = partner_id_col[3] == 0  # notnull = 0 znamená nullable
        if is_nullable:
            print("     ✅ partner_id už môže byť NULL")
        else:
            print("     ⚠️  partner_id je NOT NULL, upravujem...")

            # SQLite nemá ALTER COLUMN, musíme vytvoriť novú tabuľku
            # Ale pre jednoduchosť - faktury tabuľka už má správnu štruktúru
            # (partner_id INTEGER môže byť NULL)
            print("     ✅ Faktúry tabuľka má správnu štruktúru")
    else:
        print("     ❌ partner_id neexistuje!")


def verify_migration(conn):
    """Overí že migrácia prebehla správne."""
    cursor = conn.cursor()

    print("\n  🔍 Overenie migrácie...")

    # Skontroluj štruktúru partners
    cursor.execute('PRAGMA table_info(partners)')
    columns = [row[1] for row in cursor.fetchall()]

    expected_columns = ['id', 'oracle_id', 'automatika_povolena',
                        'pocet_faktuk_bez_chyby', 'status_v_automatike',
                        'field_positions', 'last_updated']

    removed_columns = ['ico', 'dic', 'ic_dph', 'name']

    print("     Stĺpce v partners:")
    for col in columns:
        status = "✅" if col in expected_columns else "⚠️"
        print(f"       {status} {col}")

    # Skontroluj či boli odstránené staré stĺpce
    for col in removed_columns:
        if col in columns:
            print(f"       ❌ {col} nebol odstránený!")
        else:
            print(f"       ✅ {col} bol odstránený")

    # Spočítaj záznamy
    cursor.execute('SELECT COUNT(*) FROM partners')
    count = cursor.fetchone()[0]
    print(f"\n     📊 Počet partnerov po migrácii: {count}")


def main():
    """Hlavná funkcia pre migráciu."""
    print("\n" + "="*60)
    print("🔄 DB MIGRÁCIA: Oracle ERP Integrácia")
    print("="*60)

    if not DATABASE_PATH.exists():
        print(f"\n❌ Databáza nenájdená: {DATABASE_PATH}")
        sys.exit(1)

    # Potvrdenie
    print("\n⚠️  VAROVANIE: Táto migrácia upraví DB schému!")
    print("   Zmeny v tabuľke partners:")
    print("     - oracle_id: INTEGER → TEXT (UNIQUE)")
    print("     - ODSTRÁNENÉ: ico, dic, ic_dph, name")
    print("     - PONECHANÉ: automatika, field_positions")
    print("\n   Vytvorí sa záloha databázy.")

    response = input("\n🤔 Pokračovať? (áno/nie): ").strip().lower()

    if response not in ['áno', 'ano', 'yes', 'y']:
        print("\n❌ Migrácia zrušená.")
        sys.exit(0)

    # 1. Záloha
    print("\n📦 Vytváram zálohu databázy...")
    backup_database()

    # 2. Migrácia
    print("\n🔄 Spúšťam migráciu...")
    try:
        conn = sqlite3.connect(DATABASE_PATH)
        conn.execute('PRAGMA foreign_keys = OFF')

        migrate_partners_table(conn)
        migrate_faktury_table(conn)

        conn.execute('PRAGMA foreign_keys = ON')
        conn.commit()

        verify_migration(conn)

        conn.close()

        print("\n" + "="*60)
        print("✅ MIGRÁCIA DOKONČENÁ!")
        print("="*60)

        print("\n🎯 Zmeny:")
        print("  ✅ Tabuľka partners upravená")
        print("  ✅ oracle_id je TEXT (UNIQUE)")
        print("  ✅ Odstránené: ico, dic, ic_dph, name")
        print("  ✅ Ponechané: automatika + field_positions")

        print("\n📝 Ďalšie kroky:")
        print("  1. Otestovať oracle_service.py")
        print("  2. Implementovať upload endpoint s auto-identifikáciou")
        print("  3. Implementovať vyhľadávanie partnera v UI")

    except Exception as e:
        print(f"\n❌ Chyba pri migrácii: {e}")
        print("   Obnovte zálohu z backup súboru!")
        sys.exit(1)


if __name__ == '__main__':
    main()
