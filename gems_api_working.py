#!/usr/bin/env python3
"""
WORKING GEMS API - Based on actual HAR file analysis
Uses the REAL endpoints discovered from the official GEMS app
"""

import requests
from requests.adapters import HTTPAdapter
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
    
    def _parse_dashboard_response(self, text):
        """Parse GEMS dashboard.action JavaScript-style JSON safely."""
        if not text or not str(text).strip():
            return []

        normalized = re.sub(r'\s+', ' ', text).strip()
        json_candidate = normalized.replace("'", '"')
        json_candidate = re.sub(r'"(\d{1,2}):(\d{2}):(\d{2})"', r'"\1|\2|\3"', json_candidate)
        json_candidate = re.sub(r'([{\[,]\s*)([A-Za-z_]\w*)\s*:', r'\1"\2":', json_candidate)
        json_candidate = json_candidate.replace('|', ':')

        data = None
        try:
            data = json.loads(json_candidate, strict=False)
        except Exception:
            try:
                sanitized = sanitize_json_text(json_candidate)
                data = json.loads(sanitized, strict=False)
            except Exception:
                # Fallback to Python-dict literal parser if names contain apostrophes or mixed quotes
                try:
                    py_text = re.sub(r'\bnull\b', 'None', normalized)
                    py_text = re.sub(r'\btrue\b', 'True', py_text)
                    py_text = re.sub(r'\bfalse\b', 'False', py_text)
                    py_text = re.sub(r'([{\[,]\s*)([A-Za-z_]\w*)\s*:', r"\1'\2':", py_text)
                    data = ast.literal_eval(py_text)
                except Exception:
                    return []

        if isinstance(data, dict) and data.get('status') == 'success':
            return data.get('classDetails', data.get('todayClasses', data.get('classes', []))) or []
        return []

    @staticmethod
    def classify_gems_status(raw_status):
        """Classify raw GEMS status string into present, absent, permission, or not_updated."""
        s = str(raw_status or 'NC').strip().upper()
        if s in ('P', 'PRESENT'):
            return 'present'
        if s in ('A', 'ABSENT', 'AB'):
            return 'absent'
        if s in ('OD', 'O.D', 'ON DUTY', 'ONDUTY', 'PR', 'PER', 'PERM', 'PERMISSION', 'P*', 'L', 'LEAVE', 'ML', 'CL', 'CO', 'DUTY', 'EC', 'CA'):
            return 'permission'
        return 'not_updated'

    @classmethod
    def extract_date_records(cls, classes, iso_date):
        """Extract absent, permission, and present records from a GEMS classDetails list for one ISO date."""
        absent_records = []
        permission_records = []
        present_records = []

        for item in (classes or []):
            raw_status = str(
                item.get('status') or item.get('attStatus') or item.get('attendanceStatus') or 'NC'
            ).strip().upper()
            kind = cls.classify_gems_status(raw_status)
            if kind == 'not_updated':
                continue

            code = str(item.get('code', '')).strip()
            subj_name = str(item.get('subjectName', '')).strip()
            cls_time = str(item.get('time', '')).strip()
            faculty = str(item.get('facultyName', '')).strip()
            extra_note = str(item.get('remarks') or item.get('reason') or item.get('leaveType') or '').strip()

            if kind == 'absent':
                absent_records.append({
                    'date': iso_date,
                    'subject_code': code,
                    'subject_name': subj_name,
                    'time': cls_time,
                    'faculty': faculty,
                    'reason': extra_note or 'Marked Absent by Faculty in GEMS',
                    'source': 'gems'
                })
            elif kind == 'permission':
                permission_records.append({
                    'date': iso_date,
                    'end_date': iso_date,
                    'subject_code': code,
                    'subject_name': subj_name,
                    'all_subjects': False,
                    'permission_type': raw_status,
                    'hours': cls_time or 'Scheduled Period',
                    'faculty': faculty,
                    'reason': extra_note or f'Permission synced from GEMS ({raw_status})',
                    'status': 'approved',
                    'source': 'gems'
                })
            elif kind == 'present':
                present_records.append({
                    'date': iso_date,
                    'subject_code': code,
                    'subject_name': subj_name,
                    'time': cls_time,
                    'faculty': faculty,
                    'source': 'gems'
                })

        return absent_records, permission_records, present_records

    def get_classes_for_date(self, student_details, date_str_ddmmyy, session_obj=None):
        """Fetch class details and statuses for a specific DD/MM/YY date from GEMS."""
        student_id = student_details['id']
        auth_token = student_details['authToken']
        url = f"{self.base_url}//studentApp/dashboard.action"
        params = {
            'tkn': auth_token,
            'stdnt.id': student_id,
            'studentId': student_id,
            'studentType': 'student',
            'dateString': date_str_ddmmyy
        }
        client = session_obj or requests
        for attempt in range(2):
            try:
                kwargs = {'params': params, 'timeout': 12}
                if session_obj is None:
                    kwargs['headers'] = dict(self.session.headers)
                    kwargs['cookies'] = self.session.cookies.get_dict()
                response = client.get(url, **kwargs)
                response.encoding = 'utf-8'
                if response.status_code == 200:
                    return self._parse_dashboard_response(response.text)
                return []
            except Exception as e:
                if attempt == 1:
                    print(f"⚠️ Error fetching classes for {date_str_ddmmyy}: {e}")
                    return []
        return []

    def scan_date_wise_attendance(self, username, password, start_date_str=None, end_date_str=None, days_back=180):
        """Scan GEMS dashboard.action across up to a full semester (180-240 days) to extract all dates."""
        from concurrent.futures import ThreadPoolExecutor, as_completed
        from datetime import datetime, timedelta

        scan_session = requests.Session()
        adapter = HTTPAdapter(pool_connections=16, pool_maxsize=16)
        scan_session.mount('http://', adapter)
        scan_session.mount('https://', adapter)
        scan_session.headers.update(dict(self.session.headers))

        student_details = None
        orig_session = self.session
        try:
            self.session = scan_session
            student_details = self.login(username, password)
        finally:
            self.session = orig_session

        if not student_details:
            return {'success': False, 'error': 'Invalid GEMS credentials or portal unreachable'}

        today = datetime.now().date()
        try:
            end_dt = datetime.strptime(end_date_str, '%Y-%m-%d').date() if end_date_str else today
        except ValueError:
            end_dt = today
        try:
            bounded_days = max(1, min(int(days_back or 180), 240))
            start_dt = datetime.strptime(start_date_str, '%Y-%m-%d').date() if start_date_str else (end_dt - timedelta(days=bounded_days))
        except ValueError:
            start_dt = end_dt - timedelta(days=180)

        if start_dt > end_dt:
            start_dt, end_dt = end_dt, start_dt

        # Allow full semester range (up to 240 days / ~8 months)
        if (end_dt - start_dt).days > 240:
            start_dt = end_dt - timedelta(days=240)

        dates_to_scan = []
        cur = start_dt
        while cur <= end_dt:
            # Skip Sundays (weekday() == 6)
            if cur.weekday() != 6:
                dates_to_scan.append(cur)
            cur += timedelta(days=1)

        absent_records = []
        permission_records = []
        present_records = []
        days_with_schedule = 0
        days_with_faculty_marks = 0
        raw_statuses_seen = set()

        def _fetch_one(target_date):
            ddmmyy = target_date.strftime('%d/%m/%y')
            classes = self.get_classes_for_date(student_details, ddmmyy, session_obj=scan_session)
            return target_date.strftime('%Y-%m-%d'), classes

        with ThreadPoolExecutor(max_workers=12) as executor:
            futures = [executor.submit(_fetch_one, d) for d in dates_to_scan]
            for fut in as_completed(futures):
                iso_date, classes = fut.result()
                if classes:
                    days_with_schedule += 1
                    for cls in classes:
                        st = str(cls.get('status') or cls.get('attStatus') or cls.get('attendanceStatus') or 'NC').strip().upper()
                        raw_statuses_seen.add(st)
                abs_r, perm_r, pres_r = self.extract_date_records(classes, iso_date)
                if abs_r or perm_r or pres_r:
                    days_with_faculty_marks += 1
                absent_records.extend(abs_r)
                permission_records.extend(perm_r)
                present_records.extend(pres_r)

        scan_session.close()

        absent_records.sort(key=lambda x: (x['date'], x.get('time', '')), reverse=True)
        permission_records.sort(key=lambda x: x['date'], reverse=True)
        present_records.sort(key=lambda x: (x['date'], x.get('time', '')), reverse=True)

        return {
            'success': True,
            'student_id': student_details.get('usn') or username,
            'scanned_days': len(dates_to_scan),
            'days_with_schedule': days_with_schedule,
            'days_with_faculty_marks': days_with_faculty_marks,
            'raw_statuses_seen': sorted(raw_statuses_seen),
            'start_date': start_dt.strftime('%Y-%m-%d'),
            'end_date': end_dt.strftime('%Y-%m-%d'),
            'present_classes_found': len(present_records),
            'present_dates': present_records,
            'absent_dates': absent_records,
            'permission_dates': permission_records
        }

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
                try:
                    classes = self._parse_dashboard_response(text)
                except Exception as e:
                    print(f"⚠️ JSON parse error: {e}")
                    print(f"📄 Processed text: {text[:1000]}")
                    return []
                
                if classes:
                    print(f"✅ Found {len(classes)} classes today!")
                    print(f"📋 Classes: {json.dumps(classes, indent=2)}")
                    return classes
                else:
                    print(f"❌ Failed to get today's classes or none scheduled")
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
