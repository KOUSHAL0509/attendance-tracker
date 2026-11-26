#!/usr/bin/env python3
"""
WORKING GEMS API - Based on actual HAR file analysis
Uses the REAL endpoints discovered from the official GEMS app
"""

import requests
import json
import re
import ast  # For parsing Python-style dictionaries
import unicodedata

def has_control_characters(text):
    """
    Check if text contains problematic control characters.
    Returns True if control characters are found (needed for some 3rd year students).
    """
    for char in text:
        code = ord(char)
        # Check for control characters except tab, newline, carriage return
        if code < 32 and char not in '\t\n\r':
            return True
    return False

def sanitize_json_text(text):
    """
    Remove control characters that break JSON parsing.
    Only removes ASCII control characters (0x00-0x1F) except common whitespace.
    Preserves Unicode characters and normal content.
    
    Note: This is only needed for some 3rd year students whose data contains
    control characters in the GEMS API response.
    """
    # Remove only ASCII control characters, keeping tab(\t), newline(\n), carriage return(\r)
    # These are: 0x00-0x08, 0x0B, 0x0C, 0x0E-0x1F, 0x7F
    cleaned = []
    for char in text:
        code = ord(char)
        # Keep if it's not a control character, OR if it's tab/newline/carriage return
        if code >= 32 or char in '\t\n\r':
            cleaned.append(char)
        else:
            # Replace control char with space
            cleaned.append(' ')
    return ''.join(cleaned)

