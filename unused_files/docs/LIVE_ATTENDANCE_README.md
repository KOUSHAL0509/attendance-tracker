# 📱 Live Attendance Monitor - iOS Web App

## Overview

This iOS-optimized web application provides **real-time attendance updates** from the MITSIMS portal, similar to the GEMS APK teacher application. When a teacher marks attendance in the IMS portal, students see the update automatically on their mobile devices.

## 🌟 Key Features

### 1. **Live Updates**
- Automatic attendance notifications when teacher marks present/absent
- Real-time WebSocket connection for instant updates
- No manual refresh needed - updates push automatically

### 2. **Background Monitoring**
- Server polls IMS portal every 2 minutes
- Compares attendance data to detect changes
- Broadcasts changes to all connected mobile clients

### 3. **iOS Optimization**
- Full-screen web app mode (no browser UI)
- Native iOS look and feel
- Pull-to-refresh gesture support
- Add to home screen capability
- Status bar styling for immersive experience

### 4. **Smart Attendance Tracking**
- Shows present/absent/pending status
- Real-time percentage calculations
- Subject-wise attendance breakdown
- Overall attendance statistics

## 🚀 How It Works

### Architecture

```
┌─────────────────┐
│   IMS Portal    │  ← Teacher marks attendance
│  (mitsims.in)   │
└────────┬────────┘
         │
         │ Polls every 2 minutes
         ↓
┌─────────────────┐
│ Attendance      │  ← Playwright scraper
│ Monitor Service │     Detects changes
└────────┬────────┘
         │
         │ WebSocket broadcasts
         ↓
┌─────────────────┐
│  Mobile Clients │  ← Students see updates
│  (iOS Devices)  │     in real-time
└─────────────────┘
```

### Data Flow

1. **Student Login** (`/mobile-live-login`)
   - Student enters IMS credentials
   - App starts monitoring their attendance
   - Credentials stored in sessionStorage

2. **Initial Data Load**
   - App scrapes current attendance from IMS
   - Stores baseline data
   - Displays on mobile interface

3. **Continuous Monitoring**
   - Server checks IMS every 2 minutes
   - Compares new data with previous data
   - Detects changes (new attendance marked)

4. **Real-Time Updates**
   - When change detected, broadcasts via WebSocket
   - All connected clients receive update instantly
   - UI animates new attendance status

## 📁 File Structure

```
attendance-optimizer 2/
├── app.py                          # Main Flask application
├── attendance_monitor.py           # Live monitoring service
├── templates/
│   ├── mobile-live-login.html     # iOS login page
│   └── mobile-live.html           # Live attendance view
└── requirements.txt               # Python dependencies
```

## 🔧 Technical Implementation

### Backend (Python/Flask)

**attendance_monitor.py**
- `AttendanceMonitor` class manages monitoring
- Polls IMS portal using existing `scrape_attendance()` function
- Detects changes by comparing old vs new data
- Broadcasts updates via Flask-SocketIO

**app.py WebSocket Handlers**
```python
@socketio.on('start_monitoring')  # Start monitoring student
@socketio.on('stop_monitoring')   # Stop monitoring student
@socketio.on('request_attendance') # Manual data refresh
```

### Frontend (JavaScript/SocketIO)

**mobile-live-login.html**
- Collects IMS credentials
- Starts monitoring via WebSocket
- Redirects to live view on success

**mobile-live.html**
- Connects to WebSocket server
- Receives real-time updates
- Updates UI with animations
- Pull-to-refresh functionality

### WebSocket Events

**Client → Server**
- `start_monitoring` - Begin monitoring a student
- `stop_monitoring` - Stop monitoring a student
- `request_attendance` - Request current attendance data

**Server → Client**
- `attendance_update` - Full attendance data
- `attendance_change` - Specific attendance changed
- `monitoring_started` - Monitoring activated
- `error` - Error occurred

## 📱 Usage Instructions

### For Students

1. **Access the App**
   ```
   Open: http://localhost:8080/mobile-live-login
   (or your deployed URL)
   ```

2. **Login**
   - Enter your IMS Student ID (e.g., 24691A28C9)
   - Enter your IMS password
   - Click "Start Live Monitoring"

3. **View Live Attendance**
   - App shows current attendance for all subjects
   - When teacher marks attendance, you'll see update instantly
   - Pull down to manually refresh
   - Auto-refreshes every 30 seconds

