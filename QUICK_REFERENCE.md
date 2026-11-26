# 🚀 Quick Reference Guide

**MITS Attendance Optimizer - Clean Version**

---

## ⚡ Quick Start

```bash
# Start application
./start.sh

# Access URLs
http://localhost:8080/          # Login
http://localhost:8080/portal    # Portal
```

---

## 📁 File Structure

```
attendance-optimizer/
├── app.py                    ⭐ Main application
├── templates/
│   ├── luxury-login.html     🔐 Login
│   └── luxury-portal.html    🎨 Portal
├── start.sh                  🚀 Start script
└── test_cleanup.sh          🧪 Tests
```

---

## 🎯 Key Routes

| URL | Description |
|-----|-------------|
| `/` | Login page |
| `/portal` | Main portal |
| `/health` | Health check |
| `/api/gems-scrape` | Fetch attendance |

---

## 🛠️ Commands

```bash
# Start
./start.sh

# Test
./test_cleanup.sh

# Logs
tail -f logs/app.log

# Stop
kill $(cat logs/app.pid)
```

---

## 📊 Status

- ✅ 27 routes active
- ✅ 2 templates
- ✅ 100% tests passed
- ✅ Production ready

---

**Quick Help:** Read TEST_RESULTS.md for details
