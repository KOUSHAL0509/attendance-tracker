#!/usr/bin/env python3
"""
WORKING GEMS API - Based on actual HAR file analysis
Uses the REAL endpoints discovered from the official GEMS app
"""

import requests
from requests.adapters import HTTPAdapter
from concurrent.futures import ThreadPoolExecutor, as_completed
from html.parser import HTMLParser
import http.cookiejar
import hashlib
import json
import re
import ast  # For parsing Python-style dictionaries
import threading
import time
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


class _AttendanceTableParser(HTMLParser):
    """Lightweight HTML table extractor for MITSIMS web portal fallback."""
    def __init__(self):
        super().__init__()
        self.tables = []
        self._in_table = False
        self._in_row = False
        self._in_cell = False
        self._cur_table = []
        self._cur_row = []
        self._cur_cell = []

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        if t == 'table':
            self._in_table = True
            self._cur_table = []
        elif t == 'tr' and self._in_table:
            self._in_row = True
            self._cur_row = []
        elif t in ('td', 'th') and self._in_row:
            self._in_cell = True
            self._cur_cell = []

    def handle_endtag(self, tag):
        t = tag.lower()
        if t in ('td', 'th') and self._in_cell:
            self._in_cell = False
            self._cur_row.append(' '.join(''.join(self._cur_cell).split()))
        elif t == 'tr' and self._in_row:
            self._in_row = False
            if self._cur_row:
                self._cur_table.append(self._cur_row)
        elif t == 'table' and self._in_table:
            self._in_table = False
            if self._cur_table:
                self.tables.append(self._cur_table)

    def handle_data(self, data):
        if self._in_cell and data:
            self._cur_cell.append(data)


class _BlockAllCookiePolicy(http.cookiejar.DefaultCookiePolicy):
    def set_ok(self, cookie, request):
        return False

    def return_ok(self, cookie, request):
        return False


