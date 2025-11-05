import os
import time
from typing import Dict, Any, Optional
from . import pdf_handler as pdf
from . import tesseract_handler as ocr
from . import parser
from . import regex_patterns as rp
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from db.models import get_db_connection
import json


def extract_invoice_data(file_path: str) -> Dict[str, Any]:
    """
    Hlavná funkcia na extrahovanie údajov z faktúry.
    Automaticky detekuje typ súboru a použije príslušnú metódu extrahovania.

    Args:
        file_path: Cesta k súboru faktúry

    Returns:
        Dictionary s extrahovanými údajmi a metadátami
    """
    start_time = time.time()

    if not os.path.exists(file_path):
        return {
            'status': 'error',
            'message': f'Súbor nenájdený: {file_path}',
            'extraction_time_ms': 0
        }

    try:
        # Detekuj typ súboru
        file_ext = os.path.splitext(file_path)[1].lower()

        # Extrahuj text
        text = None
        extraction_method = None

        if file_ext == '.pdf':
            # Skús najprv extrahovať text z PDF
            if pdf.is_text_pdf(file_path):
                text = pdf.extract_text_from_pdf(file_path)
                extraction_method = 'pdfplumber'
            else:
                # Skenované PDF - použite OCR
                text = ocr.extract_text_from_scanned_pdf(file_path)
                extraction_method = 'tesseract_ocr (scanned PDF)'

        elif ocr.is_supported_image_format(file_path):
            # Obrázok - použite OCR
            text = ocr.extract_text_from_image(file_path)
            extraction_method = 'tesseract_ocr'

        else:
            return {
                'status': 'error',
                'message': f'Nepodporovaný formát súboru: {file_ext}',
                'extraction_time_ms': 0
            }

        if not text:
            return {
                'status': 'error',
                'message': 'Nepodarilo sa extrahovať text zo súboru',
                'extraction_method': extraction_method,
                'extraction_time_ms': int((time.time() - start_time) * 1000)
            }

        # Overenie, či je to faktúra
        if not rp.is_invoice(text):
            return {
                'status': 'warning',
                'message': 'Dokument pravdepodobne nie je faktúra',
                'is_invoice': False,
                'extraction_method': extraction_method,
                'extraction_time_ms': int((time.time() - start_time) * 1000)
            }

        # Parsuj údaje z textu
        parsed_data = parser.parse_invoice_data(text)

        # Validuj údaje
        validated_result = parser.validate_extracted_data(parsed_data)

        # Vypočítaj čas extrakcie
        extraction_time_ms = int((time.time() - start_time) * 1000)

        # Vráť výsledok
        result = {
            'status': 'success',
            'data': validated_result['data'],
            'confidence': validated_result['confidence'],
            'partner_found': validated_result['partner_found'],
            'partner_id': validated_result.get('partner_id'),
            'partner_found_by': validated_result.get('found_by'),  # Metóda vyhľadania partnera
            'errors': validated_result['errors'],
            'extraction_method': extraction_method,
            'extraction_time_ms': extraction_time_ms,
            'raw_text': text  # Pre debugging
        }

        return result

    except Exception as e:
        return {
            'status': 'error',
            'message': f'Chyba pri extrahovaní: {str(e)}',
            'extraction_time_ms': int((time.time() - start_time) * 1000)
        }


