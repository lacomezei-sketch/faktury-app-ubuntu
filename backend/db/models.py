import sqlite3
import os
from datetime import datetime

DATABASE_PATH = os.getenv('DATABASE_PATH', '/home/posam/faktury-app/database/faktury.db')

def get_db_connection():
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_database():
    os.makedirs(os.path.dirname(DATABASE_PATH), exist_ok=True)
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Partners table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS partners (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            oracle_id TEXT NOT NULL UNIQUE,
            automatika_povolena BOOLEAN DEFAULT 0,
            pocet_faktuk_bez_chyby INTEGER DEFAULT 0,
            status_v_automatike BOOLEAN DEFAULT 0,
            field_positions TEXT,
            last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Faktury table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS faktury (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_name TEXT NOT NULL,
            file_path TEXT,
            partner_id INTEGER,
            invoice_number TEXT,
            datum_vyhotovenia DATE,
            datum_splatnosti DATE,
            datum_dodania DATE,
            suma_bez_dph DECIMAL(10,2),
            suma_dph_total DECIMAL(10,2),
            suma_s_dph DECIMAL(10,2),
            status TEXT DEFAULT 'na_verifikaciu',
            extrahove_udaje TEXT,
            korektury TEXT,
            operator_schvalil TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            ico TEXT,
            dic TEXT,
            ic_dph TEXT,
            iban TEXT,
            supplier_name TEXT,
            field_positions TEXT,
            variabilny_symbol TEXT DEFAULT NULL,
            dph_rozpis TEXT DEFAULT '[]',
            FOREIGN KEY (partner_id) REFERENCES partners(id)
        )
    ''')
    
    # DPH rozpis table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS dph_rozpis (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            faktury_id INTEGER NOT NULL,
            sadzba_dph DECIMAL(5,2),
            zaklad_dph DECIMAL(10,2),
            suma_dph DECIMAL(10,2),
            FOREIGN KEY (faktury_id) REFERENCES faktury(id)
        )
    ''')
    
    # Log table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            faktury_id INTEGER,
            typ_akcie TEXT,
            popis TEXT,
            details TEXT,
            operator TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (faktury_id) REFERENCES faktury(id)
        )
    ''')

    # Oracle partners table (helper table for Oracle ERP integration)
    # Obsahuje partnerov z Oracle ERP systému
    # Používa sa pre lookup pri uploade faktúr
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS oracle_partners (
            oracle_id TEXT PRIMARY KEY,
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

    # Index pre rýchle vyhľadávanie
    cursor.execute('''
        CREATE INDEX IF NOT EXISTS idx_oracle_ico ON oracle_partners(ico)
    ''')
    cursor.execute('''
        CREATE INDEX IF NOT EXISTS idx_oracle_dic ON oracle_partners(dic)
    ''')
    cursor.execute('''
        CREATE INDEX IF NOT EXISTS idx_oracle_ic_dph ON oracle_partners(ic_dph)
    ''')
    cursor.execute('''
        CREATE INDEX IF NOT EXISTS idx_oracle_name ON oracle_partners(name)
    ''')

    conn.commit()
    conn.close()
    print("Database initialized successfully!")

if __name__ == '__main__':
    init_database()
