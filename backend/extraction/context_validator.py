"""
Validátor kontextu OCR - rozlišuje medzi údajmi dodávateľa a odberateľa.
"""

import os
import sys
import re
from typing import Optional, Dict, Any, Tuple
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from db.models import get_db_connection

try:
    import pytesseract
    from PIL import Image
    import pdf2image
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False


def extract_context_around_region(pdf_path: str, page_num: int, x: float, y: float,
                                  width: float, height: float,
                                  context_height_above: float = 15.0) -> Optional[str]:
    """
    Extrahuje textový kontext nad označenou oblasťou pre určenie, či ide o dodávateľa alebo odberateľa.

    Args:
        pdf_path: Cesta k PDF súboru
        page_num: Číslo strany
        x, y, width, height: Pozícia oblasti v percentách
        context_height_above: Koľko percent nad oblasťou extrahovať (default 15%)

    Returns:
        Text kontextu alebo None pri chybe
    """
    if not OCR_AVAILABLE:
        return None

    try:
        # Konvertuj PDF na obrázok
        images = pdf2image.convert_from_path(pdf_path, dpi=300)

        if page_num < 1 or page_num > len(images):
            return None

        image = images[page_num - 1]
        img_width, img_height = image.size

        # Vypočítaj oblasť nad označenou oblasťou
        context_y = max(0, y - context_height_above)  # Začni vyššie
        context_height = min(context_height_above + height, 100 - context_y)  # Zahŕňaj aj označenú oblasť

        # Prepočítaj percentá na pixely
        left = int((x / 100.0) * img_width)
        top = int((context_y / 100.0) * img_height)
        right = int(((x + width) / 100.0) * img_width)
        bottom = int(((context_y + context_height) / 100.0) * img_height)

        # Orezaj kontextovú oblasť
        context_image = image.crop((left, top, right, bottom))

        # OCR na kontextovú oblasť
        context_text = pytesseract.image_to_string(context_image, lang='slk+eng')
        return context_text.strip() if context_text else None

    except Exception as e:
        print(f"Chyba pri extrakcii kontextu: {str(e)}")
        return None


def detect_supplier_or_customer(context_text: str) -> str:
    """
    Určí, či ide o sekciu dodávateľa alebo odberateľa na základe kontextového textu.

    Args:
        context_text: Text z okolia oblasti

    Returns:
        "supplier", "customer", alebo "unknown"
    """
    if not context_text:
        return "unknown"

    context_lower = context_text.lower()

    # Kľúčové slová pre dodávateľa
    supplier_keywords = [
        'dodávateľ', 'dodavatel', 'supplier', 'predajca', 'predávajúci',
        'vystavil', 'vystaviteľ', 'seller', 'vendor', 'fakturant'
    ]

    # Kľúčové slová pre odberateľa
    customer_keywords = [
        'odberateľ', 'odberatel', 'customer', 'zákazník', 'zakaznik',
        'kupujúci', 'kupujuci', 'buyer', 'purchaser', 'client', 'klient'
    ]

    # Počítaj zhody
    supplier_score = sum(1 for keyword in supplier_keywords if keyword in context_lower)
    customer_score = sum(1 for keyword in customer_keywords if keyword in context_lower)

    if supplier_score > customer_score:
        return "supplier"
    elif customer_score > supplier_score:
        return "customer"
    else:
        return "unknown"


def validate_ico_against_partners(ico: str) -> Tuple[bool, Optional[Dict[str, Any]]]:
    """
    Validuje, či IČO patrí známemu partnerovi v databáze.

    Args:
        ico: IČO na validáciu

    Returns:
        Tuple (is_valid, partner_data)
    """
    if not ico:
        return False, None

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM partners WHERE ico = ?', (ico,))
        partner = cursor.fetchone()
        conn.close()

        if partner:
            return True, dict(partner)
        return False, None

    except Exception as e:
        print(f"Chyba pri validácii IČO: {str(e)}")
        return False, None


