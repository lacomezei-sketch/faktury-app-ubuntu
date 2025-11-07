#!/bin/bash

# Zastaviť všetky backend procesy
pkill -9 -f "python.*backend/app.py"
sleep 2

# Vyčistiť Python cache
find backend -type f -name "*.pyc" -delete 2>/dev/null
find backend -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null

# Aktivovať venv a spustiť backend
source venv/bin/activate
PYTHONDONTWRITEBYTECODE=1 python backend/app.py > backend.log 2>&1 &

echo "Backend starting..."
sleep 3

# Over či beží
if curl -s http://localhost:5000/health > /dev/null 2>&1; then
    echo "✅ Backend is running on port 5000"
    ps aux | grep "python.*app.py" | grep -v grep
else
    echo "❌ Backend failed to start"
    tail -20 backend.log
    exit 1
fi
