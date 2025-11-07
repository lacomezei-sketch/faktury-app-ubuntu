# Session Locking & Authentication - Implementačný Plán

**Dátum vytvorenia:** 2025-11-07
**Status:** Plánované (Not Started)
**Priorita:** High

---

## 📋 Problém, ktorý riešime

### Aktuálny stav:
- Viacero používateľov môže pristupovať k aplikácii súčasne
- Súbežné editovanie faktúr spôsobuje **race conditions** a **stratené zmeny**
- SQLite databáza má obmedzenia pri concurrent writes ("Database locked" errors)
- Žiadna autentifikácia → nevieme kto robí zmeny

### Race Condition príklad:
```
Používateľ A: Načíta faktúru (suma: 100€)
Používateľ B: Načíta faktúru (suma: 100€)
Používateľ A: Upraví na 150€ → Uloží ✅
Používateľ B: Upraví na 200€ → Uloží ✅
Výsledok: 200€ (zmena A sa stratila!) ❌
```

---

## 🎯 Riešenie: Single-User Session Lock

### Koncept:
**S aplikáciou môže pracovať vždy len JEDEN používateľ súčasne.**

Ostatní používatelia uvidia **lock screen** s informáciou:
```
🔒 Aplikácia je momentálne používaná

Používateľ: Ján Novák
Prihlásený: 14:23 (pred 12 minútami)
Aktívny: pred 30 sekundami
Aktuálna činnosť: Edituje faktúru #456

[ Obnoviť stav ]

(admin: [ 🔓 Force Unlock ])
```

---

## 💓 Heartbeat Mechanizmus

### Čo to je?
**Pravidelný signál** (ping), ktorý frontend posiela backendu každých 30 sekúnd:
*"Hej, stále som tu! Stále pracujem!"*

### Prečo je to potrebné?
Bez heartbeatu by session zostala zamknutá natrvalo po crashe/zatvorení prehliadača.

### Ako to funguje:

**Frontend:**
```javascript
// Každých 30 sekúnd pošle ping
setInterval(() => {
  fetch('/api/session/heartbeat', {
    method: 'POST',
    body: JSON.stringify({
      activity: "Edituje faktúru #123"
    })
  });
}, 30000);
```

**Backend:**
```python
# Updatni last_heartbeat timestamp
UPDATE active_sessions
SET last_heartbeat = CURRENT_TIMESTAMP,
    current_activity = ?
WHERE user_id = ?
```

**Cleanup Job:**
```python
# Každú minútu: Zmaž sessions kde last_heartbeat > 90 sekúnd
DELETE FROM active_sessions
WHERE last_heartbeat < datetime('now', '-90 seconds')
```

### Timeline príklad:
```
14:00:00 | Prihlásenie             | last_heartbeat: 14:00:00 | ✅ Active
14:00:30 | ❤️ Heartbeat            | last_heartbeat: 14:00:30 | ✅ Active
14:01:00 | ❤️ Heartbeat            | last_heartbeat: 14:01:00 | ✅ Active
14:01:30 | 💥 Počítač crashol     | last_heartbeat: 14:01:30 | ✅ Active
14:03:00 | (90s timeout)           | -                        | ⏰ Expired
14:03:10 | Backend cleanup         | Session deleted          | ❌ Removed
14:03:20 | Mária sa prihlási       | -                        | ✅ Allowed
```

### Kľúčové parametre:
- **Heartbeat interval:** 30 sekúnd (ako často sa posiela ping)
- **Timeout:** 90 sekúnd (session expiruje ak žiadny ping)
- **Cleanup interval:** 60 sekúnd (backend čistí expired sessions)

---

## 🏗️ Architektúra

### 1. Databázové schémy

#### Tabuľka `users`:
```sql
CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    full_name TEXT NOT NULL,
    email TEXT,
    role TEXT DEFAULT 'user', -- 'user' alebo 'admin'
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_login TIMESTAMP
);
```

#### Tabuľka `active_sessions`:
```sql
CREATE TABLE active_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    username TEXT NOT NULL,
    full_name TEXT NOT NULL,
    token TEXT UNIQUE NOT NULL,
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_heartbeat TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    ip_address TEXT,
    user_agent TEXT,
    current_activity TEXT DEFAULT 'Prezerá aplikáciu',
    FOREIGN KEY (user_id) REFERENCES users(id)
);
```

**Constraint:** Max 1 riadok v tabuľke = Single-user lock

