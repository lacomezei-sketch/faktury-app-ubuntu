# PROJEKT: Extrahovanie údajov z faktúr
## Project Specification Document v1.0

---

## 1. POPIS PROJEKTU

### Cieľ
Vytvoriť nástroj na automatické extrahovanie hlavičkových údajov z faktúr (PDF, JPEG, TIFF, BMP, PNG) s validačným webovým UI.

### Kontext
- Firma faktúruje cca **6000 faktúr ročne** (~500/mesiac)
- Faktúry príchadzajú na Exchange mailovú adresu (Phase 2)
- V súčasnosti: **papierové faktúry** (skenovanie) a **digitálne PDF**
- Cieľ: **Automatizovať extrahovanie**, najskôr s ľudskou validáciou, neskôr plná automatika
- **Pilot:** RPI4 (4GB RAM, 32-bit OS, 128GB SD)
- **Produkcia:** Azure VM / VMware + Oracle DB

### Hlavné fázy
1. **Fáza 1 (TERAZ):** Pilot na RPI s SQLite DB
2. **Fáza 1b:** Dashboard s štatistikami
3. **Fáza 2:** Exchange integrácia
4. **Fáza 3:** Automation (Claude API alebo lokálny LLM)

---

## 2. WORKFLOW

### Sekvenčný process (Možnosť 1 - vybraná):

```
1. Používateľ klikne: "Nahraj faktúru"
   ↓
2. Upload PDF + prílohy (drag&drop)
   ↓
3. Systém detekuje faktúry vs. prílohy (podľa textu "Faktúra"/"Invoice")
   ↓
4. Extrahovanie textu:
   - Textové PDF: pdfplumber
   - Skenované: Tesseract OCR
   ↓
5. Parsing dát:
   - Regex na známe polia
   - Validácia proti partnerom (Oracle/SQLite)
   ↓
6. Zobrazenie v UI:
   - Extrahované polia na editáciu
   - PDF náhľad
   - Prílohy
   ↓
7. Operátor:
   - Skontroluje a opraví chyby
   - Klikne: "Schváliť" alebo "Odmietnuť"
   ↓
8. Export:
   - JSON/XML pre ERP import
   - Logging v DB
   ↓
9. Learning:
   - Po 10 faktúrach bez chyby → Partner sa presunie do "automatiky"
```

---

## 3. TECHNOLOGICKÝ STACK

| Komponent | Technológia | Verzia | Dôvod |
|-----------|-------------|--------|-------|
| **OS** | Ubuntu 22.04 ARM32 | 22.04 | Už nainštalovaný na RPI |
| **Backend** | Python | 3.11+ | OCR support, lightweight |
| **Framework** | Flask | 2.3+ | Lightweight API |
| **Frontend** | React | 18+ | Responsive UI |
| **Databáza** | SQLite3 | 3.40+ | Na SD, bez servera |
| **OCR** | Tesseract-OCR | 5.2+ | Free, on-device |
| **PDF Parsing** | pdfplumber | 0.10+ | Pythonic, simple |
| **Kontajnerizácia** | Docker | 24.0+ | Migration na VMware |
| **Server** | Gunicorn | 21.2+ | Production WSGI |

---

## 4. ARCHITEKTÚRA SYSTÉMU

```
┌─────────────────────────────────────────────┐
│         Frontend (React)                     │
│    http://192.168.115.142:3000             │
│  - Upload faktúr                            │
│  - Validácia & editácia                     │
│  - PDF náhľad                               │
│  - Export JSON/XML                          │
└────────────────┬────────────────────────────┘
                 ↓
┌─────────────────────────────────────────────┐
│         Backend API (Flask)                  │
│    http://192.168.115.142:5000             │
│  - /api/upload (POST)                       │
│  - /api/extract (POST)                      │
│  - /api/validate (POST)                     │
│  - /api/export (POST)                       │
│  - /api/partners (GET, POST)                │
│  - /api/faktury (GET)                       │
└────────────┬─────────────────────────────────┘
             ↓
    ┌────────┴────────────┐
    ↓                     ↓
┌──────────────────┐  ┌──────────────────────┐
│   SQLite3 DB     │  │  Extraction Service  │
│  /sd/faktury.db  │  │  - Tesseract OCR     │
│                  │  │  - pdfplumber        │
│ Tables:          │  │  - Regex patterns    │
│ - partners       │  │  - JSON output       │
│ - faktury        │  │                      │
│ - dph_rozpis     │  └──────────────────────┘
│ - log            │
└──────────────────┘
```

