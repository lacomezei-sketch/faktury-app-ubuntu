# Funkčnosť systému - Faktúry App

**Dátum:** 2025-11-04
**Stav:** Funkčné + 1 známy problém (DPH tabuľka)

---

## ✅ FUNKČNÉ MODULY

### 1. Upload a automatická identifikácia partnera

**Workflow:**
1. Užívateľ nahrá PDF faktúru
2. Automaticky sa spustí OCR extrakcia (pdfplumber)
3. Systém extrahuje: IČO, DIČ, IČ DPH, názov dodávateľa
4. Automatické vyhľadanie partnera v Oracle ERP
   - Priorita: **IČ DPH → IČO → DIČ**
   - Názov sa nepoužíva (nie je spoľahlivý)
5. Ak partner nájdený → údaje sa predvyplnia
6. Ak partner nenájdený → `partner_id = NULL`

**Súbory:**
- Backend: `backend/routes/faktury.py:31-170` (upload endpoint)
- Frontend: `frontend/src/components/UploadSection.jsx`

**Databáza:**
- Tabuľka `faktury`: partner_id = Oracle ID (nie interné DB id!)
- Tabuľka `oracle_partners`: 27,107 partnerov z Oracle ERP
- Oracle ID **bez medzier** (opravené 2025-11-04)

---

### 2. Označenie a OCR extrakcia polí v PDF

**Workflow:**
1. V náhľade faktúry kliknete na pole (napr. "IČO")
2. Myšou označíte oblasť v PDF
3. Backend spustí OCR na označenej oblasti (Tesseract)
4. Text sa automaticky vyplní do poľa
5. **Pozícia sa uloží:**
   - Do `faktury.field_positions` (pre túto faktúru)
   - Do `partners.field_positions` (šablóna partnera)

**Súbory:**
- Backend: `backend/routes/extraction.py:148-293` (ocr-region endpoint)
- Frontend: `frontend/src/components/PDFSelector.jsx`

**Šablóna partnera:**
- Automaticky sa vytvára/aktualizuje pri každom označení
- Ukladá sa podľa `oracle_id` (nie `id`!)
- Kľúčové: riadok 245-284 v `extraction.py`

---

### 3. Aplikovanie šablóny

**Workflow:**
1. Faktúra má `partner_id` (Oracle ID)
2. Systém nájde partnera v tabuľke `partners`
3. Načíta `field_positions` (šablónu)
4. Pre každé pole spustí OCR na uloženej pozícii
5. Automaticky vyplní všetky polia

**Validácia:**
- Kontroluje, či extrahované IČO/DIČ/IČ DPH sedí s partnerom
- Ak nesedí → varovanie + pole sa neuloží
- Confidence threshold: 70%

**Súbory:**
- Backend: `backend/routes/extraction.py:343-542` (apply-template endpoint)
- Frontend: `frontend/src/components/ValidationPanel.jsx:220-263`

**Aktuálny stav:**
- Partner G4S Technology Solutions má šablónu s **10 poľami**
- Funguje správne po opravách Oracle ID

---

### 4. Automatická konverzia dátumov

**Problém:** OCR extrahuje slovenský formát `31. 10. 2025`, ale HTML `<input type="date">` vyžaduje ISO `2025-10-31`

**Riešenie:**
- Funkcia `parseDate()` vo frontende
- Podporované formáty:
  - `DD. MM. YYYY` → `YYYY-MM-DD`
  - `DD.MM.YYYY` → `YYYY-MM-DD`
  - `DD/MM/YYYY` → `YYYY-MM-DD`
  - `DD-MM-YYYY` → `YYYY-MM-DD`

**Aplikuje sa:**
- Pri OCR extrakcii (`handleTextExtracted`)
- Pri načítaní faktúry (`loadFakturyDetail`)
- Pri aplikovaní šablóny (`handleApplyTemplate`)

**Súbor:** `frontend/src/components/ValidationPanel.jsx:9-39`

---

### 5. Oracle ERP integrácia

**Databáza:**
- Tabuľka `oracle_partners`: 27,107 záznamov
- Stĺpce: oracle_id, ico, dic, ic_dph, name, ulica, psc, mesto, mena, krajina
- Indexy pre rýchle vyhľadávanie

**Import:**
- Súbor: `backend/db/import_oracle_partners.py`
- CSV: `oracle_partners.csv`
- Oracle ID **bez medzier** (opravené 2025-11-04)

**Vyhľadávanie:**
- Endpoint: `backend/routes/partners.py`
- Hľadá podľa IČO, DIČ, IČ DPH, názvu
- Frontend: ENTER na identifikátorových poliach

---

### 6. Audit log

**Všetky akcie sa logujú:**
- Upload faktúry
- OCR extrakcia
- Manuálne úpravy (korektúry)
- Aplikovanie šablóny
- Schválenie/odmietnutie

**Tabuľka:** `log`
- Stĺpce: faktury_id, typ_akcie, popis, details (JSON), operator, created_at

**Diagnostika:**
- Skript: `/home/posam/check_logs.py`
- Vypíše históriu všetkých operácií

