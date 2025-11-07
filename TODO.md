Tlačidlo Odmietnuť zmeniť na vymazať faktúru, pre prípady duplicitného nahratia, faktúra nám nepatrí apodobne
preveriť, či viacnásobne spustené procesy frontend a beckend nie sú spôsobené tým, že sa nedohlasuje z Web UI


# TODO List - Faktúry App

Prioritizovaný zoznam úloh pre projekt spracovania faktúr.

**Aktualizované:** 2025-10-28 13:45

---

## 🔴 Vysoká priorita (Urobiť ako prvé)

### 1. Zlepšiť OCR extrakciu ⏳
**Status:** Naplánované
**Odhadovaný čas:** 2-3 hodiny
**Súbory:** `backend/services/extraction_service.py`, `requirements.txt`

**Úlohy:**
- [ ] Nainštalovať PaddleOCR alebo EasyOCR
- [ ] Implementovať nový OCR engine
- [ ] Vytvoriť comparison test (Tesseract vs nový engine)
- [ ] Otestovať na 5+ reálnych faktúrach
- [ ] Zaznamenať presnosť extrakcie

**Poznámky:**
- PaddleOCR: Lepšia presnosť, ale väčšia inštalácia
- EasyOCR: Jednoduchšia inštalácia, slovenčina support
- Začať s EasyOCR ako prvé

**Akceptačné kritériá:**
- Presnosť extrakcie >85%
- Správne extrahované IČO, sumy, dátumy

---

### 2. Otestovať validáciu tlačidla "Schváliť" ⏳
**Status:** Implementované, potrebné testovanie
**Odhadovaný čas:** 30 minút
**Súbory:** `frontend/src/components/ValidationPanel.jsx`

**Úlohy:**
- [ ] Nahrať testovaciu faktúru cez UI
- [ ] Spustiť extrakciu údajov
- [ ] Overiť, že tlačidlo "Schváliť" je disabled pri chýbajúcich poliach
- [ ] Doplniť chýbajúce polia manuálne
- [ ] Overiť, že tlačidlo sa aktivuje
- [ ] Schváliť faktúru a overiť zápis do DB

**Akceptačné kritériá:**
- Tlačidlo disabled pri chýbajúcich poliach
- Zobrazujú sa validačné správy
- Po doplnení polí sa tlačidlo aktivuje
- Schválenie funguje

---

### 3. Skontrolovať databázové operácie 🔍
**Status:** Naplánované
**Odhadovaný čas:** 1 hodina
**Súbory:** `backend/models/`, databázové súbory

**Úlohy:**
- [ ] Overiť, že sa všetky extrahované údaje ukladajú do DB
- [ ] Skontrolovať vzťahy medzi tabuľkami (faktury ↔ partners)
- [ ] Overiť, že sa ukladajú korektúry pri manuálnych zmenách
- [ ] Skontrolovať extraction_history záznamy
- [ ] Napísať SQL query na kontrolu integrity

**Akceptačné kritériá:**
- Všetky polia sa ukladajú správne
- Vzťahy medzi tabuľkami fungujú
- Korektúry sa zaznamenávajú

---

## 🟡 Stredná priorita (Dôležité, ale nie urgentné)

### 4. Automatika schvaľovania - testovanie 🤖
**Status:** Backend implementovaný, neotestované
**Odhadovaný čas:** 1 hodina

**Úlohy:**
- [ ] Vytvoriť 10 testovacích faktúr od jedného partnera
- [ ] Postupne ich nahrať a schváliť
- [ ] Overiť, že sa počítadlo zväčšuje
- [ ] Pri 10. faktúre overiť aktiváciu automatiky
- [ ] Skontrolovať, že sa 11. faktúra automaticky schvaľuje

**Akceptačné kritériá:**
- Partner má flag `automatika_enabled = true` po 10 faktúrach
- 11. faktúra sa automaticky schvaľuje
- Zobrazuje sa notifikácia o aktivácii

---

### 5. Implementovať tracking korektúr 📊
**Status:** Čiastočne hotové
**Odhadovaný čas:** 2 hodiny

**Úlohy:**
- [ ] Doplniť tracking zmien v `ValidationPanel.jsx`
- [ ] Zaznamenávať, ktoré polia boli zmenené
- [ ] Uložiť korektúry do DB pri save
- [ ] Vytvoriť analytics view pre korektúry
- [ ] Zobraziť štatistiku na Analytics komponente

