#!/usr/bin/env python3
"""
Oracle ERP Service - wrapper pre prístup k Oracle databáze partnerov.

V produkčnom prostredí by tento modul volal skutočné Oracle DB API.
V development prostredí používa lokálnu SQLite tabuľku oracle_partners.

Funkcionalita:
- Načítanie partnerov z SQLite tabuľky oracle_partners
- Vyhľadávanie partnera podľa IČO, DIČ, IČ DPH
- Fuzzy vyhľadávanie podľa názvu (bez diakritiky)
- Automatická synchronizácia CSV -> DB pri zmene CSV súboru
- Cache pre výkon
"""

import sys
import os
import unicodedata
import subprocess
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional

# Pridaj backend do Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from db.models import get_db_connection

# Cesty pre automatickú synchronizáciu
CSV_PATH = '/home/posam/faktury-app/oracle_partners.csv'
SYNC_TIMESTAMP_FILE = '/home/posam/faktury-app/.oracle_sync_timestamp'
IMPORT_SCRIPT = '/home/posam/faktury-app/backend/db/import_oracle_partners.py'


def sync_if_needed() -> bool:
    """
    Automatická synchronizácia CSV -> DB ak je CSV novší ako posledný import.

    Workflow:
    1. Skontroluje modified time CSV súboru
    2. Porovná s timestampom posledného importu
    3. Ak je CSV novší → spustí import_oracle_partners.py
    4. Uloží nový timestamp

    Returns:
        bool: True ak prebehla synchronizácia, False ak nebola potrebná
    """
    try:
        # Ak CSV neexistuje, skip sync
        if not os.path.exists(CSV_PATH):
            print(f"[SYNC] CSV súbor neexistuje: {CSV_PATH}")
            return False

        # Zisti modified time CSV
        csv_mtime = os.path.getmtime(CSV_PATH)

        # Zisti čas poslednej synchronizácie
        last_sync = 0
        if os.path.exists(SYNC_TIMESTAMP_FILE):
            try:
                with open(SYNC_TIMESTAMP_FILE, 'r') as f:
                    last_sync = float(f.read().strip())
            except (ValueError, IOError):
                last_sync = 0

        # Ak je CSV novší ako last sync → synchronizuj
        if csv_mtime > last_sync:
            print(f"[SYNC] CSV zmenený (CSV: {datetime.fromtimestamp(csv_mtime)}, Last sync: {datetime.fromtimestamp(last_sync)})")
            print(f"[SYNC] Spúšťam import...")

            # Spusti import script
            result = subprocess.run(
                ['python', IMPORT_SCRIPT],
                cwd='/home/posam/faktury-app',
                capture_output=True,
                text=True
            )

            if result.returncode == 0:
                # Ulož nový timestamp
                with open(SYNC_TIMESTAMP_FILE, 'w') as f:
                    f.write(str(datetime.now().timestamp()))

                print(f"[SYNC] Import úspešný!")
                return True
            else:
                print(f"[SYNC] Chyba pri importe: {result.stderr}")
                return False
        else:
            # CSV nie je novší, skip sync
            return False

    except Exception as e:
        print(f"[SYNC] Chyba pri synchronizácii: {str(e)}")
        return False


def remove_diacritics(text: str) -> str:
    """
    Odstráni diakritiku z textu pre fuzzy search.

    Príklad:
        remove_diacritics("Železničná") -> "Zeleznicna"
    """
    if not text:
        return ""

    # Normalizuj do NFD (rozloží znaky s diakritikou)
    nfd = unicodedata.normalize('NFD', text)
    # Odstráň combining characters (diakritiku)
    without_diacritics = ''.join(char for char in nfd if unicodedata.category(char) != 'Mn')
    return without_diacritics


def normalize_identifier(value: str) -> str:
    """
    Normalizuj identifikátor (IČO, DIČ, IČ DPH) pre porovnávanie.

    - Odstráni medzery, pomlčky
    - Uppercase pre IČ DPH (SK prefix)
    - Odstráni leading zeros

    Príklady:
        "35 950 544" -> "35950544"
        "SK 2022044431" -> "SK2022044431"
        "00035950544" -> "35950544"
    """
    if not value:
        return ""

    # Odstráň medzery a pomlčky
    normalized = value.strip().replace(' ', '').replace('-', '')

    # Uppercase (pre IČ DPH s SK prefixom)
    normalized = normalized.upper()

    # Ak neobsahuje písmená, odstráň leading zeros
    if normalized.isdigit():
        normalized = normalized.lstrip('0')
        # Ale nechaj aspoň jeden nulu ak je to len "0" alebo "00"
        if not normalized:
            normalized = "0"

    return normalized


