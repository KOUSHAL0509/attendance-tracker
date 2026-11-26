from flask import Flask, render_template, request, jsonify, session
from flask_socketio import SocketIO, emit
from playwright.sync_api import sync_playwright
import time
import os
import sys
import traceback
from typing import Optional, Dict, List
import logging
import threading
from datetime import datetime
from curl_cffi import requests
from bs4 import BeautifulSoup
import redis
import hashlib
import json

# Optional OpenAI import (won't crash if not installed or incompatible)
OPENAI_AVAILABLE = False
openai_client = None

try:
    from openai import OpenAI
    OPENAI_AVAILABLE = True
    logging.info("✅ OpenAI package found")
except ImportError:
    logging.info("ℹ️ OpenAI package not installed - using traditional parsing")
except Exception as import_err:
    logging.warning(f"⚠️ OpenAI import failed: {import_err} - using traditional parsing")

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

# --- OpenAI Setup for AI-powered parsing ---
if OPENAI_AVAILABLE:
    try:
        OPENAI_API_KEY = os.getenv('OPENAI_API_KEY', '')
        if OPENAI_API_KEY and len(OPENAI_API_KEY) > 20:  # Validate key exists and is reasonable length
            openai_client = OpenAI(api_key=OPENAI_API_KEY)
            logging.info("✅ OpenAI AI parser enabled")
        else:
            logging.info("ℹ️ OpenAI API key not found - using traditional parsing")
    except Exception as openai_err:
        logging.warning(f"⚠️ OpenAI initialization failed: {openai_err} - using traditional parsing")
        openai_client = None
        OPENAI_AVAILABLE = False  # Disable if initialization fails

# --- Redis Cache Setup ---
REDIS_URL = os.getenv('REDIS_URL', 'redis://localhost:6379')
try:
    redis_client = redis.from_url(REDIS_URL, decode_responses=True)
    redis_client.ping()
    logging.info("✅ Redis connected successfully")
except:
    redis_client = None
    logging.warning("⚠️ Redis not available, caching disabled")

# --- TLSAdapter for custom SSL context ---
import ssl
from requests.adapters import HTTPAdapter
from urllib3.poolmanager import PoolManager

class TLSAdapter(HTTPAdapter):
    def init_poolmanager(self, *args, **kwargs):
        ctx = ssl.create_default_context()
        try:
            ctx.set_ciphers('DEFAULT@SECLEVEL=1')
        except ssl.SSLError:
            # macOS LibreSSL fallback (skip cipher enforcement)
            pass
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        kwargs['ssl_context'] = ctx
        return super(TLSAdapter, self).init_poolmanager(*args, **kwargs)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    stream=sys.stdout
)

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'cst-b-attendance-secret-key-2024')

# Initialize SocketIO for live attendance updates
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')
logging.info("✅ SocketIO initialized for live attendance updates")

# Import attendance monitor
from attendance_monitor import AttendanceMonitor

# Concurrent scraping control
MAX_CONCURRENT_SCRAPES = int(os.environ.get('MAX_CONCURRENT_SCRAPES', 2))
scrape_semaphore = threading.Semaphore(MAX_CONCURRENT_SCRAPES)
logging.info(f"MAX_CONCURRENT_SCRAPES set to {MAX_CONCURRENT_SCRAPES}")

# CST-B Timetable
TIMETABLE = {
    "Monday": [
        {"time": "09:10-10:10", "subject": "UHV", "classroom": "WB-321"},
        {"time": "10:10-11:10", "subject": "DMS", "classroom": "WB-322"},
        {"time": "11:10-12:10", "subject": "EFAE", "classroom": "WB-315"},
        {"time": "13:00-14:00", "subject": "Python Lab", "classroom": "Lab-09"},
        {"time": "14:00-15:00", "subject": "DBMS", "classroom": "WB-320"}
    ],
    "Tuesday": [
        {"time": "09:10-10:10", "subject": "DLCO", "classroom": "WB-321"},
        {"time": "10:10-11:10", "subject": "UHV", "classroom": "WB-322"},
        {"time": "11:10-12:10", "subject": "DMS", "classroom": "WB-315"},
        {"time": "13:00-14:00", "subject": "Python Lab", "classroom": "Lab-09"},
        {"time": "14:00-15:00", "subject": "DBMS", "classroom": "WB-320"},
        {"time": "15:00-16:00", "subject": "JAVA", "classroom": "WB-315"}
    ],
    "Wednesday": [
        {"time": "09:10-10:10", "subject": "DBMS", "classroom": "WB-320"},
        {"time": "10:10-11:10", "subject": "JAVA Lab", "classroom": "Lab-10"},
        {"time": "11:10-12:10", "subject": "DMS", "classroom": "WB-322"}
    ],
    "Thursday": [
        {"time": "09:10-10:10", "subject": "Soft Skills", "classroom": "WB-321"},
        {"time": "10:10-11:10", "subject": "DMS", "classroom": "WB-322"},
        {"time": "11:10-12:10", "subject": "JAVA", "classroom": "WB-315"},
        {"time": "13:00-14:00", "subject": "DLCO", "classroom": "WB-320"},
        {"time": "14:00-15:00", "subject": "Aptitude", "classroom": "WB-321"},
        {"time": "15:00-16:00", "subject": "Technical Training", "classroom": "Lab-09"}
    ],
    "Friday": [
        {"time": "09:10-10:10", "subject": "UHV", "classroom": "WB-321"},
        {"time": "10:10-11:10", "subject": "DBMS Lab", "classroom": "Lab-09"},
        {"time": "11:10-12:10", "subject": "DLCO", "classroom": "WB-320"},
        {"time": "13:00-14:00", "subject": "DMS", "classroom": "WB-322"},
        {"time": "14:00-15:00", "subject": "EFAE", "classroom": "WB-315"},
        {"time": "15:00-16:00", "subject": "DBMS", "classroom": "WB-320"}
    ],
    "Saturday": [
        {"time": "09:10-10:10", "subject": "JAVA", "classroom": "WB-315"},
        {"time": "10:10-11:10", "subject": "Technical Training", "classroom": "Lab-10"}
    ]
}

def parse_attendance_with_ai(page_html: str) -> List[Dict]:
    """
    Use OpenAI GPT to intelligently parse attendance table from HTML.
    Returns list of courses: [{subject, attended, conducted, percentage}, ...]
    """
    if not openai_client:
        logging.warning("⚠️ OpenAI client not configured. Skipping AI parsing.")
        return []
    
    try:
        logging.info("🤖 Using AI to parse attendance table...")
        
        # Create a focused prompt for GPT
        prompt = """You are parsing a student attendance table from an HTML page.

Look for a table that contains attendance information with these characteristics:
- Columns like: S.NO, SUBJECT CODE, CLASSES ATTENDED, TOTAL CONDUCTED, ATTENDANCE %
- Each row represents one course/subject
- Subject names may be in all caps (e.g., APTITUDE, SOFTSKILLS, DBMS, JAVA)
- Numbers represent classes attended and total classes conducted
- Percentage is calculated as (attended/conducted) * 100

Extract ALL rows and return them as a JSON array with this EXACT format:
[
  {
    "subject": "SUBJECT NAME",
    "attended": 4,
    "conducted": 9,
    "percentage": 44.44
  },
  ...
]

IMPORTANT:
- subject: string (course name in uppercase)
- attended: integer (classes attended)
- conducted: integer (total classes)
- percentage: float (calculated percentage)
- Return ONLY the JSON array, no markdown, no explanation
- If no attendance table found, return empty array: []

HTML to parse:
"""
        
        # Truncate HTML if too large (keep first 50K chars to stay within token limits)
        html_snippet = page_html[:50000] if len(page_html) > 50000 else page_html
        
        response = openai_client.chat.completions.create(
            model="gpt-4o-mini",  # Fast and cost-effective
            messages=[
                {"role": "system", "content": "You are an expert at parsing HTML tables and extracting structured data. Always return valid JSON."},
                {"role": "user", "content": prompt + html_snippet}
            ],
            temperature=0,  # Deterministic output
            max_tokens=2000
        )
        
        result_text = response.choices[0].message.content.strip()
        logging.info(f"🤖 AI Response: {result_text[:200]}...")
        
        # Parse JSON response
        import json
        courses_data = json.loads(result_text)
        
        if not isinstance(courses_data, list):
            logging.error("❌ AI did not return a list")
            return []
        
        logging.info(f"✅ AI parsed {len(courses_data)} courses from attendance table")
        return courses_data
        
    except Exception as e:
        logging.error(f"❌ AI parsing failed: {e}")
        return []