---

## ❌ ZNÁME PROBLÉMY

### 1. DPH tabuľka - React crash (CRITICAL)

**Symptóm:**
- Kliknutie na "Pridať DPH riadok" → biela obrazovka
- React error #31: renderovanie objektu namiesto primitívnej hodnoty

**Debug info:**
- Hodnoty sú správne (`number` typy)
- Renderuje sa 3x (React Strict Mode), potom crashuje
- Console.log ukazuje správne dáta pred crashom

**Možné príčiny:**
- Cached verzia komponentu v prehliadači?
- React Developer Mode double-rendering?
- Konflikt s iným komponentom?

**Súbor:** `frontend/src/components/DPHTable.jsx`

**Backup:** `frontend/src/components/DPHTable_backup.jsx`

**Potrebné:**
- Ďalšia diagnostika v novej session
- Možno použiť React Developer Tools
- Skúsiť production build (nie development)

---

## 🗂️ DATABÁZOVÁ ŠTRUKTÚRA

### Tabuľka `faktury`
- `partner_id` = **Oracle ID** (nie interné DB id!)
- `field_positions` = JSON s pozíciami označených polí
- `extrahove_udaje` = JSON s výsledkami automatickej extrakcie

### Tabuľka `partners`
- `oracle_id` = PRIMARY KEY (TEXT)
- `field_positions` = JSON šablóna
- Riadky sa vytvárajú automaticky pri prvom označení poľa

### Tabuľka `oracle_partners`
- `oracle_id` = PRIMARY KEY (TEXT, **bez medzier**)
- Import z CSV: `backend/db/import_oracle_partners.py`

### Tabuľka `dph_rozpis`
- Viazaná na `faktury_id`
- Stĺpce: sadzba_dph, zaklad_dph, suma_dph

---

## 🔧 DÔLEŽITÉ OPRAVY (2025-11-04)

### 1. Oracle ID bez medzier
**Pred:** `27 315`
**Po:** `27315`

**Opravené:**
- CSV súbor: `/home/posam/faktury-app/oracle_partners.csv`
- Reimport: 27,107 záznamov
- Update faktúr: `partner_id` bez medzier

### 2. Hľadanie partnera v `partners` tabuľke
**Pred:** `WHERE id = ?` (zlé!)
**Po:** `WHERE oracle_id = ?` (správne!)

**Opravené súbory:**
- `backend/extraction/extractor.py:248`
- `backend/routes/extraction.py:400, 443`

### 3. Šablóna partnera - automatické vytvorenie
**Nové:** Ak partner neexistuje v `partners`, automaticky sa vytvorí pri prvom označení poľa

**Súbor:** `backend/routes/extraction.py:245-284`

---

## 📊 ŠTATISTIKY

**Databáza:**
- Faktúry: 2
- Oracle partneri: 27,107
- Partneri so šablónami: 1 (G4S Technology Solutions)
- Logy: 9+ záznamov

**Partner G4S:**
- Oracle ID: 27315
- IČO: 36662259
- Šablóna: 10 polí (ico, dic, ic_dph, iban, invoice_number, variabilny_symbol, 3x dátum, suma_bez_dph)

---

## 🚀 ĎALŠÍ KROK

**Priorita 1:** Opraviť DPH tabuľku
- Diagnostikovať React error #31
- Možné riešenia:
  - Vymazať browser cache úplne
  - Skúsiť iný prehliadač
  - Production build namiesto dev
  - Identifikovať konfliktný komponent

**Priorita 2:** Automatizácia DPH rozpisu
- Smart tlačidlo: "Vypočítať DPH"
- Automatické vytvorenie riadku z `suma_bez_dph` + `suma_dph_total`

---

## 📁 KĽÚČOVÉ SÚBORY

**Backend:**
- `backend/routes/faktury.py` - upload, update, validate
- `backend/routes/extraction.py` - OCR, šablóny, apply-template
- `backend/routes/partners.py` - vyhľadávanie partnerov
- `backend/extraction/extractor.py` - core extrakcia
- `backend/db/import_oracle_partners.py` - import z CSV

**Frontend:**
- `frontend/src/components/ValidationPanel.jsx` - hlavný panel
- `frontend/src/components/PDFSelector.jsx` - označovanie v PDF
- `frontend/src/components/DPHTable.jsx` - ⚠️ PROBLÉM
- `frontend/src/api/client.js` - API volania

**Diagnostika:**
- `/home/posam/check_logs.py` - analýza logov
- `/home/posam/fix_oracle_csv.py` - oprava CSV

---

## 🔑 DÔLEŽITÉ POZNÁMKY

1. **Oracle ID** = vždy bez medzier (TEXT)
2. **partner_id** v `faktury` = Oracle ID (nie interné DB id!)
3. **Šablóna** sa ukladá do `partners.field_positions` pri každom označení
4. **Dátumy** sa konvertujú automaticky vo frontende
5. **DPH tabuľka** - známy bug, vyžaduje opravu
6. **Frontend port:** 3002 (po reštarte)
7. **Backend port:** 5000

---

**Koniec dokumentácie**
