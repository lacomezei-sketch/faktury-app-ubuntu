from flask import request, jsonify, send_file
from db.models import get_db_connection
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from utils.validators import validate_faktury_completeness, compare_with_extracted_data

def register_faktury_routes(app):
    
    @app.route('/api/faktury', methods=['GET'])
    def get_faktury():
        try:
            status = request.args.get('status', 'all')
            limit = request.args.get('limit', 10, type=int)
            
            conn = get_db_connection()
            cursor = conn.cursor()
            
            if status == 'all':
                cursor.execute('SELECT * FROM faktury LIMIT ?', (limit,))
            else:
                cursor.execute('SELECT * FROM faktury WHERE status = ? LIMIT ?', (status, limit))
            
            faktury = [dict(row) for row in cursor.fetchall()]
            conn.close()
            
            return jsonify({'faktury': faktury, 'total': len(faktury)})
        except Exception as e:
            return jsonify({'status': 'error', 'message': str(e)}), 500
    
    @app.route('/api/upload', methods=['POST'])
    def upload():
        """
        Upload faktúry s automatickou identifikáciou partnera.

        Workflow:
        1. Uloží PDF do uploads/
        2. OCR extrakcia identifikátorov (IČO, DIČ, IČ DPH, názov)
        3. Oracle lookup partnera (priorita: IČ DPH > IČO > DIČ > názov)
        4. Ak nájde -> predvyplní údaje z Oracle
        5. Ak nenájde -> partner_id = NULL, flag "Neznámy dodávateľ"

        DÔLEŽITÉ:
        - Podporuje faktúry s len názvom (bez IČO/DIČ/IČ DPH)
        - Ak nájde viac partnerov s rovnakým názvom -> nenájde partnera (aby sa vyhla zle priradeniu)
        - Ak nájde presne jeden výsledok pri hľadaní podľa názvu -> automaticky priradí
        """
        try:
            import json
            from extraction.tesseract_handler import extract_identifiers_from_pdf
            from services.oracle_service import lookup_by_any_identifier

            if 'files' not in request.files:
                return jsonify({'status': 'error', 'message': 'No files'}), 400

            files = request.files.getlist('files')
            upload_folder = os.getenv('UPLOAD_FOLDER', '/home/posam/faktury-app/backend/uploads')
            os.makedirs(upload_folder, exist_ok=True)

            uploaded_files = []
            for file in files:
                if file:
                    filename = file.filename
                    filepath = os.path.join(upload_folder, filename)
                    file.save(filepath)
                    uploaded_files.append({'name': filename, 'path': filepath})

            # KROK 1: Extrakcia identifikátorov z PDF
            pdf_path = uploaded_files[0]['path']
            identifiers = extract_identifiers_from_pdf(pdf_path)

            ico = identifiers.get('ico')
            dic = identifiers.get('dic')
            ic_dph = identifiers.get('ic_dph')
            supplier_name = identifiers.get('supplier_name')

            # KROK 2: Oracle lookup partnera
            # Hľadá podľa IČO, DIČ, IČ DPH (priorita: IČ DPH > IČO > DIČ)
            # DÔLEŽITÉ: NEVYHĽADÁVAME podľa názvu! OCR často extrahuje názov nesprávne.
            # Ak nenájde partnera → partner_id = NULL, operátor vyberie manuálne.
            partner = lookup_by_any_identifier(ico=ico, dic=dic, ic_dph=ic_dph, name=None)

            # KROK 3: Uložiť do DB
            conn = get_db_connection()
            cursor = conn.cursor()

            if partner:
                # Partner nájdený - predvyplniť údaje z Oracle
                cursor.execute('''
                    INSERT INTO faktury (
                        file_name, file_path, status,
                        partner_id, supplier_name, ico, dic, ic_dph
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    uploaded_files[0]['name'],
                    uploaded_files[0]['name'],
                    'na_verifikaciu',
                    partner['oracle_id'],
                    partner['name'],
                    partner['ico'],
                    partner['dic'],
                    partner['ic_dph']
                ))

                partner_found = True
                partner_info = {
                    'oracle_id': partner['oracle_id'],
                    'name': partner['name'],
                    'ico': partner['ico'],
                    'dic': partner['dic'],
                    'ic_dph': partner['ic_dph']
                }
            else:
                # Partner nenájdený - uložiť bez partnera
                cursor.execute('''
                    INSERT INTO faktury (
                        file_name, file_path, status, partner_id
                    ) VALUES (?, ?, ?, NULL)
                ''', (
                    uploaded_files[0]['name'],
                    uploaded_files[0]['name'],
                    'na_verifikaciu'
                ))

                partner_found = False
                partner_info = None

            conn.commit()
            faktury_id = cursor.lastrowid

            # Zaloguj upload + identifikáciu
            cursor.execute('''
                INSERT INTO log (faktury_id, typ_akcie, popis, details, operator)
                VALUES (?, ?, ?, ?, ?)
            ''', (
                faktury_id,
                'upload_auto_identify',
                f'Upload faktúry - partner {"nájdený" if partner_found else "nenájdený"}',
                json.dumps({
                    'extracted_identifiers': {
                        'ico': ico,
                        'dic': dic,
                        'ic_dph': ic_dph,
                        'supplier_name': supplier_name
                    },
                    'partner_found': partner_found,
                    'partner': partner_info
                }, ensure_ascii=False),
                'system'
            ))

            conn.commit()
            conn.close()

            return jsonify({
                'status': 'success',
                'faktury_id': faktury_id,
                'pocet_files': len(uploaded_files),
                'partner_found': partner_found,
                'partner': partner_info,
                'extracted_identifiers': {
                    'ico': ico,
                    'dic': dic,
                    'ic_dph': ic_dph,
                    'supplier_name': supplier_name
                }
            })

        except Exception as e:
            return jsonify({'status': 'error', 'message': str(e)}), 500
    
    @app.route('/api/validate', methods=['POST'])
    def validate():
        """
        Validácia faktúry - schválenie alebo odmietnutie.

        Request body:
        {
            "faktury_id": 123,
            "action": "schvalena" | "odmietnuta",
            "operator": "user@example.com",
            "korektury": {"field": "value"} (optional)
        }

        Functionality:
        - Updates invoice status
        - Logs action to audit log
        - Updates partner statistics (if approved)
        - Enables automatic approval after 10 successful invoices
        """
        try:
            import json
            from datetime import datetime

            data = request.json
            faktury_id = data.get('faktury_id')
            action = data.get('action')
            operator = data.get('operator', 'unknown')
            korektury = data.get('korektury')

            if not faktury_id or not action:
                return jsonify({
                    'status': 'error',
                    'message': 'Chýba faktury_id alebo action'
                }), 400

            if action not in ['schvalena', 'odmietnuta']:
                return jsonify({
                    'status': 'error',
                    'message': 'Neplatná akcia. Použite "schvalena" alebo "odmietnuta"'
                }), 400

            conn = get_db_connection()
            cursor = conn.cursor()

            # Získaj faktúru a partnera s extrahovanými údajmi
            cursor.execute('''
                SELECT id, partner_id, ico, dic, ic_dph, supplier_name, iban,
                       invoice_number, datum_vyhotovenia, datum_splatnosti, datum_dodania,
                       suma_bez_dph, suma_dph_total, suma_s_dph, extrahove_udaje
                FROM faktury
                WHERE id = ?
            ''', (faktury_id,))
            faktury = cursor.fetchone()

            if not faktury:
                conn.close()
                return jsonify({
                    'status': 'error',
                    'message': 'Faktúra nenájdená'
                }), 404

            # Získaj DPH rozpis
            cursor.execute('SELECT * FROM dph_rozpis WHERE faktury_id = ?', (faktury_id,))
            dph_rozpis = [dict(row) for row in cursor.fetchall()]

            # Priprav data pre validáciu
            faktury_data = dict(faktury)
            faktury_data['dph_rozpis'] = dph_rozpis

            # Aktualizuj status faktúry
            cursor.execute('''
                UPDATE faktury
                SET status = ?, operator_schvalil = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            ''', (action, operator, faktury_id))

            # Ulož korektúry (ak existujú)
            if korektury:
                cursor.execute('''
                    UPDATE faktury
                    SET korektury = ?
                    WHERE id = ?
                ''', (json.dumps(korektury, ensure_ascii=False), faktury_id))

            # Log akciu do audit logu
            log_details = {
                'action': action,
                'operator': operator,
                'invoice_number': faktury['invoice_number'],
                'suma_s_dph': faktury['suma_s_dph'],
                'timestamp': datetime.now().isoformat()
            }

            if korektury:
                log_details['korektury'] = korektury

            cursor.execute('''
                INSERT INTO log (faktury_id, typ_akcie, popis, details, operator)
                VALUES (?, ?, ?, ?, ?)
            ''', (
                faktury_id,
                'schvalenie' if action == 'schvalena' else 'odmietnutie',
                f'Faktúra {action} operátorom',
                json.dumps(log_details, ensure_ascii=False),
                operator
            ))

            # Ak je schválená a má partnera, aktualizuj štatistiky partnera
            partner_updated = False
            automatika_enabled = False
            faktury_bez_chyby = False
            validation_result = None
            changes_result = None

            if action == 'schvalena' and faktury['partner_id']:
                partner_id = faktury['partner_id']

                # 1. VALIDÁCIA KOMPLETNOSTI
                validation_result = validate_faktury_completeness(faktury_data)

                # 2. KONTROLA MANUÁLNYCH ZMIEN
                changes_result = compare_with_extracted_data(faktury_data, faktury_data.get('extrahove_udaje'))

                # 3. FAKTÚRA JE "BEZ CHYBY" LEN AK:
                # - Je úplná (všetky povinné polia)
                # - Nemá matematické chyby
                # - Neboli vykonané manuálne zmeny
                faktury_bez_chyby = validation_result['is_valid'] and not changes_result['has_changes']

                # Získaj aktuálny počet faktúr bez chyby
                cursor.execute('''
                    SELECT pocet_faktuk_bez_chyby, automatika_povolena, status_v_automatike
                    FROM partners
                    WHERE id = ?
                ''', (partner_id,))
                partner = cursor.fetchone()

                if partner:
                    if faktury_bez_chyby:
                        # Faktúra BEZ CHYBY - inkrementuj počítadlo
                        new_count = (partner['pocet_faktuk_bez_chyby'] or 0) + 1

                        cursor.execute('''
                            UPDATE partners
                            SET pocet_faktuk_bez_chyby = ?,
                                last_updated = CURRENT_TIMESTAMP
                            WHERE id = ?
                        ''', (new_count, partner_id))

                        partner_updated = True

                        # Zaloguj schválenie bez chyby
                        cursor.execute('''
                            INSERT INTO log (faktury_id, typ_akcie, popis, details, operator)
                            VALUES (?, ?, ?, ?, ?)
                        ''', (
                            faktury_id,
                            'schvalenie_bez_chyby',
                            f'Faktúra schválená bez chyby - počítadlo partnera: {new_count}',
                            json.dumps({
                                'partner_id': partner_id,
                                'pocet_faktuk_bez_chyby': new_count,
                                'validation': validation_result,
                                'no_changes': True
                            }, ensure_ascii=False),
                            operator
                        ))

                        # Ak dosiahol 10 faktúr bez chyby, zapni automatiku
                        if new_count >= 10 and not partner['status_v_automatike']:
                            cursor.execute('''
                                UPDATE partners
                                SET status_v_automatike = 1,
                                    automatika_povolena = 1
                                WHERE id = ?
                            ''', (partner_id,))

                            automatika_enabled = True

                            # Zaloguj aktiváciu automatiky
                            cursor.execute('''
                                INSERT INTO log (faktury_id, typ_akcie, popis, details, operator)
                                VALUES (?, ?, ?, ?, ?)
                            ''', (
                                faktury_id,
                                'automatika_aktivovana',
                                f'Partner ID {partner_id} dosiahol 10 faktúr bez chyby - automatika aktivovaná',
                                json.dumps({
                                    'partner_id': partner_id,
                                    'pocet_faktuk_bez_chyby': new_count,
                                    'timestamp': datetime.now().isoformat()
                                }, ensure_ascii=False),
                                'system'
                            ))

                    else:
                        # Faktúra S CHYBOU/ZMENAMI - resetuj počítadlo
                        cursor.execute('''
                            UPDATE partners
                            SET pocet_faktuk_bez_chyby = 0,
                                last_updated = CURRENT_TIMESTAMP
                            WHERE id = ?
                        ''', (partner_id,))

                        partner_updated = True

                        # Zaloguj reset počítadla
                        reason = []
                        if not validation_result['is_valid']:
                            reason.append(f"Chýbajúce polia: {', '.join(validation_result['missing_fields'])}")
                        if changes_result['has_changes']:
                            reason.append(f"Manuálne zmeny: {', '.join(changes_result['changed_fields'])}")

                        cursor.execute('''
                            INSERT INTO log (faktury_id, typ_akcie, popis, details, operator)
                            VALUES (?, ?, ?, ?, ?)
                        ''', (
                            faktury_id,
                            'reset_pocitadla',
                            f'Faktúra schválená s chybami/zmenami - počítadlo partnera resetované na 0',
                            json.dumps({
                                'partner_id': partner_id,
                                'reason': '; '.join(reason),
                                'validation': validation_result,
                                'changes': changes_result
                            }, ensure_ascii=False),
                            operator
                        ))

            conn.commit()
            conn.close()

            response_data = {
                'status': 'success',
                'faktury_id': faktury_id,
                'action_taken': action,
                'operator': operator
            }

            if partner_updated:
                response_data['partner_updated'] = True

            if faktury_bez_chyby is not None:
                response_data['faktury_bez_chyby'] = faktury_bez_chyby
                if validation_result:
                    response_data['validation'] = validation_result
                if changes_result:
                    response_data['has_manual_changes'] = changes_result['has_changes']

            if automatika_enabled:
                response_data['automatika_enabled'] = True
                response_data['message'] = 'Faktúra schválená! Partner dosiahol 10 faktúr bez chyby - automatika aktivovaná.'
            elif faktury_bez_chyby == False and validation_result:
                # Faktúra s chybami - informuj používateľa
                reasons = []
                if not validation_result['is_valid']:
                    reasons.append("chýbajúce povinné polia")
                if changes_result and changes_result['has_changes']:
                    reasons.append("vykonané manuálne zmeny")
                response_data['message'] = f'Faktúra schválená, ale nepostupuje do automatiky ({", ".join(reasons)}). Počítadlo partnera resetované.'

            return jsonify(response_data), 200

        except Exception as e:
            return jsonify({
                'status': 'error',
                'message': f'Chyba pri validácii: {str(e)}'
            }), 500

    @app.route('/api/faktury/<int:faktury_id>/validate-completeness', methods=['POST'])
    def validate_faktury_completeness_endpoint(faktury_id):
        """
        Real-time validation endpoint - kontrola kompletnosti a správnosti faktúry.

        Request body:
        {
            "faktury_data": {
                "ico": "...",
                "invoice_number": "...",
                ...
            }
        }

        Response:
        {
            "is_valid": bool,
            "errors": [],
            "warnings": [],
            "missing_fields": [],
            "has_changes": bool,
            "changed_fields": []
        }
        """
        try:
            data = request.json
            faktury_data = data.get('faktury_data', {})

            # Validácia kompletnosti
            validation_result = validate_faktury_completeness(faktury_data)

            # Získaj originálne extrahované údaje
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute('SELECT extrahove_udaje FROM faktury WHERE id = ?', (faktury_id,))
            row = cursor.fetchone()
            conn.close()

            # Porovnaj so zmeny
            changes_result = {'has_changes': False, 'changed_fields': [], 'changes_count': 0}
            if row and row['extrahove_udaje']:
                changes_result = compare_with_extracted_data(faktury_data, row['extrahove_udaje'])

            return jsonify({
                **validation_result,
                **changes_result
            }), 200

        except Exception as e:
            return jsonify({
                'status': 'error',
                'message': f'Chyba pri validácii: {str(e)}'
            }), 500

    @app.route('/api/faktury/<int:faktury_id>', methods=['PUT'])
    def update_faktury(faktury_id):
        """
        Aktualizuje údaje faktúry a zaznamenáva korektúry pre Machine Learning.

        Request body:
        {
            "ico": "...",
            "dic": "...",
            "ic_dph": "...",
            "supplier_name": "...",
            "iban": "...",
            "invoice_number": "...",
            "datum_vyhotovenia": "...",
            "datum_splatnosti": "...",
            "datum_dodania": "...",
            "suma_bez_dph": ...,
            "suma_s_dph": ...,
            "suma_dph_total": ...,
            "dph_rozpis": [{sadzba_dph, zaklad_dph, suma_dph}, ...],
            "operator": "..."
        }
        """
        try:
            import json
            from datetime import datetime

            data = request.json
            operator = data.get('operator', 'unknown')

            conn = get_db_connection()
            cursor = conn.cursor()

            # Získaj aktuálne údaje a extrahované údaje
            cursor.execute('SELECT * FROM faktury WHERE id = ?', (faktury_id,))
            current_data = cursor.fetchone()

            if not current_data:
                conn.close()
                return jsonify({'status': 'error', 'message': 'Faktúra nenájdená'}), 404

            # Zaznamenaj korektúry - porovnaj nové údaje s extrahovanými údajmi
            changed_fields = []
            extrahove_udaje = json.loads(current_data['extrahove_udaje']) if current_data['extrahove_udaje'] else {}

            fields_to_check = ['ico', 'dic', 'ic_dph', 'supplier_name', 'iban',
                             'invoice_number', 'variabilny_symbol', 'datum_vyhotovenia', 'datum_splatnosti',
                             'datum_dodania', 'suma_bez_dph', 'suma_s_dph', 'suma_dph_total']

            for field in fields_to_check:
                new_value = data.get(field)
                old_value = extrahove_udaje.get(field)

                # Porovnaj hodnoty (konvertuj na string pre konzistentné porovnanie)
                if str(new_value or '') != str(old_value or ''):
                    changed_fields.append({
                        'field': field,
                        'old_value': old_value,
                        'new_value': new_value,
                        'timestamp': datetime.now().isoformat()
                    })

            # Aktualizuj faktúru
            cursor.execute('''
                UPDATE faktury
                SET ico = ?,
                    dic = ?,
                    ic_dph = ?,
                    supplier_name = ?,
                    iban = ?,
                    invoice_number = ?,
                    variabilny_symbol = ?,
                    datum_vyhotovenia = ?,
                    datum_splatnosti = ?,
                    datum_dodania = ?,
                    suma_bez_dph = ?,
                    suma_s_dph = ?,
                    suma_dph_total = ?,
                    korektury = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            ''', (
                data.get('ico'),
                data.get('dic'),
                data.get('ic_dph'),
                data.get('supplier_name'),
                data.get('iban'),
                data.get('invoice_number'),
                data.get('variabilny_symbol'),
                data.get('datum_vyhotovenia'),
                data.get('datum_splatnosti'),
                data.get('datum_dodania'),
                data.get('suma_bez_dph'),
                data.get('suma_s_dph'),
                data.get('suma_dph_total'),
                json.dumps(changed_fields, ensure_ascii=False) if changed_fields else None,
                faktury_id
            ))

            # Aktualizuj DPH rozpis
            dph_rozpis = data.get('dph_rozpis', {})
            if dph_rozpis:
                # Odstráň staré záznamy
                cursor.execute('DELETE FROM dph_rozpis WHERE faktury_id = ?', (faktury_id,))

                # Konverzia nového object formátu na DB riadky
                # Nový formát: {0: {zaklad_dph: ..., suma_dph: ...}, 5: {...}, ...}
                if isinstance(dph_rozpis, dict):
                    for sadzba, values in dph_rozpis.items():
                        # Vlož len neprázdne riadky (kde je zaklad > 0 alebo suma > 0)
                        zaklad = float(values.get('zaklad_dph', 0))
                        suma = float(values.get('suma_dph', 0))
                        if zaklad > 0 or suma > 0:
                            cursor.execute('''
                                INSERT INTO dph_rozpis (faktury_id, sadzba_dph, zaklad_dph, suma_dph)
                                VALUES (?, ?, ?, ?)
                            ''', (
                                faktury_id,
                                float(sadzba),
                                zaklad,
                                suma
                            ))
                # Backwards compatibility: starý array formát
                elif isinstance(dph_rozpis, list):
                    for item in dph_rozpis:
                        cursor.execute('''
                            INSERT INTO dph_rozpis (faktury_id, sadzba_dph, zaklad_dph, suma_dph)
                            VALUES (?, ?, ?, ?)
                        ''', (
                            faktury_id,
                            item.get('sadzba_dph'),
                            item.get('zaklad_dph'),
                            item.get('suma_dph')
                        ))

            # Zaloguj aktualizáciu
            cursor.execute('''
                INSERT INTO log (faktury_id, typ_akcie, popis, details, operator)
                VALUES (?, ?, ?, ?, ?)
            ''', (
                faktury_id,
                'aktualizacia',
                'Manuálna úprava údajov faktúry',
                json.dumps({
                    'changed_fields': changed_fields,
                    'fields_count': len(changed_fields),
                    'timestamp': datetime.now().isoformat()
                }, ensure_ascii=False),
                operator
            ))

            conn.commit()
            conn.close()

            return jsonify({
                'status': 'success',
                'faktury_id': faktury_id,
                'changed_fields': changed_fields,
                'changes_count': len(changed_fields),
                'message': f'Údaje uložené. Zaznamenané {len(changed_fields)} zmeny pre ML trénovanie.' if changed_fields else 'Údaje uložené.'
            }), 200

        except Exception as e:
            return jsonify({'status': 'error', 'message': f'Chyba pri aktualizácii: {str(e)}'}), 500

    @app.route('/api/faktury/<int:faktury_id>/file', methods=['GET'])
    def get_faktury_file(faktury_id):
        """
        Vráti súbor faktúry (PDF alebo obrázok).
        """
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute('SELECT file_name, file_path FROM faktury WHERE id = ?', (faktury_id,))
            faktury = cursor.fetchone()
            conn.close()

            if not faktury:
                return jsonify({'status': 'error', 'message': 'Faktúra nenájdená'}), 404

            upload_folder = os.getenv('UPLOAD_FOLDER', '/home/posam/faktury-app/backend/uploads')
            file_path = os.path.join(upload_folder, faktury['file_name'])

            if not os.path.exists(file_path):
                return jsonify({'status': 'error', 'message': 'Súbor neexistuje'}), 404

            return send_file(file_path)
        except Exception as e:
            return jsonify({'status': 'error', 'message': str(e)}), 500

    @app.route('/api/faktury/<int:faktury_id>/pages', methods=['GET'])
    def get_faktury_pages(faktury_id):
        """
        Vráti thumbnails všetkých stránok PDF ako base64 obrázky.

        Response:
        {
            "pages": [
                {
                    "page_number": 1,
                    "thumbnail": "base64_encoded_image"
                },
                ...
            ],
            "total_pages": 5
        }
        """
        try:
            import base64
            from io import BytesIO
            from pdf2image import convert_from_path

            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute('SELECT file_name FROM faktury WHERE id = ?', (faktury_id,))
            faktury = cursor.fetchone()
            conn.close()

            if not faktury:
                return jsonify({'status': 'error', 'message': 'Faktúra nenájdená'}), 404

            upload_folder = os.getenv('UPLOAD_FOLDER', '/home/posam/faktury-app/backend/uploads')
            file_path = os.path.join(upload_folder, faktury['file_name'])

            if not os.path.exists(file_path):
                return jsonify({'status': 'error', 'message': 'Súbor neexistuje'}), 404

            # Konvertuj PDF stránky na obrázky (thumbnails 200px wide)
            images = convert_from_path(file_path, dpi=50, size=(200, None))

            pages = []
            for i, img in enumerate(images, 1):
                # Konvertuj obrázok na base64
                buffered = BytesIO()
                img.save(buffered, format="PNG")
                img_str = base64.b64encode(buffered.getvalue()).decode()

                pages.append({
                    'page_number': i,
                    'thumbnail': f'data:image/png;base64,{img_str}'
                })

            return jsonify({
                'status': 'success',
                'pages': pages,
                'total_pages': len(pages)
            }), 200

        except Exception as e:
            return jsonify({'status': 'error', 'message': f'Chyba pri generovaní náhľadov: {str(e)}'}), 500

    @app.route('/api/faktury/<int:faktury_id>/reorder', methods=['POST'])
    def reorder_faktury_pages(faktury_id):
        """
        Prepíše existujúci PDF súbor s novým poradím stránok.

        Request body:
        {
            "page_order": [5, 1, 2, 3, 4]  // nové poradie stránok (1-indexed)
        }

        DÔLEŽITÉ: Prepíše originálny PDF súbor!
        """
        try:
            from PyPDF2 import PdfReader, PdfWriter
            import shutil
            from datetime import datetime

            data = request.json
            page_order = data.get('page_order')

            if not page_order or not isinstance(page_order, list):
                return jsonify({'status': 'error', 'message': 'Chýba pole page_order'}), 400

            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute('SELECT file_name FROM faktury WHERE id = ?', (faktury_id,))
            faktury = cursor.fetchone()

            if not faktury:
                conn.close()
                return jsonify({'status': 'error', 'message': 'Faktúra nenájdená'}), 404

            upload_folder = os.getenv('UPLOAD_FOLDER', '/home/posam/faktury-app/backend/uploads')
            file_path = os.path.join(upload_folder, faktury['file_name'])

            if not os.path.exists(file_path):
                conn.close()
                return jsonify({'status': 'error', 'message': 'Súbor neexistuje'}), 404

            # Vytvor zálohu originálneho súboru
            backup_path = f"{file_path}.backup.{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            shutil.copy2(file_path, backup_path)

            # Načítaj PDF
            reader = PdfReader(file_path)
            writer = PdfWriter()

            # Validácia page_order
            if len(page_order) != len(reader.pages):
                conn.close()
                return jsonify({
                    'status': 'error',
                    'message': f'Nesprávny počet stránok. PDF má {len(reader.pages)} stránok, ale dostali sme {len(page_order)}'
                }), 400

            # Skontroluj, či sú všetky čísla stránok validné (1-indexed)
            for page_num in page_order:
                if page_num < 1 or page_num > len(reader.pages):
                    conn.close()
                    return jsonify({
                        'status': 'error',
                        'message': f'Neplatné číslo stránky: {page_num}'
                    }), 400

            # Pridaj stránky v novom poradí (konvertuj z 1-indexed na 0-indexed)
            # Normalizuj rotáciu každej strany na 0° aby boli všetky rovnako
            for page_num in page_order:
                page = reader.pages[page_num - 1]
                # Odstráň rotáciu zo strany (ak existuje)
                if '/Rotate' in page:
                    del page['/Rotate']
                writer.add_page(page)

            # Prepíš originálny PDF
            with open(file_path, 'wb') as output_file:
                writer.write(output_file)

            # Zaloguj akciu
            cursor.execute('''
                INSERT INTO log (faktury_id, typ_akcie, popis, details, operator)
                VALUES (?, ?, ?, ?, ?)
            ''', (
                faktury_id,
                'reorder_pages',
                'Reorganizácia stránok PDF',
                f'{{"page_order": {page_order}, "backup_file": "{os.path.basename(backup_path)}"}}',
                'user'
            ))

            conn.commit()
            conn.close()

            return jsonify({
                'status': 'success',
                'message': 'PDF reorganizované',
                'page_order': page_order,
                'backup_file': os.path.basename(backup_path)
            }), 200

        except Exception as e:
            return jsonify({'status': 'error', 'message': f'Chyba pri reorganizácii: {str(e)}'}), 500