def scrape_attendance(username: str, password: str) -> Optional[Dict]:
    """Scrape attendance from MITSIMS portal using Playwright Chromium browser."""
    logging.info(f"Starting scrape for user: {username}")
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(
                headless=True,
                slow_mo=100,
                args=[
                    "--ignore-certificate-errors",
                    "--ignore-ssl-errors",
                    "--disable-web-security",
                    "--disable-features=IsolateOrigins,site-per-process",
                    "--allow-running-insecure-content",
                    "--disable-setuid-sandbox",
                    "--no-sandbox",
                    "--disable-gpu",
                    "--disable-dev-shm-usage",
                    "--disable-features=BlockInsecurePrivateNetworkRequests",
                    "--disable-features=SSLKeyLogFile"
                ]
            )
            context = browser.new_context(
                ignore_https_errors=True,
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
            )
            context.set_default_navigation_timeout(180000)
            context.set_default_timeout(180000)
            page = context.new_page()

            logging.info("🌐 Opening MITSIMS homepage...")
            page.goto("http://mitsims.in/", wait_until="domcontentloaded", timeout=180000)

            # Wait for Student Login Page - INCREASED TIMEOUT for slow connections
            logging.info("🕒 Waiting for Student Login page to load...")
            page.wait_for_load_state("networkidle", timeout=90000)  # Increased from 60s to 90s
            page.wait_for_timeout(5000)
            
            # Debug: Take screenshot and log page content
            try:
                screenshot_path = "/tmp/mits_login_page.png"
                page.screenshot(path=screenshot_path)
                logging.info(f"📸 Screenshot saved to {screenshot_path}")
            except Exception as e:
                logging.warning(f"Could not take screenshot: {e}")

            # Log all input fields on the page
            logging.info("🔍 Looking for input fields on page...")
            all_inputs = page.locator("input").all()
            logging.info(f"Found {len(all_inputs)} input fields")
            for inp in all_inputs[:10]:  # Log first 10 inputs
                try:
                    name = inp.get_attribute("name")
                    input_id = inp.get_attribute("id")
                    input_type = inp.get_attribute("type")
                    logging.info(f"  Input: name={name}, id={input_id}, type={input_type}")
                except:
                    pass

            # If inside an iframe, switch to it
            frames = page.frames
            target_frame = None
            for f in frames:
                if "studentlogin" in f.url.lower():
                    target_frame = f
                    break

            if target_frame:
                logging.info("📄 Found login iframe, using it...")
                frame = target_frame
            else:
                logging.info("⚙️ Using main page for login...")
                frame = page

            # Click on Student tab/link to show student login form
            logging.info("🎯 Looking for Student login tab...")
            student_tab_selectors = [
                '#studentLink',
                'a:has-text("Student")',
                'a[href*="student"]',
                'li:has-text("Student") a',
                'a:text-is("Student")'
            ]
            
            for selector in student_tab_selectors:
                try:
                    if frame.locator(selector).first.is_visible(timeout=3000):
                        frame.locator(selector).first.click()
                        logging.info(f"✅ Clicked Student tab with selector: {selector}")
                        page.wait_for_timeout(2000)  # Wait for form to appear
                        break
                except Exception as e:
                    logging.debug(f"Could not click student tab with {selector}: {e}")
                    continue

            # Try multiple selector strategies
            logging.info("🔑 Trying to find login form fields...")
            
            # Try to find username field with multiple selectors (STUDENT LOGIN SPECIFIC)
            username_selectors = [
                '#inputStuId',  # Student ID field
                'input[name="txtUserId"]',
                '#txtUserId',
                'input[placeholder*="Student"]',
                'input[placeholder*="Roll"]'
            ]
            
            username_field = None
            for selector in username_selectors:
                try:
                    # Wait for the field to be visible (give it time after tab click)
                    frame.locator(selector).first.wait_for(state="visible", timeout=10000)
                    username_field = selector
                    logging.info(f"✅ Found username field with selector: {selector}")
                    break
                except Exception as e:
                    logging.debug(f"Selector {selector} not found: {e}")
                    continue
            
            if not username_field:
                logging.error("❌ Could not find username field")
                # Log page HTML for debugging
                html_content = page.content()[:2000]  # First 2000 chars
                logging.error(f"Page HTML preview: {html_content}")
                browser.close()
                return None
            
            frame.fill(username_field, username)
            logging.info(f"✅ Filled username field")

            # Try to find password field (prefer the one near student login)
            password_selectors = [
                '#inputStuId ~ input[type="password"]',  # Password field near student ID
                'input[name="txtPwd"]',
                '#txtPwd'
            ]
            
            # If we found inputStuId, look for password in the same form
            if '#inputStuId' in username_field:
                # Try to get the password field in the same parent container
                try:
                    # Get parent form and find password within it
                    parent_form = frame.locator('#inputStuId').locator('xpath=ancestor::form')
                    if parent_form.locator('input[type="password"]').first.is_visible(timeout=2000):
                        password_field = 'input[type="password"]'
                        # Fill password in the context of the student form
                        parent_form.locator(password_field).first.fill(password)
                        logging.info(f"✅ Filled password field in student form")
                        password_filled = True
                    else:
                        password_filled = False
                except:
                    password_filled = False
            else:
                password_filled = False
            
            if not password_filled:
                password_field = None
                for selector in password_selectors:
                    try:
                        if frame.locator(selector).first.is_visible(timeout=5000):
                            password_field = selector
                            logging.info(f"✅ Found password field with selector: {selector}")
                            break
                    except:
                        continue
                
                if not password_field:
                    logging.error("❌ Could not find password field")
                    browser.close()
                    return None
                    
                frame.fill(password_field, password)
                logging.info(f"✅ Filled password field")

            # Try to find login button (prefer student form button)
            button_selectors = [
                '#inputStuId ~ button[type="submit"]',  # Submit button near student ID
                'input[name="btnLogin"]',
                '#btnLogin',
                'button[type="submit"]',
                'input[type="submit"]'
            ]
            
            # If we found inputStuId, look for button in the same form
            login_button = None
            if '#inputStuId' in username_field:
                try:
                    parent_form = frame.locator('#inputStuId').locator('xpath=ancestor::form')
                    if parent_form.locator('button[type="submit"]').first.is_visible(timeout=2000):
                        logging.info(f"✅ Found login button in student form")
                        parent_form.locator('button[type="submit"]').first.click()
                        logging.info("🔐 Clicked student login button")
                        button_clicked = True
                    else:
                        button_clicked = False
                except Exception as e:
                    logging.warning(f"Could not click button in student form: {e}")
                    button_clicked = False
            else:
                button_clicked = False
            
            if not button_clicked:
                for selector in button_selectors:
                    try:
                        if frame.locator(selector).first.is_visible(timeout=5000):
                            login_button = selector
                            logging.info(f"✅ Found login button with selector: {selector}")
                            break
                    except:
                        continue
                
                if not login_button:
                    logging.error("❌ Could not find login button")
                    browser.close()
                    return None
                
                # Click login button
                frame.click(login_button)
                logging.info("🔐 Clicked login button")

            # Wait for page load after login
            logging.info("⏳ Waiting for login to complete...")
            page.wait_for_timeout(8000)  # Give it 8 seconds
            
            # Take a screenshot after login attempt
            try:
                after_login_screenshot = "/tmp/mits_after_login.png"
                page.screenshot(path=after_login_screenshot)
                logging.info(f"📸 After-login screenshot saved to {after_login_screenshot}")
            except Exception as e:
                logging.warning(f"Could not take after-login screenshot: {e}")

            # First, check if login was successful by verifying URL
            current_url = page.url
            logging.info(f"📍 Current URL after login: {current_url}")
            
            # If we're on studentIndex page, login was successful - skip error checking
            if "studentIndex" in current_url.lower() or "student" in current_url.lower():
                logging.info("✅ Login successful - on student portal page")
            else:
                # Still on login page - check for error messages
                logging.warning("⚠️ Not on student portal - checking for login errors...")
                error_selectors = [
                    'text="Invalid User Id"',  # Exact MITSIMS error
                    'text="Invalid password"',
                    'text="User not found"',
                    '.error',
                    '.alert-danger',
                    '.error-message'
                ]
                
                error_found = False
                for error_sel in error_selectors:
                    try:
                        if page.locator(error_sel).first.is_visible(timeout=2000):
                            error_msg = page.locator(error_sel).first.inner_text()
                            logging.error(f"❌ Login error detected: {error_msg}")
                            error_found = True
                            break
                    except:
                        continue
                
                if error_found:
                    try:
                        browser.close()
                    except:
                        pass
                    return None
                else:
                    # No error found but not on student page either - generic failure
                    logging.error("❌ Login failed - unknown reason")
                    try:
                        browser.close()
                    except:
                        pass
                    return None

            # Wait for login confirmation - try multiple selectors
            logging.info("🔍 Looking for student name element...")
            name_selectors = [
                "#lblName",
                ".student-name",
                "#studentName",
                'span:has-text("Welcome")',
                '.navbar-text',
                '.user-name'
            ]
            
            student_name = None
            for name_sel in name_selectors:
                try:
                    if page.locator(name_sel).first.is_visible(timeout=3000):
                        student_name = page.locator(name_sel).first.inner_text().strip()
                        if student_name:  # Make sure it's not empty
                            logging.info(f"✅ Found student name: {student_name}")
                            break
                except:
                    continue
            
            # Get current URL for final verification (already checked above but get fresh value)
            current_url = page.url
            page_title = page.title()
            logging.info(f"📄 Page title: {page_title}")
            
            # Set fallback name if needed
            if not student_name:
                student_name = f"Student {username}"
                logging.info(f"✅ Using fallback name: {student_name}")
            
            # CRITICAL: Verify we're actually on the dashboard with content
            logging.info("🔍 Verifying dashboard loaded successfully...")
            try:
                initial_text = page.inner_text('body')
                if len(initial_text.strip()) < 100:
                    logging.error(f"❌ CRITICAL: Dashboard appears blank after login ({len(initial_text.strip())} chars)")
                    logging.error(f"   This suggests login succeeded but page didn't load")
                    logging.error(f"   URL: {page.url}")
                    try:
                        page.screenshot(path='/tmp/blank_dashboard_after_login.png')
                        logging.error("📸 Screenshot saved")
                    except:
                        pass
                    try:
                        browser.close()
                    except:
                        pass
                    return None
                else:
                    logging.info(f"✅ Dashboard loaded with {len(initial_text)} characters of content")
            except Exception as verify_err:
                logging.warning(f"⚠️ Could not verify dashboard content: {verify_err}")

            # Look for attendance data - it might be behind a button/tab
            logging.info("📊 Looking for attendance data...")
            
            # Initialize courses_data
            courses_data = []
            
            try:
                # Attendance is shown BY DEFAULT on landing page - no button click needed!
                logging.info("� Parsing default landing page (attendance shown by default)...")
                
                # ERROR PREDICTION 1: Better waiting - use networkidle for fully loaded page
                try:
                    page.wait_for_load_state('networkidle', timeout=15000)  # Increased from 10s to 15s
                    logging.info("✅ Page fully loaded (networkidle)")
                except Exception as wait_err:
                    logging.warning(f"⚠️ Network idle timeout: {wait_err} - using fallback wait")
                    page.wait_for_timeout(5000)  # Increased from 3s to 5s for slow connections
                
                # Additional wait for JavaScript-rendered content
                page.wait_for_timeout(2000)  # Increased from 1.5s to 2s
                
                # ERROR PREDICTION 2: Check if session expired (redirected to login)
                current_url = page.url
                if "login" in current_url.lower() or "signin" in current_url.lower():
                    logging.error("❌ ERROR: Session expired - redirected to login page")
                    try:
                        browser.close()
                    except:
                        pass
                    return None
                
                logging.info(f"✅ Currently on: {current_url}")
                
                # ERROR PREDICTION 2.5: Check if page is blank (empty body)
                try:
                    page_text = page.inner_text('body')
                    text_length = len(page_text.strip())
                    logging.info(f"📝 Page text length: {text_length} characters")
                    
                    if text_length < 100:
                        logging.error(f"❌ ERROR: Page appears blank or nearly empty ({text_length} chars)")
                        logging.error(f"   URL: {current_url}")
                        logging.error(f"   Page title: {page.title()}")
                        
                        # Try to get more info
                        try:
                            page_html = page.content()
                            logging.error(f"   HTML length: {len(page_html)} bytes")
                            logging.error(f"   HTML sample: {page_html[:500]}")
                        except:
                            pass
                        
                        # Screenshot for debugging
                        try:
                            page.screenshot(path='/tmp/blank_page_error.png')
                            logging.error("📸 Saved blank page screenshot to /tmp/blank_page_error.png")
                        except:
                            pass
                        
                        try:
                            browser.close()
                        except:
                            pass
                        return None
                except Exception as text_check_err:
                    logging.warning(f"⚠️ Could not check page text: {text_check_err}")
                
                # ERROR PREDICTION 3: Check if page has any tables at all
                table_count = page.locator('table').count()
                if table_count == 0:
                    logging.error("❌ ERROR: No tables found on page - portal might have changed")
                    try:
                        page.screenshot(path='/tmp/no_tables_error.png')
                        logging.info("📸 Saved screenshot for debugging")
                    except:
                        pass
                    try:
                        browser.close()
                    except:
                        pass
                    return None
                
                logging.info(f"✅ Found {table_count} tables on page")
                
                # Take screenshot to see what we're working with
                try:
                    page.screenshot(path='/tmp/attendance_page_attempt.png')
                    logging.info("📸 Attendance page screenshot saved")
                except:
                    pass
                
                # 🤖 STEP 1: Try AI-powered parsing first (most reliable)
                if openai_client:
                    logging.info("🤖 Attempting AI-powered attendance parsing...")
                    page_html = page.content()
                    ai_courses = parse_attendance_with_ai(page_html)
                    
                    if ai_courses:
                        # Convert AI format to our internal format
                        for course in ai_courses:
                            courses_data.append({
                                "name": course.get("subject", ""),
                                "code": course.get("subject", ""),
                                "attended": course.get("attended", 0),
                                "conducted": course.get("conducted", 0),
                                "percentage": course.get("percentage", 0.0)
                            })
                        logging.info(f"✅ AI successfully parsed {len(courses_data)} courses!")
                
                # 📊 STEP 2: If AI didn't work, try traditional table parsing as fallback
                if not courses_data:
                    logging.info("📊 AI parsing failed, trying traditional table parsing...")
                    
                    # Get ALL tables on page (including hidden ones)
                    all_tables = page.locator('table').all()
                    logging.info(f"📋 Found {len(all_tables)} total tables on page")
                    
                    # Also try to find tables in specific containers (attendance might be in a hidden div)
                    try:
                        # Check if there are any divs with "attendance" in id or class
                        attendance_containers = page.locator('[id*="attendance"], [class*="attendance"], [id*="Attendance"], [class*="Attendance"]').all()
                        if attendance_containers:
                            logging.info(f"� Found {len(attendance_containers)} attendance-related containers")
                            for container in attendance_containers:
                                container_tables = container.locator('table').all()
                                logging.info(f"  Container has {len(container_tables)} tables")
                                all_tables.extend(container_tables)
                    except Exception as container_err:
                        logging.debug(f"Error checking attendance containers: {container_err}")
                    
                    tables = all_tables
                    logging.info(f"📋 Total tables to check: {len(tables)}")
                    
                    for table_idx, table in enumerate(tables):
                        try:
                            rows = table.locator('tr').all()
                            logging.info(f"  📊 Table {table_idx + 1}: {len(rows)} rows")
                            
                            if len(rows) < 3:  # Need header + at least 2 data rows
                                logging.info(f"    ⏭️ Skip - too few rows")
                                continue
                            
                            # Check if this is the attendance table by looking for header
                            first_row_text = rows[0].inner_text().upper()
                            logging.info(f"    Header check: '{first_row_text[:100] if first_row_text else '(empty)'}'")
                            
                            # SKIP TIMETABLE TABLES: Check if this looks like a timetable (has day names)
                            has_day_names = any(day in first_row_text for day in ['MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT', 'SUN'])
                            if has_day_names:
                                logging.info(f"    ⏭️ Skip - this is a TIMETABLE (has day names)")
                                continue
                            
                            # Check multiple rows for day names (timetable in any row)
                            is_timetable = False
                            for check_idx in range(min(3, len(rows))):
                                row_text = rows[check_idx].inner_text().upper()
                                if any(day in row_text for day in ['MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT']):
                                    is_timetable = True
                                    logging.info(f"    ⏭️ Skip - this is a TIMETABLE (found day name in row {check_idx})")
                                    break
                            
                            if is_timetable:
                                continue
                            
                            # STRATEGY 1: Look for attendance table header keywords
                            has_header = 'SUBJECT' in first_row_text and ('ATTENDED' in first_row_text or 'CONDUCTED' in first_row_text)
                            
                            # STRATEGY 2: Check if first row is EMPTY (no header) but has data pattern
                            has_data_pattern = False
                            start_row = 1  # Default: start from row 1 (skip header)
                            
                            if not has_header and (not first_row_text.strip() or len(first_row_text) < 10):
                                # Header is empty/minimal - check row 1 (index 0) for data pattern
                                logging.info(f"    Empty header detected - checking for data pattern...")
                                
                                # Try checking EVERY row for the pattern (not just first)
                                for check_idx in range(min(3, len(rows))):  # Check first 3 rows
                                    try:
                                        check_row = rows[check_idx]
                                        cells = check_row.locator('td, th').all()
                                        if len(cells) >= 4:
                                            texts = [c.inner_text().strip() for c in cells]
                                            logging.info(f"    Checking row {check_idx}: {texts}")
                                            # Pattern: [digit, non-digit text, digit, digit]
                                            if (len(texts) >= 4 and
                                                texts[0].isdigit() and
                                                not texts[1].isdigit() and
                                                len(texts[1]) > 2 and
                                                texts[2].replace('.', '').replace(',', '').isdigit() and
                                                texts[3].replace('.', '').replace(',', '').isdigit()):
                                                has_data_pattern = True
                                                start_row = check_idx  # Start from wherever we found the pattern
                                                logging.info(f"    ✅ FOUND DATA PATTERN at row {check_idx}! Pattern: [S.NO={texts[0]}, SUBJECT={texts[1]}, ATTENDED={texts[2]}, CONDUCTED={texts[3]}]")
                                                break
                                    except Exception as check_err:
                                        logging.debug(f"    Error checking row {check_idx}: {check_err}")
                                        continue
                            
                            if has_header or has_data_pattern:
                                logging.info(f"    ✅ FOUND ATTENDANCE TABLE (header={has_header}, pattern={has_data_pattern})!")
                                
                                # Parse attendance data
                                for row_idx in range(start_row, len(rows)):
                                    try:
                                        row = rows[row_idx]
                                        cells = row.locator('td, th').all()
                                        
                                        if len(cells) < 4:  # Need at least: S.NO, SUBJECT, ATTENDED, CONDUCTED
                                            continue
                                        
                                        cell_texts = [cell.inner_text().strip() for cell in cells]
                                        logging.info(f"      Parsing row {row_idx}: {cell_texts}")
                                        
                                        # Expected format: [S.NO, SUBJECT CODE, CLASSES ATTENDED, TOTAL CONDUCTED, ATTENDANCE %]
                                        # Can be 4 or 5 columns (percentage is optional - we calculate it)
                                        
                                        # Extract data - handle both 4 and 5 column formats
                                        if len(cell_texts) >= 4:
                                            sno = cell_texts[0]
                                            subject = cell_texts[1]
                                            attended_str = cell_texts[2]
                                            conducted_str = cell_texts[3]
                                            
                                            # Skip if first cell is not a number (header or summary row)
                                            if not sno.isdigit():
                                                logging.info(f"        Skip - not a data row (S.NO: {sno})")
                                                continue
                                            
                                            # Skip if subject is empty or too short
                                            if not subject or len(subject) < 2:
                                                logging.info(f"        Skip - invalid subject: {subject}")
                                                continue
                                            
                                            # ERROR PREDICTION 4: Smart number parsing (handle commas, decimals, text)
                                            def parse_number(num_str: str) -> int:
                                                """Parse number from string, handling various formats"""
                                                try:
                                                    # Remove common non-numeric characters
                                                    cleaned = num_str.strip().replace(',', '').replace(' ', '')
                                                    # Remove percentage signs
                                                    cleaned = cleaned.replace('%', '')
                                                    # Extract first number if there's text (e.g., "4 classes" -> "4")
                                                    cleaned = cleaned.split()[0] if ' ' in cleaned else cleaned
                                                    # Convert to float first (handles decimals), then to int
                                                    return int(float(cleaned))
                                                except (ValueError, IndexError, AttributeError):
                                                    raise ValueError(f"Cannot parse '{num_str}' as number")
                                            
                                            # Parse numbers with smart error handling
                                            try:
                                                attended = parse_number(attended_str)
                                                conducted = parse_number(conducted_str)
                                                
                                                # ERROR PREDICTION 5: Validate numbers make sense
                                                if conducted <= 0:
                                                    logging.info(f"        Skip - conducted classes is 0 or negative: {conducted}")
                                                    continue
                                                
                                                if attended < 0:
                                                    logging.info(f"        Skip - attended is negative: {attended}")
                                                    continue
                                                
                                                if attended > conducted:
                                                    logging.warning(f"        ⚠️ Warning: attended ({attended}) > conducted ({conducted}) for {subject}")
                                                    # Don't skip - might be valid data
                                                
                                                percentage = (attended / conducted) * 100
                                                courses_data.append({
                                                    "name": subject,
                                                    "code": subject,
                                                    "attended": attended,
                                                    "conducted": conducted,
                                                    "percentage": round(percentage, 2)
                                                })
                                                logging.info(f"        ✅ ADDED: {subject} - {attended}/{conducted} = {percentage:.2f}%")
                                            except ValueError as e:
                                                logging.info(f"        Skip - invalid numbers: {e}")
                                                continue
                                    except Exception as row_err:
                                        logging.debug(f"      Row {row_idx} error: {row_err}")
                                        continue
                                
                                # If we found attendance data, break out of table loop
                                if courses_data:
                                    logging.info(f"  🎉 Successfully scraped {len(courses_data)} courses!")
                                    break
                            else:
                                logging.info(f"    ⏭️ Skip - not attendance table")
                        except Exception as table_err:
                            logging.warning(f"  ⚠️ Table {table_idx + 1} error: {table_err}")
                            continue
            except Exception as e:
                logging.error(f"❌ Error scraping attendance: {e}")
                import traceback
                logging.error(traceback.format_exc())
            
            # ERROR PREDICTION 6: If no data found, try backup strategies before giving up
            if not courses_data:
                logging.error("❌ CRITICAL: Primary parsing failed - trying backup strategies...")
                
                # DIAGNOSTIC: Log page structure to understand what we're dealing with
                try:
                    page_text = page.inner_text('body')
                    logging.error(f"📄 DEBUG: Page text sample (first 500 chars): {page_text[:500]}")
                    
                    # Check if attendance keywords appear in plain text
                    if 'ATTENDANCE' in page_text.upper() or 'ATTENDED' in page_text.upper():
                        logging.error("✅ DEBUG: Found 'ATTENDANCE' keyword in page text")
                        
                        # PARSE FROM TEXT: Extract attendance data using regex/text parsing
                        import re
                        
                        # Split into lines and clean them
                        lines = [line.strip() for line in page_text.split('\n')]
                        logging.error(f"📋 Total lines in page: {len(lines)}")
                        
                        # Find header section - look for ATTENDANCE % marker
                        header_idx = -1
                        for i, line in enumerate(lines):
                            if 'ATTENDANCE' in line.upper() and '%' in line:
                                header_idx = i
                                logging.error(f"✅ Found 'ATTENDANCE %' header at line {i}")
                                break
                        
                        if header_idx >= 0:
                            # VERTICAL FORMAT: Each value is on a separate line
                            # Format is:
                            # S.NO
                            # SUBJECT CODE  
                            # CLASSES ATTENDED
                            # TOTAL CONDUCTED
                            # ATTENDANCE %
                            # 1
                            # APTITUDE
                            # 4
                            # 9
                            # 44.44
                            # 2
                            # SOFTSKILLS
                            # ...
                            
                            # Start parsing after header
                            i = header_idx + 1
                            
                            while i < len(lines) - 4:  # Need at least 5 lines for one record
                                line = lines[i]
                                
                                # Stop at end markers
                                if any(marker in line for marker in ['Note :', 'Green :', 'Blue :', 'Overall']) and courses_data:
                                    logging.error(f"📌 Reached end of attendance section at line {i}")
                                    break
                                
                                # Skip empty lines
                                if not line or len(line) == 0:
                                    i += 1
                                    continue
                                
                                # Check if this line is a serial number (digit)
                                if line.isdigit() and int(line) > 0:
                                    try:
                                        sno = line
                                        
                                        # ERROR PREDICTION 7: Array bounds - ensure we have enough lines
                                        if i + 4 >= len(lines):
                                            logging.error(f"⚠️ Not enough lines after {i} (need 5 lines for record)")
                                            break
                                        
                                        subject = lines[i + 1].strip()
                                        attended_str = lines[i + 2].strip()
                                        conducted_str = lines[i + 3].strip()
                                        percentage_str = lines[i + 4].strip()
                                        
                                        # ERROR PREDICTION 8: Empty/invalid subject name
                                        if not subject or len(subject) < 2:
                                            logging.error(f"⚠️ Invalid subject at line {i+1}: '{subject}'")
                                            i += 1
                                            continue
                                        
                                        # ERROR PREDICTION 9: Subject might be a number (misaligned data)
                                        if subject.replace('.', '').isdigit():
                                            logging.error(f"⚠️ Subject looks like number at line {i+1}: '{subject}' - data might be misaligned")
                                            i += 1
                                            continue
                                        
                                        # ERROR PREDICTION 10: Numbers might be empty or non-numeric
                                        if not attended_str or not conducted_str:
                                            logging.error(f"⚠️ Missing attendance numbers at lines {i+2}/{i+3}")
                                            i += 1
                                            continue
                                        
                                        # ERROR PREDICTION 11: Numbers might contain text or special chars
                                        # Remove common formatting (commas, spaces, percentage signs)
                                        attended_clean = attended_str.replace(',', '').replace(' ', '').replace('%', '')
                                        conducted_clean = conducted_str.replace(',', '').replace(' ', '').replace('%', '')
                                        
                                        # Check if they're actually numbers
                                        if not attended_clean.replace('.', '').replace('-', '').isdigit():
                                            logging.error(f"⚠️ Attended is not a number at line {i+2}: '{attended_str}'")
                                            i += 1
                                            continue
                                        
                                        if not conducted_clean.replace('.', '').replace('-', '').isdigit():
                                            logging.error(f"⚠️ Conducted is not a number at line {i+3}: '{conducted_str}'")
                                            i += 1
                                            continue
                                        
                                        # Parse numbers (handle decimals and negatives)
                                        attended = int(float(attended_clean))
                                        conducted = int(float(conducted_clean))
                                        
                                        # ERROR PREDICTION 12: Negative numbers (shouldn't happen but handle it)
                                        if attended < 0 or conducted < 0:
                                            logging.error(f"⚠️ Negative numbers at line {i}: attended={attended}, conducted={conducted}")
                                            i += 1
                                            continue
                                        
                                        # ERROR PREDICTION 13: Zero or invalid conducted classes
                                        if conducted <= 0:
                                            logging.error(f"⚠️ Zero/negative conducted classes for {subject}: {conducted}")
                                            i += 1
                                            continue
                                        
                                        # ERROR PREDICTION 14: Attended > Conducted (data corruption)
                                        if attended > conducted:
                                            logging.error(f"❌ SKIPPING {subject}: Attended > Conducted ({attended}/{conducted}) - corrupted data")
                                            i += 1
                                            continue
                                        
                                        # ERROR PREDICTION 15: Unrealistic numbers (sanity check)
                                        if conducted > 200:  # More than 200 classes in one subject seems wrong
                                            logging.error(f"⚠️ Suspiciously high conducted count for {subject}: {conducted}")
                                        
                                        if conducted > 0 and attended >= 0:
                                            percentage = (attended / conducted) * 100
                                            
                                            courses_data.append({
                                                "name": subject,
                                                "code": subject,
                                                "attended": attended,
                                                "conducted": conducted,
                                                "percentage": round(percentage, 2)
                                            })
                                            
                                            logging.error(f"✅ VERTICAL PARSED #{sno}: {subject} - {attended}/{conducted} = {percentage:.2f}%")
                                            
                                            # Skip the 5 lines we just processed (sno, subject, attended, conducted, percentage)
                                            i += 5
                                        else:
                                            logging.error(f"⚠️ Invalid numbers at line {i}: attended={attended}, conducted={conducted}")
                                            i += 1
                                    
                                    except (ValueError, IndexError) as e:
                                        logging.error(f"❌ Parse error at line {i}: {e}")
                                        logging.error(f"   Line content: '{line}'")
                                        if i + 1 < len(lines):
                                            logging.error(f"   Next line: '{lines[i+1]}'")
                                        i += 1
                                    except Exception as unexpected:
                                        logging.error(f"❌ UNEXPECTED ERROR at line {i}: {unexpected}")
                                        import traceback
                                        logging.error(traceback.format_exc())
                                        i += 1
                                else:
                                    i += 1
                        else:
                            logging.error("❌ Could not find 'ATTENDANCE %' header in page text")
                        
                        if courses_data:
                            logging.error(f"🎉 TEXT PARSING SUCCESS! Found {len(courses_data)} courses")
                        else:
                            logging.error(f"❌ TEXT PARSING FAILED: Found header at line {header_idx}, processed lines but got 0 courses")
                    else:
                        logging.error("❌ DEBUG: NO 'ATTENDANCE' keyword found in page text!")
                except Exception as diag_err:
                    logging.error(f"❌ DEBUG: Diagnostic failed: {diag_err}")
                    import traceback
                    logging.error(traceback.format_exc())
                
                try:
                    # BACKUP STRATEGY: Ultra-aggressive search for ANY numeric patterns
                    logging.info("🔄 Backup: Searching ALL tables for ANY numeric patterns...")
                    all_tables = page.locator('table').all()
                    
                    for table_idx, table in enumerate(all_tables):
                        rows = table.locator('tr').all()
                        logging.info(f"  Backup checking table {table_idx + 1}: {len(rows)} rows")
                        
                        for row_idx, row in enumerate(rows):
                            cells = row.locator('td, th').all()
                            if len(cells) >= 4:
                                texts = [c.inner_text().strip() for c in cells]
                                
                                # Look for pattern: [anything, TEXT, NUMBER, NUMBER]
                                # where TEXT is not a number (subject name) and NUMBERS are digits
                                for i in range(len(texts) - 3):
                                    try:
                                        subject_candidate = texts[i]
                                        num1 = texts[i+1].replace(',', '').replace(' ', '')
                                        num2 = texts[i+2].replace(',', '').replace(' ', '')
                                        
                                        # Check if num1 and num2 are numbers, subject is not
                                        if (not subject_candidate.isdigit() and 
                                            len(subject_candidate) > 2 and
                                            num1.replace('.', '').isdigit() and 
                                            num2.replace('.', '').isdigit()):
                                            
                                            attended = int(float(num1))
                                            conducted = int(float(num2))
                                            
                                            if 0 < conducted <= 500 and 0 <= attended <= conducted:
                                                percentage = (attended / conducted) * 100
                                                courses_data.append({
                                                    "name": subject_candidate,
                                                    "code": subject_candidate,
                                                    "attended": attended,
                                                    "conducted": conducted,
                                                    "percentage": round(percentage, 2)
                                                })
                                                logging.info(f"  ✅ Backup found: {subject_candidate} - {attended}/{conducted}")
                                                break  # Found pattern in this row, move to next row
                                    except:
                                        continue
                        
                        if courses_data:
                            logging.info(f"  🎉 Backup strategy found {len(courses_data)} courses!")
                            break
                            
                except Exception as backup_err:
                    logging.error(f"  ❌ Backup strategy failed: {backup_err}")
                
                # Save HTML for debugging if still no data
                if not courses_data:
                    try:
                        html_content = page.content()
                        with open('/tmp/attendance_page_full.html', 'w', encoding='utf-8') as f:
                            f.write(html_content)
                        logging.info("💾 Saved HTML to /tmp/attendance_page_full.html for debugging")
                    except:
                        pass
                    
                    # ERROR PREDICTION 7: Check if student has NO courses enrolled
                    page_text = page.inner_text('body').lower()
                    if 'no record' in page_text or 'no data' in page_text or 'not enrolled' in page_text:
                        logging.warning("⚠️ Detected 'no record' message - student might not be enrolled in courses")
                        browser.close()
                        return {
                            "success": False,
                            "error": "No courses found - student may not be enrolled yet",
                            "name": student_name,
                            "roll_number": username
                        }
                    
                    logging.error("❌ ALL STRATEGIES FAILED: Could not scrape any attendance data")
                    browser.close()
                    return None
            
            logging.info(f"✅ FINAL RESULT: Successfully parsed {len(courses_data)} courses")
            
            # Now scrape Time Table for ALL days (dynamic for all students)
            logging.info("📅 Scraping complete timetable...")
            timetable_dict = {
                "Monday": [],
                "Tuesday": [],
                "Wednesday": [],
                "Thursday": [],
                "Friday": [],
                "Saturday": [],
                "Sunday": []
            }
            
            try:
                # Click on "Time Table" tab
                timetable_tab_clicked = False
                timetable_selectors = [
                    'button:has-text("Time Table")',
                    'a:has-text("Time Table")',
                    'text="Time Table"',
                    '[onclick*="timetable"]',
                    '[onclick*="timeTable"]'
                ]
                
                for sel in timetable_selectors:
                    try:
                        if page.locator(sel).first.is_visible(timeout=2000):
                            page.locator(sel).first.click()
                            logging.info(f"✅ Clicked Time Table tab with: {sel}")
                            timetable_tab_clicked = True
                            page.wait_for_timeout(3000)  # Wait for timetable to load
                            break
                    except:
                        continue
                
                if timetable_tab_clicked:
                    logging.info("🔍 Parsing timetable structure (horizontal: days in rows)...")
                    
                    # Take a screenshot for debugging
                    page.screenshot(path='/tmp/timetable_page.png')
                    logging.info("📸 Timetable screenshot saved")
                    
                    # Get all tables on the page
                    tables = page.locator('table').all()
                    logging.info(f"📊 Found {len(tables)} tables on timetable page")
                    
                    for table_idx, table in enumerate(tables):
                        try:
                            rows = table.locator('tr').all()
                            logging.info(f"   Table {table_idx + 1}: {len(rows)} rows")
                            
                            # Skip if too few rows
                            if len(rows) < 3:
                                continue
                            
                            # HORIZONTAL STRUCTURE: First row = time slots, subsequent rows = days
                            # Get first row (header with time slots)
                            first_row = rows[0]
                            header_cells = first_row.locator('th, td').all()
                            
                            # Extract time slots from first row (skip first cell which is usually "Day" or empty)
                            time_slots = []
                            for idx, cell in enumerate(header_cells):
                                cell_text = cell.inner_text().strip()
                                if idx == 0:
                                    continue  # Skip first column (usually "Day" label)
                                time_slots.append(cell_text if cell_text else f"Period {idx}")
                            
                            logging.info(f"   ⏰ Found {len(time_slots)} time slots: {time_slots[:3]}...")
                            
                            # Parse each subsequent row as a day
                            for row_idx in range(1, len(rows)):
                                row = rows[row_idx]
                                cells = row.locator('td, th').all()
                                
                                if len(cells) < 2:
                                    continue
                                
                                # First cell = day name
                                day_cell_text = cells[0].inner_text().strip().upper()
                                
                                # Map to full day name
                                day_name = None
                                if "MON" in day_cell_text:
                                    day_name = "Monday"
                                elif "TUE" in day_cell_text:
                                    day_name = "Tuesday"
                                elif "WED" in day_cell_text:
                                    day_name = "Wednesday"
                                elif "THU" in day_cell_text:
                                    day_name = "Thursday"
                                elif "FRI" in day_cell_text:
                                    day_name = "Friday"
                                elif "SAT" in day_cell_text:
                                    day_name = "Saturday"
                                elif "SUN" in day_cell_text:
                                    day_name = "Sunday"
                                
                                if not day_name:
                                    continue  # Not a day row
                                
                                logging.info(f"   📅 Parsing {day_name}...")
                                
                                # Parse each class (starting from second cell)
                                for col_idx in range(1, len(cells)):
                                    cell = cells[col_idx]
                                    cell_text = cell.inner_text().strip()
                                    
                                    # Skip empty cells, breaks, lunch
                                    if not cell_text or cell_text.upper() in ["", "-", "BREAK", "LUNCH", "FREE", "RECESS"]:
                                        continue
                                    
                                    # Get corresponding time slot (col_idx - 1 because we skipped first column)
                                    time_slot = time_slots[col_idx - 1] if (col_idx - 1) < len(time_slots) else f"Period {col_idx}"
                                    
                                    # Parse cell content: might be "SUBJECT\nFACULTY" or "SUBJECT\nROOM" or just "SUBJECT"
                                    lines = cell_text.split('\n')
                                    subject = lines[0].strip()
                                    
                                    # Try to extract classroom/faculty from additional lines
                                    classroom = "TBA"
                                    if len(lines) > 1:
                                        # Could be faculty name or room number
                                        extra_info = lines[1].strip()
                                        # If it looks like a room (contains numbers), use it
                                        if any(char.isdigit() for char in extra_info):
                                            classroom = extra_info
                                        else:
                                            # Might be faculty name, but we'll store it anyway
                                            classroom = extra_info
                                    
                                    # Also check for " - " separator in subject line
                                    if ' - ' in subject:
                                        parts = subject.split(' - ', 1)
                                        subject = parts[0].strip()
                                        classroom = parts[1].strip()
                                    
                                    timetable_dict[day_name].append({
                                        "time": time_slot,
                                        "subject": subject,
                                        "classroom": classroom
                                    })
                            
                            # Log what we found
                            total_classes = sum(len(classes) for classes in timetable_dict.values())
                            if total_classes > 0:
                                logging.info(f"✅ Parsed {total_classes} classes across all days")
                                for day, classes in timetable_dict.items():
                                    if classes:
                                        logging.info(f"   {day}: {len(classes)} classes - {[c['subject'] for c in classes]}")
                                break  # Found and parsed the timetable, exit table loop
                            
                        except Exception as e:
                            logging.warning(f"⚠️ Error parsing table {table_idx + 1}: {e}")
                            import traceback
                            logging.warning(traceback.format_exc())
                            continue
                    
                    # Check if we got any data
                    total_parsed = sum(len(classes) for classes in timetable_dict.values())
                    if total_parsed == 0:
                        logging.warning("⚠️ Could not parse timetable structure, using fallback")
                        timetable_dict = TIMETABLE
                else:
                    logging.warning("⚠️ Could not find Time Table tab")
                    timetable_dict = TIMETABLE
                    
            except Exception as e:
                logging.error(f"❌ Timetable scraping error: {e}")
                logging.error(traceback.format_exc())
                timetable_dict = TIMETABLE
            
            # Process and format courses for frontend
            courses = []
            total_attended = 0
            total_conducted = 0
            
            logging.info("📊 Processing attendance data...")
            
            for course in courses_data:
                attended = course["attended"]
                conducted = course["conducted"]
                
                # Calculate percentage correctly
                if conducted > 0:
                    percentage = (attended / conducted) * 100
                else:
                    percentage = 0
                
                # Use percentage from scraping if available, otherwise calculate
                if "percentage" in course:
                    percentage = course["percentage"]
                
                # SMART CALCULATIONS for students
                target_percentage = 75.0  # Required attendance
                
                # Calculate: How many classes needed to reach 75%?
                # Formula: (attended + x) / (conducted + x) >= 0.75
                # Solving: attended + x >= 0.75 * (conducted + x)
                #         attended + x >= 0.75*conducted + 0.75*x
                #         0.25*x >= 0.75*conducted - attended
                #         x >= (0.75*conducted - attended) / 0.25
                
                classes_needed_for_75 = 0
                can_skip = 0
                
                if percentage < target_percentage:
                    # Need to attend more classes
                    numerator = (target_percentage/100 * conducted) - attended
                    if numerator > 0:
                        classes_needed_for_75 = int(numerator / (1 - target_percentage/100)) + 1
                    status = "⚠️ Must Attend"
                    priority = "high"
                else:
                    # Can afford to skip some classes
                    # Formula: (attended) / (conducted + x) >= 0.75
                    # Solving: attended >= 0.75 * (conducted + x)
                    #         attended >= 0.75*conducted + 0.75*x
                    #         attended - 0.75*conducted >= 0.75*x
                    #         x <= (attended - 0.75*conducted) / 0.75
                    
                    numerator = attended - (target_percentage/100 * conducted)
                    if numerator > 0:
                        can_skip = int(numerator / (target_percentage/100))
                    
                    if percentage >= 85:
                        status = "✅ Safe to Skip"
                        priority = "low"
                    else:
                        status = "⚡ Buffer Zone"
                        priority = "medium"
                
                # Calculate: What if I attend next class?
                new_percentage_if_attend = ((attended + 1) / (conducted + 1)) * 100
                
                # Calculate: What if I skip next class?
                new_percentage_if_skip = (attended / (conducted + 1)) * 100
                
                # Estimate remaining classes (assuming 50-60 total classes per subject)
                estimated_total = max(50, conducted + 10)  # At least 50 or current + 10
                remaining = max(0, estimated_total - conducted)
                
                # WEEKLY PLANNING: Count classes this week from timetable
                classes_this_week = 0
                subject_code = course.get("code", course["name"].split()[0])
                
                for day, day_schedule in timetable_dict.items():
                    for period in day_schedule:
                        # Match by subject code or name
                        if subject_code in period["subject"] or course["name"] in period["subject"]:
                            classes_this_week += 1
                
                # Calculate weekly attendance strategy
                # If below 75%, how many of this week's classes must attend?
                must_attend_this_week = 0
                can_bunk_this_week = 0
                
                if percentage < target_percentage:
                    # Below 75% - need to attend classes
                    # Calculate: After this week, what's the minimum attendance needed?
                    # Current: attended/conducted
                    # After week: (attended + x) / (conducted + classes_this_week) >= 0.75
                    # Solve for x (minimum classes to attend)
                    
                    target_attended = target_percentage/100 * (conducted + classes_this_week)
                    must_attend_this_week = max(0, int(target_attended - attended) + 1)
                    
                    # Can't attend more than available
                    must_attend_this_week = min(must_attend_this_week, classes_this_week)
                    can_bunk_this_week = max(0, classes_this_week - must_attend_this_week)
                else:
                    # Above 75% - calculate how many can bunk
                    # (attended) / (conducted + classes_this_week) >= 0.75
                    # attended >= 0.75 * (conducted + classes_this_week)
                    # If this is already true, can bunk all
                    
                    min_attendance_after_week = target_percentage/100 * (conducted + classes_this_week)
                    
                    if attended >= min_attendance_after_week:
                        # Can bunk all classes this week
                        can_bunk_this_week = classes_this_week
                        must_attend_this_week = 0
                    else:
                        # Need to attend some classes
                        must_attend_this_week = int(min_attendance_after_week - attended) + 1
                        must_attend_this_week = min(must_attend_this_week, classes_this_week)
                        can_bunk_this_week = max(0, classes_this_week - must_attend_this_week)
                
                # Calculate what percentage would be if attend/bunk all classes this week
                percentage_if_attend_all_week = 0
                percentage_if_bunk_all_week = 0
                
                if classes_this_week > 0:
                    percentage_if_attend_all_week = ((attended + classes_this_week) / (conducted + classes_this_week)) * 100
                    percentage_if_bunk_all_week = (attended / (conducted + classes_this_week)) * 100
                else:
                    percentage_if_attend_all_week = percentage
                    percentage_if_bunk_all_week = percentage
                
                course_data = {
                    "name": course["name"],
                    "code": course.get("code", course["name"].split()[0]),
                    "attended": attended,
                    "conducted": conducted,
                    "percentage": round(percentage, 2),
                    "remaining": remaining,
                    "status": status,
                    "priority": priority,
                    "classes_needed_for_75": classes_needed_for_75,
                    "can_skip": can_skip,
                    "if_attend_next": round(new_percentage_if_attend, 2),
                    "if_skip_next": round(new_percentage_if_skip, 2),
                    # Weekly planning
                    "classes_this_week": classes_this_week,
                    "must_attend_this_week": must_attend_this_week,
                    "can_bunk_this_week": can_bunk_this_week,
                    "percentage_if_attend_all_week": round(percentage_if_attend_all_week, 2),
                    "percentage_if_bunk_all_week": round(percentage_if_bunk_all_week, 2)
                }
                
                courses.append(course_data)
                total_attended += attended
                total_conducted += conducted
                
                logging.info(f"  📌 {course_data['name']}: {attended}/{conducted} = {percentage:.2f}% | {status}")
                if classes_needed_for_75 > 0:
                    logging.info(f"     ⚠️ Need {classes_needed_for_75} more classes to reach 75%")
                elif can_skip > 0:
                    logging.info(f"     ✅ Can skip {can_skip} classes and stay above 75%")
                
                # Log weekly planning
                if classes_this_week > 0:
                    logging.info(f"     📅 This week: {classes_this_week} classes")
                    if must_attend_this_week > 0:
                        logging.info(f"     📝 Must attend: {must_attend_this_week}, Can bunk: {can_bunk_this_week}")
                    else:
                        logging.info(f"     🎉 Can bunk all {can_bunk_this_week} classes this week!")
            
            # Calculate overall percentage correctly
            if total_conducted > 0:
                overall_percentage = (total_attended / total_conducted) * 100
            else:
                overall_percentage = 0
            
            logging.info(f"📊 Overall Attendance: {total_attended}/{total_conducted} = {overall_percentage:.2f}%")
            
            result = {
                "success": True,
                "name": student_name,
                "roll_number": username,
                "courses": courses,
                "overall_percentage": round(overall_percentage, 2),
                "timetable": timetable_dict,  # Dynamic timetable for this student
                "timestamp": datetime.now().isoformat()
            }

            # Safe browser cleanup
            try:
                browser.close()
                logging.info("✅ Browser closed successfully")
            except Exception as cleanup_err:
                logging.warning(f"⚠️ Browser cleanup warning: {cleanup_err}")
            
            return result

        except Exception as e:
            logging.error(f"❌ Scraping failed: {str(e)}")
            import traceback
            logging.error(traceback.format_exc())
            
            # Safe browser cleanup on error
            try:
                if 'browser' in locals():
                    browser.close()
                    logging.info("✅ Browser closed after error")
            except Exception as cleanup_err:
                logging.warning(f"⚠️ Error cleanup warning: {cleanup_err}")
            
            return None

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/mobile-live-login')
def mobile_live_login():
    """Login page for iOS mobile web app"""
    return render_template('mobile-live-login.html')

