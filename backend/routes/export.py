from flask import request, jsonify
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from db.models import get_db_connection
import json


def register_export_routes(app):

    @app.route('/api/export', methods=['GET'])
    def export_faktury():
        """
        Exportuje faktúru do JSON formátu.

        Query params:
        - faktury_id: ID faktúry
        - format: 'json' (default)

        Response:
        {
            "faktury": {
                "id": 123,
                "invoice_number": "241700",
                "supplier": {
                    "ico": "46576371",
                    "dic": "2023501689",
                    "ic_dph": "SK2023501689",
                    "name": "123 preklady.eu"
                },
                "dates": {
                    "issued": "2024-11-22",
                    "due": "2024-12-02",
                    "delivery": "2024-11-15"
                },
                "amounts": {
                    "without_vat": 275.00,
                    "with_vat": 330.00,
                    "vat_total": 55.00
                },
                "vat_breakdown": [
                    {
                        "rate": 20.00,
                        "base": 275.00,
                        "amount": 55.00
                    }
                ]
            }
        }
        """
        try:
            faktury_id = request.args.get('faktury_id', type=int)
            export_format = request.args.get('format', 'json')

            if not faktury_id:
                return jsonify({
                    'status': 'error',
                    'message': 'Chýba faktury_id parameter'
                }), 400

            # Získaj faktúru z databázy
            conn = get_db_connection()
            cursor = conn.cursor()

            cursor.execute('''
                SELECT f.*, p.ico, p.dic, p.ic_dph, p.name as partner_name
                FROM faktury f
                LEFT JOIN partners p ON f.partner_id = p.id
                WHERE f.id = ?
            ''', (faktury_id,))

            faktury = cursor.fetchone()

            if not faktury:
                conn.close()
                return jsonify({
                    'status': 'error',
                    'message': f'Faktúra s ID {faktury_id} nenájdená'
                }), 404

            # Získaj DPH rozpis
            cursor.execute('SELECT * FROM dph_rozpis WHERE faktury_id = ?', (faktury_id,))
            dph_rozpis_rows = cursor.fetchall()

            conn.close()

            # Priprav export data
            export_data = {
                'faktury': {
                    'id': faktury['id'],
                    'invoice_number': faktury['invoice_number'],
                    'supplier': {
                        'ico': faktury['ico'],
                        'dic': faktury['dic'],
                        'ic_dph': faktury['ic_dph'],
                        'name': faktury['partner_name']
                    },
                    'dates': {
                        'issued': faktury['datum_vyhotovenia'],
                        'due': faktury['datum_splatnosti'],
                        'delivery': faktury['datum_dodania']
                    },
                    'amounts': {
                        'without_vat': float(faktury['suma_bez_dph']) if faktury['suma_bez_dph'] else None,
                        'with_vat': float(faktury['suma_s_dph']) if faktury['suma_s_dph'] else None,
                        'vat_total': float(faktury['suma_dph_total']) if faktury['suma_dph_total'] else None
                    },
                    'vat_breakdown': [
                        {
                            'rate': float(row['sadzba_dph']) if row['sadzba_dph'] else None,
                            'base': float(row['zaklad_dph']) if row['zaklad_dph'] else None,
                            'amount': float(row['suma_dph']) if row['suma_dph'] else None
                        }
                        for row in dph_rozpis_rows
                    ],
                    'status': faktury['status'],
                    'created_at': faktury['created_at'],
                    'updated_at': faktury['updated_at']
                }
            }

            # Log export akciu
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO log (faktury_id, typ_akcie, popis, details, operator)
                VALUES (?, ?, ?, ?, ?)
            ''', (
                faktury_id,
                'export',
                f'Export faktúry do {export_format}',
                json.dumps({'format': export_format}, ensure_ascii=False),
                'system'
            ))
            conn.commit()
            conn.close()

            return jsonify(export_data), 200

        except Exception as e:
            return jsonify({
                'status': 'error',
                'message': f'Chyba pri exporte: {str(e)}'
            }), 500


    @app.route('/api/export/batch', methods=['POST'])
    def export_batch():
        """
        Exportuje viacero faktúr naraz.

        Request body:
        {
            "faktury_ids": [123, 124, 125],
            "format": "json"
        }

        Response:
        {
            "faktury": [
                { ... faktúra 1 ... },
                { ... faktúra 2 ... },
                { ... faktúra 3 ... }
            ],
            "total": 3
        }
        """
        try:
            data = request.json
            faktury_ids = data.get('faktury_ids', [])
            export_format = data.get('format', 'json')

            if not faktury_ids:
                return jsonify({
                    'status': 'error',
                    'message': 'Chýba faktury_ids parameter'
                }), 400

            conn = get_db_connection()
            cursor = conn.cursor()

            faktury_list = []

            for faktury_id in faktury_ids:
                cursor.execute('''
                    SELECT f.*, p.ico, p.dic, p.ic_dph, p.name as partner_name
                    FROM faktury f
                    LEFT JOIN partners p ON f.partner_id = p.id
                    WHERE f.id = ?
                ''', (faktury_id,))

                faktury = cursor.fetchone()

                if faktury:
                    # Získaj DPH rozpis
                    cursor.execute('SELECT * FROM dph_rozpis WHERE faktury_id = ?', (faktury_id,))
                    dph_rozpis_rows = cursor.fetchall()

                    faktury_data = {
                        'id': faktury['id'],
                        'invoice_number': faktury['invoice_number'],
                        'supplier': {
                            'ico': faktury['ico'],
                            'dic': faktury['dic'],
                            'ic_dph': faktury['ic_dph'],
                            'name': faktury['partner_name']
                        },
                        'dates': {
                            'issued': faktury['datum_vyhotovenia'],
                            'due': faktury['datum_splatnosti'],
                            'delivery': faktury['datum_dodania']
                        },
                        'amounts': {
                            'without_vat': float(faktury['suma_bez_dph']) if faktury['suma_bez_dph'] else None,
                            'with_vat': float(faktury['suma_s_dph']) if faktury['suma_s_dph'] else None,
                            'vat_total': float(faktury['suma_dph_total']) if faktury['suma_dph_total'] else None
                        },
                        'vat_breakdown': [
                            {
                                'rate': float(row['sadzba_dph']) if row['sadzba_dph'] else None,
                                'base': float(row['zaklad_dph']) if row['zaklad_dph'] else None,
                                'amount': float(row['suma_dph']) if row['suma_dph'] else None
                            }
                            for row in dph_rozpis_rows
                        ],
                        'status': faktury['status'],
                        'created_at': faktury['created_at'],
                        'updated_at': faktury['updated_at']
                    }

                    faktury_list.append(faktury_data)

            conn.close()

            return jsonify({
                'faktury': faktury_list,
                'total': len(faktury_list)
            }), 200

        except Exception as e:
            return jsonify({
                'status': 'error',
                'message': f'Chyba pri batch exporte: {str(e)}'
            }), 500
