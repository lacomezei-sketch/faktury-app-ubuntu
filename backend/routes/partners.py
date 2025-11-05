from flask import request, jsonify
from db.models import get_db_connection
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from services.oracle_service import search_by_name, lookup_by_ico, lookup_by_dic, lookup_by_ic_dph

def register_partners_routes(app):
    
    @app.route('/api/partners', methods=['GET'])
    def get_partners():
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM partners')
            partners = [dict(row) for row in cursor.fetchall()]
            conn.close()
            return jsonify({'partners': partners, 'total': len(partners)})
        except Exception as e:
            return jsonify({'status': 'error', 'message': str(e)}), 500
    
    @app.route('/api/partners/import', methods=['POST'])
    def import_partners():
        try:
            if 'file' not in request.files:
                return jsonify({'status': 'error', 'message': 'No file'}), 400
            
            file = request.files['file']
            conn = get_db_connection()
            cursor = conn.cursor()
            
            imported = 0
            for line in file.stream.read().decode('utf-8').split('\n')[1:]:
                if not line.strip():
                    continue
                try:
                    parts = line.split(',')
                    oracle_id, ico, dic, ic_dph, name = parts[0], parts[1], parts[2], parts[3], parts[4]
                    cursor.execute('INSERT INTO partners (oracle_id, ico, dic, ic_dph, name) VALUES (?, ?, ?, ?, ?)', 
                                 (oracle_id, ico, dic, ic_dph, name))
                    imported += 1
                except:
                    pass
            
            conn.commit()
            conn.close()
            return jsonify({'status': 'success', 'imported': imported})
        except Exception as e:
            return jsonify({'status': 'error', 'message': str(e)}), 500

    @app.route('/api/partners/search', methods=['POST'])
    def search_partners():
        """
        Vyhľadávanie partnerov v Oracle ERP.

        Podporuje vyhľadávanie podľa:
        - IČO (presné)
        - DIČ (presné)
        - IČ DPH (presné)
        - Názov (fuzzy search, bez diakritiky, max 10 výsledkov)

        Request body:
        {
            "field": "ico" | "dic" | "ic_dph" | "name",
            "text": "hodnota na vyhľadanie"
        }

        Response:
        {
            "status": "success",
            "results": [
                {
                    "oracle_id": "28609",
                    "name": "A & A Szabó s.r.o.",
                    "ico": "35950544",
                    "dic": "2022044431",
                    "ic_dph": "SK2022044431",
                    ...
                }
            ],
            "count": 1,
            "truncated": false
        }
        """
        try:
            data = request.json
            search_field = data.get('field', 'name')
            search_text = data.get('text', '').strip()

            if not search_text:
                return jsonify({
                    'status': 'error',
                    'message': 'Prázdny vyhľadávací text'
                }), 400

            results = []

            if search_field == 'name':
                # Fuzzy search podľa názvu (max 10 výsledkov)
                results = search_by_name(search_text, limit=10)
            elif search_field == 'ico':
                # Presné vyhľadávanie podľa IČO
                partner = lookup_by_ico(search_text)
                if partner:
                    results = [partner]
            elif search_field == 'dic':
                # Presné vyhľadávanie podľa DIČ
                partner = lookup_by_dic(search_text)
                if partner:
                    results = [partner]
            elif search_field == 'ic_dph':
                # Presné vyhľadávanie podľa IČ DPH
                partner = lookup_by_ic_dph(search_text)
                if partner:
                    results = [partner]
            else:
                return jsonify({
                    'status': 'error',
                    'message': f'Neplatné pole: {search_field}'
                }), 400

            return jsonify({
                'status': 'success',
                'results': results,
                'count': len(results),
                'truncated': len(results) >= 10,
                'search_field': search_field,
                'search_text': search_text
            }), 200

        except Exception as e:
            return jsonify({
                'status': 'error',
                'message': f'Chyba pri vyhľadávaní: {str(e)}'
            }), 500