#### Tabuľka `session_history` (audit log):
```sql
CREATE TABLE session_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    username TEXT NOT NULL,
    started_at TIMESTAMP,
    ended_at TIMESTAMP,
    duration_seconds INTEGER,
    ended_by TEXT, -- 'logout', 'timeout', 'admin_force', 'expired'
    ip_address TEXT,
    FOREIGN KEY (user_id) REFERENCES users(id)
);
```

---

### 2. API Endpoints

#### Authentication:
- `POST /api/auth/login` - Prihlásenie (vracia JWT token)
- `POST /api/auth/logout` - Odhlásenie + uvoľnenie session
- `GET /api/auth/me` - Info o aktuálnom používateľovi

#### Session Management:
- `POST /api/session/start` - Začať session (po login)
- `POST /api/session/heartbeat` - Keep-alive ping (každých 30s)
- `POST /api/session/end` - Ukončiť session (logout)
- `GET /api/session/active` - Info o aktívnej session (pre lock screen)
- `POST /api/session/force-unlock` - Admin force unlock (len admin)

---

### 3. Frontend komponenty

#### `<LoginScreen />`
- Username + Password form
- JWT token storage (localStorage)
- Redirect na hlavnú aplikáciu po úspešnom login

#### `<SessionLockScreen />`
Zobrazuje sa keď niekto iný má aktívnu session:
```jsx
<SessionLockScreen
  activeUser={{
    fullName: "Ján Novák",
    startedAt: "2025-11-07T14:23:00",
    lastActivity: "2025-11-07T14:35:12",
    currentActivity: "Edituje faktúru #456"
  }}
  isAdmin={false}
  onForceUnlock={() => forceUnlockSession()}
  onRefresh={() => checkSessionStatus()}
/>
```

Features:
- Auto-refresh každých 10s (kontrola či sa session uvoľnila)
- Admin button "Force Unlock"
- Countdown timer ("Kontrola za 8 sekúnd...")

#### Heartbeat Hook:
```jsx
useEffect(() => {
  const heartbeatTimer = setInterval(async () => {
    await fetch('/api/session/heartbeat', {
      method: 'POST',
      headers: { 'Authorization': `Bearer ${token}` },
      body: JSON.stringify({
        activity: getCurrentActivity()
      })
    });
  }, 30000);

  return () => clearInterval(heartbeatTimer);
}, []);
```

#### Activity Tracking:
```javascript
const getCurrentActivity = () => {
  if (view === 'upload') return 'Nahráva faktúru';
  if (view === 'list') return 'Prehliada zoznam faktúr';
  if (view === 'validation' && selectedFaktura) {
    return `Edituje faktúru #${selectedFaktura.id}`;
  }
  return 'Prezerá aplikáciu';
};
```

---

## 🔒 Bezpečnosť

### Password Hashing:
```python
import bcrypt

# Pri registrácii/zmene hesla
password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())

# Pri prihlásení
if bcrypt.checkpw(password.encode('utf-8'), stored_hash):
    # Login OK
```

### JWT Token:
```python
import jwt
from datetime import datetime, timedelta

# Generate token
token = jwt.encode({
    'user_id': user.id,
    'username': user.username,
    'exp': datetime.utcnow() + timedelta(hours=24)
}, SECRET_KEY, algorithm='HS256')

# Verify token
try:
    payload = jwt.decode(token, SECRET_KEY, algorithms=['HS256'])
    user_id = payload['user_id']
except jwt.ExpiredSignatureError:
    # Token expired
except jwt.InvalidTokenError:
    # Invalid token
```

### Rate Limiting:
```python
# Max 5 failed login attempts → ban IP na 15 minút
failed_attempts = {}

@app.route('/api/auth/login', methods=['POST'])
def login():
    ip = request.remote_addr

    if failed_attempts.get(ip, 0) >= 5:
        return jsonify({'error': 'Too many attempts'}), 429

    # Validate credentials...
    if not valid:
        failed_attempts[ip] = failed_attempts.get(ip, 0) + 1
        return jsonify({'error': 'Invalid credentials'}), 401

    # Success - reset counter
    failed_attempts[ip] = 0
```

---

## 📊 User Flows

### Happy Path (Úspešné prihlásenie):
```
1. User otvorí http://localhost:3000
2. → Presmeruje na <LoginScreen />
3. User zadá username + password
4. → POST /api/auth/login
5. Backend: Skontroluj credentials
6. Backend: Skontroluj active_sessions:
   - Ak existuje iná aktívna session → ZAMIETNI (krok 12)
   - Ak existuje stará session (>90s) → AUTO-EXPIRE
   - Ak žiadna session → POKRAČUJ
