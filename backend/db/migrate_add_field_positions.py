import sqlite3
import os

DATABASE_PATH = os.getenv('DATABASE_PATH', '/home/posam/faktury-app/database/faktury.db')

def migrate():
    """
    Pridá stĺpec field_positions do tabuľky faktury pre uloženie pozícií označených oblastí.
    """
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()

    try:
        # Skontroluj, či už stĺpec existuje
        cursor.execute("PRAGMA table_info(faktury)")
        columns = [column[1] for column in cursor.fetchall()]

        if 'field_positions' not in columns:
            print("Pridávam stĺpec field_positions...")
            cursor.execute('''
                ALTER TABLE faktury
                ADD COLUMN field_positions TEXT
            ''')
            conn.commit()
            print("Stĺpec field_positions bol úspešne pridaný!")
        else:
            print("Stĺpec field_positions už existuje.")

    except Exception as e:
        print(f"Chyba pri migrácii: {str(e)}")
        conn.rollback()
    finally:
        conn.close()

if __name__ == '__main__':
    migrate()