**Akceptačné kritériá:**
- Každá zmena sa zaznamenáva
- V analytics vidieť najčastejšie chyby
- Dáta pre Machine Learning pipeline

---

### 6. Zlepšiť UX frontendu 🎨
**Status:** Základná funkcionalita hotová
**Odhadovaný čas:** 2 hodiny

**Úlohy:**
- [ ] Lepšie loading stavy (spinner, progress bar)
- [ ] Error handling s user-friendly správami
- [ ] Toast notifikácie namiesto alert()
- [ ] Keyboard shortcuts (Enter = Uložiť, etc.)
- [ ] Highlight zmeneného poľa
- [ ] Undo/Redo funkcionalita

**Akceptačné kritériá:**
- Žiadne alert() popupy
- Prehľadné loading stavy
- Používateľsky prívetivé chybové hlášky

---

## 🟢 Nízka priorita (Nice to have)

### 7. Export funkcionalita 📤
**Status:** Backend čiastočne hotový
**Odhadovaný čas:** 1-2 hodiny

**Úlohy:**
- [ ] Implementovať export jednotlivej faktúry
- [ ] Hromadný export (všetky schválené faktúry)
- [ ] Export formáty: JSON, CSV, Excel
- [ ] Frontend UI pre export
- [ ] Download link po exporte

---

### 8. User authentication 🔐
**Status:** Zatiaľ hardcoded operator
**Odhadovaný čas:** 4-6 hodín

**Úlohy:**
- [ ] Navrhnúť autentifikačný systém (JWT?)
- [ ] Vytvoriť login page
- [ ] Implementovať backend auth
- [ ] Uložiť logged user do session
- [ ] Zaznamenávať operátora pri všetkých operáciách

---

### 9. Pokročilá analytika 📈
**Status:** Základy hotové
**Odhadovaný čas:** 3-4 hodiny

**Úlohy:**
- [ ] Dashboard s KPI metrikami
- [ ] Grafy časových radov
- [ ] Porovnanie presnosti OCR
- [ ] Top dodávatelia
- [ ] Priemerný čas spracovania faktúry

---

### 10. Machine Learning pipeline 🧠
**Status:** Naplánované do budúcnosti
**Odhadovaný čas:** 8-12 hodín

**Úlohy:**
- [ ] Zbierať tréningové dáta z korektúr
- [ ] Vytvoriť dataset
- [ ] Natrénovať vlastný model
- [ ] Integrovať do extrakcie
- [ ] A/B testing

---

## 🐛 Známe bugy a problémy

### Bug #1: Extrakcia má nízku presnosť
**Priorita:** Vysoká
**Status:** V riešení (TODO #1)
**Súbory:** `backend/services/extraction_service.py`

### Bug #2: Alert() popupy nie sú user-friendly
**Priorita:** Stredná
**Status:** Naplánované (TODO #6)
**Súbory:** Všetky frontend komponenty

### Bug #3: Chýbajú loading stavy
**Priorita:** Stredná
**Status:** Naplánované (TODO #6)
**Súbory:** Frontend komponenty

---

## 📌 Quick wins (Rýchle vylepšenia)

- [ ] Pridať tooltips na všetky polia (5 min)
- [ ] Zlepšiť CSS responsive design (15 min)
- [ ] Pridať favicon (2 min)
- [ ] Opraviť warning v console (10 min)
- [ ] Pridať keyboard focus styling (10 min)

---

## 🎯 Sprint plán (najbližšie kroky)

### Týždeň 1:
1. Implementovať PaddleOCR/EasyOCR
2. Otestovať validáciu
3. Skontrolovať databázu

### Týždeň 2:
4. Otestovať automatiku
5. Doplniť tracking korektúr
6. Zlepšiť UX

### Týždeň 3+:
7-10. Podľa potrieb a času 


---

## 💾 Ako používať tento súbor:

1. **Na začiatku session:** Prečítaj aktuálne TODO
2. **Počas práce:** Označuj [ ] → [x] dokončené úlohy
3. **Koniec session:** Aktualizuj stav úloh
4. **Git commit:** Zahrň tento súbor do commitu

**Poznámka:** Tento súbor je living document - priebežne sa aktualizuje!
