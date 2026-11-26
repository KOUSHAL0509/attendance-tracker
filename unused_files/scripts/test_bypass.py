#!/usr/bin/env python3
"""Quick test of bypass methods"""

import sys
import time
from bypass_ims import IMSBypass

username = "24691A28C9"
password = input("Enter password: ").strip() if len(sys.argv) < 2 else sys.argv[1]

print("\n" + "="*70)
print("🔓 TESTING IMS BYPASS METHODS")
print("="*70 + "\n")

bypass = IMSBypass()

# Test Method 1: Browser Cookies
print("1️⃣  Testing Browser Cookies...")
start = time.time()
if bypass.load_browser_cookies():
    result = bypass.get_attendance_with_cookies()
    if result and bypass._validate_attendance(result):
        print(f"   ✅ SUCCESS! ({time.time()-start:.2f}s)")
        print(f"   Found {len(result.get('classDetails', []))} subjects")
        sys.exit(0)
    else:
        print(f"   ❌ Failed (no valid data)")
else:
    print(f"   ⚠️  Skipped (no cookies or library not installed)")

# Test Method 2: Web Session
print("\n2️⃣  Testing Web Session...")
start = time.time()
if bypass.establish_web_session(username, password):
    result = bypass.get_attendance_with_cookies()
    if result and bypass._validate_attendance(result):
        print(f"   ✅ SUCCESS! ({time.time()-start:.2f}s)")
        print(f"   Found {len(result.get('classDetails', []))} subjects")
        sys.exit(0)
    else:
        print(f"   ❌ Failed (no valid data)")
else:
    print(f"   ❌ Failed (session not established)")

# Test Method 3: Signed Requests
print("\n3️⃣  Testing Signed Requests...")
start = time.time()
result = bypass.bypass_with_signed_request(username, password)
if result and bypass._validate_attendance(result):
    print(f"   ✅ SUCCESS! ({time.time()-start:.2f}s)")
    sys.exit(0)
else:
    print(f"   ❌ Failed")

print("\n" + "="*70)
print("💡 All quick methods failed. Playwright would work but takes 30-60s.")
print("   Your app will automatically use Playwright fallback!")
print("="*70 + "\n")
