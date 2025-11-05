# Migrácia Faktúry App: Raspberry Pi → Ubuntu Desktop

**Dátum:** 2025-11-04
**Cieľ:** Presunúť celý projekt z Raspberry Pi do VirtualBox Ubuntu Desktop 22.04 LTS

---

## 📋 PRED MIGRÁCIOU (na RPI)

### 1. GitHub účet
- Vytvorte si účet na https://github.com (ak nemáte)
- Vytvorte nový **private repository**: `faktury-app`

### 2. GitHub Personal Access Token (PAT)
```bash
# Vygenerujte PAT na: https://github.com/settings/tokens
# Settings → Developer settings → Personal access tokens → Tokens (classic)
# Vytvoriť nový token s oprávnením: repo (full control)
# Token bude vyzerať: ghp_xxxxxxxxxxxxxxxxxxxx
# ULOŽTE SI HO - uvidíte ho len raz!
```

### 3. Push na GitHub (z RPI)
```bash
cd /home/posam/faktury-app

# Pridať FUNCNOST_SYSTEMU.md a MIGRATION.md
git add FUNCNOST_SYSTEMU.md MIGRATION.md
git commit -m "docs: Pridanie dokumentácie pre migráciu"

# Nastaviť remote (nahraďte YOUR_USERNAME)
git remote add origin https://github.com/YOUR_USERNAME/faktury-app.git

# Push (použite PAT ako heslo)
git push -u origin master
```

### 4. Export databázy
```bash
# Vytvoriť backup databázy (GitHub ignoruje *.db súbory)
cd /home/posam/faktury-app/backend/db
sqlite3 faktury.db ".dump" > faktury_backup.sql

# Pridať SQL backup do git
cd /home/posam/faktury-app
git add backend/db/faktury_backup.sql
git commit -m "chore: Backup databázy pre migráciu"
git push
```

---

## 🖥️ UBUNTU DESKTOP SETUP

### 1. Inštalácia VirtualBox
- Stiahnuť: https://www.virtualbox.org/wiki/Downloads
- Inštalovať na Windows/Mac

### 2. Ubuntu Desktop 22.04 LTS ISO
- Stiahnuť: https://ubuntu.com/download/desktop
- Verzia: **22.04.3 LTS** (cca 4.6 GB)

### 3. Vytvoriť VM vo VirtualBox
```
Názov:    Ubuntu-Faktury
Typ:      Linux
Verzia:   Ubuntu (64-bit)

Pamäť (RAM):      8192 MB (8 GB)
CPU:              6 cores
Disk:             80 GB (dynamicky alokovaný)
Video Memory:     128 MB
Network:          NAT (alebo Bridged)
```

### 4. Inštalovať Ubuntu Desktop
- Nabootovať z ISO
- Jazyk: Slovenčina (alebo English)
- Používateľ: `posam` (rovnaké ako na RPI)
- Heslo: (ľubovoľné)
- Inštalácia: Normal installation + Download updates

**Čas inštalácie: 20-30 minút**

---

## 🔧 KONFIGURÁCIA UBUNTU DESKTOP

### 1. Aktualizovať systém
```bash
sudo apt update
sudo apt upgrade -y
```

### 2. Inštalovať základné nástroje
```bash
sudo apt install -y \
  git \
  curl \
  wget \
  build-essential \
  software-properties-common
```

### 3. Inštalovať Python 3.11+
```bash
# Ubuntu 22.04 má už Python 3.10, ale môžeme upgradeovať
python3 --version  # Skontrolovať verziu

sudo apt install -y \
  python3 \
  python3-pip \
  python3-venv \
  python3-dev
```

### 4. Inštalovať Node.js 20.x (LTS)
```bash
# Pridať NodeSource repozitár
curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -

# Inštalovať Node.js + npm
sudo apt install -y nodejs

# Overiť verzie
node --version   # v20.x.x
npm --version    # v10.x.x
```

