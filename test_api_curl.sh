#!/bin/bash

echo "╔══════════════════════════════════════════════════════════════════════════╗"
echo "║         🔧 TESTING GEMS API WITH CURL (Better SSL Support)             ║"
echo "╚══════════════════════════════════════════════════════════════════════════╝"
echo ""

USERNAME="$1"
PASSWORD="$2"

if [ -z "$USERNAME" ] || [ -z "$PASSWORD" ]; then
    echo "Usage: $0 <username> <password>"
    exit 1
fi

echo "Username: $USERNAME"
echo "Testing multiple API endpoints..."
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# Test 1: Original endpoint
echo "🔧 TEST 1: Original /ims/login endpoint"
curl -k -X POST "https://mitsims.in/ims/login" \
  -H "Content-Type: application/json" \
  -H "User-Agent: GEMS/3.0" \
  -d "{\"username\":\"$USERNAME\",\"password\":\"$PASSWORD\"}" \
  -w "\nStatus: %{http_code}\n" \
  -s | head -20
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# Test 2: Try with mobile headers
echo "🔧 TEST 2: Mobile app headers"
curl -k -X POST "https://mitsims.in/ims/login" \
  -H "Content-Type: application/json" \
  -H "User-Agent: GEMS/3.0 (Android 13; SM-G998B)" \
  -H "X-Requested-With: XMLHttpRequest" \
  -H "X-App-Version: 3.0.0" \
  -H "X-Platform: Android" \
  -d "{\"username\":\"$USERNAME\",\"password\":\"$PASSWORD\",\"deviceId\":\"test123\"}" \
  -w "\nStatus: %{http_code}\n" \
  -s | head -20
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# Test 3: Try different endpoints
echo "🔧 TEST 3: Testing alternative endpoints"
ENDPOINTS=(
    "/ims/api/login"
    "/api/login"
    "/api/v1/login"
    "/mobile/login"
    "/gems/api/login"
)

for endpoint in "${ENDPOINTS[@]}"; do
    echo "Trying: $endpoint"
    curl -k -X POST "https://mitsims.in$endpoint" \
      -H "Content-Type: application/json" \
      -d "{\"username\":\"$USERNAME\",\"password\":\"$PASSWORD\"}" \
      -w "\nStatus: %{http_code}\n" \
      -s --max-time 5 | head -10
    echo ""
done

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# Test 4: Try form data
echo "🔧 TEST 4: Form data (not JSON)"
curl -k -X POST "https://mitsims.in/ims/login" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=$USERNAME&password=$PASSWORD" \
  -w "\nStatus: %{http_code}\n" \
  -s | head -20
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# Test 5: Try GET method
echo "🔧 TEST 5: GET request with parameters"
curl -k -X GET "https://mitsims.in/ims/login?username=$USERNAME&password=$PASSWORD&format=json" \
  -w "\nStatus: %{http_code}\n" \
  -s | head -20
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# Test 6: Web session approach
echo "🔧 TEST 6: Web session + cookies"
COOKIES=$(mktemp)
# Get login page first
curl -k -c $COOKIES "https://mitsims.in/login.action" -s > /dev/null
# Login via web
curl -k -b $COOKIES -c $COOKIES -X POST "https://mitsims.in/login.action" \
  -d "username=$USERNAME&password=$PASSWORD" -s > /dev/null
# Try API with cookies
curl -k -b $COOKIES -X POST "https://mitsims.in/ims/login" \
  -H "Content-Type: application/json" \
  -d "{\"username\":\"$USERNAME\",\"password\":\"$PASSWORD\"}" \
  -w "\nStatus: %{http_code}\n" \
  -s | head -20
rm $COOKIES
echo ""

echo "╔══════════════════════════════════════════════════════════════════════════╗"
echo "║                          🎯 TEST COMPLETE                                ║"
echo "╚══════════════════════════════════════════════════════════════════════════╝"
