#!/usr/bin/env python3
"""
Advanced GEMS API Bypass Attempts
Try multiple methods to get IMS API working
"""

import requests
import json
import time
import hashlib
import uuid
from datetime import datetime

class GemsAPIBypass:
    def __init__(self):
        self.base_url = "https://mitsims.in/ims"
        self.session = requests.Session()
        # Disable SSL verification and add retries
        self.session.verify = False
        from requests.adapters import HTTPAdapter
        from urllib3.util.retry import Retry
        retry_strategy = Retry(total=3, backoff_factor=1)
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)
        # Disable SSL warnings
        import urllib3
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
        
    def method_1_mobile_headers(self, username, password):
        """Try with realistic mobile app headers"""
        print("\n🔧 METHOD 1: Mobile App Headers")
        print("━" * 70)
        
        headers = {
            'User-Agent': 'GEMS/3.0 (Android 13; SM-G998B)',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'X-Requested-With': 'XMLHttpRequest',
            'X-App-Version': '3.0.0',
            'X-Platform': 'Android',
            'X-Device-ID': str(uuid.uuid4()),
            'Accept-Language': 'en-US,en;q=0.9',
            'Connection': 'keep-alive',
        }
        
        data = {
            "username": username,
            "password": password,
            "deviceId": str(uuid.uuid4()),
            "platform": "android",
            "appVersion": "3.0.0"
        }
        
        try:
            response = self.session.post(
                f"{self.base_url}/login",
                json=data,
                headers=headers,
                timeout=10
            )
            print(f"Status: {response.status_code}")
            print(f"Response: {response.text[:200]}")
            return response.json() if response.status_code == 200 else None
        except Exception as e:
            print(f"❌ Error: {e}")
            return None
    
    def method_2_web_session(self, username, password):
        """Try establishing web session first, then use API"""
        print("\n🔧 METHOD 2: Web Session + API")
        print("━" * 70)
        
        # Step 1: Get login page to establish session
        try:
            print("Step 1: Getting login page...")
            self.session.get("https://mitsims.in/login.action", timeout=10)
            
            # Step 2: Login via web form
            print("Step 2: Logging in via web form...")
            login_data = {
                "username": username,
                "password": password
            }
            
            response = self.session.post(
                "https://mitsims.in/login.action",
                data=login_data,
                allow_redirects=True,
                timeout=10
            )
            
            print(f"Login status: {response.status_code}")
            
            # Step 3: Now try API with established session
            print("Step 3: Calling API with session...")
            api_response = self.session.post(
                f"{self.base_url}/login",
                json={"username": username, "password": password},
                timeout=10
            )
            
            print(f"API Status: {api_response.status_code}")
            print(f"Response: {api_response.text[:200]}")
            return api_response.json() if api_response.status_code == 200 else None
            
        except Exception as e:
            print(f"❌ Error: {e}")
            return None
    
    def method_3_token_generation(self, username, password):
        """Try generating authentication token"""
        print("\n🔧 METHOD 3: Token Generation")
        print("━" * 70)
        
        # Try different token generation methods
        timestamp = str(int(time.time()))
        
        # Method 3a: MD5 hash
        token_md5 = hashlib.md5(f"{username}{password}{timestamp}".encode()).hexdigest()
        
        # Method 3b: SHA256 hash
        token_sha = hashlib.sha256(f"{username}{password}".encode()).hexdigest()
        
        headers = {
            'Content-Type': 'application/json',
            'X-Auth-Token': token_sha,
            'X-Timestamp': timestamp,
        }
        
        data = {
            "username": username,
            "password": password,
            "token": token_md5,
            "timestamp": timestamp
        }
        
        try:
            response = self.session.post(
                f"{self.base_url}/login",
                json=data,
                headers=headers,
                timeout=10
            )
            print(f"Status: {response.status_code}")
            print(f"Response: {response.text[:200]}")
            return response.json() if response.status_code == 200 else None
        except Exception as e:
            print(f"❌ Error: {e}")
            return None
    
    def method_4_different_endpoints(self, username, password):
        """Try different API endpoint variations"""
        print("\n🔧 METHOD 4: Different Endpoints")
        print("━" * 70)
        
        endpoints = [
            "/ims/login",
            "/ims/auth/login",
            "/ims/api/login",
            "/ims/api/v1/login",
            "/ims/api/v2/login",
            "/api/login",
            "/api/v1/login",
            "/api/auth/login",
            "/gems/login",
            "/mobile/login",
        ]
        
        data = {"username": username, "password": password}
        
        for endpoint in endpoints:
            try:
                url = f"https://mitsims.in{endpoint}"
                print(f"Trying: {endpoint}...", end=" ")
                response = self.session.post(url, json=data, timeout=5)
                print(f"{response.status_code} - {len(response.text)} bytes")
                
                if response.status_code == 200:
                    result = response.json()
                    if result.get('id') or result.get('authToken') or result.get('data'):
                        print(f"✅ SUCCESS! Working endpoint: {endpoint}")
                        print(f"Response: {json.dumps(result, indent=2)}")
                        return result
            except Exception as e:
                print(f"❌ {str(e)[:30]}")
                
        return None
    
    def method_5_form_data(self, username, password):
        """Try form data instead of JSON"""
        print("\n🔧 METHOD 5: Form Data (not JSON)")
        print("━" * 70)
        
        headers = {
            'Content-Type': 'application/x-www-form-urlencoded',
            'User-Agent': 'GEMS/3.0',
        }
        
        data = {
            'username': username,
            'password': password,
            'action': 'login',
            'format': 'json'
        }
        
        try:
            response = self.session.post(
                f"{self.base_url}/login",
                data=data,  # Not json=data
                headers=headers,
                timeout=10
            )
            print(f"Status: {response.status_code}")
            print(f"Response: {response.text[:200]}")
            return response.json() if response.status_code == 200 else None
        except Exception as e:
            print(f"❌ Error: {e}")
            return None
    
    def method_6_get_request(self, username, password):
        """Try GET request with parameters"""
        print("\n🔧 METHOD 6: GET Request")
        print("━" * 70)
        
        params = {
            'username': username,
            'password': password,
            'format': 'json'
        }
        
        try:
            response = self.session.get(
                f"{self.base_url}/login",
                params=params,
                timeout=10
            )
            print(f"Status: {response.status_code}")
            print(f"Response: {response.text[:200]}")
            return response.json() if response.status_code == 200 else None
        except Exception as e:
            print(f"❌ Error: {e}")
            return None
    
    def method_7_attendance_direct(self, username, password):
        """Try accessing attendance endpoint directly"""
        print("\n🔧 METHOD 7: Direct Attendance Access")
        print("━" * 70)
        
        # First login
        self.session.post(
            "https://mitsims.in/login.action",
            data={"username": username, "password": password}
        )
        
        attendance_endpoints = [
            "/ims/attendance",
            "/ims/api/attendance",
            "/ims/studentAttendance",
            "/ims/getAttendance",
            "/api/attendance",
        ]
        
        for endpoint in attendance_endpoints:
            try:
                url = f"https://mitsims.in{endpoint}"
                print(f"Trying: {endpoint}...", end=" ")
                
                # Try POST
                response = self.session.post(
                    url,
                    json={"username": username},
                    timeout=5
                )
                print(f"POST: {response.status_code}", end=" | ")
                
                # Try GET
                response = self.session.get(url, timeout=5)
                print(f"GET: {response.status_code} - {len(response.text)} bytes")
                
                if response.status_code == 200 and len(response.text) > 100:
                    print(f"✅ Possible success!")
                    print(f"Response: {response.text[:300]}")
                    
            except Exception as e:
                print(f"❌")
    
    def run_all_methods(self, username, password):
        """Run all bypass methods"""
        print("\n" + "=" * 70)
        print("🚀 RUNNING ALL API BYPASS METHODS")
        print("=" * 70)
        print(f"Username: {username}")
        print(f"Target: https://mitsims.in/ims/")
        print("=" * 70)
        
        methods = [
            ("Mobile Headers", self.method_1_mobile_headers),
            ("Web Session", self.method_2_web_session),
            ("Token Generation", self.method_3_token_generation),
            ("Different Endpoints", self.method_4_different_endpoints),
            ("Form Data", self.method_5_form_data),
            ("GET Request", self.method_6_get_request),
            ("Direct Attendance", self.method_7_attendance_direct),
        ]
        
        results = {}
        
        for name, method in methods:
            try:
                result = method(username, password)
                results[name] = result
                time.sleep(1)  # Be nice to the server
            except Exception as e:
                print(f"\n❌ {name} crashed: {e}")
                results[name] = None
        
        # Summary
        print("\n" + "=" * 70)
        print("📊 RESULTS SUMMARY")
        print("=" * 70)
        
        working_methods = []
        for name, result in results.items():
            status = "✅ SUCCESS" if result and (result.get('id') or result.get('authToken')) else "❌ FAILED"
            print(f"{name:25} {status}")
            if result:
                working_methods.append(name)
        
        if working_methods:
            print("\n🎉 WORKING METHODS FOUND:")
            for method in working_methods:
                print(f"  • {method}")
        else:
            print("\n😔 No working methods found yet.")
            print("\n💡 NEXT STEPS:")
            print("  1. Try with real GEMS mobile app (capture traffic)")
            print("  2. Decompile GEMS APK to find exact API calls")
            print("  3. Use Charles Proxy / mitmproxy to intercept")
            print("  4. Continue using reliable Playwright method")

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 3:
        print("Usage: python gems_api_advanced.py <username> <password>")
        sys.exit(1)
    
    username = sys.argv[1]
    password = sys.argv[2]
    
    bypass = GemsAPIBypass()
    bypass.run_all_methods(username, password)
