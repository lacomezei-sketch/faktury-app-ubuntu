from flask import jsonify
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from db.models import get_db_connection
import json
from collections import defaultdict


def register_analytics_routes(app):

    @app.route('/api/analytics/corrections', methods=['GET'])
    def get_corrections_analytics():
        """
        Analyzuje korektúry a vráti štatistiky o najproblematickejších poliach.

        Response:
        {
            "total_corrections": 15,
            "fields_corrected": {
                "ico": {"count": 5, "percentage": 33.3},
                "invoice_number": {"count": 3, "percentage": 20.0},
                ...
            },
            "most_corrected_faktury": [
                {"id": 123, "file_name": "faktura.pdf", "corrections_count": 3},
                ...
            ],
            "correction_timeline": [
                {"date": "2024-11-25", "count": 5},
                ...
            ],
            "field_suggestions": {
                "ico": "Pole IČO je často opravované. Zvážte pridanie nových regex vzorov.",
                ...
            }
        }
        """
        try:
            conn = get_db_connection()
            cursor = conn.cursor()

            # 1. Celkový počet korektúr
            cursor.execute("SELECT COUNT(*) as total FROM log WHERE typ_akcie = 'korektúra'")
            total_corrections = cursor.fetchone()['total']

            # 2. Získaj všetky korektúry s detailami
            cursor.execute('''
                SELECT l.id, l.faktury_id, l.details, l.created_at, f.file_name
                FROM log l
                JOIN faktury f ON l.faktury_id = f.id
                WHERE l.typ_akcie = 'korektúra'
                ORDER BY l.created_at DESC
            ''')
            corrections = cursor.fetchall()

            # 3. Analyzuj, ktoré polia boli najčastejšie menené
            field_corrections = defaultdict(int)
            for correction in corrections:
                try:
                    details = json.loads(correction['details'])
                    # Identifikuj, ktoré polia boli zmenené
                    for field in details.keys():
                        if field not in ['operator', 'dph_rozpis']:
                            field_corrections[field] += 1
                except (json.JSONDecodeError, TypeError):
                    continue

            # Vypočítaj percentá
            fields_corrected = {}
            for field, count in sorted(field_corrections.items(), key=lambda x: x[1], reverse=True):
                fields_corrected[field] = {
                    "count": count,
                    "percentage": round((count / total_corrections * 100), 1) if total_corrections > 0 else 0
                }

            # 4. Faktúry s najviac korektúrami
            cursor.execute('''
                SELECT f.id, f.file_name, COUNT(l.id) as corrections_count
                FROM faktury f
                JOIN log l ON f.id = l.faktury_id
                WHERE l.typ_akcie = 'korektúra'
                GROUP BY f.id
                ORDER BY corrections_count DESC
                LIMIT 10
            ''')
            most_corrected_faktury = [dict(row) for row in cursor.fetchall()]

            # 5. Timeline korektúr (posledných 30 dní)
            cursor.execute('''
                SELECT DATE(created_at) as date, COUNT(*) as count
                FROM log
                WHERE typ_akcie = 'korektúra'
                AND created_at >= datetime('now', '-30 days')
                GROUP BY DATE(created_at)
                ORDER BY date DESC
            ''')
            correction_timeline = [dict(row) for row in cursor.fetchall()]

            # 6. Získaj údaje o extrakcii pre confidence analýzu
            cursor.execute('''
                SELECT AVG(json_extract(extrahove_udaje, '$.confidence')) as avg_confidence
                FROM faktury
                WHERE extrahove_udaje IS NOT NULL
                AND extrahove_udaje != ''
            ''')
            avg_confidence_row = cursor.fetchone()
            avg_confidence = avg_confidence_row['avg_confidence'] if avg_confidence_row else None

            # 7. Generuj suggestions pre problematické polia
            field_suggestions = {}
            threshold = 3  # Ak pole má viac ako 3 korektúry, navrhni zlepšenie

            suggestion_messages = {
                'ico': 'Pole IČO je často opravované. Skontrolujte regex vzor ICO_PATTERN v regex_patterns.py. Možno potrebuje podporu pre rôzne formáty (s medzerami, pomlčkami).',
                'dic': 'DIČ extrakcia má problémy. Overte, že DIC_PATTERN rozpoznáva rôzne formáty DIČ vo faktúrach.',
                'ic_dph': 'IČ DPH nie je správne extrahované. Skontrolujte IC_DPH_PATTERN - možno chýba podpora pre medzery alebo alternatívne formátovanie.',
                'iban': 'IBAN má problémy s extrakciou. IBAN_PATTERN by mal podporovať rôzne krajiny a formáty (s/bez medzier).',
                'invoice_number': 'Číslo faktúry je často nesprávne. Pridajte nové vzory do INVOICE_PATTERNS pre rôzne formáty faktúr.',
                'datum_vyhotovenia': 'Dátum vyhotovenia nie je správny. Skontrolujte DATUM_VYHOTOVENIA_PATTERNS - možno faktúry používajú iný formát dátumu.',
                'datum_splatnosti': 'Dátum splatnosti sa často opravuje. Rozšírte DATUM_SPLATNOSTI_PATTERNS o nové varianty.',
                'datum_dodania': 'Dátum dodania má nízku presnosť. Pridajte podporu pre rôzne označenia dátumu dodania.',
                'suma_bez_dph': 'Suma bez DPH je problematická. SUMA_BEZ_DPH_PATTERNS možno nepodporuje všetky formáty čísel (medzery, bodky, čiarky).',
                'suma_s_dph': 'Suma s DPH má chyby. Rozšírte SUMA_S_DPH_PATTERNS o nové varianty označení celkovej sumy.',
                'supplier_name': 'Názov dodávateľa sa často opravuje. SUPPLIER_NAME_PATTERN by mal podporovať viac variant označení dodávateľa.',
            }

            for field, stats in fields_corrected.items():
                if stats['count'] >= threshold:
                    field_suggestions[field] = {
                        'message': suggestion_messages.get(field, f'Pole "{field}" má vysoký počet korektúr ({stats["count"]}x). Zvážte zlepšenie extrakcie.'),
                        'severity': 'high' if stats['count'] > 5 else 'medium',
                        'count': stats['count']
                    }

            conn.close()

            return jsonify({
                'status': 'success',
                'total_corrections': total_corrections,
                'total_extractions': len(corrections) if corrections else 0,
                'avg_confidence': round(avg_confidence, 2) if avg_confidence else None,
                'fields_corrected': fields_corrected,
                'most_corrected_faktury': most_corrected_faktury,
                'correction_timeline': correction_timeline,
                'field_suggestions': field_suggestions
            }), 200

        except Exception as e:
            return jsonify({
                'status': 'error',
                'message': f'Chyba pri analýze: {str(e)}'
            }), 500


    @app.route('/api/analytics/extraction-stats', methods=['GET'])
    def get_extraction_stats():
        """
        Vráti štatistiky o extrakcii faktúr.

        Response:
        {
            "total_faktury": 50,
            "extracted": 45,
            "not_extracted": 5,
            "avg_extraction_time_ms": 2340,
            "extraction_methods": {
                "pdfplumber": 40,
                "tesseract_ocr": 5
            },
            "confidence_distribution": {
                "high": 30,  # > 0.8
                "medium": 10, # 0.5 - 0.8
                "low": 5      # < 0.5
            }
        }
        """
        try:
            conn = get_db_connection()
            cursor = conn.cursor()

            # Celkový počet faktúr
            cursor.execute("SELECT COUNT(*) as total FROM faktury")
            total_faktury = cursor.fetchone()['total']

            # Počet extrahovaných
            cursor.execute("SELECT COUNT(*) as extracted FROM faktury WHERE extrahove_udaje IS NOT NULL AND extrahove_udaje != ''")
            extracted = cursor.fetchone()['extracted']

            # Priemerný čas extrakcie
            cursor.execute('''
                SELECT AVG(json_extract(extrahove_udaje, '$.extraction_time_ms')) as avg_time
                FROM faktury
                WHERE extrahove_udaje IS NOT NULL
            ''')
            avg_time_row = cursor.fetchone()
            avg_extraction_time_ms = round(avg_time_row['avg_time']) if avg_time_row['avg_time'] else None

            # Metódy extrakcie
            cursor.execute('''
                SELECT json_extract(extrahove_udaje, '$.extraction_method') as method, COUNT(*) as count
                FROM faktury
                WHERE extrahove_udaje IS NOT NULL
                GROUP BY method
            ''')
            extraction_methods = {row['method']: row['count'] for row in cursor.fetchall() if row['method']}

            # Distribúcia confidence
            cursor.execute('''
                SELECT
                    SUM(CASE WHEN json_extract(extrahove_udaje, '$.confidence') > 0.8 THEN 1 ELSE 0 END) as high,
                    SUM(CASE WHEN json_extract(extrahove_udaje, '$.confidence') BETWEEN 0.5 AND 0.8 THEN 1 ELSE 0 END) as medium,
                    SUM(CASE WHEN json_extract(extrahove_udaje, '$.confidence') < 0.5 THEN 1 ELSE 0 END) as low
                FROM faktury
                WHERE extrahove_udaje IS NOT NULL
            ''')
            confidence_dist = cursor.fetchone()

            conn.close()

            return jsonify({
                'status': 'success',
                'total_faktury': total_faktury,
                'extracted': extracted,
                'not_extracted': total_faktury - extracted,
                'avg_extraction_time_ms': avg_extraction_time_ms,
                'extraction_methods': extraction_methods,
                'confidence_distribution': {
                    'high': confidence_dist['high'] or 0,
                    'medium': confidence_dist['medium'] or 0,
                    'low': confidence_dist['low'] or 0
                }
            }), 200

        except Exception as e:
            return jsonify({
                'status': 'error',
                'message': f'Chyba pri získavaní štatistík: {str(e)}'
            }), 500
