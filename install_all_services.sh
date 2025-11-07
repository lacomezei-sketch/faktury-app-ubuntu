#!/bin/bash

echo "=============================================="
echo "Faktury App - Inštalácia Backend & Frontend"
echo "=============================================="
echo

# Zastaviť aktuálne procesy
echo "1. Zastavujem aktuálne procesy..."
pkill -9 -f "python.*backend/app.py" 2>/dev/null || true
pkill -9 -f "vite.*--port 3000" 2>/dev/null || true
sleep 2

# Vytvor adresár pre user services
echo "2. Vytváram adresár pre user services..."
mkdir -p ~/.config/systemd/user

# Skopíruj service súbory
echo "3. Kopírujem service súbory..."
cp faktury-backend-user.service ~/.config/systemd/user/faktury-backend.service
cp faktury-frontend-user.service ~/.config/systemd/user/faktury-frontend.service

# Reload systemd
echo "4. Reloadujem systemd..."
systemctl --user daemon-reload

# Enable services (automatický štart)
echo "5. Aktivujem automatický štart..."
systemctl --user enable faktury-backend.service
systemctl --user enable faktury-frontend.service

# Štart services
echo "6. Spúšťam backend..."
systemctl --user start faktury-backend.service
sleep 3

echo "7. Spúšťam frontend..."
systemctl --user start faktury-frontend.service
sleep 5

# Over status
echo
echo "=============================================="
echo "STATUS:"
echo "=============================================="
echo
echo "--- BACKEND ---"
systemctl --user status faktury-backend.service --no-pager | head -15

echo
echo "--- FRONTEND ---"
systemctl --user status faktury-frontend.service --no-pager | head -15

echo
echo "=============================================="
echo "TEST API:"
echo "=============================================="
if curl -s http://localhost:5000/health | grep -q "OK"; then
    echo "✅ Backend beží na http://localhost:5000"
else
    echo "❌ Backend neodpovedá"
fi

if curl -s http://localhost:3000 > /dev/null 2>&1; then
    echo "✅ Frontend beží na http://localhost:3000"
else
    echo "❌ Frontend neodpovedá"
fi

echo
echo "=============================================="
echo "UŽITOČNÉ PRÍKAZY:"
echo "=============================================="
echo
echo "Status oboch services:"
echo "  systemctl --user status faktury-backend faktury-frontend"
echo
echo "Zastaviť všetko:"
echo "  systemctl --user stop faktury-backend faktury-frontend"
echo
echo "Reštartovať všetko:"
echo "  systemctl --user restart faktury-backend faktury-frontend"
echo
echo "Logy:"
echo "  Backend:  tail -f backend.log"
echo "  Frontend: tail -f frontend.log"
echo
echo "Odinštalovať:"
echo "  systemctl --user stop faktury-backend faktury-frontend"
echo "  systemctl --user disable faktury-backend faktury-frontend"
echo "  rm ~/.config/systemd/user/faktury-*.service"
echo "  systemctl --user daemon-reload"
echo
echo "=============================================="
echo "✅ Inštalácia dokončená!"
echo "=============================================="
echo
echo "Aplikácia je dostupná na: http://localhost:3000"
echo "Backend API na: http://localhost:5000"
echo