@app.route('/mobile-live')
def mobile_live():
    """iOS-optimized mobile web app for live attendance"""
    return render_template('mobile-live.html')

@app.route('/health')
def health_check():
    return jsonify({'status': 'healthy', 'timestamp': datetime.now().isoformat()}), 200

@app.route('/api/timetable')
def get_timetable():
    return jsonify(TIMETABLE)

@app.route('/api/scrape', methods=['POST'])
def scrape():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')

    if not username or not password:
        return jsonify({'error': 'Credentials required'}), 400
    
    # TEMPORARILY DISABLE CACHE for testing - each login will scrape fresh data
    # Check cache first (30 minute TTL)
    # if redis_client:
    #     cache_key = f"attendance:{username}"
    #     cached_data = redis_client.get(cache_key)
    #     if cached_data:
    #         logging.info(f"✅ Returning cached data for {username}")
    #         import json
    #         return jsonify(json.loads(cached_data)), 200
    
    logging.info(f"🔄 Cache disabled - scraping fresh data for {username}")

    acquired = scrape_semaphore.acquire(blocking=False)
    if not acquired:
        return jsonify({'error': 'Server busy, please try again'}), 429

    try:
        result = scrape_attendance(username, password)
        if result:
            # TEMPORARILY DISABLE CACHE writing for testing
            # Cache the result for 30 minutes
            # if redis_client:
            #     import json
            #     redis_client.setex(f"attendance:{username}", 1800, json.dumps(result))
            #     logging.info(f"✅ Cached data for {username}")
            
            logging.info(f"✅ Returning fresh scraped data for {username}")
            session['user_data'] = result
            return jsonify(result)
        else:
            return jsonify({'error': 'Failed to fetch data'}), 400
    finally:
        scrape_semaphore.release()