---

## 5. DATABASE SCHÉMA (SQLite3)

### 5.1 Tabuľka: `partners`
```sql
CREATE TABLE partners (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    oracle_id INTEGER UNIQUE,              -- ID z Oracle DB
    ico TEXT UNIQUE NOT NULL,
    dic TEXT,
    ic_dph TEXT,
    name TEXT NOT NULL,
    automatika_povolena BOOLEAN DEFAULT 0,
    pocet_faktuk_bez_chyby INTEGER DEFAULT 0,
    status_v_automatike BOOLEAN DEFAULT 0,
    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Indexy
CREATE UNIQUE INDEX idx_ico ON partners(ico);
CREATE UNIQUE INDEX idx_oracle_id ON partners(oracle_id);
```

### 5.2 Tabuľka: `faktury`
```sql
CREATE TABLE faktury (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    file_name TEXT NOT NULL,
    file_path TEXT,
    partner_id INTEGER NOT NULL,
    invoice_number TEXT,
    datum_vyhotovenia DATE,
    datum_splatnosti DATE,
    datum_dodania DATE,
    suma_bez_dph DECIMAL(10,2),
    suma_dph_total DECIMAL(10,2),
    suma_s_dph DECIMAL(10,2),
    status TEXT DEFAULT 'na_verifikaciu',  -- 'na_verifikaciu' / 'schvalena' / 'automaticky_schvalena' / 'odmietnut'
    extrahove_udaje TEXT,                  -- JSON
    korektury TEXT,                        -- JSON s históriou opráv
    operator_schvalil TEXT,                -- Operátor, ktorý schválil
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (partner_id) REFERENCES partners(id)
);

CREATE INDEX idx_partner_id ON faktury(partner_id);
CREATE INDEX idx_status ON faktury(status);
CREATE INDEX idx_created_at ON faktury(created_at);
```

### 5.3 Tabuľka: `dph_rozpis`
```sql
CREATE TABLE dph_rozpis (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    faktury_id INTEGER NOT NULL,
    sadzba_dph DECIMAL(5,2),                -- Napr. 20.00, 10.00, 0.00
    zaklad_dph DECIMAL(10,2),
    suma_dph DECIMAL(10,2),
    FOREIGN KEY (faktury_id) REFERENCES faktury(id)
);

CREATE INDEX idx_faktury_id ON dph_rozpis(faktury_id);
```

### 5.4 Tabuľka: `log`
```sql
CREATE TABLE log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    faktury_id INTEGER,
    typ_akcie TEXT,                        -- 'upload' / 'extrahovanie' / 'korektúra' / 'schvalenie' / 'export'
    popis TEXT,
    details TEXT,                          -- JSON s detailmi
    operator TEXT,                         -- Kto to robil
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (faktury_id) REFERENCES faktury(id)
);

CREATE INDEX idx_typ_akcie ON log(typ_akcie);
CREATE INDEX idx_created_at ON log(created_at);
```

---

## 6. API ENDPOINTS

### 6.1 Upload faktúry
```
POST /api/upload
Content-Type: multipart/form-data

Request:
{
  "files": [file1.pdf, file2.jpg],  -- Fact úra + prílohy
  "partner_ico": "46576371"          -- Voliteľné, na verifikáciu
}

Response (200):
{
  "status": "success",
  "faktury_id": 123,
  "pocet_files": 2,
  "files": [
    {
      "name": "faktura.pdf",
      "type": "invoice",
      "pages": 1
    },
    {
      "name": "priloha.jpg",
      "type": "attachment",
      "pages": 1
    }
  ]
}
```

### 6.2 Extrahovanie dát z faktúry
```
POST /api/extract
Content-Type: application/json

Request:
{
  "faktury_id": 123
}

Response (200):
{
  "status": "success",
  "data": {
    "supplier_ico": "46576371",
    "supplier_dic": "2023501689",
    "supplier_ic_dph": "SK2023501689",
    "supplier_name": "123 preklady.eu",
    "invoice_number": "241700",
    "datum_vyhotovenia": "2024-11-22",
    "datum_splatnosti": "2024-12-02",
    "datum_dodania": "2024-11-15",
    "suma_bez_dph": 275.00,
    "suma_s_dph": 330.00,
    "dph_rozpis": [
      {
        "sadzba": 20.00,
        "zaklad": 275.00,
        "suma": 55.00
      }
    ],
    "confidence": 0.95,
    "partner_found": true,
    "partner_id": 5
  }
}
```