7. Backend: Vytvor JWT token
8. Backend: INSERT do active_sessions
9. Backend: Vráť token + user info
10. Frontend: Uložiť token do localStorage
11. Frontend: Spustiť heartbeat timer (30s)
12. → Presmeruj na hlavnú aplikáciu ✅

Počas práce:
- Každých 30s: Heartbeat ping
- Pri zmene view: Update current_activity
- Pri beforeunload: POST /api/session/end
```

### Locked Path (Session zamknutá):
```
1. User otvorí http://localhost:3000
2. → Presmeruje na <LoginScreen />
3. User zadá username + password
4. → POST /api/auth/login
5. Backend: Credentials OK
6. Backend: active_sessions má záznam (iný user)
7. Backend: Vráť HTTP 423 Locked + session info
8. Frontend: Zobraz <SessionLockScreen />
9. Auto-refresh každých 10s:
   → GET /api/session/active
10. Ak session stále existuje → Stay on lock screen
11. Ak session expired → Automatic redirect na login ✅
```

### Admin Force Unlock:
```
1. Admin na <SessionLockScreen />
2. Klikne "Force Unlock"
3. → Confirm dialog: "Naozaj ukončiť session pre Ján Novák?"
4. → POST /api/session/force-unlock
5. Backend: DELETE FROM active_sessions WHERE id = ?
6. Backend: INSERT do session_history (ended_by = 'admin_force')
7. Backend: Vráť success
8. Frontend: Automatic login admin usera ✅
```

---

## ⚙️ Edge Cases & Handling

| Situácia | Správanie |
|----------|-----------|
| User zavrie tab bez logout | Heartbeat prestane → po 90s session expire |
| Prehliadač crashne | Heartbeat timeout → auto-cleanup |
| Stratené WiFi/internet | Frontend retry heartbeat, grace period 2 min |
| Duplicate tab (rovnaký user, 2 taby) | Zdieľajú session, heartbeat z oboch |
| Admin force unlock | Session okamžite deleted, history log vytvorený |
| Server reštart | Sessions v DB prežijú (SQLite persist) |
| Max session duration | 8 hodín → auto-logout (bezpečnostný limit) |
| Network lag (heartbeat delay) | Timeout 90s > 2× interval 30s = buffer |

---

## 🚀 Implementačné kroky

### Fáza 1: Backend Authentication (3-4h)
- [ ] Vytvoriť `users` tabuľku (migration script)
- [ ] Implementovať `/api/auth/login`
- [ ] Implementovať `/api/auth/logout`
- [ ] Implementovať `/api/auth/me`
- [ ] Password hashing (bcrypt)
- [ ] JWT token generation & validation
- [ ] Rate limiting pre login endpoint

### Fáza 2: Backend Session Management (4-5h)
- [ ] Vytvoriť `active_sessions` tabuľku
- [ ] Vytvoriť `session_history` tabuľku
- [ ] Implementovať `/api/session/start`
- [ ] Implementovať `/api/session/heartbeat`
- [ ] Implementovať `/api/session/end`
- [ ] Implementovať `/api/session/active`
- [ ] Implementovať `/api/session/force-unlock`
- [ ] Background cleanup job (expired sessions)
- [ ] Session history logging

### Fáza 3: Frontend Login (2-3h)
- [ ] Vytvoriť `<LoginScreen />` komponent
- [ ] Form validácia (username/password required)
- [ ] API integrácia (login endpoint)
- [ ] Token storage (localStorage)
- [ ] Protected routes (redirect ak nie je token)
- [ ] Logout button v hlavnej aplikácii

### Fáza 4: Frontend Session Lock (2-3h)
- [ ] Vytvoriť `<SessionLockScreen />` komponent
- [ ] Auto-refresh každých 10s
- [ ] Countdown timer UI
- [ ] Admin force unlock button
- [ ] Error handling (network issues)

### Fáza 5: Frontend Heartbeat (2h)
- [ ] Implementovať heartbeat timer (30s interval)
- [ ] Activity tracking hook
- [ ] `beforeunload` event handler (logout on close)
- [ ] Network error handling & retry logic
- [ ] Session expiry detection & redirect

### Fáza 6: Testing (3-4h)
- [ ] Test login/logout flow
- [ ] Test session locking (2 browsers)
- [ ] Test heartbeat timeout (close browser)
- [ ] Test admin force unlock
- [ ] Test network disconnect scenario
- [ ] Test duplicate tabs (same user)
- [ ] Test rate limiting
- [ ] Test JWT expiry

### Fáza 7: UI/UX Polish (1-2h)
- [ ] Loading states (spinner počas login)
- [ ] Error messages (friendly text)
- [ ] Toast notifications
- [ ] Responsive design (mobile friendly)
- [ ] Accessibility (keyboard navigation)

### Fáza 8: Documentation (1h)
- [ ] API dokumentácia (endpoints)
- [ ] User guide (ako sa prihlásiť/odhlásiť)
- [ ] Admin guide (force unlock, user management)
- [ ] Deployment notes (env variables, secrets)

**Celkový estimate: 18-25 hodín**

---

## ✅ Akceptačné kritériá

- [ ] Len jeden používateľ môže mať aktívnu session súčasne
- [ ] Druhý používateľ vidí lock screen s info o aktívnom userovi
- [ ] Pri zavretí prehliadača sa session auto-uvoľní do 90s
- [ ] Heartbeat udržiava session alive (ping každých 30s)
- [ ] Admin môže force unlock cudziu session
- [ ] Všetky sessions sú zalogované (audit trail v session_history)
- [ ] Heslá sú bezpečne hashované (bcrypt)
- [ ] JWT token autentifikácia funguje
- [ ] Rate limiting bráni brute-force útokom
- [ ] UI je responzívne a user-friendly
- [ ] Žiadne security vulnerabilities (XSS, SQL injection)

---

## 📈 Voliteľné vylepšenia (Future)

- [ ] **Read-Only viewer mode** - Ostatní môžu pozerať, ale nie editovať
- [ ] **Email notifikácie** - Keď niekto čaká na prístup
- [ ] **Session queue** - Používatelia sa poradia v rade
- [ ] **2FA** (Two-Factor Authentication)
- [ ] **SSO integrácia** (LDAP/Active Directory)
- [ ] **Mobile app support**
- [ ] **Session analytics** - Dashboard s usage statistics
- [ ] **Multi-tenancy** - Viacero firiem na jednom serveri

---

## 🔬 Testovací checklist

### Manual Testing:
```
✅ 1. Login s valid credentials → Success
✅ 2. Login s invalid credentials → Error message
✅ 3. Login keď session je locked → Lock screen
✅ 4. Heartbeat ping funguje (DevTools Network tab)
✅ 5. Zatvorenie prehliadača → Session expire po 90s
✅ 6. Admin force unlock → Session terminated
✅ 7. Duplicate tabs (rovnaký user) → Both work
✅ 8. 2 users súčasne → Second locked
✅ 9. Network disconnect → Retry & eventual expiry
✅ 10. JWT token expiry → Redirect na login
```

### Security Testing:
```
✅ 1. SQL injection v login form → Prevented
✅ 2. XSS v username field → Sanitized
✅ 3. Brute force login → Rate limited
✅ 4. Token tampering → Rejected
✅ 5. CSRF attack → Protected (CORS + token)
```

---

## 📝 Poznámky

### Technické rozhodnutia:
- **SQLite** zachovávame (single-user lock vyriešil concurrency)
- **JWT token** v Authorization header (nie HttpOnly cookie pre jednoduchosť)
- **Frontend timer** pre heartbeat (nie WebSocket - jednoduchšie)
- **Synchronous cleanup** job (nie async worker - SQLite limitation)

### Bezpečnostné poznámky:
- **SECRET_KEY** pre JWT musí byť v `.env` súbore (nikdy v git!)
- **HTTPS** v produkcii mandatory (token encryption)
- **Password policy**: Min 8 znakov, 1 číslo (implementovať neskôr)

### Performance poznámky:
- Heartbeat každých 30s = 120 requests/hodinu/user (prijateľné)
- SQLite zvládne 1 user bez problémov
- Cleanup job je lightweight (1 DELETE query/minútu)

---

## 🎓 Učené lekcie (z tejto session)

### Problém: Systemd reštart loop
**Príčina:** `ExecStartPre=pkill -9` zabíjal sám seba
**Riešenie:** Odstránené ExecStartPre, zvýšené RestartSec na 10s
**Fix:** `/home/posam/.config/systemd/user/faktury-backend.service`

### Problém: Frontend refresh prepína na upload view
**Príčina:** React state reset pri page reload (useState default)
**Navrhované riešenie:** Session locking = eliminuje potrebu refresh

---

## 📞 Kontakt & Otázky

Pre otázky ohľadom implementácie:
- Dokumentácia: `/home/posam/faktury-app/docs/`
- Backend kód: `/home/posam/faktury-app/backend/`
- Frontend kód: `/home/posam/faktury-app/frontend/src/`

---

**Vytvorené:** 2025-11-07
**Posledná aktualizácia:** 2025-11-07
**Status:** 📋 Plánované - Ready for Implementation
