"""
Validation utilities for invoice data completeness and correctness.
"""


def validate_faktury_completeness(faktury_data):
    """
    Validates invoice data for completeness and mathematical correctness.

    Args:
        faktury_data: Dictionary with invoice data

    Returns:
        dict: {
            'is_valid': bool,
            'errors': list of error messages,
            'warnings': list of warning messages,
            'missing_fields': list of missing field names
        }
    """
    errors = []
    warnings = []
    missing_fields = []

    # 1. POVINNÉ TEXTOVÉ POLIA
    required_text_fields = {
        'ico': 'IČO',
        'invoice_number': 'Číslo faktúry',
        'datum_vyhotovenia': 'Dátum vyhotovenia',
        'datum_splatnosti': 'Dátum splatnosti',
    }

    for field, label in required_text_fields.items():
        value = faktury_data.get(field)
        if not value or str(value).strip() == '':
            errors.append(f"Chýba povinné pole: {label}")
            missing_fields.append(field)

    # 2. POVINNÉ POLIA SÚM
    required_amount_fields = {
        'suma_bez_dph': 'Celkom bez DPH',
        'suma_dph_total': 'DPH spolu',
        'suma_s_dph': 'Celkom s DPH',
    }

    for field, label in required_amount_fields.items():
        value = faktury_data.get(field)
        if value is None or value == '' or (isinstance(value, (int, float)) and value == 0):
            errors.append(f"Chýba povinné pole: {label}")
            missing_fields.append(field)

    # 3. DPH ROZPIS
    dph_rozpis = faktury_data.get('dph_rozpis', [])
    if not dph_rozpis or len(dph_rozpis) == 0:
        errors.append("Chýba DPH rozpis")
        missing_fields.append('dph_rozpis')
    else:
        # Kontrola úplnosti DPH riadkov
        for i, item in enumerate(dph_rozpis):
            if not item.get('sadzba_dph'):
                errors.append(f"DPH riadok {i+1}: Chýba sadzba DPH")
            if not item.get('zaklad_dph'):
                errors.append(f"DPH riadok {i+1}: Chýba základ DPH")
            if not item.get('suma_dph'):
                errors.append(f"DPH riadok {i+1}: Chýba suma DPH")

    # 4. MATEMATICKÁ VALIDÁCIA (ak máme všetky sumy)
    if all(faktury_data.get(f) for f in ['suma_bez_dph', 'suma_dph_total', 'suma_s_dph']):
        try:
            suma_bez = float(faktury_data['suma_bez_dph'])
            suma_dph = float(faktury_data['suma_dph_total'])
            suma_s = float(faktury_data['suma_s_dph'])

            expected_suma_s = suma_bez + suma_dph
            tolerance = 0.02  # 2 centy tolerance kvôli zaokrúhľovaniu

            if abs(expected_suma_s - suma_s) > tolerance:
                errors.append(
                    f"Nesúlad v sumách: {suma_bez:.2f} + {suma_dph:.2f} = {expected_suma_s:.2f}, "
                    f"ale suma s DPH je {suma_s:.2f}"
                )
        except (ValueError, TypeError) as e:
            warnings.append(f"Chyba pri kontrole súm: {str(e)}")

    # 5. VALIDÁCIA DPH ROZPISU VOČI SUMÁM
    if dph_rozpis and faktury_data.get('suma_bez_dph') and faktury_data.get('suma_dph_total'):
        try:
            dph_rozpis_zaklad = sum(float(item.get('zaklad_dph', 0)) for item in dph_rozpis)
            dph_rozpis_suma = sum(float(item.get('suma_dph', 0)) for item in dph_rozpis)

            suma_bez = float(faktury_data['suma_bez_dph'])
            suma_dph_total = float(faktury_data['suma_dph_total'])

            if abs(dph_rozpis_zaklad - suma_bez) > 0.02:
                warnings.append(
                    f"DPH rozpis: Súčet základov ({dph_rozpis_zaklad:.2f}) "
                    f"nesedí so sumou bez DPH ({suma_bez:.2f})"
                )

            if abs(dph_rozpis_suma - suma_dph_total) > 0.02:
                warnings.append(
                    f"DPH rozpis: Súčet DPH ({dph_rozpis_suma:.2f}) "
                    f"nesedí s celkovým DPH ({suma_dph_total:.2f})"
                )
        except (ValueError, TypeError) as e:
            warnings.append(f"Chyba pri kontrole DPH rozpisu: {str(e)}")

    is_valid = len(errors) == 0

    return {
        'is_valid': is_valid,
        'errors': errors,
        'warnings': warnings,
        'missing_fields': missing_fields
    }


def compare_with_extracted_data(current_data, extracted_data):
    """
    Compares current data with originally extracted data to detect manual changes.

    Args:
        current_data: Current invoice data
        extracted_data: Originally extracted data (from extrahove_udaje field)

    Returns:
        dict: {
            'has_changes': bool,
            'changed_fields': list of changed field names,
            'changes_count': int
        }
    """
    if not extracted_data:
        return {
            'has_changes': False,
            'changed_fields': [],
            'changes_count': 0
        }

    # Parse extracted data if it's a JSON string
    if isinstance(extracted_data, str):
        import json
        try:
            extracted_data = json.loads(extracted_data)
        except:
            return {
                'has_changes': False,
                'changed_fields': [],
                'changes_count': 0
            }

    # Get the data section from extracted_data
    original_data = extracted_data.get('data', {})

    changed_fields = []

    # Fields to compare
    fields_to_check = {
        'ico': ('supplier', 'ico'),
        'dic': ('supplier', 'dic'),
        'ic_dph': ('supplier', 'ic_dph'),
        'supplier_name': ('supplier', 'name'),
        'iban': ('supplier', 'iban'),
        'invoice_number': ('invoice', 'number'),
        'datum_vyhotovenia': ('dates', 'issued'),
        'datum_splatnosti': ('dates', 'due'),
        'datum_dodania': ('dates', 'delivery'),
        'suma_bez_dph': ('amounts', 'without_vat'),
        'suma_s_dph': ('amounts', 'with_vat'),
        'suma_dph_total': ('amounts', 'vat_total'),
    }

    for field, path in fields_to_check.items():
        current_value = current_data.get(field)

        # Navigate to nested value in original data
        original_value = original_data
        for key in path:
            if isinstance(original_value, dict):
                original_value = original_value.get(key)
            else:
                original_value = None
                break

        # Compare values (handle None, empty strings, etc.)
        current_str = str(current_value).strip() if current_value is not None else ''
        original_str = str(original_value).strip() if original_value is not None else ''

        if current_str != original_str and (current_str != '' or original_str != ''):
            changed_fields.append(field)

    return {
        'has_changes': len(changed_fields) > 0,
        'changed_fields': changed_fields,
        'changes_count': len(changed_fields)
    }