### 6.3 Validácia a schválenie
```
POST /api/validate
Content-Type: application/json

Request:
{
  "faktury_id": 123,
  "action": "schvalit",              -- 'schvalit' / 'odmietnuť'
  "korektury": {                     -- Voliteľné, ak operátor opravil
    "suma_bez_dph": 275.00,
    "popis_zmien": "Opravená suma"
  }
}

Response (200):
{
  "status": "success",
  "faktury_id": 123,
  "action_taken": "schvalena"
}
```

### 6.4 Export do JSON
```
GET /api/export?faktury_id=123&format=json

Response (200):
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
      "with_vat": 330.00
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
```

### 6.5 Partneri - Import
```
POST /api/partners/import
Content-Type: multipart/form-data

Request:
{
  "file": partners.csv  -- CSV format: oracle_id,ico,dic,ic_dph,name
}

Response (200):
{
  "status": "success",
  "imported": 25,
  "errors": 0
}
```

### 6.6 Partneri - Zoznam
```
GET /api/partners?status=aktívni

Response (200):
{
  "partners": [
    {
      "id": 1,
      "oracle_id": 12345,
      "ico": "46576371",
      "name": "123 preklady.eu",
      "automatika_povolena": true,
      "pocet_faktuk_bez_chyby": 10,
      "status_v_automatike": true
    }
  ],
  "total": 25
}
```

### 6.7 Faktúry - Zoznam
```
GET /api/faktury?status=na_verifikaciu&limit=10

Response (200):
{
  "faktury": [
    {
      "id": 123,
      "invoice_number": "241700",
      "partner_name": "123 preklady.eu",
      "suma_s_dph": 330.00,
      "status": "na_verifikaciu",
      "created_at": "2024-11-23T10:30:00"
    }
  ],
  "total": 5,
  "page": 1
}
```

---

## 7. FRONTEND REQUIREMENTS

### 7.1 Sekcia: UPLOAD

**Popis:** Miesto na upload faktúry s prílohami

**Komponenty:**
- Drag & drop zone (alebo file input button)
- Zobrazenie uploadnutých súborov pred spracovaním
- Tlačidlo: "Nahraj faktúru" (upload)
- Tlačidlo: "HOTOVO" (spustí extrahovanie)

**Detaily:**
- Supportované formáty: PDF, JPEG, TIFF, BMP, PNG
- Max veľkosť: 50 MB na súbor
- Môžu byť viaceré súbory (faktúra + prílohy)

### 7.2 Sekcia: EXTRAHOVANIE & VALIDÁCIA

**Popis:** Zobrazenie extrahovaných údajov na validáciu a editáciu

**Layout (3-panel):**

**Panel 1 - PDF NÁHĽAD (40%):**
- Zobraziť PDF/obrázok faktúry
- Scroll, zoom možnosti
- Keby boli prílohy, viditeľný selektor aby si ich pozrel

**Panel 2 - EXTRAHOVANÉ POLIA (40%):**
- Tabuľka s poľami:
  - Pole | Extrahovaná hodnota | Akcia (edit/manual)
  
Polia:
```
Dodávateľ
├── IČO (text)
├── DIČ (text)
├── IČ DPH (text)
└── Názov (text) [read-only - z DB]

Faktúra
├── Číslo (text)
└── Konštantný symbol (text)

Dátumy
├── Dátum vyhotovenia (date picker)
├── Dátum splatnosti (date picker)
└── Dátum dodania (date picker)

DPH Rozpis (dynamická tabuľka)
├── Sadzba (%) | Základ | DPH suma | Akcia (delete)
└── [Tlačidlo: Pridať DPH riadok]

Sumy
├── Celkom bez DPH (number)
├── DPH spolu (number) [automaticky z rozpisu]
└── Celkom s DPH (number)
```

**Panel 3 - AKCIE (20%):**
- Tlačidlo: "Schváliť" (zelené)
- Tlačidlo: "Odmietnuť" (červené)
- Status indikátor: "Spracovávam..." / "Pripravené" / "Chyba"

