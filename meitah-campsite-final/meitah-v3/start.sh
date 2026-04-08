#!/bin/bash
echo ""
echo "============================================="
echo " MEITAH CAMPSITE - Starting Server"
echo "============================================="
echo ""

# Check Python
if ! command -v python3 &>/dev/null; then
    echo "ERROR: python3 not found. Install from https://python.org"
    exit 1
fi

# Install Flask if needed
python3 -c "import flask" 2>/dev/null || {
    echo "Installing Flask..."
    pip3 install flask
}

cd backend
echo ""
echo " Website : http://localhost:5000"
echo " Admin   : http://localhost:5000/admin"
echo " Login   : admin / meitah@admin2025"
echo ""
python3 app.py
