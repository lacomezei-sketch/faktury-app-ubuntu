# Session State - Faktúry App

**Dátum:** 2025-11-04
**Posledná aktualizácia:** 15:57

---

## 🎯 AKTUÁLNY STAV PROJEKTU

### Systém beží:
- ✅ Backend: http://127.0.0.1:5000 (Flask)
- ✅ Frontend: http://localhost:3002 (Vite)
- ✅ Databáza: `/home/posam/faktury-app/database/faktury.db` (5.7 MB)

### Background procesy:
```bash
# Frontend beží v pozadí (2 procesy):
# feb797 - cd /home/posam/faktury-app/frontend && nohup npm run dev
# cf0b68 - cd /home/posam/faktury-app/frontend && nohup npm run dev
# Logy: /tmp/frontend.log

# Backend by mal bežať samostatne (python app.py)
```

---

## ✅ ČO BOLO DOKONČENÉ V TEJTO SESSION

### 1. Dokumentácia a migračná príprava
- ✅ **FUNCNOST_SYSTEMU.md** - Kompletná dokumentácia funkčnosti (279 riadkov)
  - Funkčné moduly: upload, OCR, šablóny, dátumy, Oracle integrácia
  - Známy problém: DPH tabuľka React crash
  - Databázová štruktúra a kľúčové opravy

- ✅ **MIGRATION.md** - Migračný návod RPI → Ubuntu Desktop (600+ riadkov)
  - VirtualBox setup (8 GB RAM, 6 CPU, 80 GB disk)
  - Ubuntu Desktop 22.04 LTS inštalácia
  - Inštalácia závislostí (Python, Node.js, Tesseract, SQLite)
  - Git clone postup
  - Troubleshooting sekcia

- ✅ **GITHUB_PUSH.md** - GitHub push inštrukcie (176 riadkov)
  - GitHub účet + repository setup
  - Personal Access Token generovanie
  - Git remote konfigurácia
  - Troubleshooting

### 2. Databázový export
- ✅ **database/faktury_backup.sql** (4.6 MB, 27,201 riadkov)
  - 27,107 Oracle partnerov
  - 2 faktúry s testovacími dátami
  - Pripravené na import v Ubuntu Desktop

- ✅ **backend/db/export_db.py** - Python script na export SQLite DB

### 3. Git commity
```
246884e docs: Pridanie GitHub push inštrukcií
5646684 docs: Migračná dokumentácia a databázový export
d00d542 feat: Oracle ERP integrácia + šablóny partnerov + automatizácia
```

### 4. GitHub push
- ✅ Všetky zmeny pushnuté na: https://github.com/lacomezei-sketch/faktury-app
- ✅ Remote nastavený: origin → lacomezei-sketch/faktury-app

---

## 📊 ŠTATISTIKY PROJEKTU

### Databáza:
- Faktúry: 2
- Oracle partneri: 27,107
- Partneri so šablónami: 1 (G4S Technology Solutions, Oracle ID: 27315)
- Šablóna G4S: 10 polí (ico, dic, ic_dph, iban, invoice_number, variabilny_symbol, 3x dátum, suma_bez_dph)
- Logy: 9+ záznamov

### Funkčnosť:
- ✅ Upload + automatická identifikácia partnera (IČO/DIČ/IČ DPH)
- ✅ Označovanie polí v PDF + OCR extrakcia (Tesseract)
- ✅ Automatické ukladanie šablón partnerov
- ✅ Aplikovanie šablón (10 polí naraz)
- ✅ Automatická konverzia dátumov (DD.MM.YYYY → YYYY-MM-DD)
- ✅ Oracle ERP integrácia (27,107 partnerov)
- ✅ Audit log všetkých akcií
- ❌ DPH tabuľka - React crash (známy problém)

---

## ❌ ZNÁME PROBLÉMY

### 1. DPH tabuľka - React error #31 (CRITICAL)

**Symptóm:**
- Kliknutie na "Pridať DPH riadok" → biela obrazovka
- React error: "Objects are not valid as a React child"

**Debugging vykonaný:**
- Console logs ukazujú správne number typy
- Renderuje sa 3x (React Strict Mode), potom crash
- Complete refactor komponenty
- Vite cache vymazaný, frontend reštartovaný na port 3002
- **Problém pretrváva**

