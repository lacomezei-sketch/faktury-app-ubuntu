# 🔄 Oracle ERP Synchronizácia - Workflow

**Dátum:** 2025-11-03
**Verzia:** 1.0
**Status:** ✅ Implementované a otestované

---

## 📋 Prehľad

Automatická synchronizácia Oracle ERP partnerov do lokálnej SQLite databázy.

### Kľúčové vlastnosti:

- ✅ **Automatická synchronizácia** - pri prvom použití po zmene CSV
- ✅ **Timestamp tracking** - sleduje čas poslednej synchronizácie
- ✅ **Zero maintenance** - nie je potrebný cron job ani manuálne spustenie
- ✅ **Rýchla detekcia zmien** - porovnanie modified time súborov
- ✅ **Bezpečná** - atomická operácia, rollback pri chybe

---

## 🔄 Workflow: Pridanie nového partnera v ERP

### 1️⃣ Vytvorenie partnera v Oracle ERP

```
Používateľ vytvorí nového partnera v Oracle ERP:
  - Názov: "Nová firma s.r.o."
  - IČO: 12345678
  - DIČ: 2012345678
  - IČ DPH: SK2012345678
  - Oracle ID: 99999 (pridelí ERP)
```

### 2️⃣ Export partnerov do CSV

```
V Oracle ERP:
  1. Spusti export partnerov
  2. Formát: CSV (delimiter: ";", encoding: UTF-8-sig)
  3. Stĺpce: P.č., IČO, DIČ, IČ DPH, Názov, Ulica, PSČ, Mesto, Mena, Krajina
  4. Stiahni oracle_partners.csv
```

### 3️⃣ Nahranie CSV na RPI

```bash
# Z lokálneho PC (Windows/Mac/Linux)
scp oracle_partners.csv posam@192.168.115.142:/home/posam/faktury-app/

# Alebo cez WinSCP / FileZilla
# Cieľová cesta: /home/posam/faktury-app/oracle_partners.csv
```

**DÔLEŽITÉ:** Súbor MUSÍ byť nahraný na presne túto cestu:
```
/home/posam/faktury-app/oracle_partners.csv
```

### 4️⃣ Automatická synchronizácia

```
Pri prvom uploade faktúry ALEBO pri prvom vyhľadávaní partnera:
  ↓
oracle_service.sync_if_needed() sa zavolá automaticky
  ↓
Porovná modified time CSV vs. timestamp poslednej synchronizácie
  ↓
┌─────────────────────────────────────┬────────────────────────────────┐
│ CSV JE NOVŠÍ (alebo prvý krát)     │ CSV NIE JE NOVŠÍ               │
├─────────────────────────────────────┼────────────────────────────────┤
│ 1. Spustí import_oracle_partners.py │ Skip synchronizáciu            │
│ 2. Importuje všetkých partnerov    │ Použije existujúce dáta z DB   │
│ 3. Vytvorí indexy                   │                                │
│ 4. Uloží nový timestamp             │                                │
│ 5. Partner je OKAMŽITE dostupný    │                                │
└─────────────────────────────────────┴────────────────────────────────┘
```

### 5️⃣ Verifikácia

```bash
# Skontroluj timestamp poslednej synchronizácie
cat /home/posam/faktury-app/.oracle_sync_timestamp

# Výstup: 1730635027.898945 (Unix timestamp)

# Skontroluj počet partnerov v DB
python -c "
from backend.services.oracle_service import get_stats
stats = get_stats()
print(f'Celkom partnerov: {stats[\"total\"]}')
"

# Výstup: Celkom partnerov: 27091 (alebo viac ak pribudol nový)
```

---

## 🧪 Testovanie

### Manuálny test:

```bash
cd /home/posam/faktury-app

# Test automatickej synchronizácie
python test_auto_sync.py
```

### Očakávaný výstup:

```
[OK] Automaticka synchronizacia funguje!

Workflow:
  1. Prve volanie -> synchronizacia prebehla
  2. Druhe volanie -> synchronizacia preskocena (CSV nie je novsi)
  3. Zmena CSV -> synchronizacia prebehla
```

### Simulácia zmeny CSV:

```bash
# Zmení modified time CSV súboru (simuluje nový export z ERP)
touch /home/posam/faktury-app/oracle_partners.csv

# Pri ďalšom uploade faktúry -> automatická synchronizácia!
```

---

## 📁 Súbory

### Hlavné súbory:

| Súbor | Účel |
|-------|------|
| `/home/posam/faktury-app/oracle_partners.csv` | CSV export z Oracle ERP (27,091+ partnerov) |
| `/home/posam/faktury-app/.oracle_sync_timestamp` | Timestamp poslednej synchronizácie |
| `backend/db/import_oracle_partners.py` | Import script (volaný automaticky) |
| `backend/services/oracle_service.py` | Automatická synchronizácia + lookup funkcie |
| `database/faktury.db` → `oracle_partners` | Tabuľka s partnermi (27,091+ záznamov) |

