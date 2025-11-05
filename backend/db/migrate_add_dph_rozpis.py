import sqlite3
import os

DATABASE_PATH = os.getenv('DATABASE_PATH', '/home/posam/faktury-app/database/faktury.db')

def migrate():
    """
    Pridá stĺpec dph_rozpis do tabuľky faktury pre uloženie rozpisu DPH (JSON array).
    """
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()

    try:
        # Skontroluj, či už stĺpec existuje
        cursor.execute("PRAGMA table_info(faktury)")
        columns = [column[1] for column in cursor.fetchall()]

        if 'dph_rozpis' not in columns:
            print("Pridávam stĺpec dph_rozpis...")
            cursor.execute('''
                ALTER TABLE faktury
                ADD COLUMN dph_rozpis TEXT DEFAULT '[]'
            ''')
            conn.commit()
            print("Stĺpec dph_rozpis bol úspešne pridaný!")
        else:
            print("Stĺpec dph_rozpis už existuje.")

    except Exception as e:
        print(f"Chyba pri migrácii: {str(e)}")
        conn.rollback()
    finally:
        conn.close()

if __name__ == '__main__':
    migrate()