### 5. Inštalovať Tesseract OCR
```bash
sudo apt install -y \
  tesseract-ocr \
  tesseract-ocr-slk \
  tesseract-ocr-eng

# Overiť inštaláciu
tesseract --version
```

### 6. Inštalovať SQLite
```bash
sudo apt install -y sqlite3

# Overiť verziu
sqlite3 --version
```

### 7. Inštalovať PDF knižnice (pre pdfplumber/pdf2image)
```bash
sudo apt install -y \
  poppler-utils \
  libtesseract-dev \
  libleptonica-dev
```

---

## 📦 CLONE PROJEKTU Z GITHUB

### 1. Nastavenie Git (ak prvýkrát)
```bash
git config --global user.name "Vaše Meno"
git config --global user.email "vas@email.com"
```

### 2. Clone repository
```bash
cd ~
git clone https://github.com/YOUR_USERNAME/faktury-app.git
cd faktury-app
```

---

## 🐍 BACKEND SETUP

### 1. Vytvoriť Python virtual environment
```bash
cd /home/posam/faktury-app/backend
python3 -m venv venv

# Aktivovať venv
source venv/bin/activate
```

### 2. Inštalovať Python závislosti
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

**Možné chyby:**
- Ak chyba pri `pytesseract`: `sudo apt install tesseract-ocr`
- Ak chyba pri `Pillow`: `sudo apt install libjpeg-dev zlib1g-dev`

### 3. Importovať databázu
```bash
cd /home/posam/faktury-app/backend/db

# Vytvoriť databázu zo SQL backupu
sqlite3 faktury.db < faktury_backup.sql

# Overiť import
sqlite3 faktury.db "SELECT COUNT(*) FROM oracle_partners;"
# Malo by vrátiť: 27107
```

### 4. Spustiť backend
```bash
cd /home/posam/faktury-app/backend
source venv/bin/activate
python app.py
```

**Očakávaný výstup:**
```
 * Running on http://127.0.0.1:5000
```

---

## ⚛️ FRONTEND SETUP

**Otvorte NOVÝ terminál (backend musí bežať na pozadí)**

### 1. Inštalovať npm balíky
```bash
cd /home/posam/faktury-app/frontend
npm install
```

**Čas: 2-3 minúty** (sťahuje React, Vite, atď.)

### 2. Spustiť frontend dev server
```bash
npm run dev
```

**Očakávaný výstup:**
```
VITE v5.4.21  ready in 720 ms

➜  Local:   http://localhost:3000/
➜  Network: http://192.168.x.x:3000/
```

---

## ✅ OVERENIE FUNKČNOSTI

### 1. Otvorte prehliadač (vo VM)
```
http://localhost:3000
```

### 2. Test upload faktúry
- Kliknite "Upload PDF"
- Nahraje faktúru → automatická extrakcia IČO/DIČ
- Partner by sa mal nájsť v Oracle databáze

### 3. Test OCR extrakcie
- Kliknite na pole (napr. "IČO")
- Označte oblasť v PDF
- Text by sa mal extrahovať a vyplniť

### 4. Test šablóny partnera
- Ak je partner G4S Technology Solutions (Oracle ID: 27315)
- Tlačidlo "Aplikovať šablónu" → extrahuje 10 polí

### 5. Test dátumov
- Extrakcia dátumu (napr. "31. 10. 2025")
- Dátumové pole by malo konvertovať na `2025-10-31`

---

## 🔄 AUTOMATICKÝ ŠTART (voliteľné)

### Backend ako systemd služba
```bash
sudo nano /etc/systemd/system/faktury-backend.service
```

```ini
[Unit]
Description=Faktury App Backend
After=network.target

[Service]
Type=simple
User=posam
WorkingDirectory=/home/posam/faktury-app/backend
Environment="PATH=/home/posam/faktury-app/backend/venv/bin"
ExecStart=/home/posam/faktury-app/backend/venv/bin/python app.py

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable faktury-backend
sudo systemctl start faktury-backend
```

