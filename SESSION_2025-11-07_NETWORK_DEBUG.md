# Session 2025-11-07 - Network Issues & Backend Crashes

## Problém
- Frontend (Vite) sa po zmene WiFi načítal pomaly ale fungoval
- Backend začal padať s chybami:
  - `500 Internal Server Error` na `/api/faktury`
  - `ERR_CONNECTION_REFUSED` na port 3000 a 5000
  - Databáza `faktury.db` sa zmenila na 0 bajtov (prázdna/poškodená)
  - Backend sa neustále reštartoval (`* Restarting with stat`)

## Diagnostika

### Databáza
- `./faktury.db` bola prázdna (0 bytes)
- Obnovená zo zálohy `./database/faktury.db` (6.1 MB, najnovšia)

### Sieťové rozhrania (VirtualBox)
```bash
ip link show
1: lo: localhost (127.0.0.1)
2: enp0s3: 192.168.1.123 (Bridged - WiFi)
3: enp0s8: bez IP
4: enp0s9: bez IP
```

### Backend konfigurácia
- `backend/app.py`: `debug=True` (Flask debug mode zapnutý)
- Host: `0.0.0.0:5000` ✅
- Filesystem: ext4 (nie shared folder) ✅

## Hlavná príčina

**Nestabilná sieť VirtualBox spôsobuje:**

1. **Flask debug mode problémy:**
   - Auto-reload deteguje zmeny siete ako zmeny súborov
   - Pokúša sa reštartovať pri každom výpadku
   - Port 5000 zostane viazaný ale nefunkčný

2. **SQLite databáza korumpcia:**
   - Výpadky siete počas transakcií
   - Databáza sa poškodí alebo ostane zamknutá
   - Výsledok: prázdny súbor (0 bajtov)

3. **Port binding konflikty:**
   - Backend sa pokúša reštartovať
   - Port 5000 už obsadený predchádzajúcim procesom
   - Nový proces nemôže štartovať

## Riešenia

### 1. Vypnúť Flask debug mode (PRIMÁRNE RIEŠENIE)

**Súbor:** `backend/app.py`

```python
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)  # ← zmeniť na False
```

**Výhody:**
- ✅ Žiadne automatické reštarty
- ✅ Stabilnejší pri výpadkoch siete
- ✅ Menšia záťaž CPU/RAM
- ✅ Žiadne problémy s file monitoring

### 2. VirtualBox sieťové nastavenia

**Odporúčané:**
- Použiť len **1 aktívne sieťové rozhranie**
- **Bridged Adapter** na WiFi/Ethernet
- Vymazať nepoužívané adaptery (enp0s8, enp0s9)

**Alternatíva:**
- **NAT + Port Forwarding**
  - Host: localhost:5000 → Guest: 192.168.x.x:5000
  - Host: localhost:3000 → Guest: 192.168.x.x:3000
  - Stabilnejšie ako Bridged, ale nedostupné z iných zariadení

### 3. Automatické zálohovanie databázy

Vytvoriť cronjob:
```bash
# Backup každých 30 minút
*/30 * * * * cp /home/posam/faktury-app/faktury.db /home/posam/faktury-app/database/faktury_backup_$(date +\%Y\%m\%d_\%H\%M\%S).db
```

### 4. Systemd service s auto-restart

**Súbor:** `faktury-backend.service`

```ini
[Unit]
Description=Faktury Backend
After=network.target

[Service]
Type=simple
User=posam
WorkingDirectory=/home/posam/faktury-app
ExecStartPre=/bin/sh -c 'fuser -k 5000/tcp || true'
ExecStart=/home/posam/faktury-app/venv/bin/python backend/app.py
Restart=always
RestartSec=5
Environment=PYTHONDONTWRITEBYTECODE=1

[Install]
WantedBy=multi-user.target
```

## Príkazy na recovery

### Kill procesy na portoch
```bash
# Backend (port 5000)
lsof -ti:5000 | xargs -r kill -9

# Frontend (port 3000)
lsof -ti:3000 | xargs -r kill -9
```

### Obnova databázy
```bash
# Zo zálohy
cp ./database/faktury.db ./faktury.db

# Skontrolovať integritu
sqlite3 faktury.db "PRAGMA integrity_check;"
```

### Štart služieb
```bash
# Backend
source venv/bin/activate
PYTHONDONTWRITEBYTECODE=1 python backend/app.py

# Frontend (iný terminál)
cd frontend
npm run dev
```

## Aktuálny stav pred reštartom

- ✅ Databáza obnovená z `./database/faktury.db`
- ✅ Backend a frontend boli spustené
- ⚠️ Flask debug mode stále zapnutý (`debug=True`)
- ⚠️ Viacero sieťových rozhraní aktívnych

## Po reštarte vykonať:

1. **Upraviť VirtualBox sieťové nastavenia:**
   - Settings → Network
   - Adapter 1: Bridged (ponechať)
   - Adapter 2, 3: Disabled (vypnúť)

2. **Vypnúť Flask debug mode:**
   ```bash
   cd /home/posam/faktury-app
   nano backend/app.py
   # Zmeniť debug=True na debug=False
   ```

3. **Vyčistiť porty a reštartovať:**
   ```bash
   lsof -ti:5000 | xargs -r kill -9
   lsof -ti:3000 | xargs -r kill -9

   # Backend
   source venv/bin/activate
   python backend/app.py &

   # Frontend
   cd frontend
   npm run dev &
   ```

4. **Overiť funkčnosť:**
   ```bash
   curl http://localhost:5000/health
   curl "http://localhost:5000/api/faktury?status=all&limit=1"
   ```

5. **Testovať stabilitu:**
   - Ponechať aplikáciu bežať 30+ minút
   - Monitorovať, či backend padá
   - Skontrolovať databázu: `ls -lh faktury.db`

## Zálohy databázy (dostupné)

```
./database/faktury.db                              6.1M  nov  7 15:38 (NAJNOVŠIA)
./database/faktury_backup_20251106_164926.db       5.8M  nov  6 16:49
./database/faktury_backup_pre_oracle_migration.db  104K  okt 30 22:03
./database/test_oracle_import.db                   3.5M  okt 30 17:06
```

## Poznámky

- VirtualBox má problémy s WiFi Bridged adaptérom pri častých výpadkoch
- SQLite nie je vhodná pre nestabilné filesystémy
- Flask debug mode nie je vhodný pre produkciu ani nestabilné prostredia
- Odporúčam prejsť na PostgreSQL/MySQL pre produkciu

## Nasledujúce kroky po stabilizácii

1. Implementovať automatické zálohovanie databázy
2. Zvážiť použitie production WSGI servera (gunicorn)
3. Nastaviť systemd services pre automatický restart
4. Migrovať na PostgreSQL pre lepšiu stabilitu
5. Implementovať health check monitoring

---

**Reštart VM:** 2025-11-07 ~18:20
**Status:** Čaká na reštart a zmenu sieťových nastavení
