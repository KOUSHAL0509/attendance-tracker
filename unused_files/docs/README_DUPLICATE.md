# 🎓 MITS Student Platform# 🎓 MITSIMS Attendance Optimizer



> Complete platform with live attendance monitoring, optimization tools, and community featuresA smart attendance tracking and planning tool for MITS students. Track your attendance in real-time, get personalized recommendations, and plan your bunks while maintaining the required 75% attendance.



[![Status](https://img.shields.io/badge/status-active-success.svg)]() [![License](https://img.shields.io/badge/license-MIT-blue.svg)]()## ✨ Features



## ⚡ Quick Start- 🔐 **Secure Login**: Connects directly to the MITS student portal with your credentials

- 📊 **Real-Time Attendance**: Fetches live attendance data for all subjects

```bash- 🎯 **Smart Recommendations**: 

# Start everything with one command  - Shows which classes you MUST attend today

./start_all.sh  - Calculates which classes you can safely skip

  - Displays classes needed to reach 75%

# Access URLs:- 📅 **Dynamic Timetable**: Automatically scrapes your personalized class schedule

# Main:       http://localhost:8080- 🧮 **Bunk Calculator**: Plan ahead - see how many classes you can miss per subject

# Live:       http://localhost:8080/mobile-live-login  - 📈 **Priority Grouping**: Courses categorized by urgency (High/Medium/Low priority)

# Community:  http://localhost:5003- 🌙 **Beautiful UI**: Modern, responsive design with smooth animations

```

## 🚀 Live Demo

## ✨ Features

Visit: **[https://attendance-optimizer.onrender.com](https://attendance-optimizer.onrender.com)**

- 📱 **Live Attendance** - Real-time updates like GEMS app

- 📊 **Optimizer** - Weekly planning + bunk calculator## 🛠️ Tech Stack

- 🎓 **Community** - Forum, badges, achievements

- 🔌 **API Ready** - 10x faster than current method### Backend

- **Python 3.11** - Core language

## 📖 Full Documentation- **Flask 3.0.0** - Web framework

- **Playwright 1.42.0** - Browser automation for scraping

See [COMPLETE_INTEGRATION_PLAN.md](COMPLETE_INTEGRATION_PLAN.md) for detailed documentation.- **Gunicorn 21.2.0** - Production WSGI server

- **BeautifulSoup4 4.12.2** - HTML parsing

## 🛠️ Commands- **Redis 5.0.1** - Caching (optional)



```bash### Frontend

./start_all.sh    # Start all services- **HTML5/CSS3** - Modern, semantic markup

./status.sh       # Check status- **Vanilla JavaScript** - No framework dependencies

./stop_all.sh     # Stop all services- **Responsive Design** - Works on mobile, tablet, and desktop

```

### Deployment

## 🔧 Diagnostics- **Docker** - Containerization

- **Render.com** - Hosting platform

```bash- **Auto-deploy** - Pushes to `main` branch trigger rebuilds

python3 check_ims_status.py         # Test IMS portal

python3 test_live_attendance.py     # Test your credentials## 📦 Installation

python3 find_gems_api.py            # API discovery guide

```### Prerequisites

- Python 3.11+

## 📁 Key Files- pip (Python package manager)

- Git

| File | Purpose |

|------|---------|### Local Development Setup

| `start_all.sh` | Master startup script |

| `app.py` | Main Flask application |1. **Clone the repository**

| `attendance_monitor.py` | Live monitoring service |```bash

| `COMPLETE_INTEGRATION_PLAN.md` | Full documentation |git clone https://github.com/prudhviraj0310/attendance-optimizer.git

| `GEMS_APK_API_ANALYSIS.md` | API reverse engineering |cd attendance-optimizer

```

## 🚀 What's Next?

2. **Create virtual environment**

1. **Discover API endpoints** (use mitmproxy)```bash

2. **Replace Playwright** with direct API callspython3 -m venv .venv

3. **Get 10x performance boost** ⚡source .venv/bin/activate  # On Windows: .venv\Scripts\activate

```

See `find_gems_api.py` for step-by-step guide.

3. **Install dependencies**

---```bash

pip install -r requirements.txt

**Built with ❤️ for MITS Students** | [Full Docs](COMPLETE_INTEGRATION_PLAN.md) | [API Guide](GEMS_APK_API_ANALYSIS.md)```


4. **Install Playwright browsers**
```bash
playwright install chromium
```

5. **Run the application**
```bash
# Quick start (production mode)
chmod +x start.sh
./start.sh

# OR Development mode (Flask)
python app.py

# OR Production mode (Gunicorn)
gunicorn -c gunicorn_config.py app:app
```

6. **Open in browser**
```
http://localhost:8000
```

## 🏗️ Project Structure

```
attendance-optimizer/
├── app.py                      # Main Flask application & scraping logic
├── requirements.txt            # Python dependencies
├── Dockerfile                  # Docker container configuration
├── gunicorn_config.py         # Gunicorn server configuration
├── start.sh                   # Startup script for production
├── render.yaml                # Render deployment config
├── templates/
│   └── index.html             # Main UI template
├── static/
│   ├── css/
│   │   ├── style.css          # Main styles
│   │   ├── animations.css     # UI animations
│   │   └── ...                # Other stylesheets
│   └── js/
│       ├── app.js             # Core application logic
│       ├── enhanced-ui-with-timetable.js
│       └── ...                # Other scripts
└── docs/
    └── SETUP-INSTRUCTIONS.md  # Detailed setup guide
```

## 🔧 How It Works

### 1. Authentication
- User enters MITS roll number and password
- Playwright launches headless Chromium browser
- Automated login to http://mitsims.in/

### 2. Data Scraping
- Navigates to student portal dashboard
- Extracts attendance data using multiple parsing strategies:
  - **HTML table parsing** (primary)
  - **Vertical text parsing** (for plain-text rendered data)
  - **Backup regex extraction** (fallback)

### 3. Smart Calculations
For each subject, the app calculates:
- **Attendance Percentage**: `(attended / conducted) * 100`
- **Classes Needed for 75%**: How many consecutive classes to attend
- **Can Skip**: How many classes you can miss while staying above 75%
- **If Attend Next**: Projected percentage if you attend next class
- **If Skip Next**: Projected percentage if you skip next class

### 4. Today's Recommendations
- Matches attendance data with timetable
- Prioritizes subjects below 75%
- Shows actionable "MUST ATTEND" vs "CAN SKIP" lists

## 🐛 Debugging & Logs

### Common Error Messages

**Login Issues:**
```
❌ Login error detected: Invalid User Id
```
→ Invalid credentials or portal is down

**Parsing Issues:**
```
❌ CRITICAL: Primary parsing failed - trying backup strategies...
```
→ Portal HTML changed, backup parsers engaged

**Timeout Issues:**
```
⚠️ Network idle timeout
Timeout 90000ms exceeded
```
→ Slow network or portal overloaded

**Data Quality Issues:**
```
⚠️ Attended > Conducted for SUBJECT: 39/35 - corrupted data
```
→ Portal has incorrect data, record skipped

### Successful Scrape Logs
```
✅ Found 'ATTENDANCE %' header at line 21
✅ VERTICAL PARSED #1: APTITUDE - 4/9 = 44.44%
✅ VERTICAL PARSED #2: SOFTSKILLS - 12/13 = 92.31%
🎉 TEXT PARSING SUCCESS! Found 12 courses
```

## 🔐 Security & Privacy

### Important Notes
- ⚠️ **Never share your credentials** - Only enter them on the official app
- 🔒 **HTTPS Only** - Always use https://attendance-optimizer.onrender.com
- 🗑️ **No Data Storage** - Credentials are never stored (used only for scraping)
- ⏱️ **Session Timeout** - Data cached for 30 minutes max (currently disabled)
- 🚫 **No Tracking** - No analytics, cookies, or user tracking

### For Developers
- Never log plaintext passwords
- Use environment variables for sensitive config
- Validate all user inputs
- Keep dependencies updated (security patches)

## 🚢 Deployment

### Deploy to Render

1. **Fork this repository**

2. **Create new Web Service on Render**
   - Connect your GitHub repository
   - Select branch: `main`
   - Environment: `Docker`

3. **Environment Variables** (optional)
   ```
   REDIS_URL=redis://...  # Optional caching
   FLASK_ENV=production
   ```

4. **Deploy**
   - Render auto-deploys on git push to `main`
   - Build time: ~2-3 minutes
   - Health check: `/health` endpoint

### Docker Deployment

```bash
# Build image
docker build -t attendance-optimizer .

# Run container
docker run -p 8000:8000 attendance-optimizer
```

## 🤝 Contributing

Contributions are welcome! Here's how:

1. Fork the repository
2. Create feature branch: `git checkout -b feature-name`
3. Make changes and test locally
4. Commit: `git commit -m "Add feature"`
5. Push: `git push origin feature-name`
6. Open Pull Request

### Development Guidelines
- Follow PEP 8 style guide for Python
- Add comments for complex logic
- Test scraping with multiple accounts
- Update README if adding features

## 🐞 Known Issues & Limitations

### Current Limitations
- **Portal Dependency**: Breaks if MITS portal HTML changes significantly
- **Rate Limiting**: No built-in protection against excessive scraping
- **Single User Session**: Can't handle concurrent logins for same user
- **No Offline Mode**: Requires live portal connection

### Planned Improvements
- [ ] Add caching layer (Redis) for better performance
- [ ] Implement retry logic with exponential backoff
- [ ] Add email/SMS notifications for low attendance
- [ ] Support multiple semesters/years
- [ ] Add data export (CSV/PDF)
- [ ] Create mobile app (React Native)

## 📝 Recent Updates

### Latest Version (November 2025)
- ✅ Fixed login error false positives
- ✅ Added vertical text parser for attendance
- ✅ Increased timeouts for slow connections (90s)
- ✅ Safe browser cleanup to prevent crashes
- ✅ Skip corrupted attendance records (attended > conducted)
- ✅ Added GitHub profile link to footer
- ✅ 9 layers of error prediction and handling

## 📄 License

This project is for educational purposes only. Use responsibly and in accordance with your institution's policies.

## 👨‍💻 Author

**Prudhvi Raj**
- GitHub: [@prudhviraj0310](https://github.com/prudhviraj0310)
- Project: [attendance-optimizer](https://github.com/prudhviraj0310/attendance-optimizer)

## 💬 Support

Having issues? Here's how to get help:

1. **Check logs** - Look for error messages in browser console or server logs
2. **Common issues** - See "Known Issues" section above
3. **Report bugs** - Open an issue on GitHub with:
   - Error message
   - Steps to reproduce
   - Browser/OS details

## 🙏 Acknowledgments

- Built with ❤️ for MITS students
- Thanks to all students who tested and provided feedback
- Special thanks to the open-source community

## 📚 Documentation

See `docs/` folder for:
- `SETUP-INSTRUCTIONS.md` - Detailed setup guide
- Additional documentation and guides

---

**⚠️ Disclaimer**: This tool is not officially affiliated with MITS. It's a student project designed to help fellow students track their attendance. Always verify important attendance information with official sources.

**🎓 Study Smart, Attend Wisely!**
