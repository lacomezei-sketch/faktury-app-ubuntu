# Inštalácia Faktury Backend ako systemd service

## Možnosť 1: System-wide service (vyžaduje sudo)

### Inštalácia:
```bash
sudo cp /home/posam/faktury-app/faktury-backend.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable faktury-backend.service
sudo systemctl start faktury-backend.service
```

### Ovládanie:
```bash
# Status
sudo systemctl status faktury-backend

# Zastaviť
sudo systemctl stop faktury-backend

# Reštartovať
sudo systemctl restart faktury-backend

# Logy
sudo journalctl -u faktury-backend -f
```

### Odinštalovanie:
```bash
sudo systemctl stop faktury-backend
sudo systemctl disable faktury-backend
sudo rm /etc/systemd/system/faktury-backend.service
sudo systemctl daemon-reload
```

---

## Možnosť 2: User service (BEZ sudo - ODPORÚČANÉ)

Tento spôsob nevyžaduje root práva a beží pod tvojím používateľom.

### Inštalácia:
```bash
# Vytvor adresár pre user services
mkdir -p ~/.config/systemd/user

# Skopíruj service súbor
cp /home/posam/faktury-app/faktury-backend-user.service ~/.config/systemd/user/faktury-backend.service

# Reload systemd
systemctl --user daemon-reload

# Enable (automatický štart)
systemctl --user enable faktury-backend.service

# Štart
systemctl --user start faktury-backend.service
```

### Ovládanie:
```bash
# Status
systemctl --user status faktury-backend

# Zastaviť
systemctl --user stop faktury-backend

# Reštartovať
systemctl --user restart faktury-backend

# Logy
journalctl --user -u faktury-backend -f

# Alebo priamo súbor
tail -f /home/posam/faktury-app/backend.log
```

### Odinštalovanie:
```bash
systemctl --user stop faktury-backend
systemctl --user disable faktury-backend
rm ~/.config/systemd/user/faktury-backend.service
systemctl --user daemon-reload
```

---

## Možnosť 3: Jednoduchý startup script (bez systemd)

Použiť existujúci `start_backend.sh`:

```bash
# Pridať do ~/.bashrc alebo ~/.profile pre automatický štart pri prihlásení
echo '/home/posam/faktury-app/start_backend.sh' >> ~/.bashrc

# Alebo vytvoriť cron job pre štart po reštarte:
crontab -e
# Pridať riadok:
@reboot sleep 10 && /home/posam/faktury-app/start_backend.sh
```

---

## Výhody systemd service:

✅ **Zabezpečuje len 1 proces** - systemd sa postará, že nikdy nebeží viac instancií
✅ **Automatický restart** - ak backend spadne, systemd ho automaticky reštartuje
✅ **Automatický štart po boote** - nemusíš nič robiť po reštarte systému
✅ **Centralizované logy** - všetky logy na jednom mieste
✅ **Profesionálne** - štandardný spôsob pre produkčné nasadenie

---

## Odporúčanie:

Pre development: **Možnosť 2 (User service)** - najjednoduchšie, bez sudo
Pre production: **Možnosť 1 (System service)** - najspoľahlivejšie
