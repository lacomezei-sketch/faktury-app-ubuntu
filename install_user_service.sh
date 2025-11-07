#!/bin/bash

echo "=========================================="
echo "Faktury Backend - Inštalácia User Service"
echo "=========================================="
echo

# Zastaviť aktuálne procesy
echo "1. Zastavujem aktuálne backend procesy..."
pkill -9 -f "python.*backend/app.py" 2>/dev/null || true
sleep 2

# Vytvor adresár pre user services
echo "2. Vytváram adresár pre user services..."
mkdir -p ~/.config/systemd/user

# Skopíruj service súbor
echo "3. Kopírujem service súbor..."
cp faktury-backend-user.service ~/.config/systemd/user/faktury-backend.service

# Reload systemd
echo "4. Reloadujem systemd..."
systemctl --user daemon-reload

# Enable service (automatický štart)
echo "5. Aktivujem automatický štart..."
systemctl --user enable faktury-backend.service

# Štart service
echo "6. Spúšťam backend..."
systemctl --user start faktury-backend.service

# Počkaj na štart
sleep 3

# Over status
echo
echo "=========================================="
echo "STATUS:"
echo "=========================================="
systemctl --user status faktury-backend.service --no-pager

echo
echo "=========================================="
echo "TEST API:"
echo "=========================================="
if curl -s http://localhost:5000/health | grep -q "OK"; then
    echo "✅ Backend beží správne na http://localhost:5000"
else
    echo "❌ Backend neodpovedá"
    echo
    echo "Posledných 20 riadkov logu:"
    tail -20 backend.log
fi

echo
echo "=========================================="
echo "UŽITOČNÉ PRÍKAZY:"
echo "=========================================="
echo "Status:      systemctl --user status faktury-backend"
echo "Zastaviť:    systemctl --user stop faktury-backend"
echo "Reštartovať: systemctl --user restart faktury-backend"
echo "Logy:        journalctl --user -u faktury-backend -f"
echo "            alebo: tail -f backend.log"
echo
echo "Odinštalovať:"
echo "  systemctl --user stop faktury-backend"
echo "  systemctl --user disable faktury-backend"
echo "  rm ~/.config/systemd/user/faktury-backend.service"
echo
