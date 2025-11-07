from . import regex_patterns as rp
from typing import Dict, Optional, Any
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from db.models import get_db_connection
from services.oracle_service import lookup_by_any_identifier, normalize_identifier


def get_company_blacklist() -> Dict[str, list]:
    """
    Načíta nastavenia vlastnej firmy a vráti blacklist identifikátorov.

    Returns:
        Dictionary s blacklistami:
        {
            'ico': ['31365078'],
            'dic': ['2020315440'],
            'ic_dph': ['SK2020315440']
        }
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT ico, dic, ic_dph FROM company_settings WHERE id = 1')
        settings = cursor.fetchone()
        conn.close()

        if not settings:
            return {'ico': [], 'dic': [], 'ic_dph': []}

        # Vytvor blacklist - každý identifikátor ako list (pre budúce rozšírenie)
        blacklist = {
            'ico': [settings['ico']] if settings['ico'] else [],
            'dic': [settings['dic']] if settings['dic'] else [],
            'ic_dph': [settings['ic_dph']] if settings['ic_dph'] else []
        }

        return blacklist

    except Exception as e:
        print(f"[WARNING] Chyba pri načítavaní company_settings: {str(e)}")
        return {'ico': [], 'dic': [], 'ic_dph': []}


def parse_invoice_data(text: str) -> Dict[str, Any]:
    """
    Parsuje text faktúry a extrahuje všetky relevantné údaje.

    Args:
        text: Text faktúry

    Returns:
        Dictionary s extrahovanými údajmi
    """
    # Načítaj nastavenia vlastnej firmy pre blacklist
    company_blacklist = get_company_blacklist()

    data = {
        'supplier': {
            'ico': rp.extract_ico(text, blacklist=company_blacklist.get('ico', [])),
            'dic': rp.extract_dic(text, blacklist=company_blacklist.get('dic', [])),
            'ic_dph': rp.extract_ic_dph(text, blacklist=company_blacklist.get('ic_dph', [])),
            'name': rp.extract_supplier_name(text),
            'iban': rp.extract_iban(text)
        },
        'invoice': {
            'number': rp.extract_invoice_number(text),
            'variabilny_symbol': rp.extract_variabilny_symbol(text),
            'constant_symbol': rp.extract_konstantny_symbol(text)
        },
        'dates': {
            'issued': rp.extract_datum_vyhotovenia(text),
            'due': rp.extract_datum_splatnosti(text),
            'delivery': rp.extract_datum_dodania(text)
        },
        'amounts': {
            'without_vat': rp.extract_suma_bez_dph(text),
            'with_vat': rp.extract_suma_s_dph(text),
            'vat_total': None  # Vypočíta sa neskôr
        },
        'vat_breakdown': rp.extract_dph_rozpis(text)
    }

    # Vypočítaj celkovú DPH z rozpisu (nový formát: dictionary s pevnými sadzbami)
    if data['vat_breakdown'] and isinstance(data['vat_breakdown'], dict):
        data['amounts']['vat_total'] = sum(
            item['suma_dph'] for item in data['vat_breakdown'].values()
        )
    elif data['amounts']['with_vat'] and data['amounts']['without_vat']:
        # Vypočítaj DPH ako rozdiel
        data['amounts']['vat_total'] = round(
            data['amounts']['with_vat'] - data['amounts']['without_vat'], 2
        )

    return data


def find_partner(ico: str = None, dic: str = None, ic_dph: str = None, name: str = None) -> Optional[Dict[str, Any]]:
    """
    Vyhľadá partnera v databáze postupne podľa rôznych identifikátorov.

    Používa oracle_service.lookup_by_any_identifier() pre jednotnú logiku.
    Postupnosť: IČ DPH → IČO → DIČ → Názov (IČ DPH je najpresnejší)

    Args:
        ico: IČO partnera
        dic: DIČ partnera
        ic_dph: IČ DPH partnera
        name: Názov partnera

    Returns:
        Dictionary s údajmi partnera a použitou metódou hľadania, alebo None
        Format: {'partner': {...}, 'found_by': 'ic_dph'|'ico'|'dic'|'name'}
    """
    # Použij centrálnu funkciu z oracle_service pre jednotnú logiku
    partner = lookup_by_any_identifier(ico=ico, dic=dic, ic_dph=ic_dph, name=name)

    if not partner:
        print("[INFO] Partner nebol nájdený v databáze")
        return None

    # Zisti, ktorým identifikátorom bol nájdený
    # Priorita v oracle_service: IČ DPH → IČO → DIČ → názov
    # Normalizuj hodnoty pre porovnanie
    found_by = None
    if ic_dph and normalize_identifier(partner.get('ic_dph', '')) == normalize_identifier(ic_dph):
        found_by = 'ic_dph'
    elif ico and normalize_identifier(partner.get('ico', '')) == normalize_identifier(ico):
        found_by = 'ico'
    elif dic and normalize_identifier(partner.get('dic', '')) == normalize_identifier(dic):
        found_by = 'dic'
    elif name and partner.get('name'):
        found_by = 'name'
    else:
        found_by = 'unknown'

    print(f"[INFO] Partner nájdený podľa {found_by}: {partner.get('name')} (Oracle ID: {partner.get('oracle_id')})")

    return {'partner': partner, 'found_by': found_by}


def validate_extracted_data(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validuje extrahované údaje a pridá informácie o confidence.

    Args:
        data: Extrahované údaje

    Returns:
        Dictionary s validovanými údajmi a confidence score
    """
    confidence_score = 0.0
    total_fields = 0
    errors = []

    # Kontrola povinných polí
    required_fields = [
        ('supplier.ico', data['supplier']['ico']),
        ('invoice.number', data['invoice']['number']),
        ('amounts.with_vat', data['amounts']['with_vat']),
    ]

    for field_name, field_value in required_fields:
        total_fields += 1
        if field_value:
            confidence_score += 1
        else:
            errors.append(f"Chýba povinné pole: {field_name}")

    # Kontrola voliteľných polí (nižšia váha)
    optional_fields = [
        ('supplier.dic', data['supplier']['dic']),
        ('supplier.ic_dph', data['supplier']['ic_dph']),
        ('dates.issued', data['dates']['issued']),
        ('dates.due', data['dates']['due']),
        ('amounts.without_vat', data['amounts']['without_vat']),
    ]

    for field_name, field_value in optional_fields:
        total_fields += 0.5
        if field_value:
            confidence_score += 0.5

    # Normalizuj confidence score (0-1)
    confidence_score = confidence_score / total_fields if total_fields > 0 else 0

    # Validácia konzistencie súm
    if data['amounts']['with_vat'] and data['amounts']['without_vat'] and data['amounts']['vat_total']:
        calculated_total = round(data['amounts']['without_vat'] + data['amounts']['vat_total'], 2)
        if abs(calculated_total - data['amounts']['with_vat']) > 0.01:
            errors.append(f"Nesúhlasia sumy: {calculated_total} != {data['amounts']['with_vat']}")
            confidence_score *= 0.8

    # Vyhľadaj partnera v databáze postupne podľa číselných identifikátorov
    # DÔLEŽITÉ: NEVYHĽADÁVAME podľa názvu! OCR často extrahuje názov nesprávne.
    partner_result = find_partner(
        ico=data['supplier']['ico'],
        dic=data['supplier']['dic'],
        ic_dph=data['supplier']['ic_dph'],
        name=None  # NEVYHĽADÁVAJ podľa názvu
    )

    partner_found = False
    partner_id = None
    found_by_method = None

    if partner_result:
        partner = partner_result['partner']
        found_by_method = partner_result['found_by']
        partner_found = True
        partner_id = partner['oracle_id']  # Použij oracle_id ako partner_id

        # PREDPLŇ VŠETKY známe údaje partnera z databázy
        # (prepíš len tie hodnoty, ktoré partner v DB má)
        if partner.get('ico'):
            data['supplier']['ico'] = partner['ico']
        if partner.get('dic'):
            data['supplier']['dic'] = partner['dic']
        if partner.get('ic_dph'):
            data['supplier']['ic_dph'] = partner['ic_dph']
        if partner.get('name'):
            data['supplier']['name'] = partner['name']
        # Poznámka: oracle_partners nemá IBAN, takže toto nebudeme predpĺňať

        # Bonus za nájdeného partnera
        confidence_score = min(confidence_score + 0.1, 1.0)

        print(f"[INFO] Partner predplnený: {partner.get('name')} (Oracle ID: {partner_id}, nájdený podľa: {found_by_method})")

    return {
        'data': data,
        'confidence': round(confidence_score, 2),
        'partner_found': partner_found,
        'partner_id': partner_id,
        'found_by': found_by_method,  # Nová informácia o metóde vyhľadania
        'errors': errors
    }


def calculate_confidence_score(data: Dict[str, Any]) -> float:
    """
    Vypočíta confidence score pre extrahované údaje.

    Args:
        data: Extrahované údaje

    Returns:
        Confidence score (0-1)
    """
    score = 0.0
    max_score = 0.0

    # Dôležité polia
    important_fields = {
        'supplier.ico': 0.2,
        'invoice.number': 0.2,
        'amounts.with_vat': 0.2,
        'amounts.without_vat': 0.1,
        'dates.issued': 0.1,
        'dates.due': 0.1,
        'supplier.dic': 0.05,
        'supplier.ic_dph': 0.05,
    }

    for field_path, weight in important_fields.items():
        max_score += weight
        parts = field_path.split('.')
        value = data
        for part in parts:
            value = value.get(part, None)
            if value is None:
                break
        if value:
            score += weight

    return round(score / max_score if max_score > 0 else 0, 2)