@app.route('/api/save-attendance', methods=['POST'])
def save_attendance():
    data = request.get_json()
    if 'user_data' not in session:
        return jsonify({'error': 'No session'}), 401

    session['user_data']['attendanceData'] = data.get('attendanceData', {})
    session.modified = True
    return jsonify({'success': True})

@app.route('/api/diagnostic', methods=['GET'])
def diagnostic():
    """Check if Playwright and Chromium are properly installed"""
    import subprocess
    import os
    
    diagnostics = {
        "playwright_module": False,
        "chromium_path": None,
        "chromium_exists": False,
        "user": os.getenv("USER", "unknown"),
        "home": os.path.expanduser("~"),
        "cache_dir": None,
    }
    
    try:
        from playwright.sync_api import sync_playwright
        diagnostics["playwright_module"] = True
        
        # Try to get Chromium path
        try:
            result = subprocess.run(
                ["python", "-m", "playwright", "install", "--dry-run", "chromium"],
                capture_output=True,
                text=True,
                timeout=5
            )
            diagnostics["install_output"] = result.stdout + result.stderr
        except Exception as e:
            diagnostics["install_check_error"] = str(e)
        
        # Check common cache locations
        cache_locations = [
            os.path.expanduser("~/.cache/ms-playwright/chromium-1105/chrome-linux/chrome"),
            "/home/appuser/.cache/ms-playwright/chromium-1105/chrome-linux/chrome",
            "/root/.cache/ms-playwright/chromium-1105/chrome-linux/chrome",
        ]
        
        for path in cache_locations:
            if os.path.exists(path):
                diagnostics["chromium_path"] = path
                diagnostics["chromium_exists"] = True
                break
        
        # List cache directory
        cache_dir = os.path.expanduser("~/.cache/ms-playwright")
        diagnostics["cache_dir"] = cache_dir
        if os.path.exists(cache_dir):
            try:
                diagnostics["cache_contents"] = os.listdir(cache_dir)
            except:
                pass
                
    except Exception as e:
        diagnostics["error"] = str(e)
        diagnostics["traceback"] = traceback.format_exc()
    
    return jsonify(diagnostics)


