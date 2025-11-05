# 🎯 Návrh riešenia: Oracle ERP integrácia

**Dátum:** 2025-10-30
**Verzia:** 1.0
**Status:** Návrh odsúhlasený, čaká na implementáciu

---

## 📋 Obsah

1. [Prehľad zmien](#prehľad-zmien)
2. [Krok 1: Upload faktúry - Automatická identifikácia](#krok-1-upload-faktúry)
3. [Krok 2: Neznámy dodávateľ - Identifikácia](#krok-2-neznámy-dodávateľ)
4. [Krok 3: Známy dodávateľ - Použitie šablóny](#krok-3-známy-dodávateľ)
5. [Krok 4: Oracle API - Real-time vždy](#krok-4-oracle-api)
6. [Krok 5: DB schéma - Tabuľka partners](#krok-5-db-schéma)
7. [Krok 6: Validácia a automatika](#krok-6-validácia-a-automatika)
8. [Krok 7: Zrušenie automatiky](#krok-7-zrušenie-automatiky)
9. [CSV simulácia Oracle DB (dev)](#csv-simulácia-oracle-db)
10. [UI zmeny](#ui-zmeny)

---

## 🎯 Prehľad zmien

### Hlavné ciele:
- ✅ Integrácia s Oracle ERP databázou partnerov
- ✅ Automatická identifikácia dodávateľa pri uploade
- ✅ Real-time Oracle API volania (žiadna lokálna cache)
- ✅ Vyhľadávanie partnera podľa IČO, DIČ, IČ DPH, názvu
- ✅ Automatické schvaľovanie po 10 správnych faktúrach
- ✅ Možnosť deaktivácie automatiky

### Kľúčové rozhodnutia:
1. **Oracle DB je referenčná** - vždy real-time API
2. **Lokálna tabuľka `partners`** - len pre šablóny a automatiku
3. **IČO nie je vždy povinné** - zahraničné faktúry nemajú IČO
4. **CSV simulácia pre vývoj** - namiesto Oracle API

---

## ✅ KROK 1: Upload faktúry - Automatická identifikácia

### Workflow:

```
XXXXXXXXXXXXXXXXXXXXXXX
doplniť pole Variabilný symbol
XXXXXXXXXXXXXXXXXXXXXXX
1. Používateľ uploadne PDF faktúru
   ↓
2. Backend uloží do uploads/ + vytvorí záznam v DB
   ↓
3. OCR - extrakcia ĽLEN identifikátorov:
   - IČO
   - DIČ
   - IČ DPH
   ↓
4. Oracle API volanie:
   SELECT oracle_id, name, ico, dic, ic_dph
   FROM partners
   WHERE ico = ? OR dic = ? OR ic_dph = ?
   ↓
5a. Partner NÁJDENÝ:
    → faktury.partner_id = oracle_id
    → Predplní: supplier_name, ico, dic, ic_dph (z Oracle)
    → Status: "na_verifikaciu"

5b. Partner NENÁJDENÝ:
    → faktury.partner_id = NULL
    → Status: "na_verifikaciu"
    → Flag: "Neznámy dodávateľ"
```

### Backend implementácia:

**Súbory na úpravu:**
- `backend/routes/faktury.py` - upload endpoint
- `backend/extraction/tesseract_handler.py` - OCR identifikátorov
- `backend/services/oracle_service.py` - NOVÝ (Oracle API client)

**Pseudokód:**

```python
@app.route('/api/faktury/upload', methods=['POST'])
def upload_faktura():
    # 1. Uložiť PDF
    pdf_path = save_uploaded_file(request.files['file'])

    # 2. OCR - extrakcia identifikátorov
    identifiers = extract_identifiers(pdf_path)  # IČO, DIČ, IČ DPH

    # 3. Oracle lookup
    partner = oracle_lookup(
        ico=identifiers['ico'],
        dic=identifiers['dic'],
        ic_dph=identifiers['ic_dph']
    )

    # 4. Uložiť do DB
    if partner:
        cursor.execute('''
            INSERT INTO faktury (
                file_name, file_path, partner_id,
                supplier_name, ico, dic, ic_dph, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'na_verifikaciu')
        ''', (
            file_name, pdf_path, partner['oracle_id'],
            partner['name'], partner['ico'],
            partner['dic'], partner['ic_dph']
        ))
    else:
        cursor.execute('''
            INSERT INTO faktury (
                file_name, file_path, status
            ) VALUES (?, ?, 'na_verifikaciu')
        ''', (file_name, pdf_path))

    return jsonify({'status': 'success', 'partner_found': bool(partner)})
```

---

## ✅ KROK 2: Neznámy dodávateľ - Identifikácia

### Workflow:

```
Operátor otvorí faktúru (partner_id = NULL)
  ↓
Tri spôsoby identifikácie:

A) Manuálne označenie identifikátora:
   1. Klikne do poľa IČO
   2. Označí oblasť v PDF
   3. OCR automaticky vyplní hodnotu
   4. Po vyplnení → Stlačí ENTER
   5. Oracle API lookup
   6. Ak nájde → Autodoplnenie všetkých údajov z Oracle

B) Vyhľadávanie podľa názvu:
   1. Do poľa "Názov dodávateľa" napíše: "hkk"
   2. Stlačí ENTER
   3. Oracle API: LIKE '%hkk%' (case-insensitive, bez diakritiky)
   4. Zobrazí max 10 výsledkov v dropdowne
   5. Vyberie správneho partnera
   6. Autodoplnenie všetkých údajov z Oracle

C) Partner neexistuje v ERP:
   1. Operátor ide do Oracle ERP
   2. Vytvorí nového partnera (dostane oracle_id)
   3. Vráti sa do nášho systému
   4. Prepíše IČO/názov → ENTER
   5. Oracle dotiahne údaje → Autodoplnenie
```

### Vyhľadávanie podľa názvu - špecifikácia:

**Parametre:**
- `LIKE '%text%'` - obsahuje kdekoľvek v názve
- Case-insensitive - malé/veľké písmená ignorované
- Bez diakritiky - ä=a, č=c, ľ=l, atď.
- Max 10 výsledkov
- Ak viac → "Nájdených X partnerov. Spresni vyhľadávanie."

**Príklady:**
```
Používateľ zadá: "hkk moto"
Nájde:
  - "HKK MOTO s.r.o."
  - "HKK Moto Slovakia"
  - "hkk mótó trade"
```

### Backend implementácia:

**Endpoint:** `POST /api/partners/search`

```python
@app.route('/api/partners/search', methods=['POST'])
def search_partners():
    data = request.json
    search_text = data.get('text', '')
    field = data.get('field', 'name')  # 'name', 'ico', 'dic', 'ic_dph'

    # Normalizácia
    normalized = remove_diacritics(search_text.lower())

    # Oracle API search
    if field == 'name':
        results = oracle_search_by_name(normalized, limit=10)
    else:
        results = oracle_search_by_field(field, search_text)

    return jsonify({
        'status': 'success',
        'results': results,
        'count': len(results),
        'truncated': len(results) >= 10
    })
```

### Frontend implementácia:

**Event handlers na identifikátorových poliach:**

```jsx
const handleIdentifierChange = async (field, value) => {
  setFormData(prev => ({ ...prev, [field]: value }));
};

const handleIdentifierKeyPress = async (field, value, event) => {
  if (event.key === 'Enter') {
    // Oracle lookup
    const partner = await searchPartner({ field, text: value });

    if (partner) {
      // Autodoplnenie všetkých údajov z Oracle
      setFormData(prev => ({
        ...prev,
        partner_id: partner.oracle_id,
        supplier_name: partner.name,
        ico: partner.ico,
        dic: partner.dic,
        ic_dph: partner.ic_dph
      }));

      alert(`Partner nájdený: ${partner.name}`);
    } else {
      alert('Partner nenájdený v ERP');
    }
  }
};

// Pole IČO
<input
  value={formData.ico}
  onChange={(e) => handleIdentifierChange('ico', e.target.value)}
  onKeyPress={(e) => handleIdentifierKeyPress('ico', formData.ico, e)}
/>
```

**Dropdown pre vyhľadávanie podľa názvu:**

```jsx
const [searchResults, setSearchResults] = useState([]);
const [showDropdown, setShowDropdown] = useState(false);

const handleNameSearch = async (text) => {
  if (text.length < 2) return;

  const results = await searchPartner({ field: 'name', text });
  setSearchResults(results.results);
  setShowDropdown(results.count > 0);
};

const handleNameKeyPress = async (event) => {
  if (event.key === 'Enter') {
    await handleNameSearch(formData.supplier_name);
  }
};

const selectPartner = (partner) => {
  setFormData(prev => ({
    ...prev,
    partner_id: partner.oracle_id,
    supplier_name: partner.name,
    ico: partner.ico,
    dic: partner.dic,
    ic_dph: partner.ic_dph
  }));
  setShowDropdown(false);
};

// UI
<input
  value={formData.supplier_name}
  onChange={(e) => handleIdentifierChange('supplier_name', e.target.value)}
  onKeyPress={handleNameKeyPress}
/>
{showDropdown && (
  <div className="partner-dropdown">
    {searchResults.map(partner => (
      <div key={partner.oracle_id} onClick={() => selectPartner(partner)}>
        {partner.name} (IČO: {partner.ico || '-'})
      </div>
    ))}
  </div>
)}
```

---

## ✅ KROK 3: Známy dodávateľ - Použitie šablóny

### Workflow:

```
Upload faktúry → Partner nájdený pri uploade
  ↓
Automaticky predplnené údaje z Oracle:
  ✅ partner_id (oracle_id)
  ✅ supplier_name
  ✅ ico
  ✅ dic
  ✅ ic_dph

Stále prázdne:
  ❌ invoice_number
	❌ variabilný_symbol
  ❌ datum_vyhotovenia
  ❌ datum_splatnosti
  ❌ datum_dodania
  ❌ suma_bez_dph
  ❌ suma_s_dph
  ❌ suma_dph_total
  ❌ iban
  ↓
Operátor otvorí faktúru na editáciu
  ↓
Skontroluje, či má partner šablónu:
  SELECT field_positions FROM partners WHERE oracle_id = ?
  ↓
ÁNO - má šablónu:
  → Tlačidlo "🎯 Použiť šablónu" ENABLED
  → Klikne → OCR všetkých polí podľa šablóny
  → Vyplní všetky údaje
  → Operátor skontroluje, prípadne opraví

NIE - nemá šablónu:
  → Tlačidlo "🎯 Použiť šablónu" DISABLED
  → Operátor musí označiť polia manuálne
  → Šablóna sa vytvorí automaticky
```

### Bez zmien:

Tento krok funguje už teraz správne. Len musíme zabezpečiť, že:
- Partner údaje sa načítavajú z Oracle (nie z lokálnej DB)
- Šablóna (`field_positions`) sa načítava z lokálnej tabuľky `partners`

---

## ✅ KROK 4: Oracle API - Real-time vždy

### Rozhodnutie:

**Oracle DB je VŽDY referenčná.**

**Dôvody:**
- Zmeny partnerov v Oracle sa prejavia okamžite
- Žiadna synchronizácia
- Žiadne problémy s neaktuálnymi dátami
- Ak Oracle nedostupný → Systém nefunguje (ale to je OK)

### Lokálna tabuľka `partners`:

```sql
CREATE TABLE partners (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    oracle_id INTEGER UNIQUE NOT NULL,
    field_positions TEXT,              -- JSON šablóna
    automatika_povolena BOOLEAN DEFAULT 0,
    pocet_faktuk_bez_chyby INTEGER DEFAULT 0,
    status_v_automatike BOOLEAN DEFAULT 0,
    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
```

**Čo obsahuje:**
- ✅ `oracle_id` - ID partnera v Oracle
- ✅ `field_positions` - Lokálna šablóna pozícií polí
- ✅ Automatika polia - Lokálna funkcionalita

**Čo NEOBSAHUJE:**
- ❌ `name` - získava sa z Oracle
- ❌ `ico` - získava sa z Oracle
- ❌ `dic` - získava sa z Oracle
- ❌ `ic_dph` - získava sa z Oracle

### Oracle API volania:

**1. Pri uploade faktúry:**
```python
partner = oracle_lookup(ico=ico, dic=dic, ic_dph=ic_dph)
```

**2. Pri stlačení ENTER na identifikátorových poliach:**
```python
partner = oracle_search_by_field(field='ico', value='52664058')
```

**3. Pri vyhľadávaní podľa názvu:**
```python
partners = oracle_search_by_name(text='hkk', limit=10)
```

**4. Pri načítaní detailu faktúry (ak treba aktuálne údaje):**
```python
partner = oracle_get_by_id(oracle_id=12345)
```

### Ak Oracle nedostupný:

```
→ Error message: "ERP nedostupný. Faktúry nemožno spracovať."
→ Upload ZABLOKOVANÝ
→ Editácia ZABLOKOVANÁ (ak treba Oracle údaje)
→ Schvaľovanie môže fungovať (ak už máme partner_id)
```

---

## ✅ KROK 5: DB schéma - Tabuľka partners

### Aktuálna schéma (PRED zmenou):

```sql
CREATE TABLE partners (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    oracle_id INTEGER UNIQUE,
    ico TEXT UNIQUE NOT NULL,
    dic TEXT,
    ic_dph TEXT,
    name TEXT NOT NULL,
    automatika_povolena BOOLEAN DEFAULT 0,
    pocet_faktuk_bez_chyby INTEGER DEFAULT 0,
    status_v_automatike BOOLEAN DEFAULT 0,
    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
```

### Nová schéma (PO zmene):

```sql
CREATE TABLE partners (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    oracle_id INTEGER UNIQUE NOT NULL,
    field_positions TEXT,
    automatika_povolena BOOLEAN DEFAULT 0,
    pocet_faktuk_bez_chyby INTEGER DEFAULT 0,
    status_v_automatike BOOLEAN DEFAULT 0,
    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
```

### Zmeny:

**Odstránené stĺpce:**
- ❌ `ico` - získava sa z Oracle
- ❌ `dic` - získava sa z Oracle
- ❌ `ic_dph` - získava sa z Oracle
- ❌ `name` - získava sa z Oracle

**Pridané stĺpce:**
- ✅ `field_positions` - JSON šablóna (už existuje, len sa presúva do schémy)

**Zmenené stĺpce:**
- `oracle_id` teraz `NOT NULL` (predtým NULLABLE)

### Migračný skript:

**Súbor:** `backend/db/migrate_oracle_integration.py`

```python
import sqlite3
import os

DATABASE_PATH = os.getenv('DATABASE_PATH', '/home/posam/faktury-app/database/faktury.db')

def migrate():
    """
    Migrácia tabuľky partners pre Oracle integráciu.
    Odstráni name, ico, dic, ic_dph (získavajú sa z Oracle).
    """
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()

    try:
        print("Migrácia tabuľky partners pre Oracle integráciu...")

        # 1. Vytvor novú tabuľku
        cursor.execute('''
            CREATE TABLE partners_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                oracle_id INTEGER UNIQUE NOT NULL,
                field_positions TEXT,
                automatika_povolena BOOLEAN DEFAULT 0,
                pocet_faktuk_bez_chyby INTEGER DEFAULT 0,
                status_v_automatike BOOLEAN DEFAULT 0,
                last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # 2. Prekopíruj dáta (len oracle_id a lokálne polia)
        cursor.execute('''
            INSERT INTO partners_new (
                oracle_id, field_positions, automatika_povolena,
                pocet_faktuk_bez_chyby, status_v_automatike, last_updated
            )
            SELECT oracle_id, field_positions, automatika_povolena,
                   pocet_faktuk_bez_chyby, status_v_automatike, last_updated
            FROM partners
            WHERE oracle_id IS NOT NULL
        ''')

        # 3. Zmaž starú tabuľku
        cursor.execute('DROP TABLE partners')

        # 4. Premenuj novú tabuľku
        cursor.execute('ALTER TABLE partners_new RENAME TO partners')

        conn.commit()
        print("✅ Migrácia dokončená úspešne!")

    except Exception as e:
        print(f"❌ Chyba pri migrácii: {str(e)}")
        conn.rollback()
    finally:
        conn.close()

if __name__ == '__main__':
    migrate()
```

### Spustenie migrácie:

```bash
cd ~/faktury-app
source venv/bin/activate
python backend/db/migrate_oracle_integration.py
```

---

## ✅ KROK 6: Validácia a automatika

### Tlačidlo "Schváliť" - validácia:

**Disabled ak:**
```
❌ partner_id = NULL (dodávateľ neidentifikovaný)
❌ Chýbajú povinné polia (IČO, invoice_number, dátumy, sumy)
❌ Matematická validácia zlyhá (suma s DPH ≠ bez DPH + DPH)
```

**Enabled ak:**
```
✅ partner_id existuje
✅ Všetky povinné polia vyplnené
✅ Validácia prešla
```

### Tooltip:

```jsx
<button
  disabled={!validationState.isValid || !formData.partner_id}
  title={
    !formData.partner_id
      ? 'Nemožno schváliť - dodávateľ nebol identifikovaný'
      : validationState.missingFields.length > 0
      ? 'Nemožno schváliť - chýbajú povinné polia'
      : validationState.errors.length > 0
      ? 'Nemožno schváliť - opravte chyby'
      : 'Schváliť faktúru'
  }
>
  ✓ Schváliť
</button>
```

### Automatické schvaľovanie:

**Aktivácia automatiky:**
```
Po 10× stlačení "Schváliť" (bez predchádzajúcej manuálnej korekcie):
  ↓
Backend aktualizuje:
  partners.automatika_povolena = true
  partners.pocet_faktuk_bez_chyby = 10
  partners.status_v_automatike = true
  ↓
Response:
  {
    "status": "success",
    "automatika_enabled": true,
    "message": "Partner dosiahol 10 faktúr bez chyby - automatika aktivovaná!"
  }
```

**11. a ďalšie faktúry od tohto partnera:**
```
Upload faktúry
  ↓
Partner nájdený (oracle_id = 12345)
  ↓
Skontroluj: partners.automatika_povolena = true?
  ↓
ÁNO:
  1. Aplikuj šablónu (OCR všetkých polí)
  2. Validuj údaje
  3. Ak validácia OK → AUTOMATICKY SCHVÁĽ
  4. Status = "automaticky_schvalena"
  5. Vygeneruj JSON/XML pre import do ERP
  6. Operátor ani nemusí zasahovať

NIE:
  Status = "na_verifikaciu"
  Operátor manuálne spracuje
```

### Backend implementácia:

**Pri schválení faktúry:**

```python
@app.route('/api/faktury/<int:faktury_id>/validate', methods=['POST'])
def validate_faktury(faktury_id):
    data = request.json
    action = data.get('action')  # 'schvalena' alebo 'odmietnuta'

    # ... validácia ...

    if action == 'schvalena':
        # Získaj partner_id
        cursor.execute('SELECT partner_id FROM faktury WHERE id = ?', (faktury_id,))
        partner_id = cursor.fetchone()['partner_id']

        if partner_id:
            # Zväčši počítadlo
            cursor.execute('''
                UPDATE partners
                SET pocet_faktuk_bez_chyby = pocet_faktuk_bez_chyby + 1
                WHERE oracle_id = ?
            ''', (partner_id,))

            # Skontroluj, či dosiahol 10
            cursor.execute('''
                SELECT pocet_faktuk_bez_chyby
                FROM partners
                WHERE oracle_id = ?
            ''', (partner_id,))

            count = cursor.fetchone()['pocet_faktuk_bez_chyby']

            automatika_enabled = False
            if count >= 10:
                # Aktivuj automatiku
                cursor.execute('''
                    UPDATE partners
                    SET automatika_povolena = 1, status_v_automatike = 1
                    WHERE oracle_id = ?
                ''', (partner_id,))
                automatika_enabled = True

            conn.commit()

            return jsonify({
                'status': 'success',
                'automatika_enabled': automatika_enabled,
                'message': 'Partner dosiahol 10 faktúr bez chyby - automatika aktivovaná!' if automatika_enabled else 'Faktúra schválená!'
            })
```

**Pri uploade (ak automatika aktivovaná):**

```python
@app.route('/api/faktury/upload', methods=['POST'])
def upload_faktura():
    # ... upload a identifikácia partnera ...

    if partner and partner['oracle_id']:
        # Skontroluj automatiku
        cursor.execute('''
            SELECT automatika_povolena, field_positions
            FROM partners
            WHERE oracle_id = ?
        ''', (partner['oracle_id'],))

        partner_data = cursor.fetchone()

        if partner_data and partner_data['automatika_povolena'] and partner_data['field_positions']:
            # Automatické spracovanie
            try:
                # 1. Aplikuj šablónu
                extracted_fields = apply_template_automatically(
                    faktura_id,
                    partner['oracle_id'],
                    partner_data['field_positions']
                )

                # 2. Validuj
                validation = validate_extracted_data(extracted_fields)

                # 3. Ak OK → Schváľ
                if validation['is_valid']:
                    cursor.execute('''
                        UPDATE faktury
                        SET status = 'automaticky_schvalena'
                        WHERE id = ?
                    ''', (faktura_id,))

                    # 4. Vygeneruj JSON/XML pre ERP
                    export_data = generate_erp_export(faktura_id)

                    conn.commit()

                    return jsonify({
                        'status': 'success',
                        'automaticky_schvalena': True,
                        'export_data': export_data
                    })
                else:
                    # Validácia zlyhala → Manuálne spracovanie
                    cursor.execute('''
                        UPDATE faktury
                        SET status = 'na_verifikaciu'
                        WHERE id = ?
                    ''', (faktura_id,))

            except Exception as e:
                # Chyba → Manuálne spracovanie
                pass
```

---

## ✅ KROK 7: Zrušenie automatiky

### UI - Tlačidlá v panel-header:

**Ak `partner.automatika_povolena = FALSE`:**
```jsx
✅ Tlačidlo "Extrahovať údaje" (VISIBLE)
✅ Tlačidlo "🎯 Použiť šablónu" (VISIBLE)
❌ Tlačidlo "⚠️ Deaktivovať automatiku" (HIDDEN)
```

**Ak `partner.automatika_povolena = TRUE`:**
```jsx
❌ Tlačidlo "Extrahovať údaje" (HIDDEN)
❌ Tlačidlo "🎯 Použiť šablónu" (HIDDEN)
✅ Tlačidlo "⚠️ Deaktivovať automatiku" (VISIBLE)
```

### Deaktivácia automatiky:

**Workflow:**
```
Operátor klikne "⚠️ Deaktivovať automatiku"
  ↓
Potvrdzovacie okno:
  "Naozaj chceš deaktivovať automatiku pre partnera HKK MOTO s.r.o.?

   Po deaktivácii budú faktúry vyžadovať manuálnu kontrolu.
   Počítadlo faktúr bez chyby sa vynuluje.

   [Zrušiť] [Áno, deaktivovať]"
  ↓
Po potvrdení:
  Backend API call: POST /api/partners/{oracle_id}/deactivate-automation
  ↓
Backend:
  partners.automatika_povolena = false
  partners.pocet_faktuk_bez_chyby = 0
  partners.status_v_automatike = false
  ↓
Frontend refresh:
  Skryje "Deaktivovať automatiku"
  Zobrazí "Extrahovať údaje" + "Použiť šablónu"
```

### Frontend implementácia:

```jsx
const [partnerHasAutomation, setPartnerHasAutomation] = useState(false);

useEffect(() => {
  // Načítaj info o automatike
  if (formData.partner_id) {
    checkPartnerAutomation(formData.partner_id).then(result => {
      setPartnerHasAutomation(result.automatika_povolena);
    });
  }
}, [formData.partner_id]);

const handleDeactivateAutomation = async () => {
  if (!confirm(`Naozaj chceš deaktivovať automatiku pre partnera ${formData.supplier_name}?\n\nPo deaktivácii budú faktúry vyžadovať manuálnu kontrolu.\nPočítadlo faktúr bez chyby sa vynuluje.`)) {
    return;
  }

  try {
    await deactivateAutomation(formData.partner_id);
    setPartnerHasAutomation(false);
    alert('Automatika bola deaktivovaná.');
  } catch (error) {
    alert('Chyba pri deaktivácii: ' + error.message);
  }
};

// UI - panel-header
<div className="panel-header">
  <button onClick={onBack}>← Späť</button>
  <h2>Validácia faktúry #{faktura.id}</h2>

  {!partnerHasAutomation && (
    <>
      <button onClick={handleExtract} disabled={extracting}>
        {extracting ? 'Extrahujem...' : 'Extrahovať údaje'}
      </button>
      <button onClick={handleApplyTemplate} disabled={extracting}>
        {extracting ? 'Aplikujem...' : '🎯 Použiť šablónu'}
      </button>
    </>
  )}

  {partnerHasAutomation && (
    <button
      onClick={handleDeactivateAutomation}
      className="btn-warning"
    >
      ⚠️ Deaktivovať automatiku
    </button>
  )}
</div>
```

### Backend implementácia:

**Endpoint:** `POST /api/partners/<int:oracle_id>/deactivate-automation`

```python
@app.route('/api/partners/<int:oracle_id>/deactivate-automation', methods=['POST'])
def deactivate_automation(oracle_id):
    """
    Deaktivuje automatiku pre partnera.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Skontroluj, či partner existuje
        cursor.execute('SELECT * FROM partners WHERE oracle_id = ?', (oracle_id,))
        partner = cursor.fetchone()

        if not partner:
            conn.close()
            return jsonify({
                'status': 'error',
                'message': f'Partner s oracle_id {oracle_id} nenájdený'
            }), 404

        # Deaktivuj automatiku
        cursor.execute('''
            UPDATE partners
            SET automatika_povolena = 0,
                pocet_faktuk_bez_chyby = 0,
                status_v_automatike = 0,
                last_updated = CURRENT_TIMESTAMP
            WHERE oracle_id = ?
        ''', (oracle_id,))

        conn.commit()
        conn.close()

        return jsonify({
            'status': 'success',
            'message': 'Automatika bola deaktivovaná'
        }), 200

    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': f'Chyba pri deaktivácii: {str(e)}'
        }), 500
```

**Endpoint:** `GET /api/partners/<int:oracle_id>/automation-status`

```python
@app.route('/api/partners/<int:oracle_id>/automation-status', methods=['GET'])
def get_automation_status(oracle_id):
    """
    Vráti status automatiky pre partnera.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute('''
            SELECT automatika_povolena, pocet_faktuk_bez_chyby, status_v_automatike
            FROM partners
            WHERE oracle_id = ?
        ''', (oracle_id,))

        partner = cursor.fetchone()
        conn.close()

        if not partner:
            return jsonify({
                'status': 'error',
                'message': 'Partner nenájdený'
            }), 404

        return jsonify({
            'status': 'success',
            'automatika_povolena': bool(partner['automatika_povolena']),
            'pocet_faktuk_bez_chyby': partner['pocet_faktuk_bez_chyby'],
            'status_v_automatike': bool(partner['status_v_automatike'])
        }), 200

    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 500
```

---

## 🔧 CSV simulácia Oracle DB (dev)

### Účel:

Pre vývoj a testovanie namiesto reálneho Oracle API použijeme CSV súbor.

### Súbor:

**Cesta:** `/home/posam/faktury-app/oracle_partners.csv`

**Formát:**
- Oddeľovač: `;` (semicolon)
- Encoding: UTF-8 with BOM (kvôli diakritike)
- Prázdne hodnoty: `""` alebo `"0"` → považujú sa za NULL

**Aktuálna štruktúra (27,095 partnerov):**
```csv
P.č.;IČO;DIČ;IČ DPH;Názov;Ulica;PSČ;Mesto;Mena;Krajina
28609;35950544;2022044431;SK2022044431;A & A Szabó s.r.o.;216;90301;Kostolná pri Dunaji;EUR;Slovenská Republika
29162;;;0;A & B Computer services;High Street;de554hd;Somercotes;EUR;Veľká Británia a Sev. Írsko
16361;35818905;2020260330;SK2020260330;A - INVESTAV, s. r. o.;Krížna 52;82108;Bratislava 2;EUR;Slovenská Republika
30163;;;;8121 Georgia Ave;Suite 504;MD 20910;Silver Spring;EUR;USA
```

**Poznámky:**
- `P.č.` = oracle_id (unikátny identifikátor v ERP)
- Zahraničné faktúry často nemajú IČO, DIČ (hodnota "0" alebo prázdne)
- `Mena`: EUR, USD, GBP...
- `Krajina`: Slovenská Republika, USA, Veľká Británia...

### Pomocná tabuľka v SQLite:

```sql
CREATE TABLE oracle_partners (
    oracle_id INTEGER PRIMARY KEY,
    ico TEXT,
    dic TEXT,
    ic_dph TEXT,
    name TEXT NOT NULL,
    ulica TEXT,
    psc TEXT,
    mesto TEXT,
    mena TEXT,
    krajina TEXT
)
```

**Nové stĺpce (rozšírené):**
- `ulica` - Adresa partnera
- `psc` - Poštové smerovacie číslo
- `mesto` - Mesto
- `mena` - Mena partnera (EUR, USD, GBP...)
- `krajina` - Krajina partnera

**Výhody:**
- Lepšia identifikácia zahraničných partnerov (podľa krajiny)
- Možnosť validácie adresy na faktúre vs ERP
- Filtrovanie podľa meny a krajiny

### Automatická synchronizácia:

**Pred každým vyhľadávaním:**

```python
import os
import csv
from datetime import datetime

CSV_PATH = '/home/posam/faktury-app/oracle_partners.csv'
LAST_SYNC_FILE = '/home/posam/faktury-app/.oracle_sync_timestamp'

def sync_oracle_partners_if_needed():
    """
    Synchronizuje CSV do pomocnej tabuľky ak je CSV novší.
    """
    # Zisti čas posledného importu
    last_sync = 0
    if os.path.exists(LAST_SYNC_FILE):
        with open(LAST_SYNC_FILE, 'r') as f:
            last_sync = float(f.read().strip())

    # Zisti modified time CSV
    csv_mtime = os.path.getmtime(CSV_PATH)

    # Ak CSV je novší → Import
    if csv_mtime > last_sync:
        print("CSV súbor sa zmenil, synchronizujem...")
        import_oracle_partners_from_csv()

        # Ulož čas importu
        with open(LAST_SYNC_FILE, 'w') as f:
            f.write(str(datetime.now().timestamp()))

        print("Synchronizácia dokončená.")

def import_oracle_partners_from_csv():
    """
    Importuje CSV do oracle_partners tabuľky.
    Ošetruje UTF-8 BOM, prázdne hodnoty a "0" ako NULL.
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        # Vymaž staré dáta
        cursor.execute('DELETE FROM oracle_partners')

        # Pomocná funkcia na normalizáciu prázdnych hodnôt
        def normalize(value):
            """Konvertuje prázdne stringy alebo '0' na None."""
            if not value or value.strip() in ['', '0']:
                return None
            return value.strip()

        # Načítaj CSV s UTF-8 BOM handling
        with open(CSV_PATH, 'r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f, delimiter=';')

            for row in reader:
                cursor.execute('''
                    INSERT INTO oracle_partners (
                        oracle_id, ico, dic, ic_dph, name,
                        ulica, psc, mesto, mena, krajina
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    int(row['P.č.']),              # oracle_id
                    normalize(row['IČO']),         # ico
                    normalize(row['DIČ']),         # dic
                    normalize(row['IČ DPH']),      # ic_dph
                    row['Názov'].strip(),          # name (vždy vyžadované)
                    normalize(row['Ulica']),       # ulica
                    normalize(row['PSČ']),         # psc
                    normalize(row['Mesto']),       # mesto
                    normalize(row['Mena']),        # mena
                    normalize(row['Krajina'])      # krajina
                ))

        conn.commit()
        print(f"Importovaných {cursor.rowcount} partnerov z CSV.")

    except Exception as e:
        print(f"Chyba pri importe CSV: {str(e)}")
        conn.rollback()
    finally:
        conn.close()
```

### Oracle service wrapper:

**Súbor:** `backend/services/oracle_service.py`

```python
"""
Oracle service wrapper.
Pre vývoj používa CSV, pre produkciu Oracle API.
"""

import os
from db.models import get_db_connection

USE_CSV = os.getenv('USE_CSV_ORACLE', 'true').lower() == 'true'

def oracle_lookup(ico=None, dic=None, ic_dph=None):
    """
    Nájde partnera podľa IČO, DIČ alebo IČ DPH.
    """
    if USE_CSV:
        return _csv_lookup(ico, dic, ic_dph)
    else:
        return _oracle_api_lookup(ico, dic, ic_dph)

def _csv_lookup(ico, dic, ic_dph):
    """CSV implementácia."""
    from .csv_oracle import sync_oracle_partners_if_needed

    # Sync ak treba
    sync_oracle_partners_if_needed()

    conn = get_db_connection()
    cursor = conn.cursor()

    # Hľadaj podľa IČO, DIČ alebo IČ DPH
    conditions = []
    params = []

    if ico:
        conditions.append('ico = ?')
        params.append(ico)
    if dic:
        conditions.append('dic = ?')
        params.append(dic)
    if ic_dph:
        conditions.append('ic_dph = ?')
        params.append(ic_dph)

    if not conditions:
        return None

    query = f"SELECT * FROM oracle_partners WHERE {' OR '.join(conditions)}"
    cursor.execute(query, params)

    result = cursor.fetchone()
    conn.close()

    return dict(result) if result else None

def _oracle_api_lookup(ico, dic, ic_dph):
    """Oracle API implementácia (TODO)."""
    # TODO: Implementovať Oracle API volanie
    raise NotImplementedError("Oracle API nie je ešte implementované")

def oracle_search_by_name(text, limit=10):
    """
    Vyhľadá partnerov podľa názvu.
    """
    if USE_CSV:
        return _csv_search_by_name(text, limit)
    else:
        return _oracle_api_search_by_name(text, limit)

def _csv_search_by_name(text, limit):
    """CSV implementácia."""
    from .csv_oracle import sync_oracle_partners_if_needed
    import unicodedata

    # Sync ak treba
    sync_oracle_partners_if_needed()

    # Normalizuj text (odstráň diakritiku)
    normalized = remove_diacritics(text.lower())

    conn = get_db_connection()
    cursor = conn.cursor()

    # SQLite nemá built-in funkciu na odstránenie diakritiky
    # Musíme načítať všetkých a filtrovať v Pythone
    cursor.execute('SELECT * FROM oracle_partners')
    results = []

    for row in cursor.fetchall():
        name_normalized = remove_diacritics(row['name'].lower())
        if normalized in name_normalized:
            results.append(dict(row))
            if len(results) >= limit:
                break

    conn.close()
    return results

def remove_diacritics(text):
    """
    Odstráni diakritiku z textu.
    """
    import unicodedata
    return ''.join(
        c for c in unicodedata.normalize('NFD', text)
        if unicodedata.category(c) != 'Mn'
    )

def _oracle_api_search_by_name(text, limit):
    """Oracle API implementácia (TODO)."""
    raise NotImplementedError("Oracle API nie je ešte implementované")
```

### Použitie:

```python
from services.oracle_service import oracle_lookup, oracle_search_by_name

# Pri uploade faktúry
partner = oracle_lookup(ico='52664058', dic='2121106768', ic_dph='SK2121106768')

# Pri vyhľadávaní
results = oracle_search_by_name('hkk moto', limit=10)
```

### Prepínanie medzi CSV a Oracle API:

**.env súbor:**
```
# Pre vývoj
USE_CSV_ORACLE=true

# Pre produkciu
USE_CSV_ORACLE=false
ORACLE_DB_HOST=...
ORACLE_DB_USER=...
ORACLE_DB_PASSWORD=...
```

---

## 🎨 UI zmeny

### 1. FakturyList.jsx - Odstránenie tlačidla "Extrahovať"

**PRED:**
```jsx
{!faktura.invoice_number && (
  <button onClick={() => handleExtract(faktura)}>
    Extrahovať
  </button>
)}
<button onClick={() => onSelectFaktura(faktura)}>
  Editovať
</button>
```

**PO:**
```jsx
<button onClick={() => onSelectFaktura(faktura)}>
  Editovať
</button>
```

**Dôvod:** Tlačidlo "Extrahovať" bolo zbytočné v zozname faktúr. Extrahovanie sa rieši vo ValidationPanel.

---

### 2. ValidationPanel.jsx - Dynamické tlačidlá

**Panel-header:**

```jsx
<div className="panel-header">
  <button onClick={onBack}>← Späť</button>
  <h2>Validácia faktúry #{faktura.id}</h2>

  {/* Identifikátor partnera */}
  {formData.partner_id && (
    <div className="partner-info">
      Partner: {formData.supplier_name} (ID: {formData.partner_id})
    </div>
  )}

  {/* Tlačidlá - závisí od stavu automatiky */}
  {!partnerHasAutomation && (
    <>
      <button
        onClick={handleExtract}
        disabled={extracting}
        className="extract-btn"
      >
        {extracting ? 'Extrahujem...' : (formData.invoice_number ? '🔄 Extrahovať znova' : 'Extrahovať údaje')}
      </button>
      <button
        onClick={handleApplyTemplate}
        disabled={extracting || !hasTemplate}
        className="template-btn"
        title={hasTemplate ? 'Použije uloženú šablónu od partnera' : 'Partner nemá šablónu'}
      >
        {extracting ? 'Aplikujem...' : '🎯 Použiť šablónu'}
      </button>
    </>
  )}

  {partnerHasAutomation && (
    <button
      onClick={handleDeactivateAutomation}
      className="btn-warning"
      title="Deaktivovať automatické schvaľovanie"
    >
      ⚠️ Deaktivovať automatiku
    </button>
  )}
</div>
```

---

### 3. Identifikátorové polia - ENTER lookup

**IČO, DIČ, IČ DPH:**

```jsx
<div className="form-field">
  <label>
    IČO *
    {activeField === 'ico' && <span className="active-field-indicator">✓ Aktívne</span>}
  </label>
  <input
    type="text"
    value={formData.ico}
    onChange={(e) => handleInputChange('ico', e.target.value)}
    onFocus={() => setActiveField('ico')}
    onKeyPress={(e) => handleIdentifierKeyPress('ico', formData.ico, e)}
    placeholder="46576371"
    className={activeField === 'ico' ? 'active-field' : ''}
  />
  {searching && <span className="searching">🔍 Hľadám...</span>}
</div>
```

**Handler:**

```jsx
const [searching, setSearching] = useState(false);

const handleIdentifierKeyPress = async (field, value, event) => {
  if (event.key === 'Enter' && value.trim()) {
    setSearching(true);

    try {
      const result = await searchPartner({ field, text: value });

      if (result.found) {
        // Autodoplnenie
        setFormData(prev => ({
          ...prev,
          partner_id: result.partner.oracle_id,
          supplier_name: result.partner.name,
          ico: result.partner.ico || prev.ico,
          dic: result.partner.dic || prev.dic,
          ic_dph: result.partner.ic_dph || prev.ic_dph
        }));

        alert(`Partner nájdený: ${result.partner.name}`);

        // Skontroluj, či má šablónu
        checkPartnerTemplate(result.partner.oracle_id);
      } else {
        alert('Partner nenájdený v ERP. Skontroluj údaj alebo vytvor partnera v ERP.');
      }
    } catch (error) {
      alert('Chyba pri vyhľadávaní: ' + error.message);
    } finally {
      setSearching(false);
    }
  }
};
```

---

### 4. Názov dodávateľa - Dropdown vyhľadávanie

```jsx
const [nameSearchResults, setNameSearchResults] = useState([]);
const [showNameDropdown, setShowNameDropdown] = useState(false);

const handleNameSearch = async (text) => {
  if (text.length < 2) {
    setShowNameDropdown(false);
    return;
  }

  setSearching(true);

  try {
    const results = await searchPartner({ field: 'name', text });

    if (results.results && results.results.length > 0) {
      setNameSearchResults(results.results);
      setShowNameDropdown(true);
    } else {
      setShowNameDropdown(false);
      alert('Žiadni partneri nenájdení. Spresni vyhľadávanie.');
    }

    if (results.truncated) {
      alert(`Nájdených viac ako ${results.results.length} partnerov. Spresni vyhľadávanie.`);
    }
  } catch (error) {
    alert('Chyba pri vyhľadávaní: ' + error.message);
  } finally {
    setSearching(false);
  }
};

const handleNameKeyPress = async (event) => {
  if (event.key === 'Enter') {
    await handleNameSearch(formData.supplier_name);
  }
};

const selectPartnerFromDropdown = (partner) => {
  setFormData(prev => ({
    ...prev,
    partner_id: partner.oracle_id,
    supplier_name: partner.name,
    ico: partner.ico || '',
    dic: partner.dic || '',
    ic_dph: partner.ic_dph || ''
  }));
  setShowNameDropdown(false);

  // Skontroluj šablónu
  checkPartnerTemplate(partner.oracle_id);
};

// UI
<div className="form-field full-width">
  <label>
    Názov dodávateľa
    {activeField === 'supplier_name' && <span className="active-field-indicator">✓ Aktívne</span>}
  </label>
  <div className="autocomplete-wrapper">
    <input
      type="text"
      value={formData.supplier_name}
      onChange={(e) => handleInputChange('supplier_name', e.target.value)}
      onFocus={() => setActiveField('supplier_name')}
      onKeyPress={handleNameKeyPress}
      placeholder="Alza.sk s.r.o. (stlač ENTER pre vyhľadávanie)"
      className={activeField === 'supplier_name' ? 'active-field' : ''}
    />
    {searching && <span className="searching">🔍 Hľadám...</span>}

    {showNameDropdown && (
      <div className="partner-dropdown">
        {nameSearchResults.map(partner => (
          <div
            key={partner.oracle_id}
            className="partner-dropdown-item"
            onClick={() => selectPartnerFromDropdown(partner)}
          >
            <strong>{partner.name}</strong>
            <div className="partner-identifiers">
              {partner.ico && <span>IČO: {partner.ico}</span>}
              {partner.dic && <span>DIČ: {partner.dic}</span>}
              {partner.ic_dph && <span>IČ DPH: {partner.ic_dph}</span>}
            </div>
          </div>
        ))}
      </div>
    )}
  </div>
</div>
```

**CSS:**

```css
.autocomplete-wrapper {
  position: relative;
}

.partner-dropdown {
  position: absolute;
  top: 100%;
  left: 0;
  right: 0;
  background: white;
  border: 1px solid #ccc;
  border-top: none;
  max-height: 300px;
  overflow-y: auto;
  z-index: 1000;
  box-shadow: 0 4px 6px rgba(0,0,0,0.1);
}

.partner-dropdown-item {
  padding: 10px;
  cursor: pointer;
  border-bottom: 1px solid #eee;
}

.partner-dropdown-item:hover {
  background: #f5f5f5;
}

.partner-dropdown-item strong {
  display: block;
  margin-bottom: 5px;
}

.partner-identifiers {
  font-size: 0.85em;
  color: #666;
}

.partner-identifiers span {
  margin-right: 15px;
}

.searching {
  position: absolute;
  right: 10px;
  top: 50%;
  transform: translateY(-50%);
  color: #666;
  font-size: 0.9em;
}
```

---

### 5. Tlačidlo "Schváliť" - Rozšírená validácia

```jsx
<button
  onClick={() => handleValidate('schvalena')}
  className="btn btn-approve"
  disabled={!validationState.isValid || !formData.partner_id}
  title={
    !formData.partner_id
      ? 'Nemožno schváliť - dodávateľ nebol identifikovaný v ERP'
      : validationState.hasChanges
      ? 'Nemožno schváliť - boli robené manuálne úpravy. Použite "Uložiť zmeny".'
      : validationState.missingFields.length > 0
      ? `Nemožno schváliť - chýbajú povinné polia: ${validationState.missingFields.join(', ')}`
      : validationState.errors.length > 0
      ? 'Nemožno schváliť - opravte chyby'
      : 'Schváliť faktúru'
  }
>
  ✓ Schváliť
</button>
```

---

## 📝 Implementačné poznámky

### Poradie implementácie:

1. **CSV simulácia Oracle** (najprv, aby sme mohli testovať)
   - Vytvor `oracle_partners.csv`
   - Vytvor `oracle_partners` tabuľku
   - Implementuj sync logiku
   - Vytvor `oracle_service.py` wrapper

2. **Migrácia DB schémy**
   - Vytvor `migrate_oracle_integration.py`
   - Spusti migráciu
   - Otestuj novú schému

3. **Upload s automatickou identifikáciou**
   - Uprav upload endpoint
   - Pridaj OCR identifikátorov
   - Pridaj Oracle lookup
   - Otestuj

4. **Vyhľadávanie partnera**
   - Implementuj ENTER handler na identifikátoroch
   - Implementuj dropdown vyhľadávanie podľa názvu
   - Autodoplnenie údajov z Oracle
   - Otestuj

5. **Tlačidlá v UI**
   - Odstráň "Extrahovať" z FakturyList
   - Dynamické tlačidlá v ValidationPanel
   - Tlačidlo "Deaktivovať automatiku"
   - Otestuj

6. **Validácia a automatika**
   - Rozšír validáciu tlačidla "Schváliť"
   - Implementuj počítadlo + aktiváciu automatiky
   - Automatické spracovanie pri uploade
   - Otestuj

7. **Deaktivácia automatiky**
   - Endpoint pre deaktiváciu
   - UI tlačidlo + potvrdenie
   - Otestuj

### Testovanie:

**1. CSV import:**
```bash
# Vytvor testovací CSV
echo "oracle_id;ico;dic;ic_dph;name" > oracle_partners.csv
echo "12345;52664058;2121106768;SK2121106768;HKK MOTO s.r.o." >> oracle_partners.csv
echo "12346;46576371;2023501689;SK2023501689;Alza.sk, a.s." >> oracle_partners.csv

# Spusti backend → Malo by automaticky načítať CSV
```

**2. Upload s identifikáciou:**
```bash
# Upload faktúry od HKK MOTO
# Malo by automaticky nájsť partnera a predplniť údaje
```

**3. Vyhľadávanie:**
```bash
# Otvor faktúru s neznámym dodávateľom
# Zadaj IČO: 52664058 → ENTER
# Malo by nájsť a predplniť

# Zadaj názov: "hkk" → ENTER
# Malo by zobraziť dropdown s HKK MOTO
```

**4. Automatika:**
```bash
# Schváľ 10 faktúr od HKK MOTO
# Pri 10. by malo prísť oznámenie o aktivácii automatiky
# Upload 11. faktúry → Malo by sa automaticky spracovať
```

---

## 🚀 Ďalšie kroky

1. **Vytvor CSV súbor** s testovacími partnermi
2. **Spusti migráciu DB**
3. **Implementuj CSV sync**
4. **Postupne implementuj ostatné funkcie**
5. **Testuj na každom kroku**

---

**Koniec návrhu**
**Verzia:** 1.0
**Dátum:** 2025-10-30