4. **Add to Home Screen** (iOS)
   - Tap Safari's Share button
   - Select "Add to Home Screen"
   - App launches full-screen like native app

### For Developers

1. **Start the Server**
   ```bash
   cd "attendance-optimizer 2"
   PORT=8080 python3 app.py
   ```

2. **Test WebSocket Connection**
   - Open browser console
   - Check for "✅ Connected to live attendance server"
   - Monitor incoming events

3. **Monitor Logs**
   ```bash
   tail -f /tmp/live_attendance.log
   ```

## 🔍 How It Compares to GEMS APK

### GEMS Teacher App
- Teachers mark attendance in GEMS app
- Students see updates when they sync
- Push notifications when marked

### Our Web App
- Teachers mark attendance in IMS portal
- Our server detects changes by polling
- Students see updates in real-time via WebSocket
- Similar UX to GEMS but web-based

### Key Difference
- **GEMS**: Direct database access (native app)
- **Our App**: Polls IMS portal (web scraping)
- **Result**: Similar user experience, different architecture

## ⚙️ Configuration

### Monitoring Settings

In `attendance_monitor.py`:
```python
self.poll_interval = 120  # Check IMS every 2 minutes
```

Adjust this value to change polling frequency:
- Lower = More frequent checks, faster updates, more server load
- Higher = Less frequent checks, slower updates, less server load

### WebSocket Settings

In `app.py`:
```python
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')
```

For production, specify allowed origins:
```python
socketio = SocketIO(app, cors_allowed_origins="https://yourdomain.com")
```

## 🚀 Deployment

### Requirements
```txt
Flask==3.0.0
flask-socketio==5.3.6
python-socketio==5.11.1
playwright==1.42.0
```

### Environment Variables
```bash
PORT=8080                    # Server port
SECRET_KEY=your-secret-key   # Flask secret
```

### Production Considerations

1. **Scaling**
   - Use Redis for WebSocket message queue
   - Run multiple worker processes
   - Load balance with nginx

2. **Security**
   - Use HTTPS (wss:// for WebSocket)
   - Encrypt stored credentials
   - Rate limit IMS scraping

3. **Performance**
   - Cache attendance data
   - Batch WebSocket broadcasts
   - Monitor server resources

## 📊 Monitoring & Debugging

### Check Monitor Status
```python
# In Python console or route
monitor = get_monitor()
status = monitor.get_status()
print(status)
```

Output:
```python
{
    'is_running': True,
    'monitored_count': 5,
    'students': ['24691A28C9', '24691A28D1', ...],
    'poll_interval': 120
}
```

### Server Logs

Look for these log messages:
```
📱 Client connected: [session_id]
📊 Started monitoring for: [username]
🔍 Checking attendance for: [username]
🆕 2 attendance updates found for [username]
📢 Broadcast: [username] - [subject] - [status]
```

### Common Issues

1. **WebSocket not connecting**
   - Check Flask-SocketIO installed
   - Verify port not blocked by firewall
   - Check CORS settings

2. **No live updates**
   - Verify monitoring started (check logs)
   - Check poll_interval not too long
   - Ensure IMS credentials valid

3. **iOS app not loading**
   - Clear browser cache
   - Remove from home screen and re-add
   - Check sessionStorage has credentials

## 🎯 Next Steps

### Enhancements

1. **Push Notifications**
   - Add Web Push API
   - Notify students when marked
   - Works even when app closed

2. **Offline Mode**
   - Service worker for caching
   - Show last known attendance
   - Queue updates for sync

3. **Analytics**
   - Track attendance patterns
   - Predict which classes to attend
   - Weekly/monthly reports

4. **Multi-User**
   - Monitor multiple students (parents/teachers)
   - Group notifications
   - Attendance comparison

## 📞 Support

For issues or questions:
1. Check server logs: `/tmp/live_attendance.log`
2. Test WebSocket in browser console
3. Verify IMS credentials in portal
4. Check monitor status via API

## 🔐 Security Notes

- Credentials stored in sessionStorage (client-side)
- Server stores username + password for polling
- Use HTTPS in production
- Consider OAuth/JWT tokens instead of passwords
- Implement rate limiting on IMS scraper

---

**Built with ❤️ for MITSIMS students**

Real-time attendance updates, no more constant portal checking!
