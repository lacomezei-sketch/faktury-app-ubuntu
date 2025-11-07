  ? Vytvorené systemd sluby:

  1. faktury-backend.service - Flask backend
    - Port: 5000
    - Autostart: ? Povolenı
    - Stav: ? Beí
  2. faktury-frontend.service - React/Vite frontend
    - Port: 3000
    - Autostart: ? Povolenı
    - Stav: ? Beí

  ?? Prístupové URL:

  - Backend: http://192.168.115.142:5000
  - Frontend: http://192.168.115.142:3000
  - Health check: http://192.168.115.142:5000/health

  ---
  ?? Uitoèné príkazy pre správu sluieb:

  # Skontrolova stav sluieb
  sudo systemctl status faktury-backend.service
  sudo systemctl status faktury-frontend.service

  # Reštartova sluby
  sudo systemctl restart faktury-backend.service
  sudo systemctl restart faktury-frontend.service

  # Zastavi sluby
  sudo systemctl stop faktury-backend.service
  sudo systemctl stop faktury-frontend.service

  # Spusti sluby
  sudo systemctl start faktury-backend.service
  sudo systemctl start faktury-frontend.service

  # Zobrazi logy v reálnom èase
  sudo journalctl -u faktury-backend.service -f
  sudo journalctl -u faktury-frontend.service -f

  # Aplikaèné logy
  tail -f ~/faktury-app/logs/backend.log
  tail -f ~/faktury-app/logs/frontend.log

  ---
  ? Po reštarte RPI:

  Obe sluby sa automaticky spustia po boote systému! iadna manuálna intervencia nie je potrebná.

Vymazanie do poèiatoèného stavu:

  cd /home/posam/faktury-app
  /home/posam/faktury-app/venv/bin/python backend/db/reset_faktury_only.py

  # Test oracle service
  python3 backend/services/oracle_service.py

  # Reset faktúr (ponechá CSV)
  python3 backend/db/reset_faktury_only.py

  # Kompletnı reset (všetko)
  python3 backend/db/complete_reset.py

  # DB migrácia (u spustená)
  python3 backend/db/migrate_oracle_integration.py

Status oboch services:
  systemctl --user status faktury-backend faktury-frontend

Zastavi všetko:
  systemctl --user stop faktury-backend faktury-frontend

Reštartova všetko:
  systemctl --user restart faktury-backend faktury-frontend

Logy:
  Backend:  tail -f backend.log
  Frontend: tail -f frontend.log

Odinštalova:
  systemctl --user stop faktury-backend faktury-frontend
  systemctl --user disable faktury-backend faktury-frontend
  rm ~/.config/systemd/user/faktury-*.service
  systemctl --user daemon-reload

