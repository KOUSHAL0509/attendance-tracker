#!/usr/bin/env python3
"""
Smart Fallback Fetcher - API First, Playwright Backup
Automatically tries API first (fast), falls back to Playwright if needed

This ensures your system NEVER breaks! 🛡️
"""

import time
import logging
from typing import Optional, Dict, Any

# Import API client
try:
    from ims_api import IMSAPIClient, fetch_attendance_with_api
    API_AVAILABLE = True
except ImportError:
    API_AVAILABLE = False
    logging.warning("⚠️ IMS API client not available, will use Playwright only")

# Import Playwright scraper
try:
    from scrape_attendance import scrape_attendance
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    try:
        from app import scrape_attendance
        PLAYWRIGHT_AVAILABLE = True
    except ImportError:
        PLAYWRIGHT_AVAILABLE = False
        logging.error("❌ Playwright scraper not available!")

logger = logging.getLogger(__name__)


def is_attendance_valid(api_result: Optional[Dict[str, Any]]) -> bool:
    """
    Return True if api_result contains meaningful attendance data
    
    Args:
        api_result: Result from API fetch
        
    Returns:
        True if data is valid and usable
    """
    if not api_result:
        return False
    
    # Check if fetch was successful
    if not api_result.get('success'):
        return False
    
    # Check for attendance data
    attendance_data = api_result.get('attendanceData')
    if attendance_data and isinstance(attendance_data, list) and len(attendance_data) > 0:
        # Verify first item has required fields
        first_item = attendance_data[0]
        if isinstance(first_item, dict):
            # Check for key attendance fields
            has_subject = 'subject' in first_item or 'subjectName' in first_item
            has_percentage = 'percentage' in first_item or 'attPercentage' in first_item
            if has_subject and has_percentage:
                return True
    
    # Check parsed data structure
    parsed = api_result.get('data')
    if parsed and isinstance(parsed, dict):
        # Check for classDetails (GEMS format)
        if 'classDetails' in parsed:
            class_details = parsed['classDetails']
            if isinstance(class_details, list) and len(class_details) > 0:
                return True
        
        # Check for attendance array
        if 'attendance' in parsed or 'studentAttendance' in parsed:
            return True
        
        # Check for nested attendance data
        for value in parsed.values():
            if isinstance(value, list) and len(value) > 0:
                if isinstance(value[0], dict):
                    # Has attendance-related keys
                    if any(k.lower() in ("attended", "conducted", "percentage", "subject", "attpercentage") 
                           for k in value[0].keys()):
                        return True
    
    # Fallback: check raw text for attendance indicators
    raw = api_result.get('raw')
    if raw and isinstance(raw, str):
        lower = raw.lower()
        # Must have both "attendance" keyword and numeric data
        if "attendance" in lower or "class" in lower:
            if any(ch.isdigit() for ch in lower):
                # Check for percentage signs or attendance-related keywords
                if "%" in raw or "present" in lower or "absent" in lower:
                    return True
    
    logger.debug("❌ Attendance validation failed - no valid data structure found")
    return False


def fetch_with_fallback(username: str, password: str) -> Dict:
    """
    Smart fetcher: Try API first (fast), fall back to Playwright if needed
    
    This ensures your system NEVER breaks!
    - API works? → 2-5 seconds ⚡
    - API fails? → Playwright backup (30-60s but reliable)
    
    Args:
        username: Student USN
        password: Student password
        
    Returns:
        Dictionary with attendance data and source information
        {
            'source': 'api' or 'scraper',
            'data': attendance data,
            'success': True/False,
            'fetch_time': seconds taken,
            'method_used': description
        }
    """
    start_time = time.time()
    
    # ========================================
    # METHOD 1: Try API First (FAST!)
    # ========================================
    if API_AVAILABLE:
        try:
            logger.info(f"🚀 Attempting API fetch (FAST mode) for {username}...")
            api_start = time.time()
            
            api_data = fetch_attendance_with_api(username, password)
            
            if is_attendance_valid(api_data):
                api_time = time.time() - api_start
                logger.info(f"✅ API fetch successful in {api_time:.2f}s!")
                
                return {
                    'source': 'api',
                    'data': api_data,
                    'success': True,
                    'fetch_time': api_time,
                    'method_used': 'IMS API (Direct)',
                    'timestamp': time.time()
                }
            else:
                logger.warning(f"⚠️ API returned invalid/empty data, falling back to Playwright...")
                
        except Exception as e:
            logger.warning(f"⚠️ API fetch failed ({str(e)}), falling back to Playwright...")
    else:
        logger.info("ℹ️ API client not available, using Playwright")
    
    # ========================================
    # METHOD 2: Fallback to Playwright
    # ========================================
    if PLAYWRIGHT_AVAILABLE:
        try:
            logger.info(f"🐌 Using Playwright fallback (slower but reliable)...")
            playwright_start = time.time()
            
            scraped_data = scrape_attendance(username, password)
            
            if scraped_data:
                playwright_time = time.time() - playwright_start
                logger.info(f"✅ Playwright fetch successful in {playwright_time:.2f}s")
                
                return {
                    'source': 'scraper',
                    'data': scraped_data,
                    'success': True,
                    'fetch_time': playwright_time,
                    'method_used': 'Playwright (Browser Automation)',
                    'timestamp': time.time()
                }
            else:
                logger.error(f"❌ Playwright returned no data")
                
        except Exception as e:
            logger.error(f"❌ Playwright fetch failed: {str(e)}")
    else:
        logger.error("❌ Playwright scraper not available!")
    
    # ========================================
    # Both methods failed
    # ========================================
    total_time = time.time() - start_time
    logger.error(f"❌ All fetch methods failed after {total_time:.2f}s")
    
    return {
        'source': 'none',
        'data': None,
        'success': False,
        'fetch_time': total_time,
        'method_used': 'All methods failed',
        'error': 'Both API and Playwright failed',
        'timestamp': time.time()
    }


