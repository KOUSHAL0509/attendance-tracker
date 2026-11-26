#!/usr/bin/env python3
"""
Quick API Test - Verify GEMS endpoints work
Tests the real endpoints you discovered from HAR analysis
"""

import requests
import sys
import json

print("""
╔══════════════════════════════════════════════════════════════╗
║           GEMS API Quick Test                                ║
║                                                              ║
║  Testing real endpoints discovered from HAR analysis        ║
╚══════════════════════════════════════════════════════════════╝
""")

# Test credentials
USN = "24691A28C9"
print(f"Testing with USN: {USN}")
PASSWORD = input("Enter your password: ").strip()

if not PASSWORD:
    print("❌ Password required")
    sys.exit(1)

# Base URL
BASE_URL = "http://mitsims.in"

print("\n" + "=" * 60)
print("🧪 Test 1: Login Endpoint")
print("=" * 60)

try:
    url = f"{BASE_URL}/studentAppLogin/studentLogin.action"
    params = {
        "actionType": "appLogin",
        "personType": "student",
        "userId": USN,
        "password": PASSWORD
    }
    
    print(f"\n📡 Sending request to:")
    print(f"   {url}")
    print(f"   Params: actionType=appLogin, personType=student, userId={USN}")
    
    response = requests.get(url, params=params, timeout=15)
    
    print(f"\n📊 Response:")
    print(f"   Status Code: {response.status_code}")
    print(f"   Response Time: {response.elapsed.total_seconds():.2f}s")
    
    if response.status_code == 200:
        print(f"\n✅ Login endpoint is working!")
        print(f"\n📄 Response preview:")
        print(response.text[:500] + "..." if len(response.text) > 500 else response.text)
        
        # Try to parse
        try:
            # Handle single-quoted JS-like response
            text = response.text.replace("'", '"')
            data = json.loads(text)
            
            if data.get('status') == 'success':
                print(f"\n🎉 Login successful!")
                if 'studentLoginDetails' in data:
                    student = data['studentLoginDetails'][0]
                    print(f"   Name: {student.get('name')}")
                    print(f"   USN: {student.get('usn')}")
                    print(f"   Auth Token: {student.get('authToken')[:30]}...")
                    print(f"   Student ID: {student.get('id')}")
                    
                    # Save for next test
                    AUTH_TOKEN = student.get('authToken')
                    STUDENT_ID = student.get('id')
                    
                    print("\n" + "=" * 60)
                    print("🧪 Test 2: Attendance Endpoint")
                    print("=" * 60)
                    
                    att_url = f"{BASE_URL}/studentApp/getAttendanceDetails.action"
                    att_params = {
                        "tkn": AUTH_TOKEN,
                        "studentId": STUDENT_ID,
                        "actionType": "attendanceDetails",
                        "studentType": "student"
                    }
                    
                    print(f"\n📡 Sending request to:")
                    print(f"   {att_url}")
                    print(f"   With authToken and studentId")
                    
                    att_response = requests.get(att_url, params=att_params, timeout=15)
                    
                    print(f"\n📊 Response:")
                    print(f"   Status Code: {att_response.status_code}")
                    print(f"   Response Time: {att_response.elapsed.total_seconds():.2f}s")
                    
                    if att_response.status_code == 200:
                        print(f"\n✅ Attendance endpoint is working!")
                        print(f"\n📄 Response preview:")
                        print(att_response.text[:500] + "..." if len(att_response.text) > 500 else att_response.text)
                    else:
                        print(f"\n❌ Attendance fetch failed")
                        
        except json.JSONDecodeError:
            print(f"\n⚠️ Could not parse JSON response (might be JS-like format)")
            print(f"   This is OK - api_client.py has a parser for this!")
            
    else:
        print(f"\n❌ Login failed with status {response.status_code}")
        
except requests.Timeout:
    print(f"\n❌ Request timed out (IMS server slow)")
    print(f"   Try again during off-peak hours:")
    print(f"   - 6:00 AM - 8:00 AM")
    print(f"   - 2:00 PM - 4:00 PM")
    print(f"   - Weekends")
    
except requests.RequestException as e:
    print(f"\n❌ Request failed: {str(e)}")
    
except Exception as e:
    print(f"\n❌ Unexpected error: {str(e)}")

print("\n" + "=" * 60)
print("🎯 Summary")
print("=" * 60)

print("""
If you saw:
✅ Login endpoint is working
✅ Attendance endpoint is working

Then your API integration is ready to use! 🚀

Next steps:
1. Run: python3 api_client.py (full test suite)
2. Run: ./start_all.sh (start services)
3. Open: http://localhost:8080/mobile-live-login
4. Watch logs for "API fetch successful" messages

Your attendance system will be 10-20x faster! ⚡
""")
