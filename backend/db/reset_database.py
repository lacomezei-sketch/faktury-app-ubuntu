import sqlite3
import os
from datetime import datetime

DATABASE_PATH = os.getenv('DATABASE_PATH', '/home/posam/faktury-app/database/faktury.db')

def reset_database():
    """
    Resetuje databázu do čistého stavu pre testovanie.

    Vykoná:
    1. Zmazanie všetkých logov
    2. Zmazanie DPH rozpisov
    3. Reset partnerov (počítadlá na 0)
    4. Vynulovanie extrahovaných údajov faktúr

    Zachová:
    - PDF súbory a ich cesty
    - Dátumy uploadu (created_at)
    - Štruktúru databázy
    """

    print("="*60)
    print("RESET DATABÁZY - Prečistenie testovacích dát")
    print("="*60)
    print(f"Databáza: {DATABASE_PATH}")
    print(f"Čas: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()

    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()

    try:
        # Počiatočný stav
        cursor.execute("SELECT COUNT(*) FROM log")
        log_count = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM dph_rozpis")
        dph_count = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM partners")
        partners_count = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM faktury")
        faktury_count = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM faktury WHERE status != 'na_verifikaciu'")
        non_pending_count = cursor.fetchone()[0]

        print("📊 Stav PRED resetom:")
        print(f"  Logy: {log_count} záznamov")
        print(f"  DPH rozpisy: {dph_count} záznamov")
        print(f"  Partneri: {partners_count} záznamov")
        print(f"  Faktúry: {faktury_count} záznamov")
        print(f"  Faktúry s dátami: {non_pending_count} záznamov")
        print()

        # Krok 1: Zmazať všetky logy
        print("🗑️  Krok 1/4: Mazanie logov...")
        cursor.execute("DELETE FROM log")
        deleted_logs = cursor.rowcount
        print(f"   ✅ Zmazané: {deleted_logs} záznamov")

        # Krok 2: Zmazať DPH rozpisy
        print("🗑️  Krok 2/4: Mazanie DPH rozpisov...")
        cursor.execute("DELETE FROM dph_rozpis")
        deleted_dph = cursor.rowcount
        print(f"   ✅ Zmazané: {deleted_dph} záznamov")

        # Krok 3: Resetovať partnerov
        print("🔄 Krok 3/4: Resetovanie partnerov...")
        cursor.execute("""
            UPDATE partners SET
                pocet_faktuk_bez_chyby = 0,
                automatika_povolena = 0,
                status_v_automatike = 0,
                last_updated = CURRENT_TIMESTAMP
        """)
        updated_partners = cursor.rowcount
        print(f"   ✅ Resetované: {updated_partners} partnerov")

        # Krok 4: Vynulovať extrahované údaje faktúr
        print("🔄 Krok 4/4: Vynulovanie extrahovaných údajov faktúr...")
        cursor.execute("""
            UPDATE faktury SET
                invoice_number = NULL,
                datum_vyhotovenia = NULL,
                datum_splatnosti = NULL,
                datum_dodania = NULL,
                suma_bez_dph = NULL,
                suma_dph_total = NULL,
                suma_s_dph = NULL,
                ico = NULL,
                dic = NULL,
                ic_dph = NULL,
                iban = NULL,
                supplier_name = NULL,
                partner_id = NULL,
                status = 'na_verifikaciu',
                extrahove_udaje = NULL,
                korektury = NULL,
                operator_schvalil = NULL,
                field_positions = NULL,
                updated_at = CURRENT_TIMESTAMP
        """)
        updated_faktury = cursor.rowcount
        print(f"   ✅ Resetované: {updated_faktury} faktúr")

        # Commit zmien
        conn.commit()

        print()
        print("="*60)
        print("✅ RESET DOKONČENÝ ÚSPEŠNE!")
        print("="*60)

        # Finálny stav
        cursor.execute("SELECT COUNT(*) FROM log")
        log_count_after = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM dph_rozpis")
        dph_count_after = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM faktury WHERE status = 'na_verifikaciu'")
        pending_count_after = cursor.fetchone()[0]

        print()
        print("📊 Stav PO resete:")
        print(f"  Logy: {log_count_after} záznamov")
        print(f"  DPH rozpisy: {dph_count_after} záznamov")
        print(f"  Faktúry na verifikáciu: {pending_count_after}/{faktury_count}")
        print()
        print("🎯 Faktúry sú teraz v čistom stave ako po uploade!")
        print("   Môžeš začať testovať interaktívny výber a OCR.")
        print()

    except Exception as e:
        print(f"\n❌ CHYBA pri resete: {str(e)}")
        conn.rollback()
        print("   Databáza nebola zmenená (rollback).")
        return False
    finally:
        conn.close()

    return True

if __name__ == '__main__':
    print()
    input("Stlač ENTER pre pokračovanie alebo CTRL+C pre zrušenie...")
    print()

    success = reset_database()

    if success:
        print("✅ Reset databázy prebehol úspešne!")
    else:
        print("❌ Reset databázy zlyhal!")

    print()
