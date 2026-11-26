# 🎓 MITS Attendance Optimizer

**Complete attendance tracking platform with DIRECT API INTEGRATION**

A smart attendance tracking and planning tool for MITS students. Track your attendance in real-time, get personalized recommendations, and plan your bunks while maintaining the required 75% attendance.



Now using **REAL GEMS endpoints** for lightning-fast attendance updates:

- **Before**: 30-60 seconds (Playwright browser automation)

- **After**: 2-5 seconds (Direct API calls) 🚀[![Status](https://img.shields.io/badge/status-active-success.svg)]() [![License](https://img.shields.io/badge/license-MIT-blue.svg)]()## ✨ Features

- **Automatic fallback** to Playwright if API fails

- **Same reliable data**, just much faster!



---## ⚡ Quick Start- 🔐 **Secure Login**: Connects directly to the MITS student portal with your credentials



## 🚀 Quick Start- 📊 **Real-Time Attendance**: Fetches live attendance data for all subjects



```bash```bash- 🎯 **Smart Recommendations**: 

# Start all services with one command

./start_all.sh# Start everything with one command  - Shows which classes you MUST attend today



# Check service status./start_all.sh  - Calculates which classes you can safely skip

./status.sh

  - Displays classes needed to reach 75%

# Stop all services

./stop_all.sh# Access URLs:- 📅 **Dynamic Timetable**: Automatically scrapes your personalized class schedule

```

# Main:       http://localhost:8080- 🧮 **Bunk Calculator**: Plan ahead - see how many classes you can miss per subject

### Access URLs

# Live:       http://localhost:8080/mobile-live-login  - 📈 **Priority Grouping**: Courses categorized by urgency (High/Medium/Low priority)

Once started, open:

# Community:  http://localhost:5003- 🌙 **Beautiful UI**: Modern, responsive design with smooth animations

- **📊 Main Dashboard**: http://localhost:8080

- **📱 Live Monitor** (iOS-optimized): http://localhost:8080/mobile-live-login```

- **🎓 Community Platform**: http://localhost:5003

## 🚀 Live Demo

---

## ✨ Features

## ✨ Features

Visit: **[https://attendance-optimizer.onrender.com](https://attendance-optimizer.onrender.com)**

### 📱 Live Attendance System

- **Real-time updates** using WebSocket (like GEMS app)- 📱 **Live Attendance** - Real-time updates like GEMS app

- **iOS-optimized** mobile interface

- **Background monitoring** - polls IMS every 2 minutes- 📊 **Optimizer** - Weekly planning + bunk calculator## 🛠️ Tech Stack

- **Instant notifications** when attendance is marked

- **Pull-to-refresh** support- 🎓 **Community** - Forum, badges, achievements

- **Auto-updates** every 30 seconds

- 🔌 **API Ready** - 10x faster than current method### Backend

### 📊 Attendance Optimizer

- **Weekly schedule** planning- **Python 3.11** - Core language

- **Bunk calculator** - shows which classes you can skip

- **Subject-wise analytics**## 📖 Full Documentation- **Flask 3.0.0** - Web framework

- **Attendance predictions**

- **Priority recommendations**- **Playwright 1.42.0** - Browser automation for scraping



### 🎓 Student CommunitySee [COMPLETE_INTEGRATION_PLAN.md](COMPLETE_INTEGRATION_PLAN.md) for detailed documentation.- **Gunicorn 21.2.0** - Production WSGI server

- **Email verification** with OTP

- **Discussion forum**- **BeautifulSoup4 4.12.2** - HTML parsing

- **Entrance exam system**

- **Badges & achievements**## 🛠️ Commands- **Redis 5.0.1** - Caching (optional)

- **Activity monitoring**

- **Cross-platform integration**



### ⚡ API Integration (NEW!)```bash### Frontend

- **Direct GEMS endpoints** discovered from HAR analysis

- **10-20x faster** than browser automation./start_all.sh    # Start all services- **HTML5/CSS3** - Modern, semantic markup

- **Login**: 1-2 seconds (was 15-30s)

- **Attendance fetch**: 2-3 seconds (was 30-45s)./status.sh       # Check status- **Vanilla JavaScript** - No framework dependencies

- **Smart fallback** to Playwright if API fails

- **Comprehensive logging** with performance metrics./stop_all.sh     # Stop all services- **Responsive Design** - Works on mobile, tablet, and desktop



---```



## 🧪 Test the API Integration### Deployment



### Quick Test## 🔧 Diagnostics- **Docker** - Containerization



```bash- **Render.com** - Hosting platform

# Test API client directly

python3 api_client.py```bash- **Auto-deploy** - Pushes to `main` branch trigger rebuilds

# Enter your password when prompted

```python3 check_ims_status.py         # Test IMS portal



**Expected output:**python3 test_live_attendance.py     # Test your credentials## 📦 Installation

```

✅ Login Test: PASSEDpython3 find_gems_api.py            # API discovery guide

   Auth Token: 246ca7ae-8462-4294-a5b4...

   Student ID: 22572```### Prerequisites



✅ Attendance Test: PASSED (in ~2-3 seconds!)- Python 3.11+

✅ Dashboard Test: PASSED

✅ Timetable Test: PASSED## 📁 Key Files- pip (Python package manager)

✅ Logout Test: PASSED

```- Git



### Test with Live Monitoring| File | Purpose |



```bash|------|---------|### Local Development Setup

# Start services

./start_all.sh| `start_all.sh` | Master startup script |



# Open mobile interface| `app.py` | Main Flask application |1. **Clone the repository**

# http://localhost:8080/mobile-live-login

| `attendance_monitor.py` | Live monitoring service |```bash

# Watch logs to see API in action

tail -f logs/attendance.log| `COMPLETE_INTEGRATION_PLAN.md` | Full documentation |git clone https://github.com/prudhviraj0310/attendance-optimizer.git

```

| `GEMS_APK_API_ANALYSIS.md` | API reverse engineering |cd attendance-optimizer

Look for:

``````

🚀 Attempting API fetch (FAST mode)...

✅ API fetch successful in 2.34s!## 🚀 What's Next?

```

2. **Create virtual environment**

---

1. **Discover API endpoints** (use mitmproxy)```bash

## 📖 Documentation

2. **Replace Playwright** with direct API callspython3 -m venv .venv

| Document | Description |

|----------|-------------|3. **Get 10x performance boost** ⚡source .venv/bin/activate  # On Windows: .venv\Scripts\activate

| **API_INTEGRATION_GUIDE.md** | Complete API integration guide with examples |

| **COMPLETE_INTEGRATION_PLAN.md** | Full system architecture & deployment |```

| **GEMS_APK_API_ANALYSIS.md** | API reverse engineering details |

| **INTEGRATION_COMPLETE.md** | Integration summary & achievement |See `find_gems_api.py` for step-by-step guide.

| **README.md** | This file - quick start guide |

3. **Install dependencies**

---

---```bash

## 🛠️ Management Commands

pip install -r requirements.txt

### Start/Stop/Status

**Built with ❤️ for MITS Students** | [Full Docs](COMPLETE_INTEGRATION_PLAN.md) | [API Guide](GEMS_APK_API_ANALYSIS.md)```

```bash

./start_all.sh    # Start all services

./status.sh       # Check what's running4. **Install Playwright browsers**

./stop_all.sh     # Stop all services```bash

```playwright install chromium

```

### Diagnostics

5. **Run the application**

```bash```bash

python3 check_ims_status.py         # Test IMS portal connectivity# Quick start (production mode)

python3 test_live_attendance.py     # Test with your credentialschmod +x start.sh

python3 api_client.py               # Test API integration./start.sh

python3 find_gems_api.py            # API discovery guide (if needed)

```# OR Development mode (Flask)

python app.py

### View Logs

# OR Production mode (Gunicorn)

```bashgunicorn -c gunicorn_config.py app:app

tail -f logs/attendance.log         # Attendance tracker logs```

tail -f logs/community.log          # Community platform logs

tail -f logs/attendance.log | grep "API"  # Show only API calls6. **Open in browser**

``````

http://localhost:8000

---```



## 🎯 API Endpoints (Discovered from GEMS)## 🏗️ Project Structure



### Base URL```

```attendance-optimizer/

http://mitsims.in├── app.py                      # Main Flask application & scraping logic

```├── requirements.txt            # Python dependencies

├── Dockerfile                  # Docker container configuration

### Endpoints├── gunicorn_config.py         # Gunicorn server configuration

├── start.sh                   # Startup script for production

**1. Login** (GET)├── render.yaml                # Render deployment config

```├── templates/

/studentAppLogin/studentLogin.action│   └── index.html             # Main UI template

?actionType=appLogin&personType=student&userId=USN&password=PWD├── static/

```│   ├── css/

│   │   ├── style.css          # Main styles

**2. Attendance** (GET)│   │   ├── animations.css     # UI animations

```│   │   └── ...                # Other stylesheets

/studentApp/getAttendanceDetails.action│   └── js/

?tkn=TOKEN&studentId=ID&actionType=attendanceDetails&studentType=student│       ├── app.js             # Core application logic

```│       ├── enhanced-ui-with-timetable.js

│       └── ...                # Other scripts

**3. Dashboard** (GET)└── docs/

```    └── SETUP-INSTRUCTIONS.md  # Detailed setup guide

/studentApp/dashboard.action```

?tkn=TOKEN&studentId=ID

```## 🔧 How It Works



**4. Timetable** (GET)### 1. Authentication

```- User enters MITS roll number and password

/studentApp/getAttendanceDetails.action- Playwright launches headless Chromium browser

?tkn=TOKEN&studentId=ID&actionType=timeTableDetails&studentType=student- Automated login to http://mitsims.in/

```

### 2. Data Scraping

**5. Mentor Info** (GET)- Navigates to student portal dashboard

```- Extracts attendance data using multiple parsing strategies:

/studentApp/mentor.action  - **HTML table parsing** (primary)

?tkn=TOKEN&studentId=ID&actionType=mentor  - **Vertical text parsing** (for plain-text rendered data)

```  - **Backup regex extraction** (fallback)



**6. Logout** (GET)### 3. Smart Calculations

```For each subject, the app calculates:

/studentAppLogin/studentAppLogout.action- **Attendance Percentage**: `(attended / conducted) * 100`

?personType=student&studentId=ID- **Classes Needed for 75%**: How many consecutive classes to attend

```- **Can Skip**: How many classes you can miss while staying above 75%

- **If Attend Next**: Projected percentage if you attend next class

---- **If Skip Next**: Projected percentage if you skip next class



## ⚡ Performance Comparison### 4. Today's Recommendations

- Matches attendance data with timetable

### Before API Integration (Playwright)- Prioritizes subjects below 75%

```- Shows actionable "MUST ATTEND" vs "CAN SKIP" lists

Operation: Login + Fetch Attendance

Method:    Browser automation## 🐛 Debugging & Logs

Time:      30-60 seconds

CPU:       High (browser overhead)### Common Error Messages

Memory:    ~200-300 MB

Issues:    Timeouts, slow IMS server**Login Issues:**

``````

❌ Login error detected: Invalid User Id

### After API Integration```

```→ Invalid credentials or portal is down

Operation: Login + Fetch Attendance

Method:    Direct HTTP API calls**Parsing Issues:**

Time:      2-5 seconds  🚀```

CPU:       Low (no browser)❌ CRITICAL: Primary parsing failed - trying backup strategies...

Memory:    ~50-100 MB```

Issues:    None!→ Portal HTML changed, backup parsers engaged



Result: 10-20x FASTER!**Timeout Issues:**

``````

⚠️ Network idle timeout

### Real-World ImpactTimeout 90000ms exceeded

```

Monitoring 10 students:→ Slow network or portal overloaded

- **Before**: 5-10 minutes per cycle ⏳

- **After**: 20-50 seconds per cycle ⚡**Data Quality Issues:**

- **Benefit**: Students get updates 10x faster!```

⚠️ Attended > Conducted for SUBJECT: 39/35 - corrupted data

---```

→ Portal has incorrect data, record skipped

## 🔧 System Requirements

### Successful Scrape Logs

### Prerequisites```

- Python 3.9+✅ Found 'ATTENDANCE %' header at line 21

- macOS, Linux, or Windows✅ VERTICAL PARSED #1: APTITUDE - 4/9 = 44.44%

- Internet connection✅ VERTICAL PARSED #2: SOFTSKILLS - 12/13 = 92.31%

- MITS IMS portal credentials🎉 TEXT PARSING SUCCESS! Found 12 courses

```

### Python Packages (installed automatically)

```## 🔐 Security & Privacy

Flask 3.0.0

Flask-SocketIO 5.3.6### Important Notes

python-socketio 5.11.1- ⚠️ **Never share your credentials** - Only enter them on the official app

Playwright 1.42.0- 🔒 **HTTPS Only** - Always use https://attendance-optimizer.onrender.com

requests 2.31.0- 🗑️ **No Data Storage** - Credentials are never stored (used only for scraping)

... and more (see requirements.txt)- ⏱️ **Session Timeout** - Data cached for 30 minutes max (currently disabled)

```- 🚫 **No Tracking** - No analytics, cookies, or user tracking



---### For Developers

- Never log plaintext passwords

## 🐛 Troubleshooting- Use environment variables for sensitive config

- Validate all user inputs

### API not working?- Keep dependencies updated (security patches)



**Check if API client is loaded:**## 🚢 Deployment

```bash

python3 -c "import api_client; print('✅ API Client OK')"### Deploy to Render

```

1. **Fork this repository**

**Test API directly:**

```bash2. **Create new Web Service on Render**

python3 api_client.py   - Connect your GitHub repository

```   - Select branch: `main`

   - Environment: `Docker`

**Check logs:**

```bash3. **Environment Variables** (optional)

tail -f logs/attendance.log | grep "API"   ```

```   REDIS_URL=redis://...  # Optional caching

   FLASK_ENV=production

### Services won't start?   ```



**Check ports:**4. **Deploy**

```bash   - Render auto-deploys on git push to `main`

lsof -i :8080  # Attendance tracker   - Build time: ~2-3 minutes

lsof -i :5003  # Community platform   - Health check: `/health` endpoint

```

### Docker Deployment

**Kill existing processes:**

```bash```bash

./stop_all.sh# Build image

./start_all.shdocker build -t attendance-optimizer .

```

# Run container

### IMS portal slow?docker run -p 8000:8000 attendance-optimizer

```

**Check portal status:**

```bash## 🤝 Contributing

python3 check_ims_status.py

```Contributions are welcome! Here's how:



**Best times to use:**1. Fork the repository

- 6:00 AM - 8:00 AM (morning)2. Create feature branch: `git checkout -b feature-name`

- 2:00 PM - 4:00 PM (afternoon)3. Make changes and test locally

- 9:00 PM - 11:00 PM (night)4. Commit: `git commit -m "Add feature"`

- Weekends (less load)5. Push: `git push origin feature-name`

6. Open Pull Request

**Avoid:**

- 9:00 PM - 10:00 PM (peak hours)### Development Guidelines

- During exam periods- Follow PEP 8 style guide for Python

- Add comments for complex logic

---- Test scraping with multiple accounts

- Update README if adding features

## 🚀 What's Next?

## 🐞 Known Issues & Limitations

### Future Enhancements

### Current Limitations

- [ ] **Push Notifications** - Get alerts when attendance is marked- **Portal Dependency**: Breaks if MITS portal HTML changes significantly

- [ ] **Offline PWA Mode** - Works without internet- **Rate Limiting**: No built-in protection against excessive scraping

- [ ] **Analytics Dashboard** - Track attendance trends- **Single User Session**: Can't handle concurrent logins for same user

- [ ] **Parent Portal** - Let parents monitor attendance- **No Offline Mode**: Requires live portal connection

- [ ] **Smart Predictions** - AI-powered attendance forecasts

- [ ] **Multi-semester Support** - Track multiple semesters### Planned Improvements

- [ ] **Export Data** - Download as CSV/PDF- [ ] Add caching layer (Redis) for better performance

- [ ] Implement retry logic with exponential backoff

### Want to Contribute?- [ ] Add email/SMS notifications for low attendance

- [ ] Support multiple semesters/years

See [COMPLETE_INTEGRATION_PLAN.md](COMPLETE_INTEGRATION_PLAN.md) for:- [ ] Add data export (CSV/PDF)

- System architecture- [ ] Create mobile app (React Native)

- Development guidelines

- Testing procedures## 📝 Recent Updates

- Deployment strategies

### Latest Version (November 2025)

---- ✅ Fixed login error false positives

- ✅ Added vertical text parser for attendance

## 📁 Project Structure- ✅ Increased timeouts for slow connections (90s)

- ✅ Safe browser cleanup to prevent crashes

```- ✅ Skip corrupted attendance records (attended > conducted)

attendance-optimizer 2/- ✅ Added GitHub profile link to footer

├── app.py                          # Main Flask app (port 8080)- ✅ 9 layers of error prediction and handling

├── attendance_monitor.py           # Background monitoring with API

├── api_client.py                   # NEW! Direct GEMS API client## 📄 License

├── scrape_attendance.py            # Playwright fallback

├── requirements.txt                # Python dependenciesThis project is for educational purposes only. Use responsibly and in accordance with your institution's policies.

├── start_all.sh                    # Master startup script

├── stop_all.sh                     # Shutdown script## 👨‍💻 Author

├── status.sh                       # Status checker

├── templates/**Prudhvi Raj**

│   ├── index.html                  # Main dashboard- GitHub: [@prudhviraj0310](https://github.com/prudhviraj0310)

│   ├── mobile-live-login.html      # Live monitor login- Project: [attendance-optimizer](https://github.com/prudhviraj0310/attendance-optimizer)

│   └── mobile-live.html            # Live monitor view

├── static/## 💬 Support

│   ├── css/style.css              # Styles

│   └── js/app.js                  # Frontend logicHaving issues? Here's how to get help:

├── logs/

│   ├── attendance.log              # Service logs1. **Check logs** - Look for error messages in browser console or server logs

│   └── *.pid                       # Process IDs2. **Common issues** - See "Known Issues" section above

└── docs/3. **Report bugs** - Open an issue on GitHub with:

    ├── API_INTEGRATION_GUIDE.md    # API integration docs   - Error message

    ├── COMPLETE_INTEGRATION_PLAN.md # Full system docs   - Steps to reproduce

    └── GEMS_APK_API_ANALYSIS.md    # API analysis   - Browser/OS details

```

## 🙏 Acknowledgments

---

- Built with ❤️ for MITS students

## 🔐 Security & Privacy- Thanks to all students who tested and provided feedback

- Special thanks to the open-source community

### ✅ What We Do

- Use HTTPS-ready configuration## 📚 Documentation

- No password storage (memory only)

- Session management with tokensSee `docs/` folder for:

- Email verification (OTP)- `SETUP-INSTRUCTIONS.md` - Detailed setup guide

- Activity logging- Additional documentation and guides

- Input validation

---

### ❌ What We Don't Do

- Store your IMS credentials**⚠️ Disclaimer**: This tool is not officially affiliated with MITS. It's a student project designed to help fellow students track their attendance. Always verify important attendance information with official sources.

- Share data with third parties

- Track your activity**🎓 Study Smart, Attend Wisely!**

- Use cookies for tracking
- Sell your data

### 🔒 Best Practices
- Never share your password
- Use strong, unique passwords
- Verify the URL before login
- Log out after use
- Report suspicious activity

---

##  Acknowledgments

- **Students** - For testing and feedback
- **Open Source Community** - For amazing tools and libraries

---

## 📄 License

This project is for educational purposes only. Use responsibly.

---

## ⚠️ Disclaimer

This tool is **not officially affiliated with MITS**. It's a student project designed to help fellow students track their attendance more efficiently. Always verify important attendance information with official sources.

---

## 🎉 Achievement Unlocked!

### What We've Built

```
✅ iOS Web App           - Apple-optimized interface
✅ WebSocket System      - Real-time communication
✅ Live Monitoring       - Background polling service
✅ Community Platform    - Forum, badges, achievements
✅ Email Verification    - OTP system
✅ Security Features     - Activity logging
✅ API Integration       - 10-20x faster! 🚀
✅ Management Tools      - One-command operation
✅ Documentation         - 8,300+ lines
✅ Complete Integration  - All features unified
```

### Performance Stats

- **Total Code**: ~8,300 lines
- **Speed Improvement**: 10-20x faster
- **Time Saved**: 45-60 seconds per check
- **Services**: 2 platforms integrated
- **Documentation**: 5 comprehensive guides

---

**🎓 Built with ❤️ for MITS Students**

*Study Smart, Attend Wisely! ⚡*

---

**Last Updated**: November 4, 2025  
**Status**: ✅ All Systems Operational  
**Version**: 2.0.0 (API Integration Complete)
