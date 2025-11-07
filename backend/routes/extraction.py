from flask import request, jsonify
import os
import sys
import json
import re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from db.models import get_db_connection
from extraction.extractor import extract_invoice_data, save_extracted_data_to_db, get_faktury_by_id
from extraction.tesseract_handler import extract_text_from_pdf_region
from extraction.context_validator import validate_extracted_field


def normalize_number(text):
    """
    Normalizuje číslo z rôznych formátov na float.
    Podporuje:
    - Slovenský formát: "1 950,00" (medzera = tisíce, čiarka = desatinná)
    - Anglický formát: "1,950.00" (čiarka = tisíce, bodka = desatinná)
    - Čistý formát: "1950.00"

    Returns:
        float: Normalizovaná číselná hodnota
    """
    if not text:
        return 0.0

    # Konvertuj na string a odstráň whitespace na začiatku/konci
    text = str(text).strip()

    # Odstráň všetky medzery (slovenský oddeľovač tisícok)
    text = text.replace(' ', '')

    # Zisti, či používa čiarku alebo bodku ako desatinný oddeľovač
    # Ak je posledná čiarka/bodka až pri posledných 1-2 znakoch, je to desatinný oddeľovač
    # Ak je čiarka následovaná 3 číslicami a ďalšou čiarkou/bodkou, je to oddeľovač tisícok

    # Detekcia: Ak má čiarku A bodku, tak bodka je desatinná (anglický formát)
    if ',' in text and '.' in text:
        # Anglický formát: 1,950.00
        text = text.replace(',', '')  # Odstráň oddeľovače tisícok
    # Ak má len čiarku, pravdepodobne slovenský formát
    elif ',' in text:
        # Skontroluj, či je to desatinná čiarka (1 950,00) alebo oddeľovač tisícok (1,950)
        comma_pos = text.rfind(',')
        # Ak sú za čiarkou 2 znaky alebo menej, je to desatinná čiarka
        if len(text) - comma_pos - 1 <= 2:
            text = text.replace(',', '.')  # Slovenský formát
        else:
            # Možno viacero čiarok - odstráň všetky okrem poslednej
            parts = text.split(',')
            if len(parts[-1]) <= 2:
                text = ''.join(parts[:-1]) + '.' + parts[-1]
            else:
                text = text.replace(',', '')

    # Odstráň všetky non-numeric znaky okrem bodky a mínusu
    text = re.sub(r'[^\d.\-]', '', text)

    try:
        return float(text)
    except ValueError:
        print(f"[WARNING] Nepodarilo sa konvertovať '{text}' na float, vraciam 0.0")
        return 0.0