### 7.3 Sekcia: ZOZNAM FAKTÚR

**Popis:** Dashboard s históriou spracovaných faktúr

**Tabuľka:**
```
Číslo | Partner | Suma | Status | Dátum | Akcia
────────────────────────────────────────────────
241700 | 123 preklady.eu | 330,00 € | Schválená | 23.11 | Zobraziť
241701 | Alza.sk | 630,00 € | Na verifikáciu | 23.11 | Editovať
241702 | HKK MOTO | 1213,55 € | Automaticky schválená | 23.11 | -
```

**Filtre:**
- Status: Všetky / Na verifikáciu / Schválené / Automaticky schválené
- Dátum od-do
- Partner

**Štatistika:**
```
┌─────────────────────────────────────┐
│ Štatistika                          │
├─────────────────────────────────────┤
│ Spolu faktúr: 150                   │
│ Na verifikáciu: 5                   │
│ Schválené: 140                      │
│ Automaticky: 5                      │
│ Odmietnuté: 0                       │
└─────────────────────────────────────┘
```

### 7.4 Sekcia: IMPORT PARTNEROV

**Popis:** Import obchodných partnerov z CSV

**Komponenty:**
- Upload CSV
- Preview tabuľka: Koľko partnerov sa importuje
- Tlačidlo: "Importuj"

**CSV format:**
```
oracle_id,ico,dic,ic_dph,name
12345,46576371,2023501689,SK2023501689,123 preklady.eu
12346,36562939,2021863811,SK2021863811,Alza.sk
```

---

## 8. EXTRAHOVANIE TEXTU - TECHNICKÉ DETAILY

### 8.1 Detekcia typu dokumentu

**Faktúra vs. príloha:**
```python
# Hľadáme v texte:
keywords = ["faktúra", "invoice", "счет-фактура", "facture", "fattura"]

# Ak nájdeme: JE TO FAKTÚRA
# Ak nie: PRÍLOHA
```

### 8.2 Extrahovanie textu

**Pre textové PDF:**
```python
import pdfplumber

with pdfplumber.open(pdf_path) as pdf:
    text = ""
    for page in pdf.pages:
        text += page.extract_text()
```

**Pre skenované (obrázky):**
```python
import pytesseract
from PIL import Image

image = Image.open(image_path)
text = pytesseract.image_to_string(image, lang='slk+eng')
```

### 8.3 Parsing - Regex patterns

```python
# IČO (8-10 číslic, bez pomlčiek alebo s ними)
ICO_PATTERN = r'IČO:?\s*([0-9]{8,10})'

# DIČ (9-10 znakov, bez medzier)
DIC_PATTERN = r'DIČ:?\s*([0-9]{9,10})'

# IČ DPH (SK + 10 číslic)
IC_DPH_PATTERN = r'IČ\s*DPH:?\s*(SK[0-9]{10})'

# Faktúra číslo
INVOICE_PATTERN = r'FAKTÚRA\s*č\.?:?\s*([A-Z0-9\-/]+)'

# Dátumy (SK formát: DD.MM.YYYY)
DATE_PATTERN = r'(\d{1,2})\.(\d{1,2})\.(\d{4})'

# Sumy (s € alebo bez)
AMOUNT_PATTERN = r'([0-9]{1,10}[,\.][0-9]{2})\s*€?'

# DPH sadzby
DPH_PATTERN = r'(\d{1,2})[,\.]?0*\s*%'
```

### 8.4 Output - JSON format

```json
{
  "status": "success",
  "supplier": {
    "ico": "46576371",
    "dic": "2023501689",
    "ic_dph": "SK2023501689",
    "name": "123 preklady.eu"
  },
  "invoice": {
    "number": "241700",
    "constant_symbol": "2020315440"
  },
  "dates": {
    "issued": "2024-11-22",
    "due": "2024-12-02",
    "delivery": "2024-11-15"
  },
  "amounts": {
    "without_vat": 275.00,
    "vat_total": 55.00,
    "with_vat": 330.00
  },
  "vat_breakdown": [
    {
      "rate": 20.00,
      "base": 275.00,
      "amount": 55.00
    }
  ],
  "confidence_score": 0.92,
  "extraction_time_ms": 2340,
  "errors": []
}
```

