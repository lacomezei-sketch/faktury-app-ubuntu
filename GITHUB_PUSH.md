# GitHub Push Inštrukcie

**Dátum:** 2025-11-04
**Pripravené na RPI** ✅

---

## 1. Vytvorte GitHub účet (ak nemáte)

Prejdite na: https://github.com/signup

---

## 2. Vytvorte nový repository

1. Prihláste sa na GitHub
2. Kliknite na **"+"** vpravo hore → **"New repository"**
3. Vyplňte:
   - **Repository name:** `faktury-app`
   - **Description:** "Faktúry App - OCR + Oracle ERP integrácia"
   - **Visibility:** 🔒 **Private** (odporúčam - obsahuje firemné dáta)
   - **NEINICIALIZUJTE** (žiadne README, .gitignore, license)
4. Kliknite **"Create repository"**

---

## 3. Vygenerujte Personal Access Token (PAT)

GitHub už nepodporuje heslá pri push. Potrebujete PAT.

### Kroky:
1. Prejdite na: https://github.com/settings/tokens
2. Alebo: **Settings** → **Developer settings** → **Personal access tokens** → **Tokens (classic)**
3. Kliknite **"Generate new token"** → **"Generate new token (classic)"**
4. Vyplňte:
   - **Note:** `RPI faktury-app`
   - **Expiration:** 90 days (alebo No expiration)
   - **Select scopes:** ✅ **repo** (Full control of private repositories)
5. Kliknite **"Generate token"**
6. **SKOPÍRUJTE TOKEN TERAZ!** (uvidíte ho len raz)
   - Vyzerá ako: `ghp_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx`
   - Uložte si ho do textového súboru na RPI

---

## 4. Nastavte Git remote (na RPI)

Otvorte terminál na Raspberry Pi:

```bash
cd /home/posam/faktury-app

# Nahraďte YOUR_USERNAME za váš GitHub username
git remote add origin https://github.com/YOUR_USERNAME/faktury-app.git

# Overte, že remote je nastavený
git remote -v
```

**Výstup by mal byť:**
```
origin  https://github.com/YOUR_USERNAME/faktury-app.git (fetch)
origin  https://github.com/YOUR_USERNAME/faktury-app.git (push)
```

---

## 5. Push na GitHub

```bash
cd /home/posam/faktury-app

# Push na GitHub
git push -u origin master
```

**GitHub sa vás opýta:**
```
Username: [váš GitHub username]
Password: [sem VLOŽTE PERSONAL ACCESS TOKEN, nie heslo!]
```

**DÔLEŽITÉ:** Do "Password" vložte PAT (začína `ghp_...`), NIE vaše heslo!

---

## 6. Overenie úspechu

Po úspešnom push prejdite na:
```
https://github.com/YOUR_USERNAME/faktury-app
```

Mali by ste vidieť:
- ✅ FUNCNOST_SYSTEMU.md
- ✅ MIGRATION.md
- ✅ backend/, frontend/, database/
- ✅ Commit: "docs: Migračná dokumentácia a databázový export"

---

## 7. Klonovanie v Ubuntu Desktop (neskôr)

Po nainštalovaní Ubuntu Desktop:

```bash
# V Ubuntu Desktop termináli
cd ~
git clone https://github.com/YOUR_USERNAME/faktury-app.git

# Ak je repo private, GitHub opäť požiada o PAT
Username: [váš GitHub username]
Password: [PAT token]

# Po clone
cd faktury-app
ls -la
# Mali by ste vidieť všetky súbory vrátane MIGRATION.md
```

---

## Troubleshooting

### "remote origin already exists"
```bash
git remote remove origin
git remote add origin https://github.com/YOUR_USERNAME/faktury-app.git
```

### "Authentication failed"
- Uistite sa, že ste použili PAT, nie heslo
- Overte, že PAT má scope **repo**
- Skúste vygenerovať nový PAT

### "Repository not found"
- Overte, že ste nahradili `YOUR_USERNAME` za váš skutočný username
- Overte, že repository existuje na GitHub

### "Permission denied"
- Uistite sa, že ste prihlásený na správny GitHub účet
- Overte, že máte write prístup k repository (ak ste vlastník, máte)

---

## Alternatíva: SSH namiesto HTTPS (pokročilé)

Ak nechcete zakaždým zadávať PAT:

```bash
# Vygenerujte SSH kľúč na RPI
ssh-keygen -t ed25519 -C "vas@email.com"

# Skopírujte public key
cat ~/.ssh/id_ed25519.pub

# Pridajte na GitHub:
# Settings → SSH and GPG keys → New SSH key

# Zmeňte remote na SSH
git remote set-url origin git@github.com:YOUR_USERNAME/faktury-app.git

# Push
git push -u origin master
```

---

## Záver

Po úspešnom push:
1. ✅ Celý projekt je zálohovaný na GitHub
2. ✅ Môžete klonrovať v Ubuntu Desktop VM
3. ✅ Pokračujte podľa MIGRATION.md

**Next step:** Nainštalujte Ubuntu Desktop vo VirtualBox podľa `MIGRATION.md`
