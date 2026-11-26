#!/usr/bin/env python3
"""
Attendance Scraper using Playwright
Reliable browser automation for IMS portal
"""

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout
import logging
from typing import Dict, List, Optional
import time

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def scrape_attendance(username: str, password: str, timeout: int = 60000) -> Dict:
    """
    Scrape attendance data from IMS portal using Playwright
    
    Args:
        username: Student USN
        password: Student password
        timeout: Timeout in milliseconds (default: 60s)
    
    Returns:
        Dict with success status and attendance data
    """
    logger.info(f"🎭 Starting Playwright scrape for user: {username}")
    start_time = time.time()
    
    try:
        with sync_playwright() as p:
            # Launch browser
            browser = p.chromium.launch(
                headless=True,
                args=['--disable-blink-features=AutomationControlled']
            )
            
            context = browser.new_context(
                viewport={'width': 1920, 'height': 1080},
                user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
            )
            
            page = context.new_page()
            
            # Navigate to IMS login
            logger.info("📍 Navigating to IMS portal...")
            page.goto("http://mitsims.in/login.action", timeout=timeout)
            page.wait_for_load_state("networkidle", timeout=10000)
            
            # Fill login form
            logger.info("🔐 Logging in...")
            page.select_option("select#personType", "student")
            page.fill("input#userId", username)
            page.fill("input#password", password)
            
            # Submit form
            page.click("button[type='submit'], input[type='submit']")
            page.wait_for_load_state("networkidle", timeout=20000)
            
            # Check if login successful
            if "login" in page.url.lower() or "error" in page.content().lower():
                logger.error("❌ Login failed - incorrect credentials or captcha")
                browser.close()
                return {
                    "success": False,
                    "error": "Login failed - check credentials"
                }
            
            logger.info("✅ Login successful!")
            
            # Navigate to attendance page
            logger.info("📊 Fetching attendance data...")
            page.goto("http://mitsims.in/attendanceApp/classattendance.action", timeout=timeout)
            page.wait_for_load_state("networkidle", timeout=10000)
            
            # Wait for attendance table
            try:
                page.wait_for_selector("table.table, table[class*='attendance']", timeout=10000)
            except:
                logger.warning("⚠️ Attendance table not found, trying alternative selectors...")
            
            # Extract attendance data
            attendance_data = []
            
            # Try multiple table selectors
            tables = page.query_selector_all("table")
            
            for table in tables:
                rows = table.query_selector_all("tbody tr")
                
                if len(rows) == 0:
                    continue
                
                for row in rows:
                    cols = row.query_selector_all("td")
                    
                    if len(cols) < 4:
                        continue
                    
                    # Extract data (adjust indices based on actual table structure)
                    try:
                        subject = cols[0].inner_text().strip()
                        
                        # Find percentage column (usually last or second to last)
                        percentage_text = ""
                        for col in reversed(cols):
                            text = col.inner_text().strip()
                            if "%" in text or text.replace(".", "").isdigit():
                                percentage_text = text.replace("%", "").strip()
                                break
                        
                        if subject and percentage_text:
                            # Additional info
                            faculty = cols[1].inner_text().strip() if len(cols) > 1 else ""
                            code = cols[2].inner_text().strip() if len(cols) > 2 else ""
                            
                            attendance_data.append({
                                "subjectName": subject,
                                "code": code,
                                "facultyName": faculty,
                                "attPercentage": percentage_text,
                            })
                    except Exception as e:
                        logger.debug(f"Row parsing error: {e}")
                        continue
                
                # If we found data, break
                if attendance_data:
                    break
            
            browser.close()
            
            elapsed = time.time() - start_time
            
            if attendance_data:
                logger.info(f"✅ Successfully scraped {len(attendance_data)} subjects in {elapsed:.2f}s")
                return {
                    "success": True,
                    "classDetails": attendance_data,
                    "attendance": attendance_data,  # Also return in alternate format
                    "fetch_time": elapsed,
                    "source": "playwright"
                }
            else:
                logger.warning("⚠️ No attendance data found")
                return {
                    "success": False,
                    "error": "No attendance data found on page"
                }
                
    except PlaywrightTimeout as e:
        logger.error(f"❌ Timeout error: {e}")
        return {
            "success": False,
            "error": f"Timeout: {str(e)}"
        }
    except Exception as e:
        logger.error(f"❌ Scraping error: {e}")
        return {
            "success": False,
            "error": str(e)
        }


if __name__ == "__main__":
    """Test the scraper"""
    import sys
    
    print("""
╔══════════════════════════════════════════════════════════════════════════╗
║                                                                          ║
║                    🎭 PLAYWRIGHT ATTENDANCE SCRAPER                     ║
║                                                                          ║
╚══════════════════════════════════════════════════════════════════════════╝
    """)
    
    username = "24691A28C9"
    password = input("Enter your password: ").strip()
    
    if not password:
        print("❌ Password required!")
        sys.exit(1)
    
    print("\n🚀 Starting scrape...\n")
    
    result = scrape_attendance(username, password)
    
    print("\n" + "="*70)
    print("📊 RESULTS")
    print("="*70 + "\n")
    
    if result['success']:
        print(f"✅ SUCCESS!")
        print(f"   Time taken: {result.get('fetch_time', 0):.2f}s")
        print(f"   Subjects found: {len(result.get('classDetails', []))}")
        
        print("\n📚 Attendance:")
        for subject in result.get('classDetails', [])[:10]:
            print(f"   • {subject.get('subjectName')}: {subject.get('attPercentage')}%")
    else:
        print(f"❌ FAILED")
        print(f"   Error: {result.get('error')}")
    
    print("\n" + "="*70 + "\n")
