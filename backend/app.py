import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from flask import Flask, jsonify
from flask_cors import CORS
from dotenv import load_dotenv
from datetime import datetime

load_dotenv()

app = Flask(__name__)
CORS(app)

from db.models import init_database
init_database()

from routes.partners import register_partners_routes
from routes.faktury import register_faktury_routes
from routes.extraction import register_extraction_routes
from routes.export import register_export_routes
from routes.analytics import register_analytics_routes
from routes.settings import register_settings_routes

register_partners_routes(app)
register_faktury_routes(app)
register_extraction_routes(app)
register_export_routes(app)
register_analytics_routes(app)
register_settings_routes(app)

@app.route('/health', methods=['GET'])
def health():
    return jsonify({'status': 'OK'})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)