def validate_extracted_field(field_name: str, field_value: str,
                             pdf_path: str, page_num: int,
                             x: float, y: float, width: float, height: float,
                             expected_partner_data: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """
    Validuje extrahované pole a určí, či pravdepodobne patrí dodávateľovi alebo odberateľovi.

    DÔLEŽITÉ: Validácia je založená na partner_id a porovnaní VŠETKÝCH dostupných údajov partnera,
    nie len IČO (partner nemusí mať IČO).

    Args:
        field_name: Názov poľa (ico, dic, ic_dph, supplier_name, atď.)
        field_value: Extrahovaná hodnota
        pdf_path: Cesta k PDF
        page_num: Číslo strany
        x, y, width, height: Pozícia oblasti
        expected_partner_data: Dictionary s očakávanými údajmi partnera:
            {
                'ico': '52664058' alebo None,
                'dic': '2121106768' alebo None,
                'ic_dph': 'SK2121106768' alebo None,
                'name': 'HKK MOTO s.r.o.' alebo None
            }

    Returns:
        Dictionary s validačným výsledkom:
        {
            'is_valid': bool,
            'confidence': float (0-1),
            'entity_type': 'supplier' | 'customer' | 'unknown',
            'warning': str | None
        }
    """
    result = {
        'is_valid': True,
        'confidence': 0.5,
        'entity_type': 'unknown',
        'warning': None
    }

    # Validácia identifikátorov (IČO, DIČ, IČ DPH) a názvu
    if field_name in ['ico', 'dic', 'ic_dph', 'supplier_name'] and field_value:
        # 1. Skontroluj kontext (len pre IČO)
        if field_name == 'ico':
            context_text = extract_context_around_region(pdf_path, page_num, x, y, width, height)
            if context_text:
                entity_type = detect_supplier_or_customer(context_text)
                result['entity_type'] = entity_type

                if entity_type == 'customer':
                    result['is_valid'] = False
                    result['confidence'] = 0.8
                    result['warning'] = f"IČO {field_value} pravdepodobne patrí ODBERATEĽOVI, nie dodávateľovi!"
                    return result
                elif entity_type == 'supplier':
                    result['confidence'] = 0.9

        # 2. Validácia proti očakávaným údajom partnera
        if expected_partner_data:
            expected_value = expected_partner_data.get(field_name)

            # Normalizuj hodnoty pre porovnanie (odstráň medzery, lowercase)
            def normalize(val):
                if val is None:
                    return None
                return str(val).strip().replace(' ', '').replace('-', '').lower()

            normalized_extracted = normalize(field_value)
            normalized_expected = normalize(expected_value)

            # Ak máme očakávanú hodnotu, porovnaj
            if normalized_expected:
                if normalized_extracted == normalized_expected:
                    # PRESNÁ ZHODA - partner je správny
                    result['is_valid'] = True
                    result['confidence'] = 1.0
                    result['entity_type'] = 'supplier'
                else:
                    # NEZHODA - extrahované údaje NEPATRIA tomuto partnerovi!
                    result['is_valid'] = False
                    result['confidence'] = 0.8
                    result['warning'] = f"{field_name.upper()} '{field_value}' NEPATRÍ tomuto partnerovi (očakávané: '{expected_value}'). Pravdepodobne ide o odberateľa alebo inú faktúru!"
            else:
                # Partner nemá tento údaj - nemôžeme validovať, len upozornenie
                # Skontroluj aspoň v databáze všetkých partnerov (pre IČO)
                if field_name == 'ico':
                    is_known_partner, partner_data = validate_ico_against_partners(field_value)
                    if is_known_partner:
                        result['is_valid'] = True
                        result['confidence'] = 0.7
                        result['entity_type'] = 'supplier'
                        result['warning'] = f"IČO {field_value} nájdené v databáze partnerov, ale NEPATRÍ aktuálnemu partnerovi. Skontroluj manuálne!"
                    else:
                        # Neznáme IČO - môže byť odberateľ
                        result['confidence'] = 0.5
                        result['warning'] = f"IČO {field_value} nie je v databáze partnerov. Skontroluj, či nejde o odberateľa!"

    return result