def register_extraction_routes(app):

    @app.route('/api/extract', methods=['POST'])
    def extract():
        """
        Extrahuje údaje z faktúry.

        Request body:
        {
            "faktury_id": 123
        }

        Response:
        {
            "status": "success",
            "data": { ... extrahované údaje ... },
            "confidence": 0.95,
            "partner_found": true,
            "partner_id": 5,
            "errors": [],
            "extraction_method": "pdfplumber",
            "extraction_time_ms": 2340
        }
        """
        try:
            data = request.json
            faktury_id = data.get('faktury_id')

            if not faktury_id:
                return jsonify({
                    'status': 'error',
                    'message': 'Chýba faktury_id'
                }), 400

            # Získaj faktúru z databázy
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM faktury WHERE id = ?', (faktury_id,))
            faktury = cursor.fetchone()
            conn.close()

            if not faktury:
                return jsonify({
                    'status': 'error',
                    'message': f'Faktúra s ID {faktury_id} nenájdená'
                }), 404

            # Získaj cestu k súboru
            upload_folder = os.getenv('UPLOAD_FOLDER', '/home/posam/faktury-app/backend/uploads')
            file_path = os.path.join(upload_folder, faktury['file_name'])

            if not os.path.exists(file_path):
                return jsonify({
                    'status': 'error',
                    'message': f'Súbor nenájdený: {file_path}'
                }), 404

            # Extrahuj údaje
            extracted_data = extract_invoice_data(file_path)

            # Debug logging
            print(f"[DEBUG] Extraction result status: {extracted_data.get('status')}")
            print(f"[DEBUG] Extraction data keys: {extracted_data.keys()}")
            if 'data' in extracted_data:
                print(f"[DEBUG] Data content: {extracted_data['data']}")

            if extracted_data['status'] != 'success':
                print(f"[DEBUG] Extraction failed: {extracted_data.get('message')}")
                return jsonify(extracted_data), 400

            # Ulož do databázy
            saved = save_extracted_data_to_db(faktury_id, extracted_data)
            print(f"[DEBUG] Data saved to DB: {saved}")

            if not saved:
                return jsonify({
                    'status': 'error',
                    'message': 'Nepodarilo sa uložiť údaje do databázy'
                }), 500

            # Odstráň raw_text z response (pre menšiu veľkosť)
            if 'raw_text' in extracted_data:
                del extracted_data['raw_text']

            return jsonify(extracted_data), 200

        except Exception as e:
            return jsonify({
                'status': 'error',
                'message': f'Chyba pri extrahovaní: {str(e)}'
            }), 500


    @app.route('/api/faktury/<int:faktury_id>', methods=['GET'])
    def get_faktury_detail(faktury_id):
        """
        Získa detail faktúry vrátane DPH rozpisu.

        Response:
        {
            "id": 123,
            "file_name": "faktura.pdf",
            "invoice_number": "241700",
            "partner_id": 5,
            "datum_vyhotovenia": "2024-11-22",
            "suma_s_dph": 330.00,
            "dph_rozpis": [
                {
                    "id": 1,
                    "faktury_id": 123,
                    "sadzba_dph": 20.00,
                    "zaklad_dph": 275.00,
                    "suma_dph": 55.00
                }
            ],
            ...
        }
        """
        try:
            faktury = get_faktury_by_id(faktury_id)

            if not faktury:
                return jsonify({
                    'status': 'error',
                    'message': f'Faktúra s ID {faktury_id} nenájdená'
                }), 404

            return jsonify(faktury), 200

        except Exception as e:
            return jsonify({
                'status': 'error',
                'message': f'Chyba: {str(e)}'
            }), 500


    @app.route('/api/faktury/<int:faktury_id>/ocr-region', methods=['POST'])
    def ocr_region(faktury_id):
        """
        Extrahuje text z označenej oblasti PDF faktúry pomocou OCR.

        Request body:
        {
            "page": 1,
            "x": 10.5,
            "y": 20.3,
            "width": 30.0,
            "height": 5.0,
            "field_name": "ico"  // voliteľné, názov poľa pre uloženie pozície
        }

        Response:
        {
            "status": "success",
            "text": "46576371",
            "region": {
                "page": 1,
                "x": 10.5,
                "y": 20.3,
                "width": 30.0,
                "height": 5.0
            }
        }
        """
        try:
            data = request.json

            # Validácia vstupných údajov
            required_fields = ['page', 'x', 'y', 'width', 'height']
            for field in required_fields:
                if field not in data:
                    return jsonify({
                        'status': 'error',
                        'message': f'Chýba povinné pole: {field}'
                    }), 400

            # Získaj faktúru z databázy
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM faktury WHERE id = ?', (faktury_id,))
            faktury = cursor.fetchone()

            if not faktury:
                conn.close()
                return jsonify({
                    'status': 'error',
                    'message': f'Faktúra s ID {faktury_id} nenájdená'
                }), 404

            # Získaj cestu k súboru
            upload_folder = os.getenv('UPLOAD_FOLDER', '/home/posam/faktury-app/backend/uploads')
            file_path = os.path.join(upload_folder, faktury['file_name'])

            if not os.path.exists(file_path):
                conn.close()
                return jsonify({
                    'status': 'error',
                    'message': f'Súbor nenájdený: {file_path}'
                }), 404

            # Extrahuj text z oblasti
            field_name = data.get('field_name', None)
            result = extract_text_from_pdf_region(
                file_path,
                int(data['page']),
                float(data['x']),
                float(data['y']),
                float(data['width']),
                float(data['height']),
                field_name=field_name
            )

            # Ak bolo zadané pole, ulož pozíciu do databázy
            if 'field_name' in data and result['status'] == 'success':
                field_name = data['field_name']
                extracted_value = result.get('text', '')

                # Načítaj existujúce pozície pre faktúru
                field_positions = {}
                if faktury['field_positions']:
                    try:
                        field_positions = json.loads(faktury['field_positions'])
                    except:
                        field_positions = {}

                # Ulož novú pozíciu
                field_positions[field_name] = result['region']

                # Ulož do faktury
                cursor.execute(
                    'UPDATE faktury SET field_positions = ? WHERE id = ?',
                    (json.dumps(field_positions), faktury_id)
                )
                conn.commit()

                # DÔLEŽITÉ: Ak je pole identifikačné (ico, dic, ic_dph), znovu vyhľadaj partnera v Oracle
                oracle_id = faktury['partner_id']  # Aktuálny partner_id (môže byť nesprávny)

                if field_name in ['ico', 'dic', 'ic_dph'] and extracted_value:
                    from services.oracle_service import lookup_by_any_identifier

                    # Vytvor slovník pre lookup - použi extrahovanú hodnotu pre aktuálne pole
                    lookup_params = {
                        'ico': faktury['ico'],
                        'dic': faktury['dic'],
                        'ic_dph': faktury['ic_dph']
                    }
                    # Aktualizuj s novou hodnotou
                    lookup_params[field_name] = extracted_value

                    # Vyhľadaj partnera v Oracle
                    partner = lookup_by_any_identifier(
                        ico=lookup_params['ico'],
                        dic=lookup_params['dic'],
                        ic_dph=lookup_params['ic_dph'],
                        name=None
                    )

                    if partner:
                        # Partner nájdený - aktualizuj údaje vo faktúre
                        oracle_id = partner['oracle_id']
                        cursor.execute('''
                            UPDATE faktury
                            SET partner_id = ?, supplier_name = ?, ico = ?, dic = ?, ic_dph = ?, iban = ?
                            WHERE id = ?
                        ''', (
                            partner['oracle_id'],
                            partner['name'],
                            partner['ico'],
                            partner['dic'],
                            partner['ic_dph'],
                            partner.get('iban'),
                            faktury_id
                        ))
                        conn.commit()

                        result['partner_updated'] = True
                        result['partner_name'] = partner['name']
                        result['partner_oracle_id'] = oracle_id
                    else:
                        # Partner nenájdený - nastav partner_id na NULL
                        oracle_id = None
                        cursor.execute('''
                            UPDATE faktury
                            SET partner_id = NULL
                            WHERE id = ?
                        ''', (faktury_id,))
                        conn.commit()

                        result['partner_updated'] = False
                        result['warning'] = 'Partner nenájdený v Oracle - šablóna sa neuloží'

                # NOVÉ: Ulož šablónu aj do partnera (ak existuje)
                # Teraz používame aktualizované oracle_id

                # Ak máme oracle_id, ulož šablónu do partnera
                if oracle_id:
                    # Skontroluj, či záznam partnera existuje v tabuľke partners
                    cursor.execute('SELECT id, field_positions FROM partners WHERE oracle_id = ?', (oracle_id,))
                    partner_row = cursor.fetchone()

                    partner_positions = {}

                    if partner_row:
                        # Partner existuje - načítaj existujúce pozície
                        if partner_row['field_positions']:
                            try:
                                partner_positions = json.loads(partner_row['field_positions'])
                            except:
                                partner_positions = {}

                        # Aktualizuj pozíciu
                        partner_positions[field_name] = result['region']

                        # Ulož do partnera
                        cursor.execute(
                            'UPDATE partners SET field_positions = ?, last_updated = CURRENT_TIMESTAMP WHERE oracle_id = ?',
                            (json.dumps(partner_positions), oracle_id)
                        )
                    else:
                        # Partner neexistuje - vytvor nový záznam
                        partner_positions[field_name] = result['region']

                        cursor.execute('''
                            INSERT INTO partners (oracle_id, field_positions)
                            VALUES (?, ?)
                        ''', (oracle_id, json.dumps(partner_positions)))

                    conn.commit()

                    # Pridaj info do response
                    result['template_saved'] = True
                    result['partner_oracle_id'] = oracle_id

            conn.close()

            return jsonify(result), 200 if result['status'] == 'success' else 400

        except Exception as e:
            return jsonify({
                'status': 'error',
                'message': f'Chyba pri OCR oblasti: {str(e)}'
            }), 500


    @app.route('/api/faktury/<int:faktury_id>/field-positions', methods=['GET'])
    def get_field_positions(faktury_id):
        """
        Získa uložené pozície polí pre faktúru.

        Response:
        {
            "status": "success",
            "field_positions": {
                "ico": {"page": 1, "x": 10.5, "y": 20.3, "width": 30.0, "height": 5.0},
                "invoice_number": {"page": 1, "x": 50.0, "y": 15.0, "width": 25.0, "height": 4.0}
            }
        }
        """
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute('SELECT field_positions FROM faktury WHERE id = ?', (faktury_id,))
            result = cursor.fetchone()
            conn.close()

            if not result:
                return jsonify({
                    'status': 'error',
                    'message': f'Faktúra s ID {faktury_id} nenájdená'
                }), 404

            field_positions = {}
            if result['field_positions']:
                try:
                    field_positions = json.loads(result['field_positions'])
                except:
                    field_positions = {}

            return jsonify({
                'status': 'success',
                'field_positions': field_positions
            }), 200

        except Exception as e:
            return jsonify({
                'status': 'error',
                'message': f'Chyba: {str(e)}'
            }), 500


    @app.route('/api/faktury/<int:faktury_id>/apply-template', methods=['POST'])
    def apply_template(faktury_id):
        """
        Automaticky aplikuje šablónu od partnera na faktúru.

        Proces:
        1. Nájde partnera faktúry (podľa partner_id alebo IČO)
        2. Načíta field_positions z partnera
        3. Pre každú pozíciu spustí OCR extrakciu
        4. Uloží extrahované údaje do faktúry

        Response:
        {
            "status": "success",
            "extracted_fields": {
                "ico": "52664058",
                "dic": "2121106768",
                ...
            },
            "partner_id": 5,
            "partner_name": "HKK MOTO s.r.o.",
            "fields_count": 4
        }
        """
        try:
            conn = get_db_connection()
            cursor = conn.cursor()

            # Získaj faktúru
            cursor.execute('SELECT * FROM faktury WHERE id = ?', (faktury_id,))
            faktury = cursor.fetchone()

            if not faktury:
                conn.close()
                return jsonify({
                    'status': 'error',
                    'message': f'Faktúra s ID {faktury_id} nenájdená'
                }), 404

            # Nájdi partnera - partner_id v faktúre je Oracle ID
            oracle_id = faktury['partner_id']

            # Ak faktúra nemá partner_id, error
            if not oracle_id:
                conn.close()
                return jsonify({
                    'status': 'error',
                    'message': 'Partner nenájdený. Najprv musíš označiť polia manuálne.',
                    'template_available': False
                }), 404

            # Načítaj šablónu partnera + názov z oracle_partners
            cursor.execute('''
                SELECT p.field_positions, op.name
                FROM partners p
                LEFT JOIN oracle_partners op ON p.oracle_id = op.oracle_id
                WHERE p.oracle_id = ?
            ''', (oracle_id,))
            partner = cursor.fetchone()

            if not partner or not partner['field_positions']:
                # Získaj názov partnera z oracle_partners pre chybovú hlášku
                cursor.execute('SELECT name FROM oracle_partners WHERE oracle_id = ?', (oracle_id,))
                partner_name_row = cursor.fetchone()
                partner_name = partner_name_row['name'] if partner_name_row else 'neznámy'

                conn.close()
                return jsonify({
                    'status': 'error',
                    'message': f'Partner {partner_name} nemá uloženú šablónu. Najprv musíš označiť polia manuálne.',
                    'template_available': False
                }), 404

            # Parsuj šablónu
            try:
                template = json.loads(partner['field_positions'])
            except:
                conn.close()
                return jsonify({
                    'status': 'error',
                    'message': 'Chyba pri načítaní šablóny'
                }), 500

            # Získaj cestu k PDF súboru
            upload_folder = os.getenv('UPLOAD_FOLDER', '/home/posam/faktury-app/backend/uploads')
            file_path = os.path.join(upload_folder, faktury['file_name'])

            if not os.path.exists(file_path):
                conn.close()
                return jsonify({
                    'status': 'error',
                    'message': f'Súbor nenájdený: {file_path}'
                }), 404

            # Extrahuj údaje pre každé pole v šablóne
            extracted_fields = {}
            errors = []
            warnings = []

            # Získaj VŠETKY údaje partnera pre validáciu (z oracle_partners)
            cursor.execute('SELECT ico, dic, ic_dph, name FROM oracle_partners WHERE oracle_id = ?', (oracle_id,))
            partner_data_row = cursor.fetchone()
            expected_partner_data = {
                'ico': partner_data_row['ico'] if partner_data_row else None,
                'dic': partner_data_row['dic'] if partner_data_row else None,
                'ic_dph': partner_data_row['ic_dph'] if partner_data_row else None,
                'name': partner_data_row['name'] if partner_data_row else None
            }

            for field_name, position in template.items():
                try:
                    result = extract_text_from_pdf_region(
                        file_path,
                        int(position['page']),
                        float(position['x']),
                        float(position['y']),
                        float(position['width']),
                        float(position['height']),
                        field_name=field_name
                    )

                    if result['status'] == 'success':
                        extracted_value = result['text']

                        # VALIDÁCIA: Skontroluj, či extrahované údaje patria tomuto partnerovi
                        validation = validate_extracted_field(
                            field_name,
                            extracted_value,
                            file_path,
                            int(position['page']),
                            float(position['x']),
                            float(position['y']),
                            float(position['width']),
                            float(position['height']),
                            expected_partner_data  # Pošli VŠETKY údaje partnera
                        )

                        # Ak validácia zlyhala, pridaj varovanie a preskočí pole
                        if not validation['is_valid']:
                            warning_msg = f"⚠️ {field_name}: {validation['warning']}"
                            warnings.append(warning_msg)
                            errors.append(f"{field_name}: Validácia zlyhala - {validation['warning']}")
                            continue  # Neukládaj toto pole

                        # Ak je nízka dôveryhodnosť, pridaj varovanie ale ulož hodnotu
                        if validation['confidence'] < 0.7:
                            warnings.append(f"⚠️ {field_name}: Nízka dôveryhodnosť ({validation['confidence']:.0%}) - skontroluj manuálne")

                        extracted_fields[field_name] = extracted_value
                    else:
                        errors.append(f"{field_name}: {result.get('message', 'OCR zlyhalo')}")

                except Exception as e:
                    errors.append(f"{field_name}: {str(e)}")

            # Ulož extrahované údaje do faktúry
            update_fields = []
            update_values = []
            dph_fields = {}  # Slovník pre DPH polia: {rate: {zaklad_dph: ..., suma_dph: ...}}

            field_mapping = {
                'ico': 'ico',
                'dic': 'dic',
                'ic_dph': 'ic_dph',
                'supplier_name': 'supplier_name',
                'iban': 'iban',
                'invoice_number': 'invoice_number',
                'variabilny_symbol': 'variabilny_symbol',
                'datum_vyhotovenia': 'datum_vyhotovenia',
                'datum_splatnosti': 'datum_splatnosti',
                'datum_dodania': 'datum_dodania'
            }

            for field_name, db_column in field_mapping.items():
                if field_name in extracted_fields:
                    update_fields.append(f"{db_column} = ?")
                    update_values.append(extracted_fields[field_name])

            # Spracovanie DPH polí (formát: dph_19_zaklad alebo dph_19_suma)
            for field_name in extracted_fields.keys():
                if field_name.startswith('dph_'):
                    parts = field_name.split('_')
                    if len(parts) == 3:
                        rate = int(parts[1])  # 19
                        field_type = parts[2]  # 'zaklad' alebo 'suma'
                        value = normalize_number(extracted_fields[field_name])

                        if rate not in dph_fields:
                            dph_fields[rate] = {'zaklad_dph': 0, 'suma_dph': 0}

                        if field_type == 'zaklad':
                            dph_fields[rate]['zaklad_dph'] = value
                        elif field_type == 'suma':
                            dph_fields[rate]['suma_dph'] = value

            if update_fields:
                update_values.append(faktury_id)
                cursor.execute(
                    f"UPDATE faktury SET {', '.join(update_fields)} WHERE id = ?",
                    update_values
                )
                conn.commit()

            # Ulož DPH rozpis do databázy
            if dph_fields:
                # Zmaž existujúce DPH rozpis pre túto faktúru
                cursor.execute('DELETE FROM dph_rozpis WHERE faktury_id = ?', (faktury_id,))

                # Vlož nové hodnoty
                for rate, values in dph_fields.items():
                    if values['zaklad_dph'] > 0 or values['suma_dph'] > 0:
                        cursor.execute('''
                            INSERT INTO dph_rozpis (faktury_id, sadzba_dph, zaklad_dph, suma_dph)
                            VALUES (?, ?, ?, ?)
                        ''', (faktury_id, rate, values['zaklad_dph'], values['suma_dph']))

                conn.commit()

            conn.close()

            return jsonify({
                'status': 'success',
                'extracted_fields': extracted_fields,
                'partner_id': oracle_id,
                'partner_name': partner['name'],
                'fields_count': len(extracted_fields),
                'errors': errors if errors else None,
                'warnings': warnings if warnings else None
            }), 200

        except Exception as e:
            return jsonify({
                'status': 'error',
                'message': f'Chyba pri aplikovaní šablóny: {str(e)}'
            }), 500


