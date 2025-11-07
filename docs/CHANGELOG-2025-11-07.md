# Changelog - 2025-11-07

## 🐛 Opravy & Bugfixy

### Vyriešený problém: Neustále reštartovanie systemd služieb

**Problém:**
- Backend a frontend služby sa reštartovali každé 3 sekundy
- Celkovo 391 reštartov za pár minút
- Spôsobovalo to automatické refreshe web UI a prepínanie na upload stránku

**Príčina:**
- `ExecStartPre=/bin/bash -c 'pkill -9 -f "python.*backend/app.py"'` v systemd service súboroch
- Tento príkaz zabíjal sám seba signálom KILL
- Systemd vyhodnotil proces ako "Failed with result: signal"
- `Restart=always` spúšťal okamžitý reštart → nekonečný loop

**Riešenie:**
- Odstránené problematické `ExecStartPre` riadky zo service súborov
- Zvýšené `RestartSec` z 3 na 10 sekúnd (menej agresívne reštartovanie)
- Presmerované logy do `/logs/` priečinka pre lepšiu organizáciu
- Oddelené stdout a stderr logy (`backend.log` vs `backend_error.log`)

**Zmenené súbory:**
- `~/.config/systemd/user/faktury-backend.service`
- `~/.config/systemd/user/faktury-frontend.service`
- Skopírované do repozitára: `config/systemd/`

**Výsledok:**
✅ Služby bežia stabilne bez reštartov
✅ Web UI sa viac neobnovuje automaticky
✅ View zostáva zachovaný pri práci (napr. "Zoznam faktúr")

---

## 📚 Dokumentácia

### Nová dokumentácia: Session Locking & Authentication Plan

**Vytvorené:**
- `docs/session-locking-authentication-plan.md` (kompletný implementačný plán)

**Obsah:**
- Analýza problému race conditions pri multi-user prístupe
- Návrh single-user session lockingu
- Vysvetlenie heartbeat mechanizmu (keep-alive ping)
- Databázové schémy (users, active_sessions, session_history)
- API endpoints špecifikácia
- Frontend komponenty (<LoginScreen />, <SessionLockScreen />)
- Bezpečnostné aspekty (bcrypt, JWT, rate limiting)
- Implementačné kroky (18-25 hodín estimate)
- User flows (happy path, locked path, admin force unlock)
- Edge cases handling (crash, timeout, network issues)
- Testovací checklist

**Status:** 📋 Plánované - Ready for Implementation

---

## 🔧 Technické detaily

### Systemd Service Configuration

**Pred opravou:**
```ini
ExecStartPre=/bin/bash -c 'pkill -9 -f "python.*backend/app.py" || true'
ExecStartPre=/bin/sleep 1
Restart=always
RestartSec=3
```

**Po oprave:**
```ini
# ExecStartPre removed entirely
Restart=always
RestartSec=10
StandardOutput=append:/home/posam/faktury-app/logs/backend.log
StandardError=append:/home/posam/faktury-app/logs/backend_error.log
```

### Diagnostika problému

**Logy ukazovali:**
```
faktury-backend.service: Scheduled restart job, restart counter is at 391
faktury-backend.service: Control process exited, code=killed, status=9/KILL
faktury-backend.service: Failed with result 'signal'
```

**Reťazová reakcia:**
```
Backend crash (každé 3s)
    ↓
Flask nedostupný
    ↓
Frontend API volanie zlyhá
    ↓
Spojenie stratené
    ↓
Stránka sa reloaduje (automaticky)
    ↓
React state sa resetuje
    ↓
view = 'upload' (default)
    ↓
Zobrazí sa upload stránka ❌
```

---

## 🎯 Budúce úlohy

### Priorita: HIGH
- [ ] Implementovať session locking systém
- [ ] Pridať používateľskú autentifikáciu (login/logout)
- [ ] Heartbeat mechanizmus pre session management

### Priorita: MEDIUM
- [ ] Read-only viewer mode (voliteľné)
- [ ] Admin dashboard pre session management
- [ ] Email notifikácie pri čakaní na prístup

---

## 📊 Metrics

**Stabilita pred opravou:**
- Uptime backend: ~3 sekundy (kontinuálne crashe)
- Restart counter: 391 za ~20 minút
- Používateľský zážitok: ❌ Nepoužiteľné (refresh loop)

**Stabilita po oprave:**
- Uptime backend: ✅ Stabilné (bez reštartov)
- Restart counter: 0
- Používateľský zážitok: ✅ Normálna funkčnosť

---

**Dátum:** 2025-11-07
**Trvanie session:** ~2 hodiny
**Párovanie:** Claude Code + Používateľ
