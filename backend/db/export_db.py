#!/usr/bin/env python3
"""
Export SQLite databázy do SQL súboru pre migráciu
"""
import sqlite3
import sys

def export_database(db_path, output_path):
    """Export SQLite database to SQL dump file"""
    try:
        conn = sqlite3.connect(db_path)

        with open(output_path, 'w', encoding='utf-8') as f:
            for line in conn.iterdump():
                f.write(f'{line}\n')

        conn.close()
        print(f"[OK] Databaza exportovana do: {output_path}")
        return True

    except Exception as e:
        print(f"[ERROR] Chyba pri exporte: {e}")
        return False

if __name__ == '__main__':
    db_file = 'faktury.db'
    output_file = 'faktury_backup.sql'

    if export_database(db_file, output_file):
        # Zisti veľkosť súboru
        import os
        size_mb = os.path.getsize(output_file) / (1024 * 1024)
        print(f"[INFO] Velkost: {size_mb:.2f} MB")

        # Spočítaj riadky
        with open(output_file, 'r') as f:
            lines = sum(1 for _ in f)
        print(f"[INFO] Riadkov: {lines:,}")
    else:
        sys.exit(1)
