"""
API routes pre nastavenia aplikácie.
"""

from flask import request, jsonify
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from db.models import get_db_connection


def register_settings_routes(app):
    """Registruje API endpoints pre nastavenia."""

    @app.route('/api/settings/company', methods=['GET'])
    def get_company_settings():
        """
        Získa nastavenia vlastnej firmy.

        Response:
        {
            "status": "success",
            "data": {
                "id": 1,
                "company_name": "PosAm, spol. s r.o.",
                "ico": "31365078",
                "dic": "2020315440",
                "ic_dph": "SK2020315440",
                "address": "Pribinova 40, 811 09 Bratislava"
            }
        }
        """
        try:
            conn = get_db_connection()
            cursor = conn.cursor()

            # Získaj prvý (a jediný) záznam nastavení
            cursor.execute('SELECT * FROM company_settings WHERE id = 1')
            settings = cursor.fetchone()
            conn.close()

            if not settings:
                return jsonify({
                    'status': 'error',
                    'message': 'Nastavenia firmy neexistujú'
                }), 404

            return jsonify({
                'status': 'success',
                'data': dict(settings)
            }), 200

        except Exception as e:
            return jsonify({
                'status': 'error',
                'message': f'Chyba pri získavaní nastavení: {str(e)}'
            }), 500

    @app.route('/api/settings/company', methods=['POST'])
    def update_company_settings():
        """
        Aktualizuje nastavenia vlastnej firmy.

        Request body:
        {
            "company_name": "PosAm, spol. s r.o.",
            "ico": "31365078",
            "dic": "2020315440",
            "ic_dph": "SK2020315440",
            "address": "Pribinova 40, 811 09 Bratislava"
        }

        Response:
        {
            "status": "success",
            "message": "Nastavenia úspešne uložené"
        }
        """
        try:
            data = request.json

            if not data:
                return jsonify({
                    'status': 'error',
                    'message': 'Chýbajúce dáta'
                }), 400

            conn = get_db_connection()
            cursor = conn.cursor()

            # Aktualizuj nastavenia (vždy id = 1)
            cursor.execute('''
                UPDATE company_settings
                SET company_name = ?,
                    ico = ?,
                    dic = ?,
                    ic_dph = ?,
                    address = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = 1
            ''', (
                data.get('company_name', ''),
                data.get('ico', ''),
                data.get('dic', ''),
                data.get('ic_dph', ''),
                data.get('address', '')
            ))

            conn.commit()
            conn.close()

            return jsonify({
                'status': 'success',
                'message': 'Nastavenia úspešne uložené'
            }), 200

        except Exception as e:
            return jsonify({
                'status': 'error',
                'message': f'Chyba pri ukladaní nastavení: {str(e)}'
            }), 500
