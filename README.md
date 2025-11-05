# Extrahovanie údajov z faktúr

Nástroj na automatické extrahovanie hlavičkových údajov z faktúr (PDF, JPEG, TIFF, BMP, PNG) s validačným webovým UI.

## Technológie

- **Backend:** Python 3.11+, Flask 2.3+
- **Frontend:** React 18+, Vite
- **Databáza:** SQLite3
- **OCR:** Tesseract-OCR 5.2+
- **PDF Parsing:** pdfplumber

## Štruktúra projektu

```
faktury-app/
├── backend/
│   ├── app.py                    # Flask app entry point
│   ├── db/
│   │   ├── models.py             # Database models
│   │   └── init_db.py            # Schema initialization
│   ├── extraction/
│   │   ├── extractor.py          # Main extraction service
│   │   ├── pdf_handler.py        # PDF text extraction
│   │   ├── tesseract_handler.py  # OCR processing
│   │   ├── regex_patterns.py     # Regex patterns
│   │   └── parser.py             # Data parsing
│   └── routes/
│       ├── partners.py           # /api/partners
│       ├── faktury.py            # /api/faktury
│       ├── extraction.py         # /api/extract
│       └── export.py             # /api/export
├── frontend/
│   ├── src/
│   │   ├── App.jsx               # Main app component
│   │   ├── components/
│   │   │   ├── UploadSection.jsx # Upload faktúr
│   │   │   ├── FakturyList.jsx   # Zoznam faktúr
│   │   │   ├── ValidationPanel.jsx # Validácia faktúr
│   │   │   └── DPHTable.jsx      # DPH rozpis
│   │   └── api/
│   │       └── client.js         # API calls
│   └── package.json
├── database/
│   └── faktury.db                # SQLite database
└── requirements.txt
```

## Inštalácia

### 1. Systémové dependencies

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Python
sudo apt install -y python3.11 python3.11-venv python3-pip

# Tesseract OCR
sudo apt install -y tesseract-ocr libtesseract-dev tesseract-ocr-slk tesseract-ocr-eng

# PDF dependencies
sudo apt install -y libpoppler-cpp-dev pkg-config build-essential

# Image dependencies (pre Pillow)
sudo apt install -y libjpeg-dev zlib1g-dev libfreetype6-dev liblcms2-dev libwebp-dev
```

### 2. Backend setup

```bash
cd /home/posam/faktury-app

# Vytvor virtual environment
python3.11 -m venv venv
source venv/bin/activate

# Inštaluj dependencies
pip install -r requirements.txt

# Inicializuj databázu
python backend/db/init_db.py
```

### 3. Frontend setup

```bash
cd /home/posam/faktury-app/frontend

# Inštaluj Node dependencies
npm install
```

## Spustenie aplikácie

### Backend (Terminal 1)

```bash
cd /home/posam/faktury-app
source venv/bin/activate
python backend/app.py
```

Backend bude bežať na: `http://0.0.0.0:5000`

### Frontend (Terminal 2)

```bash
cd /home/posam/faktury-app/frontend
npm run dev
```

Frontend bude bežať na: `http://0.0.0.0:3000`

## Prístup z iného počítača

```
Frontend: http://192.168.115.142:3000
Backend API: http://192.168.115.142:5000
```

## API Endpoints

### Upload faktúry
```
POST /api/upload
Content-Type: multipart/form-data
Body: files (array of files)
```

### Extrahovanie údajov
```
POST /api/extract
Body: { "faktury_id": 123 }
```

### Získanie faktúr
```
GET /api/faktury?status=all&limit=10
```

### Aktualizácia faktúry
```
PUT /api/faktury/:id
Body: { "invoice_number": "...", "suma_s_dph": 330.00, ... }
```

### Validácia faktúry
```
POST /api/validate
Body: { "faktury_id": 123, "action": "schvalena" }
```

### Export faktúry
```
GET /api/export?faktury_id=123&format=json
```

## Workflow

1. **Upload faktúry:** Používateľ nahrá PDF alebo obrázok faktúry
2. **Extrahovanie:** Systém automaticky extrahuje text pomocou pdfplumber alebo Tesseract OCR
3. **Parsing:** Regex patterny extrahujú konkrétne údaje (IČO, DIČ, sumy, dátumy, atď.)
4. **Validácia:** Operátor skontroluje a opraví extrahované údaje v UI
5. **Schválenie:** Operátor schváli alebo odmietne faktúru
6. **Export:** Export do JSON pre import do ERP systému

## Podporované údaje

- **Dodávateľ:** IČO, DIČ, IČ DPH, Názov
- **Faktúra:** Číslo faktúry, Konštantný symbol
- **Dátumy:** Vyhotovenia, Splatnosti, Dodania
- **Sumy:** Bez DPH, S DPH, DPH spolu
- **DPH rozpis:** Sadzba, Základ, Suma DPH

## Databáza

SQLite databáza obsahuje 4 tabuľky:
- `partners` - Obchodní partneri
- `faktury` - Faktúry
- `dph_rozpis` - DPH rozpis pre každú faktúru
- `log` - Audit log

## Troubleshooting

### Problém s Tesseract
```bash
# Overenie inštalácie
tesseract --version

# Overenie jazykov
tesseract --list-langs
```

### Problém s PDF
```bash
# Inštaluj poppler-utils
sudo apt install -y poppler-utils
```

### Port už používaný
```bash
# Backend (port 5000)
sudo lsof -i :5000
sudo kill -9 <PID>

# Frontend (port 3000)
sudo lsof -i :3000
sudo kill -9 <PID>
```

## Development

### Pridanie nového partnera do DB

```python
import sqlite3
conn = sqlite3.connect('/home/posam/faktury-app/database/faktury.db')
cursor = conn.cursor()
cursor.execute('''
    INSERT INTO partners (oracle_id, ico, dic, ic_dph, name)
    VALUES (12345, '46576371', '2023501689', 'SK2023501689', '123 preklady.eu')
''')
conn.commit()
conn.close()
```

### Testovanie API

```bash
# Health check
curl http://localhost:5000/health

# Získať faktúry
curl http://localhost:5000/api/faktury

# Získať partnerov
curl http://localhost:5000/api/partners
```

## TODO (Budúce vylepšenia)

- [ ] PDF náhľad v UI
- [ ] User authentication
- [ ] Dashboard so štatistikami
- [ ] Exchange integrácia (automatický príjem emailov)
- [ ] Claude API / lokálny LLM na lepšie extrahovanie
- [ ] Oracle DB integrácia (namiesto SQLite)
- [ ] Automatické spracovanie (po 10 faktúrach bez chyby)

## Licencia

Internal use only - Posam DFA

## Kontakt

Pre podporu kontaktujte IT tím.