class GemsAPIClient:
    def __init__(self):
        # Use HTTP (not HTTPS) as discovered in HAR file
        self.base_url = "http://mitsims.in"
        self.session = requests.Session()
        # Set user agent like the real GEMS app
        self.session.headers.update({
            'User-Agent': 'Dalvik/2.1.0 (Linux; U; Android 15; SM-G990B2 Build/AP3A.240905.015.A2)',
            'Connection': 'Keep-Alive',
            'Accept-Encoding': 'gzip',
            'Accept-Charset': 'UTF-8'  # Support Telugu characters
        })
    
    def login(self, username, password):
        """
        Login using the REAL GEMS API endpoint
        Discovered from HAR file: Uses GET method, not POST!
        """
        print(f"🔐 Logging in as {username}...")
        
        # Exact endpoint from HAR file
        url = f"{self.base_url}//studentAppLogin/studentLogin.action"
        
        # Clean username and password (remove whitespace)
        username = str(username).strip()
        password = str(password).strip()
        
        # Exact parameters from HAR file
        params = {
            'actionType': 'studentAppLogin',
            'personType': 'student',
            'userId': username,
            'password': password
        }
        
        try:
            response = self.session.get(url, params=params, timeout=15)
            # Set UTF-8 encoding to handle Telugu characters
            response.encoding = 'utf-8'
            print(f"Status: {response.status_code}")
            
            if response.status_code == 200:
                # Response has single quotes and unquoted keys, need to handle
                text = response.text
                print(f"📄 Raw response: {text[:500]}")  # Debug: show raw response
                
                # Fix JavaScript-style JSON to proper JSON
                # 1. Add quotes around unquoted keys
                text = re.sub(r'(\w+)\s*:', r'"\1":', text)
                # 2. Fix single quotes to double quotes  
                text = text.replace("'", '"')
                
                # Try parsing - if control character error, sanitize and retry
                try:
                    data = json.loads(text)
                except json.JSONDecodeError as e:
                    if 'control character' in str(e).lower():
                        print("⚠️ Control character error - applying sanitization for 3rd year student data")
                        text = sanitize_json_text(text)
                        data = json.loads(text)
                    else:
                        raise
                
                if data.get('status') == 'success':
                    details = data['studentLoginDetails'][0]
                    print(f"✅ Login successful!")
                    print(f"   Name: {details['name']}")
                    print(f"   Student ID: {details['id']}")
                    print(f"   Auth Token: {details['authToken'][:20]}...")
                    return details
                else:
                    error_msg = data.get('message', 'Login failed')
                    print(f"❌ Login failed: {data}")
                    print(f"💡 Error message: {error_msg}")
                    return None
            else:
                print(f"❌ HTTP Error: {response.status_code}")
                print(f"Response: {response.text[:200]}")
                return None
                
        except Exception as e:
            print(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def get_attendance(self, student_details):
        """
        Get attendance using the REAL GEMS API endpoint
        Discovered from HAR file
        """
        print(f"\n📊 Fetching attendance...")
        
        student_id = student_details['id']
        auth_token = student_details['authToken']
        
        # Exact endpoint from HAR file
        url = f"{self.base_url}//studentApp/getAttendanceDetails.action"
        
        # Exact parameters from HAR file
        params = {
            'tkn': auth_token,
            'stdnt.id': student_id,
            'studentId': student_id,
            'actionType': 'attendanceDetails',
            'studentType': 'student'
        }
        
        try:
            response = self.session.get(url, params=params, timeout=15)
            # Set UTF-8 encoding to handle Telugu characters
            response.encoding = 'utf-8'
            print(f"Status: {response.status_code}")
            
            if response.status_code == 200:
                # Response uses JavaScript-style JSON (unquoted keys)
                # Need more aggressive parsing
                text = response.text
                
                # Save original for debugging
                print(f"Raw response (first 500 chars): {text[:500]}")
                
                # Use regex to fix JavaScript JSON to proper JSON
                # Add quotes around unquoted keys
                text = re.sub(r'(\w+):', r'"\1":', text)
                # Fix single quotes to double quotes  
                text = text.replace("'", '"')
                
                # Try parsing - if it fails due to control characters, sanitize and retry
                # (Issue affects some 3rd year students intermittently)
                try:
                    data = json.loads(text, strict=False)
                except json.JSONDecodeError as e:
                    if 'control character' in str(e).lower():
                        print("⚠️ Control character error - applying sanitization for 3rd year student data")
                        text = sanitize_json_text(text)
                        data = json.loads(text, strict=False)
                    else:
                        raise  # Re-raise if it's a different error
                
                if data.get('status') == 'success':
                    attendance_list = data['attendanceDetails']
                    print(f"✅ Found {len(attendance_list)} subjects!")
                    return attendance_list
                else:
                    print(f"❌ Failed to get attendance")
                    return None
            else:
                print(f"❌ HTTP Error: {response.status_code}")
                return None
                
        except Exception as e:
            print(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def get_todays_classes(self, student_details):
        """
        Get today's classes using the REAL GEMS API endpoint
        This returns classes scheduled for today with time and status
        """
        print(f"\n📅 Fetching today's classes...")
        
        student_id = student_details['id']
        auth_token = student_details['authToken']
        
        # Get today's date in DD/MM/YY format
        from datetime import datetime
        today = datetime.now().strftime('%d/%m/%y')
        
        # Endpoint for today's classes - dashboard.action with dateString
        url = f"{self.base_url}//studentApp/dashboard.action"
        
        params = {
            'tkn': auth_token,
            'stdnt.id': student_id,
            'studentId': student_id,
            'studentType': 'student',
            'dateString': today
        }
        
        try:
            response = self.session.get(url, params=params, timeout=15)
            response.encoding = 'utf-8'
            
            if response.status_code == 200:
                text = response.text
                print(f"📄 Today's classes raw: {text[:500]}")
                
                # Fix JavaScript-style JSON
                # 1. Normalize whitespace
                text = re.sub(r'\s+', ' ', text)
                # 2. Fix single quotes to double quotes FIRST
                text = text.replace("'", '"')
                # 3. Protect time values (HH:MM:SS) by temporarily replacing : with |
                text = re.sub(r'"(\d{2}):(\d{2}):(\d{2})"', r'"\1|\2|\3"', text)
                # 4. Add quotes around unquoted keys
                text = re.sub(r'(\w+)\s*:', r'"\1":', text)
                # 5. Restore colons in time values
                text = text.replace('|', ':')
                
                # Try parsing - if control character error, sanitize and retry
                try:
                    data = json.loads(text)
                except json.JSONDecodeError as e:
                    if 'control character' in str(e).lower():
                        print("⚠️ Control character error - applying sanitization for 3rd year student data")
                        text = sanitize_json_text(text)
                        data = json.loads(text)
                    else:
                        raise
                except Exception as e:
                    print(f"⚠️ JSON parse error: {e}")
                    print(f"📄 Processed text: {text[:1000]}")
                    return []
                
                if data.get('status') == 'success':
                    # Try different field names
                    classes = data.get('classDetails', data.get('todayClasses', data.get('classes', [])))
                    print(f"✅ Found {len(classes)} classes today!")
                    print(f"📋 Classes: {json.dumps(classes, indent=2)}")
                    return classes
                else:
                    print(f"❌ Failed to get today's classes")
                    return []
            else:
                print(f"❌ HTTP Error: {response.status_code}")
                return []
                
        except Exception as e:
            print(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()
            return []
    
    def get_timetable(self, student_details):
        """
        Get timetable using the REAL GEMS API endpoint
        """
        print(f"\n🗓️  Fetching timetable...")
        
        student_id = student_details['id']
        auth_token = student_details['authToken']
        
        # Same endpoint, different action type
        url = f"{self.base_url}//studentApp/getAttendanceDetails.action"
        
        params = {
            'tkn': auth_token,
            'stdnt.id': student_id,
            'studentId': student_id,
            'actionType': 'timeTableDetails',
            'studentType': 'student'
        }
        
        try:
            response = self.session.get(url, params=params, timeout=15)
            response.encoding = 'utf-8'
            
            if response.status_code == 200:
                text = response.text
                print(f"📄 Timetable raw (first 1500 chars): {text[:1500]}")
                
                # GEMS uses mixed syntax: key='value' and key:'value'
                # Convert ALL to key:'value' format first
                text = re.sub(r"(\w+)='", r"\1:'", text)  # key='value' → key:'value'
                text = re.sub(r'(\w+)="', r'\1:"', text)  # key="value" → key:"value"
                text = re.sub(r'(\w+)\s*:', r'\1:', text)  # remove spaces before :
                
                try:
                    # Now try ast.literal_eval (Python dict format)
                    data = ast.literal_eval(text)
                    print(f"✅ Parsed with ast.literal_eval!")
                except Exception as e:
                    print(f"⚠️ ast failed: {e}")
                    # Last resort: convert to JSON
                    text = re.sub(r'(\w+):', r'"\1":', text)
                    text = text.replace("'", '"')
                    
                    # Try parsing - if control character error, sanitize and retry
                    try:
                        data = json.loads(text)
                    except json.JSONDecodeError as e2:
                        if 'control character' in str(e2).lower():
                            print("⚠️ Control character error - applying sanitization for 3rd year student data")
                            text = sanitize_json_text(text)
                            data = json.loads(text)
                        else:
                            raise
                
                if data.get('status') == 'success':
                    timetable = data['TimeTableDetails']
                    print(f"✅ Timetable retrieved!")
                    return timetable
                else:
                    print(f"❌ Failed to get timetable")
                    return None
            else:
                print(f"❌ HTTP Error: {response.status_code}")
                return None
                
        except Exception as e:
            print(f"❌ Error: {e}")
            return None
    
    def scrape_full_data(self, username, password):
        """
        Complete scraping: Login + Attendance + Timetable
        """
        print("=" * 70)
        print("🚀 STARTING GEMS API SCRAPE (WORKING METHOD)")
        print("=" * 70)
        
        # Step 1: Login
        student_details = self.login(username, password)
        if not student_details:
            return None
        
        # Step 2: Get Attendance
        attendance = self.get_attendance(student_details)
        if not attendance:
            return None
        
        # Step 3: Get Today's Classes (better than full timetable)
        todays_classes = self.get_todays_classes(student_details)
        
        # Format result
        result = {
            'success': True,
            'student': {
                'id': student_details['id'],
                'name': student_details['name'],
                'usn': student_details['usn'],
                'email': student_details['email']
            },
            'attendance': [],
            'todaysClasses': todays_classes  # Use today's classes instead of full timetable
        }
        
        # Parse attendance
        total_attended = 0
        total_conducted = 0
        total_attended_with_tt = 0
        total_conducted_with_tt = 0
        
        for subject in attendance:
            attended = int(subject['attended'].strip())
            conducted = int(subject['conducted'].strip())
            percentage = float(subject['percentage'].strip())
            
            result['attendance'].append({
                'subjectName': subject['subjectName'],
                'code': subject['code'],
                'attended': attended,
                'conducted': conducted,
                'percentage': percentage
            })
            
            # Calculate totals
            code = subject['code'].upper()
            if code not in ['TECHNICALTRAINING', 'APTITUDE', 'SOFTSKILLS']:
                # Count for official attendance (without technical training)
                total_attended += attended
                total_conducted += conducted
            
            # Count for overall (with everything)
            total_attended_with_tt += attended
            total_conducted_with_tt += conducted
        
        # Calculate percentages - NEW METHOD: Average of all subject percentages
        # Official: Average of non-TT subjects
        official_subjects = [s for s in result['attendance'] if s['code'].upper() not in ['TECHNICALTRAINING', 'APTITUDE', 'SOFTSKILLS']]
        overall_percentage = sum(s['percentage'] for s in official_subjects) / len(official_subjects) if official_subjects else 0
        
        # Overall: Average of ALL subjects including TT
        overall_with_tt = sum(s['percentage'] for s in result['attendance']) / len(result['attendance']) if result['attendance'] else 0
        
        # Add to result
        result['overallAttendance'] = {
            'percentage': round(overall_percentage, 2),
            'attended': total_attended,
            'conducted': total_conducted,
            'label': 'Official Attendance (excl. TT, Aptitude, Soft Skills)'
        }
        
        result['overallWithTT'] = {
            'percentage': round(overall_with_tt, 2),
            'attended': total_attended_with_tt,
            'conducted': total_conducted_with_tt,
            'label': 'Overall Attendance (with everything)'
        }
        
        print("\n" + "=" * 70)
        print("✅ SCRAPE COMPLETE!")
        print("=" * 70)
        print(f"Student: {result['student']['name']}")
        print(f"Subjects: {len(result['attendance'])}")
        print(f"\n📊 Official Attendance (excl. TT/Aptitude/Soft Skills): {overall_percentage:.2f}%")
        print(f"   Classes: {total_attended}/{total_conducted}")
        print(f"\n📊 Overall Attendance (with everything): {overall_with_tt:.2f}%")
        print(f"   Classes: {total_attended_with_tt}/{total_conducted_with_tt}")
        print("\n📊 Subject-wise Attendance:")
        
        for i, subject in enumerate(result['attendance'], 1):
            status = "🎉" if subject['percentage'] >= 75 else "⚠️" if subject['percentage'] >= 60 else "🚨"
            print(f"{i:2}. {subject['code']:20} {subject['attended']:2}/{subject['conducted']:2} = {subject['percentage']:5.2f}% {status}")
        
        return result

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 3:
        print("Usage: python gems_api_working.py <username> <password>")
        sys.exit(1)
    
    username = sys.argv[1]
    password = sys.argv[2]
    
    client = GemsAPIClient()
    result = client.scrape_full_data(username, password)
    
    if result:
        print("\n" + "=" * 70)
        print("📄 JSON OUTPUT:")
        print("=" * 70)
        print(json.dumps(result, indent=2))
    else:
        print("\n❌ Scraping failed!")
        sys.exit(1)