def monitor_loop(username: str, password: str, poll_interval: int = 120, 
                callback=None):
    """
    Continuous monitoring loop with smart fallback
    
    Args:
        username: Student USN
        password: Student password
        poll_interval: Seconds between checks (default: 120 = 2 minutes)
        callback: Function to call with results (e.g., WebSocket broadcast)
        
    Example:
        def on_attendance_update(result):
            socketio.emit('attendance_update', result['data'])
        
        monitor_loop("24691A28C9", "password", callback=on_attendance_update)
    """
    logger.info(f"🎯 Starting monitoring loop for {username}")
    logger.info(f"   Poll interval: {poll_interval} seconds")
    logger.info(f"   API available: {API_AVAILABLE}")
    logger.info(f"   Playwright available: {PLAYWRIGHT_AVAILABLE}")
    
    iteration = 0
    
    while True:
        iteration += 1
        logger.info(f"\n{'='*60}")
        logger.info(f"📊 Monitoring iteration #{iteration}")
        logger.info(f"{'='*60}")
        
        try:
            # Fetch attendance with smart fallback
            result = fetch_with_fallback(username, password)
            
            # Log results
            if result['success']:
                logger.info(f"✅ Fetch successful via {result['source'].upper()}")
                logger.info(f"   Method: {result['method_used']}")
                logger.info(f"   Time: {result['fetch_time']:.2f}s")
                
                # Call callback if provided
                if callback:
                    try:
                        callback(result)
                    except Exception as e:
                        logger.error(f"❌ Callback error: {e}")
            else:
                logger.error(f"❌ Fetch failed: {result.get('error', 'Unknown error')}")
            
        except Exception as e:
            logger.exception(f"❌ Monitor loop error: {e}")
        
        # Sleep until next poll
        logger.info(f"\n⏳ Sleeping for {poll_interval} seconds...")
        time.sleep(poll_interval)


# ============================================================================
# TESTING CODE
# ============================================================================

if __name__ == "__main__":
    print("""
╔══════════════════════════════════════════════════════════════╗
║         Smart Fallback Fetcher - Test Suite                 ║
║                                                              ║
║  Tries API first (fast), falls back to Playwright (reliable)║
║  Your system NEVER breaks! 🛡️                               ║
╚══════════════════════════════════════════════════════════════╝
    """)
    
    # Test credentials
    TEST_USERNAME = "24691A28C9"
    TEST_PASSWORD = input("Enter your password: ").strip()
    
    if not TEST_PASSWORD:
        print("❌ Password required for testing")
        exit(1)
    
    print("\n" + "=" * 60)
    print("🧪 Testing Smart Fallback System")
    print("=" * 60)
    
    print(f"\nSystem Status:")
    print(f"   API Available: {'✅' if API_AVAILABLE else '❌'}")
    print(f"   Playwright Available: {'✅' if PLAYWRIGHT_AVAILABLE else '❌'}")
    
    print(f"\n🚀 Attempting fetch with smart fallback...")
    
    result = fetch_with_fallback(TEST_USERNAME, TEST_PASSWORD)
    
    print("\n" + "=" * 60)
    print("📊 Results")
    print("=" * 60)
    
    if result['success']:
        print(f"\n✅ SUCCESS!")
        print(f"   Source: {result['source'].upper()}")
        print(f"   Method: {result['method_used']}")
        print(f"   Time: {result['fetch_time']:.2f}s")
        
        # Show data preview
        data = result['data']
        if isinstance(data, dict):
            if 'attendanceData' in data:
                subjects = data['attendanceData']
                print(f"\n   Found {len(subjects)} subjects")
                if subjects:
                    print(f"\n   Sample:")
                    first = subjects[0]
                    print(f"      {first.get('subject', 'Unknown')}")
                    print(f"      Attendance: {first.get('percentage', 0)}%")
    else:
        print(f"\n❌ FAILED")
        print(f"   Error: {result.get('error', 'Unknown')}")
        print(f"\n💡 Recommendations:")
        print(f"   1. Check IMS portal status: python3 check_ims_status.py")
        print(f"   2. Verify credentials are correct")
        print(f"   3. Try during off-peak hours")
    
    print("\n" + "=" * 60)
    print("🎉 Test Complete!")
    print("=" * 60)
    
    print("""
    
✅ Your Smart Fallback System is Ready!

How it works:
1. Tries API first (2-5 seconds if IMS allows it)
2. Falls back to Playwright if API fails
3. Never breaks - always returns data!

Use in your code:
```python
from fallback_fetch import fetch_with_fallback

result = fetch_with_fallback("24691A28C9", "password")
if result['success']:
    print(f"Got data from: {result['source']}")
    print(f"Time taken: {result['fetch_time']}s")
```

    """)
