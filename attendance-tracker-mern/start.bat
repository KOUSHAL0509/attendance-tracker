@echo off
echo ========================================================
echo   Starting Smart Attendance Tracker (React + Node.js)
echo ========================================================

echo Checking Node.js installation...
where node >nul 2>nul
if %errorlevel% neq 0 (
    echo [!] Node.js is not found in your PATH.
    echo [i] You can still run the standalone React app immediately by opening:
    echo     react_attendance_tracker.html
    echo.
    echo To install Node.js, download from https://nodejs.org or run:
    echo     winget install OpenJS.NodeJS.LTS
    pause
    exit /b 1
)

echo.
echo [1/2] Starting Node.js Backend on port 5000...
start cmd /k "cd /d %~dp0backend && npm install && npm start"

timeout /t 3 /nobreak >nul

echo [2/2] Starting React Frontend on port 3000...
start cmd /k "cd /d %~dp0frontend && npm install && npm run dev"

echo.
echo Server processes launched in background terminals.
echo Open http://localhost:3000 in your browser.
echo ========================================================
pause
