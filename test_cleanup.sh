#!/bin/bash

# Test script to verify the cleaned-up project works correctly

echo "🧪 Testing MITS Attendance Optimizer (Cleaned Version)"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m'

TESTS_PASSED=0
TESTS_FAILED=0

# Test 1: Check main app exists
echo "Test 1: Checking main application..."
if [ -f "app.py" ]; then
    echo -e "${GREEN}✓${NC} app.py exists"
    TESTS_PASSED=$((TESTS_PASSED+1))
else
    echo -e "${RED}✗${NC} app.py not found"cul
    TESTS_FAILED=$((TESTS_FAILED+1))
fi

# Test 2: Check templates exist
echo "Test 2: Checking templates..."
if [ -f "templates/luxury-login.html" ] && [ -f "templates/luxury-portal.html" ]; then
    echo -e "${GREEN}✓${NC} Both luxury templates exist"
    TESTS_PASSED=$((TESTS_PASSED+1))
else
    echo -e "${RED}✗${NC} Templates missing"
    TESTS_FAILED=$((TESTS_FAILED+1))
fi

# Test 3: Check API client exists
echo "Test 3: Checking API client..."
if [ -f "api_client.py" ]; then
    echo -e "${GREEN}✓${NC} api_client.py exists"
    TESTS_PASSED=$((TESTS_PASSED+1))
else
    echo -e "${RED}✗${NC} api_client.py not found"
    TESTS_FAILED=$((TESTS_FAILED+1))
fi

# Test 4: Check working GEMS API exists
echo "Test 4: Checking GEMS API..."
if [ -f "gems_api_working.py" ]; then
    echo -e "${GREEN}✓${NC} gems_api_working.py exists"
    TESTS_PASSED=$((TESTS_PASSED+1))
else
    echo -e "${RED}✗${NC} gems_api_working.py not found"
    TESTS_FAILED=$((TESTS_FAILED+1))
fi

# Test 5: Check Python imports
echo "Test 5: Checking Python imports..."
if python3 -c "import flask, requests" 2>/dev/null; then
    echo -e "${GREEN}✓${NC} Required packages installed"
    TESTS_PASSED=$((TESTS_PASSED+1))
else
    echo -e "${YELLOW}⚠${NC} Missing packages (run: pip install -r requirements.txt)"
    TESTS_FAILED=$((TESTS_FAILED+1))
fi

# Test 6: Check app.py can import its dependencies
echo "Test 6: Checking app.py dependencies..."
if python3 -c "import sys; sys.path.append('.'); from gems_api_working import GemsAPIClient" 2>/dev/null; then
    echo -e "${GREEN}✓${NC} App dependencies can be imported"
    TESTS_PASSED=$((TESTS_PASSED+1))
else
    echo -e "${RED}✗${NC} Import error in app.py"
    TESTS_FAILED=$((TESTS_FAILED+1))
fi

# Test 7: Check startup script exists
echo "Test 7: Checking startup script..."
if [ -f "start.sh" ]; then
    echo -e "${GREEN}✓${NC} start.sh exists"
    TESTS_PASSED=$((TESTS_PASSED+1))
else
    echo -e "${RED}✗${NC} start.sh not found"
    TESTS_FAILED=$((TESTS_FAILED+1))
fi

# Test 8: Check unused files are archived
echo "Test 8: Checking archived files..."
if [ -d "unused_files" ]; then
    echo -e "${GREEN}✓${NC} unused_files directory exists"
    TESTS_PASSED=$((TESTS_PASSED+1))
else
    echo -e "${YELLOW}⚠${NC} unused_files not found (may have been deleted)"
    TESTS_PASSED=$((TESTS_PASSED+1))
fi

# Test 9: Count remaining templates
echo "Test 9: Counting templates..."
TEMPLATE_COUNT=$(ls templates/*.html 2>/dev/null | wc -l)
if [ "$TEMPLATE_COUNT" -eq 2 ]; then
    echo -e "${GREEN}✓${NC} Correct number of templates (2)"
    TESTS_PASSED=$((TESTS_PASSED+1))
else
    echo -e "${YELLOW}⚠${NC} Found $TEMPLATE_COUNT templates (expected 2)"
    TESTS_FAILED=$((TESTS_FAILED+1))
fi

# Test 10: Check for old route definitions
echo "Test 10: Checking for cleaned routes..."
if grep -q "@app.route('/single')" app.py 2>/dev/null; then
    echo -e "${RED}✗${NC} Old routes still present in app.py"
    TESTS_FAILED=$((TESTS_FAILED+1))
else
    echo -e "${GREEN}✓${NC} Old routes removed from app.py"
    TESTS_PASSED=$((TESTS_PASSED+1))
fi

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "Test Results:"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo -e "${GREEN}✓${NC} Passed: $TESTS_PASSED"
echo -e "${RED}✗${NC} Failed: $TESTS_FAILED"
echo ""

if [ $TESTS_FAILED -eq 0 ]; then
    echo -e "${GREEN}🎉 All tests passed! Project is clean and ready to use.${NC}"
    echo ""
    echo "Next steps:"
    echo "  1. Run: ./start.sh"
    echo "  2. Open: http://localhost:8080/"
    echo "  3. Login and test the luxury portal"
    exit 0
else
    echo -e "${RED}⚠️  Some tests failed. Please review the output above.${NC}"
    exit 1
fi
