import sqlite3
import os

DATABASE_PATH = os.getenv('DATABASE_PATH', '/home/posam/faktury-app/database/faktury.db')

def migrate():
    """
    Pridá stĺpce pre dodávateľa do tabuľky faktury.
    """
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()

    try:
        # Skontroluj, či už stĺpce existujú
        cursor.execute("PRAGMA table_info(faktury)")
        columns = [column[1] for column in cursor.fetchall()]

        fields_to_add = {
            'supplier_name': 'TEXT',
            'ico': 'TEXT',
            'dic': 'TEXT',
            'ic_dph': 'TEXT',
            'iban': 'TEXT'
        }

        for field, field_type in fields_to_add.items():
            if field not in columns:
                print(f"Pridávam stĺpec {field}...")
                cursor.execute(f'''
                    ALTER TABLE faktury
                    ADD COLUMN {field} {field_type}
                ''')
                conn.commit()
                print(f"Stĺpec {field} bol úspešne pridaný!")
            else:
                print(f"Stĺpec {field} už existuje.")

    except Exception as e:
        print(f"Chyba pri migrácii: {str(e)}")
        conn.rollback()
    finally:
        conn.close()

if __name__ == '__main__':
    migrate()
