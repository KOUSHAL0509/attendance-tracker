#!/bin/bash

# 🎓 MITS Student Platform - Master Startup Script
# Starts all services in one command

echo "╔══════════════════════════════════════════════════════════════╗"
echo "║     MITS Student Platform - Starting All Services           ║"
echo "╚══════════════════════════════════════════════════════════════╝"
echo ""

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Check if ports are available
check_port() {
    if lsof -Pi :$1 -sTCP:LISTEN -t >/dev/null 2>&1 ; then
        echo -e "${RED}✗${NC} Port $1 is already in use"
        return 1
    else
        echo -e "${GREEN}✓${NC} Port $1 is available"
        return 0
    fi
}

echo "🔍 Checking ports..."
check_port 8080
PORT_8080=$?
check_port 5003
PORT_5003=$?

if [ $PORT_8080 -ne 0 ] || [ $PORT_5003 -ne 0 ]; then
    echo ""
    echo -e "${YELLOW}⚠️  Some ports are in use. Kill existing processes? (y/n)${NC}"
    read -r response
    if [[ "$response" =~ ^([yY][eE][sS]|[yY])$ ]]; then
        echo "🔪 Killing existing processes..."
        lsof -ti:8080 | xargs kill -9 2>/dev/null
        lsof -ti:5003 | xargs kill -9 2>/dev/null
        sleep 2
    else
        echo "❌ Cannot start - ports are occupied"
        exit 1
    fi
fi

echo ""
echo "📦 Checking dependencies..."

# Check Python
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}✗${NC} Python 3 not found"
    exit 1
else
    echo -e "${GREEN}✓${NC} Python 3 found"
fi

# Check pip packages
echo "📋 Verifying required packages..."
python3 -c "import flask" 2>/dev/null || {
    echo -e "${YELLOW}⚠️${NC}  Installing Flask..."
    pip3 install flask -q
}

python3 -c "import flask_socketio" 2>/dev/null || {
    echo -e "${YELLOW}⚠️${NC}  Installing Flask-SocketIO..."
    pip3 install flask-socketio -q
}

echo -e "${GREEN}✓${NC} All dependencies ready"

echo ""
echo "🚀 Starting services..."
echo ""

# Create log directory
mkdir -p logs

# Start Attendance Tracker + Live Monitor
echo -e "${BLUE}[Service 1]${NC} Starting Attendance Tracker + Live Monitor (Port 8080)..."
cd "/Users/prudhviraj/Downloads/attendance-optimizer 2" || exit
PORT=8080 nohup python3 app.py > logs/attendance.log 2>&1 &
ATTENDANCE_PID=$!
echo -e "${GREEN}✓${NC} Attendance Tracker started (PID: $ATTENDANCE_PID)"

# Wait a bit for first service to initialize
sleep 3

# Start Community Platform
echo -e "${BLUE}[Service 2]${NC} Starting Student Community Platform (Port 5003)..."
cd ~/Downloads/student-community || exit
nohup python3 app.py > logs/community.log 2>&1 &
COMMUNITY_PID=$!
echo -e "${GREEN}✓${NC} Community Platform started (PID: $COMMUNITY_PID)"

# Wait for services to be ready
echo ""
echo "⏳ Waiting for services to initialize..."
sleep 5

# Check if services are running
echo ""
echo "🔍 Verifying services..."

if ps -p $ATTENDANCE_PID > /dev/null; then
    echo -e "${GREEN}✓${NC} Attendance Tracker is running"
    ATTENDANCE_STATUS="✓"
else
    echo -e "${RED}✗${NC} Attendance Tracker failed to start"
    ATTENDANCE_STATUS="✗"
fi

if ps -p $COMMUNITY_PID > /dev/null; then
    echo -e "${GREEN}✓${NC} Community Platform is running"
    COMMUNITY_STATUS="✓"
else
    echo -e "${RED}✗${NC} Community Platform failed to start"
    COMMUNITY_STATUS="✗"
fi

# Save PIDs for later shutdown
echo $ATTENDANCE_PID > logs/attendance.pid
echo $COMMUNITY_PID > logs/community.pid

echo ""
echo "╔══════════════════════════════════════════════════════════════╗"
echo "║                  🎉 ALL SERVICES STARTED!                   ║"
echo "╚══════════════════════════════════════════════════════════════╝"
echo ""
echo "📊 Service Status:"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo -e "  ${ATTENDANCE_STATUS} Attendance Tracker:  http://localhost:8080"
echo -e "  ${ATTENDANCE_STATUS} Live Monitor:        http://localhost:8080/mobile-live-login"
echo -e "  ${COMMUNITY_STATUS} Community Platform:  http://localhost:5003"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "📱 Mobile Quick Access (iOS):"
echo "  → http://localhost:8080/mobile-live-login"
echo ""
echo "📝 Logs Location:"
echo "  → Attendance: logs/attendance.log"
echo "  → Community:  logs/community.log"
echo ""
echo "🛠️  Management Commands:"
echo "  → View attendance logs: tail -f logs/attendance.log"
echo "  → View community logs:  tail -f logs/community.log"
echo "  → Stop all services:    ./stop_all.sh"
echo "  → Check status:         ./status.sh"
echo ""
echo "🔧 Troubleshooting:"
echo "  → Test IMS portal:      python3 check_ims_status.py"
echo "  → Find GEMS API:        python3 find_gems_api.py"
echo "  → Test credentials:     python3 test_live_attendance.py"
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo -e "${GREEN}✨ System is ready! Open the URLs above in your browser${NC}"
echo ""
echo "Press Ctrl+C to stop viewing logs (services will keep running)"
echo ""
echo "Showing live logs (Ctrl+C to exit)..."
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# Show live logs from both services
tail -f logs/attendance.log logs/community.log 2>/dev/null