**Súbory:**
- `/home/posam/faktury-app/frontend/src/components/DPHTable.jsx` (aktuálny)
- `/home/posam/faktury-app/frontend/src/components/DPHTable_backup.jsx` (backup s debug logmi)

**Potrebné v ďalšej session:**
- Skúsiť production build (nie dev)
- Testovať v inom prehliadači
- React Developer Tools analýza
- Možný konflikt s parent komponentom

**Dočasné riešenie:**
- Používatelia musia vyplniť DPH polia manuálne (nie cez tabuľku)

---

## 🔧 DÔLEŽITÉ OPRAVY (2025-11-04)

### 1. Oracle ID normalizácia
- **Pred:** `27 315` (s medzerou)
- **Po:** `27315` (bez medzery)
- **Opravené súbory:**
  - CSV: `/home/posam/faktury-app/oracle_partners.csv` (26,832 záznamov)
  - Reimport: 27,107 partnerov
  - Update faktúr: `partner_id` bez medzier

### 2. Hľadanie partnera v `partners` tabuľke
- **Pred:** `WHERE id = ?` (zlé - interné DB id)
- **Po:** `WHERE oracle_id = ?` (správne - Oracle ID)
- **Opravené súbory:**
  - `backend/extraction/extractor.py:248`
  - `backend/routes/extraction.py:400, 443`

### 3. Automatické vytvorenie partnera v `partners` tabuľke
- Pri prvom označení poľa sa automaticky vytvorí záznam
- `backend/routes/extraction.py:245-284`

### 4. SQL joins pre partner name lookup
- Pridané `LEFT JOIN oracle_partners` pre získanie názvu partnera
- `backend/routes/extraction.py:382-543`

### 5. Automatická konverzia dátumov
- Funkcia `parseDate()` vo frontende
- Podporuje: `DD. MM. YYYY`, `DD.MM.YYYY`, `DD/MM/YYYY`, `DD-MM-YYYY`
- `frontend/src/components/ValidationPanel.jsx:9-39`

---

## 📁 KĽÚČOVÉ SÚBORY

### Backend:
- `backend/routes/faktury.py` - Upload, update, validate
- `backend/routes/extraction.py` - OCR, šablóny, apply-template
- `backend/routes/partners.py` - Vyhľadávanie Oracle partnerov
- `backend/extraction/extractor.py` - Core extrakcia
- `backend/db/import_oracle_partners.py` - Import z CSV
- `backend/app.py` - Flask server (port 5000)

### Frontend:
- `frontend/src/components/ValidationPanel.jsx` - Hlavný panel (parseDate funkcia)
- `frontend/src/components/PDFSelector.jsx` - Označovanie v PDF
- `frontend/src/components/DPHTable.jsx` - ⚠️ PROBLÉM - React crash
- `frontend/src/api/client.js` - API volania

### Databáza:
- `database/faktury.db` - Hlavná databáza (5.7 MB)
- `database/faktury_backup.sql` - SQL export pre migráciu (4.6 MB)
- `oracle_partners.csv` - CSV s Oracle partnermi (27,107 záznamov)

### Diagnostika:
- `/home/posam/check_logs.py` - Analýza databázových logov
- `/home/posam/fix_oracle_csv.py` - Oprava Oracle ID (medzery)
- `backend/db/export_db.py` - Export SQLite do SQL

### Dokumentácia:
- `FUNCNOST_SYSTEMU.md` - Kompletná dokumentácia funkčnosti
- `MIGRATION.md` - Migračný návod RPI → Ubuntu Desktop
- `GITHUB_PUSH.md` - GitHub push inštrukcie
- `SESSION_STATE.md` - Tento súbor (aktuálny stav session)

---

## 🚀 ĎALŠIE KROKY

### Priorita 1: Migrácia do Ubuntu Desktop (používateľ pracuje na tom)
1. ✅ GitHub push dokončený
2. ⏳ Inštalácia VirtualBox + Ubuntu Desktop 22.04 LTS
3. ⏳ Konfigurácia VM (8 GB RAM, 6 CPU, 80 GB disk)
4. ⏳ Git clone z https://github.com/lacomezei-sketch/faktury-app
5. ⏳ Inštalácia závislostí (podľa MIGRATION.md)
6. ⏳ Import databázy z faktury_backup.sql
7. ⏳ Testovanie funkčnosti