class GemsAPIClient:
    def __init__(self):
        # Use HTTP (not HTTPS) as discovered in HAR file
        self.base_url = "http://mitsims.in"
        self.session = self._make_pooled_session()
        self._shared_http = self._make_cookieless_pool_session()
        self._auth_cache = {}
        self._timetable_cache = {}
        self._web_empty_cache = {}
        self._auth_lock = threading.Lock()
        self._scan_semaphore = threading.BoundedSemaphore(6)
        self._thread_error = threading.local()

    def _set_last_error(self, kind, message):
        self._thread_error.info = {'kind': kind, 'message': str(message or '')}

    def get_last_error(self):
        return getattr(self._thread_error, 'info', {'kind': 'unknown', 'message': ''})

    @staticmethod
    def _parse_js_object(text):
        """Parse GEMS unquoted-key / single-quoted JS-style dict responses safely without corrupting colons or quotes inside values."""
        if not text or not str(text).strip():
            return None
        norm = re.sub(r'\s+', ' ', str(text)).strip()
        py_text = re.sub(r'([{\[,]\s*)([A-Za-z_]\w*)\s*[:=]\s*', r"\1'\2': ", norm)
        py_text = re.sub(r'\bnull\b', 'None', py_text)
        py_text = re.sub(r'\btrue\b', 'True', py_text)
        py_text = re.sub(r'\bfalse\b', 'False', py_text)
        for candidate in (py_text, sanitize_json_text(py_text)):
            try:
                parsed = ast.literal_eval(candidate)
                if isinstance(parsed, dict):
                    return parsed
            except Exception:
                pass

        json_cand = re.sub(r'([{\[,]\s*)([A-Za-z_]\w*)\s*:\s*', r'\1"\2": ', norm)
        json_cand = re.sub(r"'([^'\\]*(?:\\.[^'\\]*)*)'", lambda m: '"' + m.group(1).replace('"', '\\"') + '"', json_cand)
        json_cand = re.sub(r',\s*([}\]])', r'\1', json_cand)
        for candidate in (json_cand, sanitize_json_text(json_cand)):
            try:
                parsed = json.loads(candidate, strict=False)
                if isinstance(parsed, dict):
                    return parsed
            except Exception:
                pass
        return None

    @staticmethod
    def _make_cookieless_pool_session():
        """Persistent Keep-Alive HTTP session that never stores cookies across users."""
        s = requests.Session()
        s.cookies.set_policy(_BlockAllCookiePolicy())
        adapter = HTTPAdapter(pool_connections=64, pool_maxsize=64)
        s.mount('http://', adapter)
        s.mount('https://', adapter)
        s.headers.update({
            'User-Agent': 'Dalvik/2.1.0 (Linux; U; Android 15; SM-G990B2 Build/AP3A.240905.015.A2)',
            'Connection': 'Keep-Alive',
            'Accept-Encoding': 'gzip',
            'Accept-Charset': 'UTF-8'
        })
        return s

    @staticmethod
    def _make_pooled_session():
        s = requests.Session()
        adapter = HTTPAdapter(pool_connections=20, pool_maxsize=20)
        s.mount('http://', adapter)
        s.mount('https://', adapter)
        s.headers.update({
            'User-Agent': 'Dalvik/2.1.0 (Linux; U; Android 15; SM-G990B2 Build/AP3A.240905.015.A2)',
            'Connection': 'Keep-Alive',
            'Accept-Encoding': 'gzip',
            'Accept-Charset': 'UTF-8'  # Support Telugu characters
        })
        return s

    def _invalidate_auth_cache(self, username, password):
        uname = str(username).strip().upper()
        pw_hash = hashlib.sha256(str(password).encode('utf-8')).hexdigest()
        pw_strip_hash = hashlib.sha256(str(password).strip().encode('utf-8')).hexdigest()
        login_obj = getattr(self.login, '__func__', self.login)
        with self._auth_lock:
            self._auth_cache.pop((uname, pw_hash, id(login_obj)), None)
            self._auth_cache.pop((uname, pw_strip_hash, id(login_obj)), None)

    def _login_for_task(self, username, password, task_session=None, ttl_seconds=600, force_refresh=False):
        """Return (student_details, cookies_dict) using a short-TTL auth cache to avoid redundant login round-trips."""
        uname = str(username).strip()
        pw = str(password)
        pw_hash = hashlib.sha256(pw.encode('utf-8')).hexdigest()
        login_obj = getattr(self.login, '__func__', self.login)
        cache_key = (uname.upper(), pw_hash, id(login_obj))

        if not force_refresh:
            with self._auth_lock:
                cached = self._auth_cache.get(cache_key)
                if cached and cached['expires_at'] > time.time():
                    if task_session is not None and cached['cookies']:
                        task_session.cookies.update(cached['cookies'])
                    return cached['details'], dict(cached['cookies'])

        temp_session = None
        sess_to_use = task_session
        cookies_out = {}
        uses_custom_login = getattr(self.login, '__func__', None) is not GemsAPIClient.login
        if sess_to_use is None and uses_custom_login:
            temp_session = self._make_pooled_session()
            sess_to_use = temp_session
        try:
            if uses_custom_login:
                details = self.login(uname, pw)
                cookies_dict = sess_to_use.cookies.get_dict() if sess_to_use else {}
            elif sess_to_use is None:
                details = self.login(uname, pw, session_obj=self._shared_http, cookies_out=cookies_out)
                cookies_dict = cookies_out
            else:
                details = self.login(uname, pw, session_obj=sess_to_use)
                cookies_dict = sess_to_use.cookies.get_dict() if sess_to_use else {}
        finally:
            if temp_session is not None:
                temp_session.close()

        if details:
            now_ts = time.time()
            with self._auth_lock:
                if len(self._auth_cache) > 500:
                    expired_keys = [k for k, v in self._auth_cache.items() if v['expires_at'] <= now_ts]
                    for ek in expired_keys:
                        self._auth_cache.pop(ek, None)
                    while len(self._auth_cache) > 500:
                        oldest_k = next(iter(self._auth_cache))
                        self._auth_cache.pop(oldest_k, None)
                self._auth_cache[cache_key] = {
                    'details': details,
                    'cookies': dict(cookies_dict),
                    'expires_at': now_ts + ttl_seconds
                }
            return details, cookies_dict
        return None, {}

    def _attempt_login_request(self, username, password, session_obj=None, cookies_out=None):
        """Perform single GEMS studentAppLogin GET call cleanly and classify response."""
        url = f"{self.base_url}//studentAppLogin/studentLogin.action"
        params = {
            'actionType': 'studentAppLogin',
            'personType': 'student',
            'userId': username,
            'password': password
        }
        client = session_obj or self.session
        last_exc = None
        for attempt in range(2):
            try:
                response = client.get(url, params=params, timeout=(3, 5))
                response.encoding = 'utf-8'
                if response.status_code != 200:
                    self._set_last_error('network', f'GEMS portal returned HTTP {response.status_code}')
                    if attempt == 0 and response.status_code >= 500:
                        time.sleep(0.05)
                        continue
                    return None, ''

                text = response.text
                data = self._parse_js_object(text)
                if data is None:
                    self._set_last_error('network', 'Unexpected response from GEMS login endpoint')
                    return None, ''

                if data.get('status') == 'success' and data.get('studentLoginDetails'):
                    details = data['studentLoginDetails'][0]
                    if cookies_out is not None:
                        cookies_out.clear()
                        cookies_out.update(response.cookies.get_dict())
                    self._set_last_error('', '')
                    return details, ''

                error_msg = str(data.get('message') or 'Login failed').strip()
                self._set_last_error('auth', error_msg)
                return None, error_msg
            except Exception as e:
                last_exc = e
                if attempt == 0:
                    time.sleep(0.05)
                    continue
        self._set_last_error('network', f'GEMS portal unreachable: {last_exc}')
        return None, ''

    def login(self, username, password, session_obj=None, cookies_out=None):
        """
        Login using the REAL GEMS API endpoint
        Discovered from HAR file: Uses GET method, not POST!
        """
        uname_clean = str(username).strip()
        pw_raw = str(password)

        # Keep candidate variants tight (<= 2) so auth failures stay well within 5-10s
        candidates = [(uname_clean, pw_raw)]
        if uname_clean.upper() != uname_clean:
            candidates.append((uname_clean.upper(), pw_raw))
        elif pw_raw.strip() and pw_raw.strip() != pw_raw:
            candidates.append((uname_clean, pw_raw.strip()))

        for idx, (cand_user, cand_pw) in enumerate(candidates):
            details, err_msg = self._attempt_login_request(cand_user, cand_pw, session_obj=session_obj, cookies_out=cookies_out)
            if details:
                return details
            err_kind = self.get_last_error().get('kind')
            if err_kind == 'network':
                return None
            # Only retry uppercase / trimmed variants on auth fail
        return None

    def get_attendance(self, student_details, session_obj=None, cookies=None):
        """
        Get attendance using the REAL GEMS API endpoint
        Discovered from HAR file
        """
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
            if session_obj is not None:
                response = session_obj.get(url, params=params, timeout=(3, 5))
            elif cookies is not None:
                response = self._shared_http.get(url, params=params, cookies=cookies, timeout=(3, 5))
            else:
                response = self.session.get(url, params=params, timeout=(3, 5))
            response.encoding = 'utf-8'

            if response.status_code == 200:
                text = response.text
                data = self._parse_js_object(text)
                if data is None:
                    self._set_last_error('attendance', 'Could not parse attendance payload from GEMS')
                    return None

                if data.get('status') == 'success':
                    attendance_list = (
                        data.get('attendanceDetails')
                        or data.get('studentAttendance')
                        or data.get('attendance')
                        or data.get('details')
                    )
                    if attendance_list is None:
                        attendance_list = []
                    return attendance_list
                else:
                    msg = str(data.get('message') or 'Failed to get attendance')
                    self._set_last_error('attendance', msg)
                    print(f"❌ Failed to get attendance: {msg}")
                    return None
            else:
                self._set_last_error('attendance', f'Attendance endpoint HTTP {response.status_code}')
                print(f"❌ HTTP Error: {response.status_code}")
                return None

        except Exception as e:
            self._set_last_error('attendance', f'Attendance fetch error: {e}')
            print(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def _parse_dashboard_payload(self, text):
        """Parse GEMS dashboard.action response and report (classes, is_auth_error, error_msg)."""
        if not text or not str(text).strip():
            return [], False, 'Empty response'

        raw_str = str(text).strip()
        lower_head = raw_str[:400].lower()
        if lower_head.startswith('<!doctype') or '<html' in lower_head or 'studentapp/login' in lower_head:
            return [], True, 'Session redirected to login HTML'

        normalized = re.sub(r'\s+', ' ', raw_str).strip()
        # Try ast.literal_eval first on GEMS JS-style objects (handles internal quotes & HH:MM:SS cleanly)
        data = None
        try:
            py_text = re.sub(r'\bnull\b', 'None', normalized)
            py_text = re.sub(r'\btrue\b', 'True', py_text)
            py_text = re.sub(r'\bfalse\b', 'False', py_text)
            py_text = re.sub(r'([{\[,]\s*)([A-Za-z_]\w*)\s*:', r"\1'\2':", py_text)
            data = ast.literal_eval(py_text)
        except Exception:
            json_candidate = normalized.replace("'", '"')
            json_candidate = re.sub(r'"(\d{1,2}):(\d{2})(?::(\d{2}))?"', lambda m: f'"{m.group(1)}|{m.group(2)}' + (f'|{m.group(3)}' if m.group(3) else '') + '"', json_candidate)
            json_candidate = re.sub(r'([{\[,]\s*)([A-Za-z_]\w*)\s*:', r'\1"\2":', json_candidate)
            json_candidate = re.sub(r',\s*([}\]])', r'\1', json_candidate)
            json_candidate = json_candidate.replace('|', ':')
            try:
                data = json.loads(json_candidate, strict=False)
            except Exception:
                try:
                    sanitized = sanitize_json_text(json_candidate)
                    data = json.loads(sanitized, strict=False)
                except Exception as parse_err:
                    return [], False, f'Parse error: {parse_err}'

        if isinstance(data, dict):
            if data.get('status') == 'success':
                classes = data.get('classDetails', data.get('todayClasses', data.get('classes', []))) or []
                return classes, False, ''
            msg = str(data.get('message') or data.get('action') or data.get('status') or 'Unknown failure')
            msg_low = msg.lower()
            is_auth = any(tok in msg_low for tok in ('session', 'login', 'token', 'expired', 'unauthorized', 'invalid user', 'tkn'))
            return [], is_auth, msg
        return [], False, 'Unexpected response type'

    def _parse_dashboard_response(self, text):
        """Parse GEMS dashboard.action JavaScript-style JSON safely."""
        classes, _, _ = self._parse_dashboard_payload(text)
        return classes

    @staticmethod
    def classify_gems_status(raw_status):
        """Classify raw GEMS status string into present, absent, permission, or not_updated."""
        s = str(raw_status or 'NC').strip().upper()
        if not s or s in ('NC', 'NA', 'N/A', '-', 'NONE', 'NOT UPDATED', 'NOT CONDUCTED'):
            return 'not_updated'

        # Check explicit permission / OD markers first (including P* / P(OD))
        perm_exact = {
            'OD', 'O.D', 'O.D.', 'ON DUTY', 'ONDUTY', 'ON-DUTY',
            'PR', 'PER', 'PERM', 'PERMISSION', 'PERMITTED',
            'P*', 'P(OD)', 'L', 'LEAVE', 'ML', 'CL', 'SL', 'AL',
            'CO', 'DUTY', 'EC', 'CA', 'MEDICAL', 'SPORTS', 'NCC', 'NSS'
        }
        if s in perm_exact or any(tok in s for tok in ('PERMISSION', 'ON DUTY', 'ONDUTY', 'ON-DUTY', '(OD)', 'LEAVE')):
            return 'permission'

        absent_exact = {'A', 'AA', 'AB', 'ABS', 'ABSENT', 'A/A', 'PA', 'AP', 'P/A', 'A/P', '0', 'FALSE'}
        if s in absent_exact or ('ABSENT' in s and 'NOT ABSENT' not in s):
            return 'absent'

        present_exact = {'P', 'PP', 'P/P', 'PRESENT', '1', 'TRUE'}
        if s in present_exact or ('PRESENT' in s and 'ABSENT' not in s):
            return 'present'

        return 'not_updated'

    @classmethod
    def extract_date_records(cls, classes, iso_date):
        """Extract absent, permission, and present records from a GEMS classDetails list for one ISO date."""
        absent_records = []
        permission_records = []
        present_records = []

        for item in (classes or []):
            raw_val = None
            for key in ('status', 'attStatus', 'attendanceStatus', 'statusFlag', 'att_status', 'presentStatus', 'attendance', 'statusName', 'leaveStatus'):
                val = item.get(key)
                if val is not None and str(val).strip():
                    raw_val = val
                    break
            raw_status = str(raw_val if raw_val is not None else 'NC').strip().upper()
            kind = cls.classify_gems_status(raw_status)
            if kind == 'not_updated':
                continue

            code = str(item.get('code') or item.get('subjectCode') or '').strip()
            subj_name = str(item.get('subjectName') or item.get('subject') or '').strip()
            cls_time = str(item.get('time') or item.get('periodTime') or '').strip()
            faculty = str(item.get('facultyName') or item.get('faculty') or '').strip()
            extra_note = str(item.get('remarks') or item.get('reason') or item.get('leaveType') or '').strip()

            if kind == 'absent':
                default_reason = 'Partial Absent (P/A) in GEMS' if raw_status in ('PA', 'AP', 'P/A', 'A/P') else f'Marked Absent ({raw_status}) by Faculty in GEMS'
                absent_records.append({
                    'date': iso_date,
                    'subject_code': code,
                    'subject_name': subj_name,
                    'time': cls_time,
                    'faculty': faculty,
                    'reason': extra_note or default_reason,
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

    def get_classes_for_date_detailed(self, student_details, date_str_ddmmyy, session_obj=None):
        """Fetch class details and statuses for a specific date from GEMS with error classification."""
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
                kwargs = {'params': params, 'timeout': 10}
                if session_obj is None:
                    kwargs['headers'] = dict(self.session.headers)
                    kwargs['cookies'] = self.session.cookies.get_dict()
                response = client.get(url, **kwargs)
                response.encoding = 'utf-8'
                if response.status_code == 200:
                    classes, is_auth_err, err_msg = self._parse_dashboard_payload(response.text)
                    if is_auth_err:
                        return [], 'auth'
                    if err_msg and err_msg.startswith('Parse error:'):
                        return [], 'network'
                    return classes, None
                if response.status_code in (401, 403):
                    return [], 'auth'
                if attempt == 0:
                    time.sleep(0.15)
            except Exception as e:
                if attempt == 1:
                    print(f"⚠️ Error fetching classes for {date_str_ddmmyy}: {e}")
                    return [], 'network'
                time.sleep(0.15)
        return [], 'network'

    def get_classes_for_date(self, student_details, date_str_ddmmyy, session_obj=None):
        """Fetch class details and statuses for a specific DD/MM/YY date from GEMS."""
        classes, _ = self.get_classes_for_date_detailed(student_details, date_str_ddmmyy, session_obj=session_obj)
        return classes

    def scan_date_wise_attendance(self, username, password, start_date_str=None, end_date_str=None, days_back=180):
        """Scan GEMS dashboard.action backwards across up to a full semester (180-240 days) using thread-safe pooled waves."""
        from datetime import datetime, timedelta

        login_session = self._make_pooled_session()
        student_details, cookies_dict = self._login_for_task(username, password, task_session=login_session)
        login_session.close()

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

        # Build dates newest-first so backward waves can stop early past semester start
        dates_to_scan = []
        cur = end_dt
        while cur >= start_dt:
            if cur.weekday() != 6:  # Skip Sundays
                dates_to_scan.append(cur)
            cur -= timedelta(days=1)

        absent_records = []
        permission_records = []
        present_records = []
        schedule_by_date = {}
        days_with_schedule = 0
        days_with_faculty_marks = 0
        scanned_actual = 0
        auth_errors = 0
        network_errors = 0
        oldest_scanned = end_dt
        raw_statuses_seen = set()

        uses_native_fetcher = getattr(self.get_classes_for_date, '__func__', None) is GemsAPIClient.get_classes_for_date
        state_lock = threading.Lock()
        shared_auth = {'details': student_details, 'cookies': dict(cookies_dict), 'refreshed': False, 'epoch': 0}
        tls = threading.local()
        worker_sessions = []

        def _get_worker_session():
            sess = getattr(tls, 'sess', None)
            epoch = getattr(tls, 'epoch', -1)
            with state_lock:
                cur_epoch = shared_auth['epoch']
                cur_cookies = shared_auth['cookies']
                cur_details = shared_auth['details']
            if sess is None or epoch != cur_epoch:
                if sess is not None:
                    try:
                        sess.close()
                    except Exception:
                        pass
                sess = self._make_pooled_session()
                if cur_cookies:
                    sess.cookies.update(cur_cookies)
                tls.sess = sess
                tls.epoch = cur_epoch
                with state_lock:
                    worker_sessions.append(sess)
            return sess, cur_details

        active_date_fmt = '%d/%m/%y'

        def _fetch_one(target_date):
            nonlocal auth_errors, network_errors
            fmt_str = target_date.strftime(active_date_fmt)
            sess, details_snap = _get_worker_session()
            if not uses_native_fetcher:
                classes = self.get_classes_for_date(details_snap, fmt_str, session_obj=sess)
                return target_date, classes, None

            classes, err_kind = self.get_classes_for_date_detailed(details_snap, fmt_str, session_obj=sess)
            if err_kind == 'auth':
                should_retry = False
                with state_lock:
                    if not shared_auth['refreshed']:
                        shared_auth['refreshed'] = True
                        self._invalidate_auth_cache(username, password)
                        fresh_sess = self._make_pooled_session()
                        fresh_details, fresh_cookies = self._login_for_task(username, password, task_session=fresh_sess, force_refresh=True)
                        fresh_sess.close()
                        if fresh_details:
                            shared_auth['details'] = fresh_details
                            shared_auth['cookies'] = dict(fresh_cookies)
                            shared_auth['epoch'] += 1
                            should_retry = True
                if should_retry:
                    sess, details_snap = _get_worker_session()
                    classes, err_kind = self.get_classes_for_date_detailed(details_snap, fmt_str, session_obj=sess)

            if err_kind == 'auth':
                with state_lock:
                    auth_errors += 1
            elif err_kind == 'network':
                with state_lock:
                    network_errors += 1
            return target_date, classes, err_kind

        wave_size = 32
        found_active_schedule = False
        empty_waves_after_active = 0
        acquired = self._scan_semaphore.acquire(timeout=12)
        if not acquired:
            return {
                'success': False,
                'error': 'Server busy syncing other users — live attendance is loaded, retry semester scan in a few seconds.'
            }
        try:
            with ThreadPoolExecutor(max_workers=4) as executor:
                    for start_idx in range(0, len(dates_to_scan), wave_size):
                        wave = dates_to_scan[start_idx:start_idx + wave_size]
                        wave_has_schedule = False
                        futures = [executor.submit(_fetch_one, d) for d in wave]
                        for fut in as_completed(futures):
                            target_date, classes, _ = fut.result()
                            scanned_actual += 1
                            if target_date < oldest_scanned:
                                oldest_scanned = target_date
                            iso_date = target_date.strftime('%Y-%m-%d')
                            if classes:
                                days_with_schedule += 1
                                wave_has_schedule = True
                                found_active_schedule = True
                                day_slots = []
                                for cls in classes:
                                    raw_val = None
                                    for k in ('status', 'attStatus', 'attendanceStatus', 'statusFlag', 'att_status', 'presentStatus', 'attendance', 'statusName', 'leaveStatus'):
                                        v = cls.get(k)
                                        if v is not None and str(v).strip():
                                            raw_val = v
                                            break
                                    st = str(raw_val if raw_val is not None else 'NC').strip().upper()
                                    raw_statuses_seen.add(st)
                                    c_code = str(cls.get('code') or cls.get('subjectCode') or '').strip()
                                    if c_code:
                                        day_slots.append({
                                            'subject_code': c_code,
                                            'subject_name': str(cls.get('subjectName') or cls.get('subject') or c_code).strip(),
                                            'time': str(cls.get('time') or cls.get('periodTime') or '').strip(),
                                            'faculty': str(cls.get('facultyName') or cls.get('faculty') or '').strip(),
                                            'status': st
                                        })
                                if day_slots:
                                    schedule_by_date[iso_date] = day_slots
                            abs_r, perm_r, pres_r = self.extract_date_records(classes, iso_date)
                            if abs_r or perm_r or pres_r:
                                days_with_faculty_marks += 1
                            absent_records.extend(abs_r)
                            permission_records.extend(perm_r)
                            present_records.extend(pres_r)

                        # Only stop early after finding semester classes and then hitting TWO consecutive empty ~5-week waves
                        if found_active_schedule:
                            if wave_has_schedule:
                                empty_waves_after_active = 0
                            else:
                                empty_waves_after_active += 1
                                if not start_date_str and empty_waves_after_active >= 2:
                                    break
        finally:
            try:
                self._scan_semaphore.release()
            except ValueError:
                pass
            for ws in worker_sessions:
                try:
                    ws.close()
                except Exception:
                    pass

        absent_records.sort(key=lambda x: (x['date'], x.get('time', '')), reverse=True)
        permission_records.sort(key=lambda x: x['date'], reverse=True)
        present_records.sort(key=lambda x: (x['date'], x.get('time', '')), reverse=True)

        api_note = ''
        if auth_errors > 0 and days_with_schedule == 0:
            api_note = 'GEMS session/token expired during date scan; retry sync or re-login.'
        elif network_errors > 0 and days_with_schedule == 0:
            api_note = f'GEMS server timed out on {network_errors} day request(s).'
        elif days_with_schedule > 0 and days_with_faculty_marks == 0:
            api_note = 'GEMS dashboard returned schedule periods with status="NC" (Not Conducted/Unmarked) instead of historical P/A/OD flags.'

        return {
            'success': True,
            'student_id': student_details.get('usn') or username,
            'scanned_days': scanned_actual,
            'days_with_schedule': days_with_schedule,
            'days_with_faculty_marks': days_with_faculty_marks,
            'raw_statuses_seen': sorted(raw_statuses_seen),
            'auth_errors': auth_errors,
            'network_errors': network_errors,
            'api_note': api_note,
            'start_date': oldest_scanned.strftime('%Y-%m-%d'),
            'end_date': end_dt.strftime('%Y-%m-%d'),
            'present_classes_found': len(present_records),
            'present_dates': present_records,
            'absent_dates': absent_records,
            'permission_dates': permission_records,
            'schedule_by_date': schedule_by_date
        }

    def get_todays_classes(self, student_details, session_obj=None, cookies=None):
        """
        Get today's classes using the REAL GEMS API endpoint
        This returns classes scheduled for today with time and status
        """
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
            if session_obj is not None:
                response = session_obj.get(url, params=params, timeout=(3, 5))
            elif cookies is not None:
                response = self._shared_http.get(url, params=params, cookies=cookies, timeout=(3, 5))
            else:
                response = self.session.get(url, params=params, timeout=(3, 5))
            response.encoding = 'utf-8'
            
            if response.status_code == 200:
                try:
                    classes = self._parse_dashboard_response(response.text)
                except Exception:
                    return []
                return classes or []
            return []
                
        except Exception:
            return []
    
    @staticmethod
    def normalize_timetable(raw_timetable):
        """Normalize GEMS TimeTableDetails into {DayName: [{time, subject_code, subject_name, faculty, room}]}."""
        normalized = {}
        items = raw_timetable if isinstance(raw_timetable, list) else ([raw_timetable] if isinstance(raw_timetable, dict) else [])
        for entry in items:
            if not isinstance(entry, dict):
                continue
            for day_name, periods in entry.items():
                d_key = str(day_name or '').strip().capitalize()
                if not d_key or not isinstance(periods, list):
                    continue
                cleaned_periods = []
                for p in periods:
                    if not isinstance(p, dict):
                        continue
                    code = str(p.get('code') or p.get('subjectCode') or '').strip()
                    name = str(p.get('subjectName') or p.get('subject') or code).strip()
                    if not code and not name:
                        continue
                    cleaned_periods.append({
                        'time': str(p.get('time') or '').strip(),
                        'subject_code': code or name,
                        'subject_name': name,
                        'faculty': str(p.get('facultyName') or p.get('faculty') or '').strip(),
                        'room': str(p.get('RoomNo') or p.get('roomNo') or '').strip()
                    })
                if cleaned_periods:
                    normalized[d_key] = cleaned_periods
        return normalized

    def get_timetable(self, student_details, session_obj=None, cookies=None):
        """
        Get weekly timetable using the REAL GEMS API endpoint (handles key='val' and unquoted keys).
        """
        student_id = student_details['id']
        auth_token = student_details['authToken']

        url = f"{self.base_url}//studentApp/getAttendanceDetails.action"
        params = {
            'tkn': auth_token,
            'stdnt.id': student_id,
            'studentId': student_id,
            'actionType': 'timeTableDetails',
            'studentType': 'student'
        }

        try:
            if session_obj is not None:
                response = session_obj.get(url, params=params, timeout=(3, 5))
            elif cookies is not None:
                response = self._shared_http.get(url, params=params, cookies=cookies, timeout=(3, 5))
            else:
                response = self.session.get(url, params=params, timeout=(3, 5))
            response.encoding = 'utf-8'

            if response.status_code == 200:
                text = response.text
                norm = re.sub(r'\s+', ' ', text).strip()
                norm = re.sub(r'([{\[,]\s*)([A-Za-z_]\w*)\s*=\s*', r"\1'\2': ", norm)
                norm = re.sub(r'([{\[,]\s*)([A-Za-z_]\w*)\s*:\s*', r"\1'\2': ", norm)
                norm = re.sub(r'\bnull\b', 'None', norm)
                norm = re.sub(r'\btrue\b', 'True', norm)
                norm = re.sub(r'\bfalse\b', 'False', norm)

                data = None
                try:
                    data = ast.literal_eval(norm)
                except Exception:
                    try:
                        sanitized = sanitize_json_text(norm)
                        data = ast.literal_eval(sanitized)
                    except Exception:
                        try:
                            json_txt = norm.replace("'", '"')
                            json_txt = re.sub(r',\s*([}\]])', r'\1', json_txt)
                            data = json.loads(json_txt, strict=False)
                        except Exception:
                            return None

                if isinstance(data, dict) and data.get('status') == 'success':
                    return data.get('TimeTableDetails')
                return None
            return None

        except Exception:
            return None

    @classmethod
    def _parse_web_portal_attendance_html(cls, html_text):
        """Extract subject-wise attendance rows from MITSIMS web studentReDirect HTML."""
        if not html_text:
            return []
        parser = _AttendanceTableParser()
        try:
            parser.feed(html_text)
        except Exception:
            return []

        day_re = re.compile(r'\b(?:MON|TUE|WED|THU|FRI|SAT|MONDAY|TUESDAY|WEDNESDAY|THURSDAY|FRIDAY|SATURDAY)\b')
        subjects = []
        for rows in parser.tables:
            if len(rows) < 2:
                continue
            if any(day_re.search(' '.join(r).upper()) for r in rows[:3]):
                continue
            headers_upper = [c.strip().upper() for c in rows[0]]
            header_joined = ' '.join(headers_upper)
            has_header = (
                ('SUBJECT' in header_joined or 'COURSE' in header_joined)
                and ('ATTEND' in header_joined or 'CONDUCT' in header_joined or 'TOTAL' in header_joined)
            )
            code_idx = name_idx = att_idx = cond_idx = pct_idx = None
            if has_header:
                for idx, h in enumerate(headers_upper):
                    if code_idx is None and ('CODE' in h or 'COURSE' in h):
                        code_idx = idx
                    elif name_idx is None and ('NAME' in h or 'SUBJECT' in h or 'TITLE' in h):
                        name_idx = idx
                    elif att_idx is None and 'ATTEND' in h:
                        att_idx = idx
                    elif cond_idx is None and ('CONDUCT' in h or 'TOTAL' in h or 'HELD' in h):
                        cond_idx = idx
                    elif pct_idx is None and ('%' in h or 'PERCENT' in h):
                        pct_idx = idx
            start_idx = 1 if has_header else 0
            table_subjects = []
            for r in rows[start_idx:]:
                if len(r) < 4:
                    continue
                sno = r[0].strip().rstrip('.')
                if not sno.isdigit():
                    continue
                if has_header and att_idx is not None and cond_idx is not None and max(att_idx, cond_idx) < len(r):
                    raw_code = r[code_idx].strip() if code_idx is not None and code_idx < len(r) else ''
                    raw_name = r[name_idx].strip() if name_idx is not None and name_idx < len(r) else ''
                    subj = raw_name or raw_code or r[1].strip()
                    code = raw_code or subj
                    raw_att, raw_cond = r[att_idx], r[cond_idx]
                    raw_pct = r[pct_idx] if pct_idx is not None and pct_idx < len(r) else ''
                else:
                    code = subj = r[1].strip()
                    raw_att, raw_cond = r[2], r[3]
                    raw_pct = r[4] if len(r) >= 5 else ''
                if not subj or len(subj) < 2:
                    continue
                try:
                    att = int(float(raw_att.replace(',', '').replace('%', '').strip()))
                    cond = int(float(raw_cond.replace(',', '').replace('%', '').strip()))
                    if cond <= 0 or att < 0:
                        continue
                    pct = round(float(raw_pct.replace('%', '').strip()), 2) if raw_pct.strip() else round((att / cond) * 100, 2)
                except Exception:
                    continue
                table_subjects.append({
                    'subjectName': subj,
                    'code': code,
                    'attended': str(att),
                    'conducted': str(cond),
                    'percentage': str(pct)
                })
            if table_subjects:
                subjects = table_subjects
                break
        return subjects

    def fetch_attendance_from_web_portal(self, username, password):
        """Pure-HTTP fallback scraping MITSIMS web portal when studentApp/getAttendanceDetails returns empty."""
        uname = str(username).strip()
        pw = str(password)
        web_sess = requests.Session()
        web_sess.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36',
            'X-Requested-With': 'XMLHttpRequest'
        })
        try:
            logged_in = False
            for cand_user in ([uname] if uname == uname.upper() else [uname, uname.upper()]):
                r_login = web_sess.post(
                    f"{self.base_url}/studentLogin/studentLogin.action",
                    params={'personType': 'student'},
                    data={'userId': cand_user, 'password': pw},
                    timeout=(3, 5)
                )
                r_login.encoding = 'utf-8'
                parsed = self._parse_js_object(r_login.text)
                if parsed and parsed.get('status') == 'success':
                    logged_in = True
                    break
            if not logged_in:
                return []
            r_page = web_sess.get(
                f"{self.base_url}/studentLogin/studentReDirect.action",
                params={'personType': 'student'},
                timeout=(3, 5)
            )
            r_page.encoding = 'utf-8'
            if r_page.status_code == 200:
                return self._parse_web_portal_attendance_html(r_page.text)
            return []
        except Exception:
            return []
        finally:
            web_sess.close()

    def get_cached_timetable(self, username):
        key = str(username or '').strip().upper()
        if not key:
            return None
        with self._auth_lock:
            entry = self._timetable_cache.get(key)
            if entry and entry['expires_at'] > time.time():
                return entry['data']
        return None

    def _set_cached_timetable(self, username, raw_timetable, ttl_seconds=21600):
        key = str(username or '').strip().upper()
        if not key or raw_timetable is None:
            return
        now_ts = time.time()
        with self._auth_lock:
            if len(self._timetable_cache) > 500:
                expired = [k for k, v in self._timetable_cache.items() if v['expires_at'] <= now_ts]
                for ek in expired:
                    self._timetable_cache.pop(ek, None)
                while len(self._timetable_cache) > 500:
                    self._timetable_cache.pop(next(iter(self._timetable_cache)), None)
            self._timetable_cache[key] = {'data': raw_timetable, 'expires_at': now_ts + ttl_seconds}

    def fetch_and_cache_timetable(self, username, password):
        cached = self.get_cached_timetable(username)
        if cached is not None:
            return cached
        details, cookies_dict = self._login_for_task(username, password)
        if not details:
            return None
        try:
            uses_native = getattr(self.get_timetable, '__func__', None) is GemsAPIClient.get_timetable
            raw_tt = self.get_timetable(details, cookies=cookies_dict) if uses_native else self.get_timetable(details)
        except Exception:
            raw_tt = None
        if raw_tt is not None:
            self._set_cached_timetable(username, raw_tt)
        return raw_tt

    def scrape_full_data(self, username, password, include_timetable=True):
        """
        Complete scraping: Pooled Keep-Alive TCP + Cached Login + Parallel Attendance & Today's Classes.
        Set include_timetable=False during interactive login so weekly timetable never blocks response.
        """
        # Step 1: Login (uses short-TTL auth cache and shared Keep-Alive HTTP pool)
        student_details, cookies_dict = self._login_for_task(username, password)
        if not student_details:
            return None

        raw_timetable = self.get_cached_timetable(username)
        todays_classes = []
        uses_native_att = getattr(self.get_attendance, '__func__', None) is GemsAPIClient.get_attendance
        uses_native_today = getattr(self.get_todays_classes, '__func__', None) is GemsAPIClient.get_todays_classes
        uses_native_tt = getattr(self.get_timetable, '__func__', None) is GemsAPIClient.get_timetable

        def _call_att():
            return self.get_attendance(student_details, cookies=cookies_dict) if uses_native_att else self.get_attendance(student_details)

        def _call_today():
            return self.get_todays_classes(student_details, cookies=cookies_dict) if uses_native_today else self.get_todays_classes(student_details)

        def _call_tt():
            return self.get_timetable(student_details, cookies=cookies_dict) if uses_native_tt else self.get_timetable(student_details)

        # Step 2: Run attendance + today's classes concurrently
        with ThreadPoolExecutor(max_workers=2) as pool:
            fut_att = pool.submit(_call_att)
            fut_today = pool.submit(_call_today)
            attendance = fut_att.result()
            try:
                todays_classes = fut_today.result() or []
            except Exception:
                todays_classes = []

        # If attendance failed on a cached session, invalidate cache and re-authenticate cleanly once
        if attendance is None:
            self._invalidate_auth_cache(username, password)
            student_details, cookies_dict = self._login_for_task(username, password, force_refresh=True)
            if not student_details:
                return None
            with ThreadPoolExecutor(max_workers=2) as pool:
                fut_att = pool.submit(_call_att)
                fut_today = pool.submit(_call_today)
                attendance = fut_att.result()
                try:
                    todays_classes = fut_today.result() or []
                except Exception:
                    todays_classes = []
            if attendance is None:
                return None

        # Step 3: Fetch weekly timetable only when requested and not already cached
        if include_timetable and raw_timetable is None:
            try:
                raw_timetable = _call_tt()
                if raw_timetable is not None:
                    self._set_cached_timetable(username, raw_timetable)
            except Exception:
                raw_timetable = None

        if attendance is None:
            return None

        mobile_subject_count = len(attendance)
        web_fallback_checked = False
        web_fallback_count = 0
        uses_native_att = getattr(self.get_attendance, '__func__', None) is GemsAPIClient.get_attendance
        if len(attendance) == 0 and uses_native_att:
            u_key = str(username or '').strip().upper()
            skip_web = False
            with self._auth_lock:
                if self._web_empty_cache.get(u_key, 0) > time.time():
                    skip_web = True
            if not skip_web:
                web_fallback_checked = True
                web_rows = self.fetch_attendance_from_web_portal(username, password)
                web_fallback_count = len(web_rows)
                if web_rows:
                    attendance = web_rows
                else:
                    with self._auth_lock:
                        if len(self._web_empty_cache) > 500:
                            self._web_empty_cache.clear()
                        self._web_empty_cache[u_key] = time.time() + 900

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
            'todaysClasses': todays_classes,  # Use today's classes instead of full timetable
            'timetable': self.normalize_timetable(raw_timetable),
            'gemsDiagnostic': {
                'mobile_subject_count': mobile_subject_count,
                'web_fallback_checked': web_fallback_checked,
                'web_fallback_count': web_fallback_count,
                'note': (
                    'MITS GEMS currently returned 0 active subjects for this semester (between semesters or subjects not yet published on mitsims.in).'
                    if len(attendance) == 0 else ''
                )
            }
        }

        # Parse attendance
        total_attended = 0
        total_conducted = 0
        total_attended_with_tt = 0
        total_conducted_with_tt = 0

        for subject in attendance:
            attended = int(float(str(subject.get('attended', 0)).strip() or 0))
            conducted = int(float(str(subject.get('conducted', 0)).strip() or 0))
            percentage = float(str(subject.get('percentage', 0)).replace('%', '').strip() or 0)
            s_code = str(subject.get('code') or subject.get('subjectName') or '').strip()
            s_name = str(subject.get('subjectName') or s_code).strip()

            result['attendance'].append({
                'subjectName': s_name,
                'code': s_code,
                'attended': attended,
                'conducted': conducted,
                'percentage': percentage
            })

            # Calculate totals
            code = s_code.upper()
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