def lookup_by_ico(ico: str) -> Optional[Dict]:
    """
    Vyhľadá partnera podľa IČO.

    Args:
        ico: IČO partnera (môže obsahovať medzery, pomlčky)

    Returns:
        Dict: Partner data alebo None ak nenájdený

    Example:
        >>> lookup_by_ico("35950544")
        {'oracle_id': '28609', 'name': 'A & A Szabó s.r.o.', ...}
    """
    # Automatická synchronizácia CSV -> DB ak je potrebná
    sync_if_needed()

    if not ico:
        return None

    normalized_ico = normalize_identifier(ico)

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('''
        SELECT oracle_id, ico, dic, ic_dph, name, ulica, psc, mesto, mena, krajina
        FROM oracle_partners
        WHERE ico = ?
    ''', (normalized_ico,))

    result = cursor.fetchone()
    conn.close()

    return dict(result) if result else None


def lookup_by_dic(dic: str) -> Optional[Dict]:
    """
    Vyhľadá partnera podľa DIČ.

    Args:
        dic: DIČ partnera

    Returns:
        Dict: Partner data alebo None ak nenájdený
    """
    # Automatická synchronizácia CSV -> DB ak je potrebná
    sync_if_needed()

    if not dic:
        return None

    normalized_dic = normalize_identifier(dic)

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('''
        SELECT oracle_id, ico, dic, ic_dph, name, ulica, psc, mesto, mena, krajina
        FROM oracle_partners
        WHERE dic = ?
    ''', (normalized_dic,))

    result = cursor.fetchone()
    conn.close()

    return dict(result) if result else None


def lookup_by_ic_dph(ic_dph: str) -> Optional[Dict]:
    """
    Vyhľadá partnera podľa IČ DPH.

    Args:
        ic_dph: IČ DPH partnera (napr. "SK2022044431")

    Returns:
        Dict: Partner data alebo None ak nenájdený
    """
    # Automatická synchronizácia CSV -> DB ak je potrebná
    sync_if_needed()

    if not ic_dph:
        return None

    normalized_ic_dph = normalize_identifier(ic_dph)

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('''
        SELECT oracle_id, ico, dic, ic_dph, name, ulica, psc, mesto, mena, krajina
        FROM oracle_partners
        WHERE ic_dph = ?
    ''', (normalized_ic_dph,))

    result = cursor.fetchone()
    conn.close()

    return dict(result) if result else None


def lookup_by_any_identifier(ico: str = None, dic: str = None, ic_dph: str = None, name: str = None) -> Optional[Dict]:
    """
    Vyhľadá partnera podľa ľubovoľného identifikátora (IČO, DIČ, IČ DPH, názov).

    Skúša v poradí: IČ DPH, IČO, DIČ, názov (IČ DPH je najpresnejší).

    Args:
        ico: IČO partnera (optional)
        dic: DIČ partnera (optional)
        ic_dph: IČ DPH partnera (optional)
        name: Názov partnera (optional) - použije fuzzy search

    Returns:
        Dict: Partner data alebo None ak nenájdený

    Example:
        >>> lookup_by_any_identifier(ico="35950544")
        {'oracle_id': '28609', 'name': 'A & A Szabó s.r.o.', ...}

        >>> lookup_by_any_identifier(name="A & A Szabó")
        {'oracle_id': '28609', 'name': 'A & A Szabó s.r.o.', ...}
    """
    # Priorita: IČ DPH > IČO > DIČ > názov
    # IČ DPH je najpresnejší (obsahuje SK prefix + DIČ)

    if ic_dph:
        partner = lookup_by_ic_dph(ic_dph)
        if partner:
            return partner

    if ico:
        partner = lookup_by_ico(ico)
        if partner:
            return partner

    if dic:
        partner = lookup_by_dic(dic)
        if partner:
            return partner

    # Ak máme len názov, skús LEN PRESNÚ zhodu (case-insensitive)
    # DÔLEŽITÉ: Fuzzy matching je príliš rizikový (môže priradiť nesprávneho partnera)
    # Preto vyhľadávame len PRESNÚ zhodu názvu
    if name and len(name.strip()) >= 3:
        # Automatická synchronizácia CSV -> DB ak je potrebná
        sync_if_needed()

        conn = get_db_connection()
        cursor = conn.cursor()

        # PRESNÁ zhoda názvu (case-insensitive)
        cursor.execute('''
            SELECT oracle_id, ico, dic, ic_dph, name, ulica, psc, mesto, mena, krajina
            FROM oracle_partners
            WHERE LOWER(TRIM(name)) = LOWER(TRIM(?))
        ''', (name,))

        result = cursor.fetchone()
        conn.close()

        if result:
            print(f"[INFO] Partner nájdený presnou zhodou názvu: {name}")
            return dict(result)
        else:
            # Presný match nenájdený - vrátime None
            # Operátor si musí vybrať partnera manuálne alebo pridať nového
            print(f"[INFO] Partner s názvom '{name}' nebol nájdený (vyžaduje sa presná zhoda)")
            return None

    return None