**Odhadovaný čas: 1.5-2 hodiny**

### Priorita 2: Oprava DPH tabuľky (po migrácii)
- Diagnostikovať React error #31 v novom prostredí
- Možné riešenia:
  - Production build namiesto dev
  - Iný prehliadač
  - React Developer Tools
  - Identifikovať konfliktný komponent

### Priorita 3: DPH automatizácia (voliteľné)
- Smart tlačidlo "Vypočítať DPH"
- Automatické vytvorenie riadku z `suma_bez_dph` + `suma_dph_total`
- **Rozhodnutie používateľa:** "otestujem funčnosť a rozhodnem sa"

---

## 💻 TECHNICKÉ DETAILY

### Python virtual environment:
```bash
cd /home/posam/faktury-app/backend
source venv/bin/activate
python app.py
```

### Frontend dev server:
```bash
cd /home/posam/faktury-app/frontend
npm run dev
# Port: 3002 (3000 a 3001 obsadené)
```

### Databáza (SQLite):
```bash
sqlite3 /home/posam/faktury-app/database/faktury.db

# Príkazy:
.tables
SELECT COUNT(*) FROM oracle_partners;  # 27107
SELECT COUNT(*) FROM faktury;          # 2
SELECT COUNT(*) FROM partners;         # 1
```

### Git workflow:
```bash
cd /home/posam/faktury-app
git status
git add .
git commit -m "message"
git push origin master
```

---

## 🔑 DÔLEŽITÉ POZNÁMKY

1. **Oracle ID** = vždy bez medzier (TEXT)
2. **partner_id** v `faktury` = Oracle ID (nie interné DB id!)
3. **Šablóna** sa ukladá do `partners.field_positions` pri každom označení
4. **Dátumy** sa konvertujú automaticky vo frontende (parseDate)
5. **DPH tabuľka** - známy bug, dočasne nefunkčná
6. **Frontend port:** 3002 (po reštarte)
7. **Backend port:** 5000
8. **GitHub repo:** https://github.com/lacomezei-sketch/faktury-app

---

## 📞 AKO POKRAČOVAŤ V SESSION

### Ak sa vráti používateľ:
1. Prečítať tento súbor (SESSION_STATE.md)
2. Zistiť aktuálny stav:
   - Je už Ubuntu Desktop nainštalovaný?
   - Prebehla migrácia?
   - Funguje projekt v novom prostredí?
3. Pokračovať podľa priority:
   - Ak nie je migrácia: pomôcť s MIGRATION.md
   - Ak je migrácia hotová: pokračovať s DPH tabuľkou
   - Ak sú otázky: odpovedať

### Diagnostické príkazy:
```bash
# Skontrolovať backendy/frontendy
lsof -i :5000  # Backend
lsof -i :3002  # Frontend

# Skontrolovať git stav
cd /home/posam/faktury-app
git log --oneline -5
git status

# Skontrolovať databázu
python3 /home/posam/check_logs.py

# Overiť závislosti
pip list | grep -E "Flask|pytesseract|pdfplumber"
npm list | grep -E "react|vite"
```

---

## 🎓 KONTEXT PRE CLAUDE

### Čo používateľ očakáva:
- Technickú presnosť
- Jasné vysvetlenia (slovensky)
- Praktické riešenia s príkladmi kódu
- Zohľadnenie kontextu (RPI → Ubuntu Desktop migrácia)

### Štyl komunikácie:
- Bez emoji (používateľ neprejavil preferenciu)
- Profesionálny, ale priateľský tón
- Kroky číslované a štruktúrované
- Kód vždy v blocku s jazykom

### Technológie v projekte:
- **Backend:** Flask, Python 3.13, SQLite, pdfplumber, Tesseract OCR
- **Frontend:** React, Vite, JavaScript
- **Databáza:** SQLite (faktury.db), 4 tabuľky
- **Oracle integrácia:** 27,107 partnerov z CSV
- **OCR:** Tesseract (slovenčina + angličtina)
- **Git:** GitHub (lacomezei-sketch/faktury-app)

---

**Koniec SESSION_STATE.md**

**Next session:** Pokračovať podľa stavu migrácie (je Ubuntu Desktop hotový?)