---

## 9. FOLDER ŠTRUKTÚRA

```
faktury-app/
├── README.md                          # Dokumentácia
├── requirements.txt                   # Python dependencies
├── .env.example                       # Environment variables template
├── docker-compose.yml                 # Docker setup
├── Dockerfile                         # Container image
│
├── backend/
│   ├── app.py                         # Flask app entry point
│   ├── config.py                      # Configuration
│   ├── wsgi.py                        # WSGI entry (Gunicorn)
│   │
│   ├── db/
│   │   ├── __init__.py
│   │   ├── database.py                # SQLite connection
│   │   ├── models.py                  # DB models/schema
│   │   ├── init_db.py                 # Schema initialization
│   │   └── seed.py                    # Sample data
│   │
│   ├── extraction/
│   │   ├── __init__.py
│   │   ├── extractor.py               # Main extraction service
│   │   ├── tesseract_handler.py       # OCR processing
│   │   ├── pdf_handler.py             # PDF text extraction
│   │   ├── regex_patterns.py          # Regex patterns
│   │   ├── parser.py                  # Data parsing logic
│   │   └── validators.py              # Data validation
│   │
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── upload.py                  # POST /api/upload
│   │   ├── extraction.py              # POST /api/extract
│   │   ├── validation.py              # POST /api/validate
│   │   ├── export.py                  # GET /api/export
│   │   ├── partners.py                # /api/partners
│   │   ├── faktury.py                 # /api/faktury
│   │   └── health.py                  # GET /health
│   │
│   ├── utils/
│   │   ├── __init__.py
│   │   ├── logger.py                  # Logging setup
│   │   ├── errors.py                  # Custom exceptions
│   │   └── helpers.py                 # Helper functions
│   │
│   └── uploads/                       # Temporary upload storage
│       └── .gitkeep
│
├── frontend/
│   ├── package.json
│   ├── public/
│   │   └── index.html
│   │
│   ├── src/
│   │   ├── index.js
│   │   ├── App.jsx
│   │   ├── index.css
│   │   │
│   │   ├── components/
│   │   │   ├── UploadSection.jsx
│   │   │   ├── ValidationPanel.jsx
│   │   │   ├── PDFViewer.jsx
│   │   │   ├── FieldsEditor.jsx
│   │   │   ├── DPHTable.jsx
│   │   │   ├── FacturyList.jsx
│   │   │   ├── PartnerImport.jsx
│   │   │   └── Stats.jsx
│   │   │
│   │   ├── pages/
│   │   │   ├── Upload.jsx
│   │   │   ├── Validation.jsx
│   │   │   ├── Dashboard.jsx
│   │   │   └── Settings.jsx
│   │   │
│   │   ├── api/
│   │   │   └── client.js              # API calls
│   │   │
│   │   └── utils/
│   │       ├── formatters.js          # Date, number formatting
│   │       └── constants.js           # Constants
│   │
│   └── .gitignore
│
├── database/
│   └── faktury.db                     # SQLite database (na SD)
│
├── logs/
│   └── .gitkeep
│
└── tests/
    ├── __init__.py
    ├── test_extraction.py
    ├── test_db.py
    └── test_api.py
```

---

## 10. SETUP NA RPI - INSTRUKCJE

### 10.1 Príprava RPI

```bash
# 1. Update system
sudo apt update && sudo apt upgrade -y

# 2. Inštalácia Python
sudo apt install -y python3.11 python3.11-venv python3-pip

# 3. Inštalácia Tesseract OCR
sudo apt install -y tesseract-ocr libtesseract-dev

# 4. Inštalácia ďalších dependencies
sudo apt install -y libpoppler-cpp-dev pkg-config build-essential
```

### 10.2 Príprava projektu

```bash
# 1. Klonuj repo (alebo nakopíruj súbory)
cd /home/posam
git clone <repo-url>  # alebo: git init + push

# 2. Vytvor virtual environment
python3.11 -m venv venv
source venv/bin/activate

# 3. Inštalácia Python packages
pip install -r requirements.txt

# 4. Inicializácia databázy
python backend/db/init_db.py
```

### 10.3 Spustenie aplikácie

