#!/usr/bin/env python3
"""
GEMS API Endpoint Finder
Analyzes network traffic to find real API endpoints used by GEMS app
"""

import subprocess
import re
import json
from datetime import datetime

print("""
╔══════════════════════════════════════════════════════════════╗
║           GEMS API Endpoint Discovery Tool                  ║
║                                                              ║
║  This tool helps you capture the REAL API endpoints         ║
║  that the GEMS Android app uses to communicate with IMS     ║
╚══════════════════════════════════════════════════════════════╝
""")

print("\n📱 Step-by-Step Guide to Capture GEMS API Calls")
print("=" * 60)

print("""
METHOD 1: Using mitmproxy (Recommended)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

1️⃣ Install mitmproxy on your computer:
   
   pip3 install mitmproxy


2️⃣ Start mitmproxy:
   
   mitmproxy -p 8888 --set block_global=false


3️⃣ Configure Android device:
   
   • Go to: Settings → WiFi
   • Long press your WiFi network → Modify
   • Advanced → Proxy → Manual
   • Proxy hostname: [Your Computer IP]
   • Proxy port: 8888
   • Save


4️⃣ Install mitmproxy certificate on Android:
   
   • Open browser on phone
   • Go to: http://mitm.it
   • Download Android certificate
   • Install it (Security → Install from storage)


5️⃣ Open GEMS app and login:
   
   • Open GEMS app
   • Enter credentials
   • Navigate through app
   • Check attendance, marks, profile


6️⃣ Watch mitmproxy console:
   
   You'll see requests like:
   
   POST http://mitsims.in/login.php
   GET http://mitsims.in/getAttendance.php?studentId=24691A28C9
   POST http://mitsims.in/api/attendance/summary


7️⃣ Save the capture:
   
   Press 'W' in mitmproxy to save traffic
   Or use: mitmweb for GUI interface


━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

METHOD 2: Using Charles Proxy (Easier GUI)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

1️⃣ Download Charles Proxy:
   https://www.charlesproxy.com/download/


2️⃣ Start Charles and note the proxy port (usually 8888)


3️⃣ Configure Android device (same as Method 1)


4️⃣ Open GEMS app - Charles will show all requests visually


5️⃣ Look for requests to mitsims.in and save them


━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

METHOD 3: Using Android Logcat (If app logs URLs)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

1️⃣ Connect Android device via USB


2️⃣ Enable USB Debugging


3️⃣ Run:
   
   adb logcat | grep -i "http\\|url\\|request"


4️⃣ Open GEMS app - URLs may appear in logs


━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
""")

print("\n📊 What You're Looking For")
print("=" * 60)

expected_patterns = {
    "Login": [
        "http://mitsims.in/login.php",
        "http://mitsims.in/studentLogin.php",
        "http://mitsims.in/authenticate.php",
        "http://mitsims.in/api/auth/login"
    ],
    "Attendance": [
        "http://mitsims.in/getAttendance.php",
        "http://mitsims.in/api/attendance/summary",
        "http://mitsims.in/api/attendance/details",
        "http://mitsims.in/studentAttendance.php"
    ],
    "Marks": [
        "http://mitsims.in/getMarks.php",
        "http://mitsims.in/api/marks/internal",
        "http://mitsims.in/api/marks/external",
        "http://mitsims.in/studentMarks.php"
    ],
    "Profile": [
        "http://mitsims.in/getProfile.php",
        "http://mitsims.in/api/student/info",
        "http://mitsims.in/studentInfo.php"
    ]
}

for category, urls in expected_patterns.items():
    print(f"\n🎯 {category} Endpoints:")
    for url in urls:
        print(f"   • {url}")

print("\n" + "=" * 60)
print("📝 Document Template for Your Findings")
print("=" * 60)

template = """
# API Endpoints Found from GEMS App

## Login
- URL: [paste here]
- Method: POST/GET
- Parameters:
  ```json
  {
    "username": "24691A28C9",
    "password": "Prudhvi2024",
    "customerCode": "MITS"
  }
  ```
- Response:
  ```json
  {
    "status": "success",
    "sessionId": "...",
    "studentName": "..."
  }
  ```

## Attendance Summary
- URL: [paste here]
- Method: POST/GET
- Parameters:
  ```json
  {
    "studentId": "24691A28C9",
    "sessionId": "..."
  }
  ```
- Response:
  ```json
  {
    "attendance": [...]
  }
  ```

## Other Endpoints
[Add as you discover them]
"""

print(template)

print("\n" + "=" * 60)
print("🚀 Once You Have the Endpoints")
print("=" * 60)

print("""
Update your attendance_monitor.py:

def fetch_attendance_api(username, password):
    '''Fast API-based attendance fetching'''
    
    # Step 1: Login
    login_response = requests.post(
        "http://mitsims.in/[FOUND_LOGIN_ENDPOINT]",
        json={
            "username": username,
            "password": password,
            "customerCode": "MITS"
        }
    )
    
    session_id = login_response.json()["sessionId"]
    
    # Step 2: Get Attendance
    attendance_response = requests.get(
        "http://mitsims.in/[FOUND_ATTENDANCE_ENDPOINT]",
        params={"studentId": username},
        headers={"Authorization": f"Bearer {session_id}"}
    )
    
    return attendance_response.json()

# Result: 10x faster than Playwright! 🚀
""")

print("\n" + "=" * 60)
print("✅ Quick Test Commands")
print("=" * 60)

print("""
# Test if mitmproxy is working:
curl -x http://localhost:8888 http://example.com

# Test direct IMS connection:
curl http://mitsims.in

# Test with saved session:
curl -H "Cookie: PHPSESSID=xyz123" http://mitsims.in/getAttendance.php
""")

print("\n" + "=" * 60)
print("💡 Pro Tips")
print("=" * 60)

print("""
1. Clear GEMS app data before testing (fresh login)
2. Take screenshots of mitmproxy for each action
3. Save request/response pairs in a file
4. Test each endpoint with curl before coding
5. Check for session timeout behavior
6. Look for rate limiting (how many requests/minute allowed)
""")

print("\n" + "=" * 60)
print("🎯 Your Goal")
print("=" * 60)

print("""
Find these 5 critical endpoints:

1. ✅ Login endpoint + parameters
2. ✅ Attendance summary endpoint
3. ✅ Attendance details endpoint (optional)
4. ✅ Marks endpoint (optional)
5. ✅ Session validation endpoint

Once you have #1 and #2, you can replace Playwright 
with direct API calls and get 10x speed boost! 🚀
""")

print("\n" + "=" * 60)
print("📞 Need Help?")
print("=" * 60)

print("""
If you get stuck:

1. Check if GEMS app requires certificate pinning bypass
2. Try HTTP instead of HTTPS if proxy fails
3. Look for API documentation (if public)
4. Check app's strings.xml for hardcoded URLs
5. Use Wireshark as last resort (more complex)
""")

print("\n" + "=" * 60)
print("🎉 Good Luck!")
print("=" * 60)

print("""
When you find the endpoints, update me and I'll help you:
1. Write the API integration code
2. Replace Playwright with direct calls
3. Implement proper error handling
4. Add retry logic
5. Make it production-ready

Your live attendance system will be MUCH faster! ⚡
""")
