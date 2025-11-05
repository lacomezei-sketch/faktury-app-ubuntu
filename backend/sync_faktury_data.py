"""
Skript na synchronizáciu údajov z extrahove_udaje JSON do stĺpcov tabuľky faktury.
Používa sa keď pridáme nové stĺpce a chceme migrovať údaje zo starších záznamov.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from db.models import get_db_connection
import json


def sync_faktury_data():
    """
    Synchronizuje údaje z JSON extrahove_udaje do stĺpcov tabuľky.
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    # Získaj všetky faktúry s extrahovanými údajmi
    cursor.execute('SELECT id, extrahove_udaje FROM faktury WHERE extrahove_udaje IS NOT NULL AND extrahove_udaje != ""')
    faktury = cursor.fetchall()

    synced_count = 0
    error_count = 0

    for faktura in faktury:
        try:
            faktury_id = faktura['id']
            extracted_data = json.loads(faktura['extrahove_udaje'])

            # Extrahuj údaje z JSON
            data = extracted_data.get('data', {})
            supplier = data.get('supplier', {})
            invoice = data.get('invoice', {})
            dates = data.get('dates', {})
            amounts = data.get('amounts', {})

            # Update stĺpce
            cursor.execute('''
                UPDATE faktury SET
                    supplier_name = ?,
                    ico = ?,
                    dic = ?,
                    ic_dph = ?,
                    iban = ?,
                    invoice_number = ?,
                    datum_vyhotovenia = ?,
                    datum_splatnosti = ?,
                    datum_dodania = ?,
                    suma_bez_dph = ?,
                    suma_dph_total = ?,
                    suma_s_dph = ?
                WHERE id = ?
            ''', (
                supplier.get('name'),
                supplier.get('ico'),
                supplier.get('dic'),
                supplier.get('ic_dph'),
                supplier.get('iban'),
                invoice.get('number'),
                dates.get('issued'),
                dates.get('due'),
                dates.get('delivery'),
                amounts.get('without_vat'),
                amounts.get('vat_total'),
                amounts.get('with_vat'),
                faktury_id
            ))

            synced_count += 1
            print(f'✓ Faktúra ID {faktury_id} synchronizovaná')

        except Exception as e:
            error_count += 1
            print(f'✗ Chyba pri faktúre ID {faktura["id"]}: {str(e)}')

    conn.commit()
    conn.close()

    print(f'\n=== Synchronizácia dokončená ===')
    print(f'Úspešne: {synced_count}')
    print(f'Chyby: {error_count}')


if __name__ == '__main__':
    print('Synchronizujem údaje faktúr...\n')
    sync_faktury_data()