```bash
# Terminal 1 - Backend
cd /home/posam/faktury-app
source venv/bin/activate
python backend/app.py
# Backend bude na http://localhost:5000

# Terminal 2 - Frontend (v novom termináli)
cd /home/posam/faktury-app/frontend
npm install
npm start
# Frontend bude na http://localhost:3000
```

### 10.4 Prístup z iného počítača

```
Web UI: http://192.168.115.142:3000
API: http://192.168.115.142:5000
```

---

## 11. ENVIRONMENT VARIABLES (.env)

```
# Flask
FLASK_ENV=development
FLASK_DEBUG=True
FLASK_APP=backend/app.py

# Database
DATABASE_PATH=/sd/faktury.db
DATABASE_TYPE=sqlite

# Upload
UPLOAD_FOLDER=/home/posam/faktury-app/backend/uploads
MAX_FILE_SIZE=52428800  # 50 MB

# OCR
TESSERACT_PATH=/usr/bin/tesseract
OCR_LANG=slk+eng

# API
API_HOST=0.0.0.0
API_PORT=5000
API_DEBUG=True

# Frontend
REACT_APP_API_URL=http://192.168.115.142:5000
```

---

## 12. REQUIREMENTS.TXT

```
Flask==2.3.3
Flask-CORS==4.0.0
Gunicorn==21.2.0
Werkzeug==2.3.7
python-dotenv==1.0.0
pdfplumber==0.10.3
Pillow==10.0.0
pytesseract==0.3.10
regex==2023.9.3
requests==2.31.0
```

---

## 13. DEPLOYMENT - PRODUCTION NA VMWARE (LATER)

### Zmeny pri migrácii z RPI na VMware:

**Databáza:**
```python
# RPI (SQLite)
DATABASE_URL = "sqlite:////sd/faktury.db"

# VMware + Oracle (neskôr)
DATABASE_URL = "oracle://user:pass@oracle-host:1521/service"
```

**API endpointy:** Bez zmien

**Frontend:** Bez zmien

---

## 14. DEVELOPMENT WORKFLOW

### Pre Claude Code na RPI:

1. **SSH pripojenie:**
   ```bash
   ssh posam@192.168.115.142
   # Heslo: PosAmDFA24
   ```

2. **Navigácia na projekt:**
   ```bash
   cd /home/posam/faktury-app
   source venv/bin/activate
   ```

3. **Spustenie:**
   ```bash
   # Vývoj
   python backend/app.py
   
   # Produkcia
   gunicorn -w 2 -b 0.0.0.0:5000 backend.wsgi:app
   ```

4. **Testing:**
   ```bash
   pytest tests/
   ```

---

## 15. POZNÁMKY A BEST PRACTICES

### Security
- ❌ Nikdy nech plain-text heslo v config
- ✅ Použite environment variables (.env)
- ✅ SSH key namiesto hesla na RPI

### Performance
- RPI je pomalá na OCR (~20-30 sekúnd/faktúra)
- Pre pilot je to OK
- Na produkciu budete potrebovať rýchlejší server

### Testing
- Najskôr: Unit testy na extraction logike
- Potom: Integration testy API
- Nakoniec: E2E testy frontend

---

## 16. KONTAKT A REVÍZJE

**Projekt vytvorený:** 27.10.2025
**Verzia:** 1.1
**Status:** Vo vývoji - Fáza 1 (Pilot na RPI)

**Zmeny:**
- [x] Schválenie technologického stacku (27.10.2025)
- [x] Schválenie DB schémy (27.10.2025)
- [x] Schválenie UI designu (27.10.2025)
- [x] Implementácia backendku (28-29.10.2025)
- [x] Implementácia frontendu (28-29.10.2025)
- [x] Interaktívny výber oblasti s OCR (29.10.2025)
- [x] Automatické šablóny per partner (29.10.2025)
- [x] Validácia dodávateľ/odberateľ (29.10.2025)
- [x] Systemd autostart služby (29.10.2025)
- [x] OCR vylepšenia (DPI 600, preprocessing) (29.10.2025)
- [ ] Testing a debugging na reálnych faktúrach (v procese)
- [ ] Dashboard s štatistikami (Fáza 1b)
- [ ] Exchange integrácia (Fáza 2)
- [ ] Automation s Claude API (Fáza 3)

**Posledná aktualizácia:** 30.10.2025

---

**END OF SPECIFICATION DOCUMENT**