# Initialize Attendance Monitor (starts monitoring after first login)
attendance_monitor = None

def get_monitor():
    """Get or create the attendance monitor instance"""
    global attendance_monitor
    if attendance_monitor is None:
        attendance_monitor = AttendanceMonitor(socketio, scrape_attendance)
        attendance_monitor.start()
    return attendance_monitor


# WebSocket handlers for live attendance updates
@socketio.on('connect')
def handle_connect():
    """Handle client connection"""
    logging.info(f"📱 Client connected: {request.sid}")
    emit('connected', {'data': 'Connected to live attendance server'})

@socketio.on('disconnect')
def handle_disconnect():
    """Handle client disconnection"""
    logging.info(f"📱 Client disconnected: {request.sid}")

@socketio.on('start_monitoring')
def handle_start_monitoring(data):
    """Start monitoring attendance for a student"""
    username = data.get('username')
    password = data.get('password')
    
    if not username or not password:
        emit('error', {'message': 'Username and password required'})
        return
        
    monitor = get_monitor()
    monitor.add_student(username, password)
    
    logging.info(f"📊 Started monitoring for: {username}")
    emit('monitoring_started', {'username': username, 'message': 'Live monitoring activated'})

@socketio.on('stop_monitoring')
def handle_stop_monitoring(data):
    """Stop monitoring attendance for a student"""
    username = data.get('username')
    
    if attendance_monitor:
        attendance_monitor.remove_student(username)
    
    logging.info(f"⏹️ Stopped monitoring for: {username}")
    emit('monitoring_stopped', {'username': username})

