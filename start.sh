#!/bin/bash

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${GREEN}Attendance Optimizer - Startup${NC}"

if ! command -v python3 &> /dev/null; then
    echo -e "${RED}Python 3 not found!${NC}"
    exit 1
fi

if [ ! -d "venv" ]; then
    python3 -m venv venv
fi

source venv/bin/activate

pip install -q --upgrade pip
pip install -r requirements.txt
playwright install chromium

if [ ! -f ".env" ]; then
    cat > .env << EOF
FLASK_DEBUG=False
SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_hex(32))')
MAX_CONCURRENT_SCRAPES=2
PORT=8080
EOF
fi

echo -e "${GREEN}Starting app on http://localhost:8080${NC}"
python app.py