### Frontend ako systemd služba
```bash
sudo nano /etc/systemd/system/faktury-frontend.service
```

```ini
[Unit]
Description=Faktury App Frontend
After=network.target

[Service]
Type=simple
User=posam
WorkingDirectory=/home/posam/faktury-app/frontend
ExecStart=/usr/bin/npm run dev

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable faktury-frontend
sudo systemctl start faktury-frontend
```

---

## ❌ ZNÁME PROBLÉMY

### 1. DPH tabuľka - React crash
**Symptóm:** Kliknutie na "Pridať DPH riadok" → biela obrazovka

**Dočasné riešenie:** Používajte manuálne vyplnenie DPH polí namiesto tabuľky

**Dokumentácia:** Pozri `FUNCNOST_SYSTEMU.md` riadok 139-163

---

## 🆘 TROUBLESHOOTING

### Backend nespustí
```bash
# Skontrolovať logy
cd /home/posam/faktury-app/backend
source venv/bin/activate
python app.py
```

### Frontend nespustí
```bash
# Vymazať node_modules a reinstal
cd /home/posam/faktury-app/frontend
rm -rf node_modules package-lock.json
npm install
npm run dev
```

### Tesseract OCR nefunguje
```bash
# Reinstal Tesseract
sudo apt install --reinstall tesseract-ocr tesseract-ocr-slk
tesseract --list-langs  # Malo by ukázať: eng, slk
```

### Databáza prázdna
```bash
cd /home/posam/faktury-app/backend/db
sqlite3 faktury.db

sqlite> SELECT COUNT(*) FROM oracle_partners;
# Ak 0 → reimportovať:
sqlite> .quit

# Reimport
python3 import_oracle_partners.py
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

---

## 📊 POROVNANIE: RPI vs Ubuntu Desktop

| Parameter | Raspberry Pi | Ubuntu Desktop VM |
|-----------|-------------|-------------------|
| CPU | ARM Cortex (4 cores) | Intel i7-1370P (6 cores) |
| RAM | 4-8 GB | 8 GB (z 32 GB celkom) |
| Disk | microSD (pomalý) | SSD (rýchly) |
| Backend build | ~10s | ~2s |
| Frontend build | ~30s | ~5s |
| OCR rýchlosť | 2-3s/pole | <1s/pole |

**Výhody VM:** Rýchlejší vývoj, ľahšie testovanie, jednoduché snapshoty

---

## 📝 CHECKLIST

**Pred migráciou (RPI):**
- [ ] GitHub účet + Private repo vytvorené
- [ ] Personal Access Token vygenerovaný
- [ ] `git push` úspešný
- [ ] Databáza exportovaná (`faktury_backup.sql` v gite)

**V Ubuntu Desktop:**
- [ ] VirtualBox nainštalovaný
- [ ] Ubuntu Desktop 22.04 nainštalovaný
- [ ] Python 3, Node.js, Tesseract nainštalované
- [ ] Git clone úspešný
- [ ] Backend venv vytvorený + `pip install -r requirements.txt`
- [ ] Frontend `npm install` dokončený
- [ ] Databáza importovaná (27,107 Oracle partnerov)
- [ ] Backend beží na http://127.0.0.1:5000
- [ ] Frontend beží na http://localhost:3000
- [ ] Upload faktúry funguje
- [ ] OCR extrakcia funguje
- [ ] Šablóna partnera funguje

---

## 🎯 ZÁVER

Po dokončení migrácie budete mať:
✅ Identický projekt ako na RPI
✅ Rýchlejší vývoj (výkonnejší hardware)
✅ Jednoduché snapshoty (VirtualBox)
✅ Možnosť vrátiť sa k RPI (všetko je v gite)

**Odhadovaný čas celej migrácie: 1.5-2 hodiny**

---

**Otázky?** Pozrite `FUNCNOST_SYSTEMU.md` alebo kontaktujte správcu.