@socketio.on('request_attendance')
def handle_attendance_request(data):
    """Handle manual attendance data request from mobile client"""
    username = data.get('username')
    password = data.get('password')
    
    logging.info(f"📊 Manual attendance requested for: {username}")
    
    if not username or not password:
        emit('error', {'message': 'Credentials required'})
        return
    
    # Scrape attendance data
    try:
        result = scrape_attendance(username, password)
        if result and 'attendanceData' in result:
            attendance_list = []
            
            for subject_name, subject_data in result['attendanceData'].items():
                attendance_list.append({
                    'subject': subject_name,
                    'present': subject_data.get('present', 0),
                    'absent': subject_data.get('absent', 0),
                    'total': subject_data.get('total', 0),
                    'percentage': subject_data.get('percentage', 0),
                    'status': 'present' if subject_data.get('percentage', 0) >= 75 else 'low',
                    'date': datetime.now().strftime('%Y-%m-%d'),
                    'time': datetime.now().strftime('%H:%M')
                })
            
            emit('attendance_update', {'attendance': attendance_list})
            logging.info(f"✅ Sent attendance data for {username}")
        else:
            emit('error', {'message': 'Failed to fetch attendance'})
    except Exception as e:
        logging.error(f"❌ Error fetching attendance: {e}")
        emit('error', {'message': str(e)})

@socketio.on('get_monitor_status')
def handle_get_status():
    """Get monitoring service status"""
    if attendance_monitor:
        status = attendance_monitor.get_status()
        emit('monitor_status', status)
    else:
        emit('monitor_status', {'is_running': False, 'monitored_count': 0})

def broadcast_attendance_update(subject, status, timestamp, username=None):
    """Broadcast attendance update to all connected clients"""
    logging.info(f"📢 Broadcasting update: {subject} - {status}")
    socketio.emit('attendance_update', {
        'subject': subject,
        'status': status,
        'timestamp': timestamp,
        'username': username
    })


import os

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    print(f"✅ Starting Flask app with SocketIO on 0.0.0.0:{port}")
    print(f"📱 Live Attendance Monitor enabled")
    print(f"🔄 Polling IMS portal every 2 minutes for updates")
    socketio.run(app, host="0.0.0.0", port=port, debug=True, allow_unsafe_werkzeug=True)
