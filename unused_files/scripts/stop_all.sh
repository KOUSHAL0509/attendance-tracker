#!/bin/bash

# Stop all MITS Platform services

echo "🛑 Stopping MITS Student Platform services..."
echo ""

# Read PIDs from files
if [ -f logs/attendance.pid ]; then
    ATTENDANCE_PID=$(cat logs/attendance.pid)
    if ps -p $ATTENDANCE_PID > /dev/null 2>&1; then
        kill $ATTENDANCE_PID 2>/dev/null
        echo "✓ Stopped Attendance Tracker (PID: $ATTENDANCE_PID)"
    fi
    rm logs/attendance.pid
fi

if [ -f logs/community.pid ]; then
    COMMUNITY_PID=$(cat logs/community.pid)
    if ps -p $COMMUNITY_PID > /dev/null 2>&1; then
        kill $COMMUNITY_PID 2>/dev/null
        echo "✓ Stopped Community Platform (PID: $COMMUNITY_PID)"
    fi
    rm logs/community.pid
fi

# Kill any remaining processes on ports
lsof -ti:8080 | xargs kill -9 2>/dev/null
lsof -ti:5003 | xargs kill -9 2>/dev/null

echo ""
echo "✅ All services stopped"