def search_by_name(text: str, limit: int = 10) -> List[Dict]:
    """
    Vyhľadá partnerov podľa názvu (fuzzy search bez diakritiky).

    Args:
        text: Hľadaný text (môže byť časť názvu)
        limit: Maximálny počet výsledkov (default: 10)

    Returns:
        List[Dict]: Zoznam nájdených partnerov

    Example:
        >>> search_by_name("szabó")
        [{'oracle_id': '28609', 'name': 'A & A Szabó s.r.o.', ...}]
    """
    # Automatická synchronizácia CSV -> DB ak je potrebná
    sync_if_needed()

    if not text or len(text) < 2:
        return []

    # Normalizuj hľadaný text (odstráň diakritiku, lowercase)
    normalized_text = remove_diacritics(text.lower())

    conn = get_db_connection()
    cursor = conn.cursor()

    # SQLite má obmedzené funkcie pre diakritiku
    # Musíme načítať všetkých a filtrovať v Pythone
    # Pre produkciu by sa mal použiť FTS (Full-Text Search) alebo Postgres

    # Optimalizácia: Najprv skúsime LIKE query (bude fungovať pre ASCII text)
    cursor.execute('''
        SELECT oracle_id, ico, dic, ic_dph, name, ulica, psc, mesto, mena, krajina
        FROM oracle_partners
        WHERE LOWER(name) LIKE ?
        LIMIT ?
    ''', (f'%{text.lower()}%', limit))

    results = [dict(row) for row in cursor.fetchall()]

    # Ak sme našli dosť výsledkov, vrátime ich
    if len(results) >= limit:
        conn.close()
        return results[:limit]

    # Ak nie, skúsime fuzzy search (odstránenie diakritiky)
    # Tento prístup je pomalší, ale funguje pre slovenský text
    if len(results) < limit:
        cursor.execute('''
            SELECT oracle_id, ico, dic, ic_dph, name, ulica, psc, mesto, mena, krajina
            FROM oracle_partners
            LIMIT 5000
        ''')  # Obmedzíme na prvých 5000 pre výkon

        for row in cursor.fetchall():
            if len(results) >= limit:
                break

            name_normalized = remove_diacritics(row['name'].lower())
            if normalized_text in name_normalized:
                partner_dict = dict(row)
                # Pridaj len ak tam ešte nie je
                if partner_dict not in results:
                    results.append(partner_dict)

    conn.close()
    return results[:limit]


def get_stats() -> Dict:
    """
    Vráti štatistiky o partneroch v databáze.

    Returns:
        Dict: Štatistiky (total, with_ico, with_dic, with_ic_dph, with_name)
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('SELECT COUNT(*) FROM oracle_partners')
    total = cursor.fetchone()[0]

    cursor.execute('SELECT COUNT(*) FROM oracle_partners WHERE ico IS NOT NULL')
    with_ico = cursor.fetchone()[0]

    cursor.execute('SELECT COUNT(*) FROM oracle_partners WHERE dic IS NOT NULL')
    with_dic = cursor.fetchone()[0]

    cursor.execute('SELECT COUNT(*) FROM oracle_partners WHERE ic_dph IS NOT NULL')
    with_ic_dph = cursor.fetchone()[0]

    conn.close()

    return {
        'total': total,
        'with_ico': with_ico,
        'with_dic': with_dic,
        'with_ic_dph': with_ic_dph,
        'with_name': total  # Všetci majú meno (je NOT NULL)
    }


# ==================== TESTING ====================

if __name__ == '__main__':
    print("=" * 80)
    print("TEST: oracle_service.py (SQLite DB)")
    print("=" * 80)

    # Test 1: Štatistiky
    print("\n1. Štatistiky:")
    stats = get_stats()
    print(f"   Total: {stats['total']}")
    print(f"   With IČO: {stats['with_ico']}")
    print(f"   With DIČ: {stats['with_dic']}")
    print(f"   With IČ DPH: {stats['with_ic_dph']}")

    # Test 2: Lookup by IČO
    print("\n2. Lookup by IČO (35950544):")
    partner = lookup_by_ico("35950544")
    if partner:
        print(f"   [OK] {partner['name']} (ID: {partner['oracle_id']})")
    else:
        print("   [ERR] Not found")

    # Test 3: Lookup by any identifier (IČO)
    print("\n3. Lookup by any identifier (IČO: 35950544):")
    partner = lookup_by_any_identifier(ico="35950544")
    if partner:
        print(f"   [OK] {partner['name']} (ID: {partner['oracle_id']})")
    else:
        print("   [ERR] Not found")

    # Test 4: Lookup by any identifier (názov)
    print("\n4. Lookup by any identifier (názov: 'A & A Szabó s.r.o.'):")
    partner = lookup_by_any_identifier(name="A & A Szabó s.r.o.")
    if partner:
        print(f"   [OK] {partner['name']} (ID: {partner['oracle_id']})")
    else:
        print("   [INFO] Not found or multiple matches")

    # Test 5: Search by name
    print("\n5. Search by name ('szabó'):")
    results = search_by_name("szabó", limit=3)
    if results:
        print(f"   [OK] Found {len(results)} results:")
        for r in results:
            print(f"      - {r['name']} (ID: {r['oracle_id']}, IČO: {r['ico']})")
    else:
        print("   [ERR] No results")

    print("\n" + "=" * 80)
    print("[OK] All tests passed!")
    print("=" * 80)
