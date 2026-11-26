# SETUP INSTRUCTIONS

## Quick Start

1. Organize files into folder structure (see README)
2. Run: `chmod +x start.sh`
3. Run: `./start.sh`
4. Visit: http://localhost:8080

## Installation

### Step 1: Create Virtual Environment
```bash
python3 -m venv venv
source venv/bin/activate
```

### Step 2: Install Dependencies
```bash
pip install -r requirements.txt
playwright install chromium
```

### Step 3: Create .env
```bash
echo "FLASK_DEBUG=False" > .env
echo "SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_hex(32))')" >> .env
echo "MAX_CONCURRENT_SCRAPES=2" >> .env
echo "PORT=8080" >> .env
```

### Step 4: Run Locally
```bash
python app.py
```

## Deployment

### GitHub
```bash
git init
git add .
git commit -m "Initial commit"
git remote add origin <url>
git push -u origin main
```

### Render.com
1. Go to render.com
2. Connect GitHub repo
3. Select "Docker"
4. Deploy

## Troubleshooting

### Port already in use
Change PORT in .env to 5000

### Import errors
Run: `pip install -r requirements.txt`

### Playwright issues
Run: `playwright install chromium`