### Pomocné súbory:

| Súbor | Účel |
|-------|------|
| `test_auto_sync.py` | Test automatickej synchronizácie |
| `ORACLE_SYNC_WORKFLOW.md` | Tento dokument |

---

## ⚙️ Technické detaily

### Funkcia: `sync_if_needed()`

```python
def sync_if_needed() -> bool:
    """
    Automatická synchronizácia CSV -> DB ak je CSV novší.

    Returns:
        True = synchronizácia prebehla
        False = nebola potrebná
    """
```

### Kde sa volá?

```python
lookup_by_ico()      → sync_if_needed()
lookup_by_dic()      → sync_if_needed()
lookup_by_ic_dph()   → sync_if_needed()
search_by_name()     → sync_if_needed()
```

**Poznámka:** `lookup_by_any_identifier()` NEVOLÁ sync, pretože volá ostatné funkcie ktoré už sync majú.

### Timestamp súbor:

```bash
# Cesta
/home/posam/faktury-app/.oracle_sync_timestamp

# Formát
1730635027.898945  # Unix timestamp (float)

# Význam
Čas poslednej synchronizácie (datetime.now().timestamp())
```

### Porovnanie časov:

```python
csv_mtime = os.path.getmtime(CSV_PATH)  # Modified time CSV
last_sync = float(open(TIMESTAMP_FILE).read())  # Last sync time

if csv_mtime > last_sync:
    # CSV je novší -> SYNCHRONIZUJ
```

---

## 🔍 Debugging

### Problém: Partner sa nenachádza po nahratí CSV

**Riešenie:**

```bash
# 1. Skontroluj, či CSV existuje
ls -lh /home/posam/faktury-app/oracle_partners.csv

# 2. Skontroluj modified time CSV
stat /home/posam/faktury-app/oracle_partners.csv | grep Modify

# 3. Skontroluj timestamp poslednej synchronizácie
cat /home/posam/faktury-app/.oracle_sync_timestamp

# 4. Vymaž timestamp a zavolaj lookup (spustí sync)
rm /home/posam/faktury-app/.oracle_sync_timestamp
python -c "from backend.services.oracle_service import lookup_by_ico; print(lookup_by_ico('12345678'))"

# 5. Skontroluj logy
tail -f backend.log | grep SYNC
```

### Problém: Synchronizácia sa nespúšťa

**Možné príčiny:**

1. CSV nie je novší ako timestamp
   - **Riešenie:** `touch oracle_partners.csv`

2. Timestamp súbor neexistuje
   - **Riešenie:** Pri prvom volaní sa vytvorí automaticky

3. CSV je na zlej ceste
   - **Riešenie:** Skontroluj `CSV_PATH` v `oracle_service.py`

### Manuálne spustenie importu:

```bash
cd /home/posam/faktury-app
source venv/bin/activate
python backend/db/import_oracle_partners.py
```

---

## 📊 Štatistiky

### Počet partnerov:

```python
from backend.services.oracle_service import get_stats

stats = get_stats()
# {
#   'total': 27091,
#   'with_ico': 19158,
#   'with_dic': 16264,
#   'with_ic_dph': 12428,
#   'with_name': 27091
# }
```

### Performance:

| Operácia | Čas |
|----------|-----|
| Prvá synchronizácia | ~10-15 sekúnd (27,091 partnerov) |
| Lookup by IČO (s indexom) | <1 ms |
| Search by name (fuzzy) | 10-50 ms |
| Porovnanie timestampov | <1 ms |

---

## ✅ Výhody tohto riešenia

| Feature | Benefit |
|---------|---------|
| **Automatická** | Nie je potrebný cron job ani manuálne spustenie |
| **Bezpečná** | Atomická operácia, rollback pri chybe |
| **Rýchla** | Porovnanie timestampov je okamžité |
| **Transparentná** | Používateľ nemusí vedieť o synchronizácii |
| **Robustná** | Funguje aj keď CSV chýba (skip sync) |

---

## 🚀 Budúce vylepšenia (optional)

1. **Inkrementálny update** namiesto full reload
   - Len nové/zmenené záznamy
   - Rýchlejšia synchronizácia

2. **Webhook z ERP** namiesto polling
   - ERP zavolá API endpoint po exporte
   - Okamžitá synchronizácia

3. **Background job** pre synchronizáciu
   - Neblokuje lookup operácie
   - Celery / Redis queue

4. **Notifikácia** po synchronizácii
   - Email/Slack po úspešnej synchronizácii
   - Upozornenie pri chybe

---

**Koniec dokumentácie**
**Implementované a otestované:** ✅
**Dátum:** 2025-11-03