def save_extracted_data_to_db(faktury_id: int, extracted_data: Dict[str, Any]) -> bool:
    """
    Uloží extrahované údaje do databázy.

    Args:
        faktury_id: ID faktúry v databáze
        extracted_data: Extrahované údaje

    Returns:
        True pri úspechu, False pri chybe
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        data = extracted_data.get('data', {})

        # Update faktury table
        cursor.execute('''
            UPDATE faktury SET
                partner_id = ?,
                supplier_name = ?,
                ico = ?,
                dic = ?,
                ic_dph = ?,
                iban = ?,
                invoice_number = ?,
                variabilny_symbol = ?,
                datum_vyhotovenia = ?,
                datum_splatnosti = ?,
                datum_dodania = ?,
                suma_bez_dph = ?,
                suma_dph_total = ?,
                suma_s_dph = ?,
                extrahove_udaje = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        ''', (
            extracted_data.get('partner_id'),
            data.get('supplier', {}).get('name'),
            data.get('supplier', {}).get('ico'),
            data.get('supplier', {}).get('dic'),
            data.get('supplier', {}).get('ic_dph'),
            data.get('supplier', {}).get('iban'),
            data.get('invoice', {}).get('number'),
            data.get('invoice', {}).get('variabilny_symbol'),
            data.get('dates', {}).get('issued'),
            data.get('dates', {}).get('due'),
            data.get('dates', {}).get('delivery'),
            data.get('amounts', {}).get('without_vat'),
            data.get('amounts', {}).get('vat_total'),
            data.get('amounts', {}).get('with_vat'),
            json.dumps(extracted_data, ensure_ascii=False),
            faktury_id
        ))

        # Ulož DPH rozpis
        vat_breakdown = data.get('vat_breakdown', [])
        if vat_breakdown:
            # Najprv vymaž staré záznamy
            cursor.execute('DELETE FROM dph_rozpis WHERE faktury_id = ?', (faktury_id,))

            # Vlož nové
            for item in vat_breakdown:
                cursor.execute('''
                    INSERT INTO dph_rozpis (faktury_id, sadzba_dph, zaklad_dph, suma_dph)
                    VALUES (?, ?, ?, ?)
                ''', (
                    faktury_id,
                    item.get('sadzba'),
                    item.get('zaklad'),
                    item.get('suma')
                ))

        # Log akciu
        cursor.execute('''
            INSERT INTO log (faktury_id, typ_akcie, popis, details, operator)
            VALUES (?, ?, ?, ?, ?)
        ''', (
            faktury_id,
            'extrahovanie',
            'Automatické extrahovanie údajov',
            json.dumps({
                'confidence': extracted_data.get('confidence'),
                'extraction_time_ms': extracted_data.get('extraction_time_ms'),
                'extraction_method': extracted_data.get('extraction_method')
            }, ensure_ascii=False),
            'system'
        ))

        conn.commit()
        conn.close()

        return True

    except Exception as e:
        print(f"Chyba pri ukladaní do databázy: {str(e)}")
        return False


def get_faktury_by_id(faktury_id: int) -> Optional[Dict[str, Any]]:
    """
    Získa faktúru podľa ID.

    Args:
        faktury_id: ID faktúry

    Returns:
        Dictionary s údajmi faktúry alebo None
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute('SELECT * FROM faktury WHERE id = ?', (faktury_id,))
        faktury = cursor.fetchone()

        if not faktury:
            conn.close()
            return None

        faktury_dict = dict(faktury)

        # Pridaj DPH rozpis - konvertuj na nový object formát s pevnými sadzbami
        cursor.execute('SELECT * FROM dph_rozpis WHERE faktury_id = ?', (faktury_id,))
        dph_rows = cursor.fetchall()

        # Aktuálne platné sadzby DPH na Slovensku
        VAT_RATES = [0, 5, 19, 23]

        # Inicializácia object formátu
        dph_rozpis = {}
        for rate in VAT_RATES:
            dph_rozpis[rate] = {'zaklad_dph': 0, 'suma_dph': 0}

        # Naplnenie hodnotami z databázy
        for row in dph_rows:
            row_dict = dict(row)
            sadzba = float(row_dict['sadzba_dph'])
            # Mapovanie na najbližšiu platnú sadzbu
            mapped_rate = min(VAT_RATES, key=lambda x: abs(x - sadzba))

            dph_rozpis[mapped_rate] = {
                'zaklad_dph': float(row_dict['zaklad_dph']) if row_dict['zaklad_dph'] else 0,
                'suma_dph': float(row_dict['suma_dph']) if row_dict['suma_dph'] else 0
            }

        faktury_dict['dph_rozpis'] = dph_rozpis

        # Skontroluj, či má partner šablónu (field_positions)
        template_available = False
        if faktury_dict.get('partner_id'):
            # partner_id v faktúre je Oracle ID, nie interné DB id
            cursor.execute(
                'SELECT field_positions FROM partners WHERE oracle_id = ?',
                (faktury_dict['partner_id'],)
            )
            partner_row = cursor.fetchone()
            if partner_row and partner_row['field_positions']:
                template_available = True

        faktury_dict['template_available'] = template_available

        conn.close()

        return faktury_dict

    except Exception as e:
        print(f"Chyba pri získavaní faktúry: {str(e)}")
        return None
