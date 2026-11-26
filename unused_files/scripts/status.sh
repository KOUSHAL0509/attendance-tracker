#!/bin/bash

# Check status of all services

echo "╔══════════════════════════════════════════════════════════════╗"
echo "║         MITS Student Platform - Service Status              ║"
echo "╚══════════════════════════════════════════════════════════════╝"
echo ""

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m'

# Check Attendance Tracker
echo "📊 Attendance Tracker (Port 8080):"
if lsof -Pi :8080 -sTCP:LISTEN -t >/dev/null 2>&1 ; then
    PID=$(lsof -ti:8080)
    echo -e "   Status: ${GREEN}● Running${NC}"
    echo "   PID: $PID"
    echo "   URL: http://localhost:8080"
    ATTENDANCE_RUNNING=true
else
    echo -e "   Status: ${RED}● Stopped${NC}"
    ATTENDANCE_RUNNING=false
fi

echo ""

# Check Community Platform
echo "🎓 Community Platform (Port 5003):"
if lsof -Pi :5003 -sTCP:LISTEN -t >/dev/null 2>&1 ; then
    PID=$(lsof -ti:5003)
    echo -e "   Status: ${GREEN}● Running${NC}"
    echo "   PID: $PID"
    echo "   URL: http://localhost:5003"
    COMMUNITY_RUNNING=true
else
    echo -e "   Status: ${RED}● Stopped${NC}"
    COMMUNITY_RUNNING=false
fi

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# Check API Integration
echo ""
echo "⚡ API Integration:"
if [ -f "api_client.py" ]; then
    if python3 -c "import api_client" 2>/dev/null; then
        echo -e "   ${GREEN}✓${NC} API Client: Loaded (10-20x faster!)"
        echo -e "   ${GREEN}✓${NC} Mode: API-first with Playwright fallback"
        echo "   Endpoints: Login, Attendance, Dashboard, Timetable"
    else
        echo -e "   ${YELLOW}⚠${NC} API Client: Import error"
        echo -e "   ${YELLOW}⚠${NC} Mode: Playwright only"
    fi
else
    echo -e "   ${RED}✗${NC} API Client: Not found"
    echo -e "   ${YELLOW}⚠${NC} Mode: Playwright only"
fi

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# Check IMS Portal
echo ""
echo "🌐 IMS Portal Status:"
if curl -s --connect-timeout 5 http://mitsims.in > /dev/null 2>&1; then
    echo -e "   ${GREEN}✓${NC} Reachable"
else
    echo -e "   ${RED}✗${NC} Unreachable or slow"
fi

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# Overall status
echo ""
if [ "$ATTENDANCE_RUNNING" = true ] && [ "$COMMUNITY_RUNNING" = true ]; then
    echo -e "${GREEN}✓${NC} All systems operational"
    echo ""
    echo "Quick Links:"
    echo "  → Main Dashboard: http://localhost:8080"
    echo "  → Live Monitor:   http://localhost:8080/mobile-live-login"
    echo "  → Community:      http://localhost:5003"
elif [ "$ATTENDANCE_RUNNING" = true ] || [ "$COMMUNITY_RUNNING" = true ]; then
    echo -e "${YELLOW}⚠${NC}  Some services are down"
    echo ""
    echo "To start all services: ./start_all.sh"
else
    echo -e "${RED}✗${NC} All services are stopped"
    echo ""
    echo "To start all services: ./start_all.sh"
fi

echo ""

# Show recent logs if services are running
if [ "$ATTENDANCE_RUNNING" = true ] || [ "$COMMUNITY_RUNNING" = true ]; then
    echo "📝 Recent Logs (last 5 lines):"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    
    if [ "$ATTENDANCE_RUNNING" = true ] && [ -f logs/attendance.log ]; then
        echo ""
        echo "Attendance Tracker:"
        tail -n 5 logs/attendance.log 2>/dev/null | sed 's/^/  /'
    fi
    
    if [ "$COMMUNITY_RUNNING" = true ] && [ -f logs/community.log ]; then
        echo ""
        echo "Community Platform:"
        tail -n 5 logs/community.log 2>/dev/null | sed 's/^/  /'
    fi
    
    echo ""
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
fi

echo ""
