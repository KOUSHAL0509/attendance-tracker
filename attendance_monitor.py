"""
Live Attendance Monitor
Polls IMS portal and broadcasts updates via WebSocket

Now with DIRECT API INTEGRATION! 🚀
- Primary: API calls (2-5 seconds)
- Fallback: Playwright (30-60 seconds)
- Result: 10-20x faster performance!
"""
import logging
import time
import threading
from datetime import datetime
from typing import Dict, List, Optional
import json

# Import API client for fast fetching
try:
    from api_client import scrape_attendance_api, GEMSAPIClient
    API_AVAILABLE = True
    logger_init = logging.getLogger(__name__)
    logger_init.info("✅ API Client loaded - will use FAST mode!")
except ImportError:
    API_AVAILABLE = False
    logger_init = logging.getLogger(__name__)
    logger_init.warning("⚠️ API Client not found - will use Playwright fallback")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class AttendanceMonitor:
    """Monitors IMS portal for attendance changes and broadcasts updates"""
    
    def __init__(self, socketio, scrape_function):
        self.socketio = socketio
        self.scrape_function = scrape_function
        self.monitored_students = {}  # username -> last_attendance_data
        self.is_running = False
        self.monitor_thread = None
        self.poll_interval = 120  # 2 minutes
        
    def add_student(self, username: str, password: str):
        """Add a student to monitor"""
        if username not in self.monitored_students:
            self.monitored_students[username] = {
                'password': password,
                'last_data': None,
                'last_check': None
            }
            logger.info(f"📱 Started monitoring: {username}")
            
    def remove_student(self, username: str):
        """Remove a student from monitoring"""
        if username in self.monitored_students:
            del self.monitored_students[username]
            logger.info(f"📱 Stopped monitoring: {username}")
            
    def start(self):
        """Start the monitoring service"""
        if not self.is_running:
            self.is_running = True
            self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
            self.monitor_thread.start()
            logger.info("✅ Attendance Monitor started")
            
    def stop(self):
        """Stop the monitoring service"""
        self.is_running = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=5)
        logger.info("⛔ Attendance Monitor stopped")
        
    def _monitor_loop(self):
        """Main monitoring loop"""
        while self.is_running:
            try:
                self._check_all_students()
            except Exception as e:
                logger.error(f"❌ Monitor loop error: {e}")
            
            # Sleep in small intervals to allow quick shutdown
            for _ in range(self.poll_interval):
                if not self.is_running:
                    break
                time.sleep(1)
                
    def _check_all_students(self):
        """Check attendance for all monitored students"""
        for username, student_data in list(self.monitored_students.items()):
            try:
                self._check_student(username, student_data)
            except Exception as e:
                logger.error(f"❌ Error checking {username}: {e}")
                
    def _check_student(self, username: str, student_data: Dict):
        """Check attendance for a single student with API-first approach"""
        logger.info(f"🔍 Checking attendance for: {username}")
        
        current_data = None
        method_used = "unknown"
        
        # Try API first if available (FAST!)
        if API_AVAILABLE:
            try:
                logger.info(f"🚀 Attempting API fetch (FAST mode)...")
                start_time = time.time()
                
                current_data = scrape_attendance_api(username, student_data['password'])
                
                if current_data:
                    elapsed = time.time() - start_time
                    logger.info(f"✅ API fetch successful in {elapsed:.2f}s!")
                    method_used = "API"
                else:
                    logger.warning(f"⚠️ API returned no data, falling back to Playwright...")
                    
            except Exception as e:
                logger.warning(f"⚠️ API fetch failed ({str(e)}), falling back to Playwright...")
        
        # Fallback to Playwright if API not available or failed
        if not current_data:
            logger.info(f"🐌 Using Playwright fallback (slower)...")
            start_time = time.time()
            
            current_data = self.scrape_function(username, student_data['password'])
            
            if current_data:
                elapsed = time.time() - start_time
                logger.info(f"✅ Playwright fetch successful in {elapsed:.2f}s")
                method_used = "Playwright"
        
        if not current_data:
            logger.warning(f"⚠️ No data returned for {username} (both methods failed)")
            return
        
        # Add method metadata
        if isinstance(current_data, dict):
            current_data['_fetch_method'] = method_used
            current_data['_fetch_time'] = datetime.now().isoformat()
            
        # First check - store baseline
        if student_data['last_data'] is None:
            student_data['last_data'] = current_data
            student_data['last_check'] = datetime.now()
            logger.info(f"📊 Baseline stored for {username} (method: {method_used})")
            self._broadcast_full_attendance(username, current_data)
            return
            
        # Compare with previous data
        changes = self._detect_changes(student_data['last_data'], current_data)
        
        if changes:
            logger.info(f"🆕 {len(changes)} attendance updates found for {username}")
            self._broadcast_changes(username, changes)
            
        # Update stored data
        student_data['last_data'] = current_data
        student_data['last_check'] = datetime.now()
        logger.info(f"✅ Check complete for {username} using {method_used}")
        
    def _detect_changes(self, old_data: Dict, new_data: Dict) -> List[Dict]:
        """Detect changes in attendance data"""
        changes = []
        
        old_attendance = old_data.get('attendanceData', {})
        new_attendance = new_data.get('attendanceData', {})
        
        # Check each subject
        for subject_name, new_subject_data in new_attendance.items():
            old_subject_data = old_attendance.get(subject_name, {})
            
            old_present = old_subject_data.get('present', 0)
            old_absent = old_subject_data.get('absent', 0)
            old_total = old_subject_data.get('total', 0)
            
            new_present = new_subject_data.get('present', 0)
            new_absent = new_subject_data.get('absent', 0)
            new_total = new_subject_data.get('total', 0)
            
            # Detect if attendance was marked
            if new_total > old_total:
                # Determine if present or absent
                status = 'present' if new_present > old_present else 'absent'
                
                changes.append({
                    'subject': subject_name,
                    'status': status,
                    'old_present': old_present,
                    'new_present': new_present,
                    'old_absent': old_absent,
                    'new_absent': new_absent,
                    'old_percentage': old_subject_data.get('percentage', 0),
                    'new_percentage': new_subject_data.get('percentage', 0),
                    'timestamp': datetime.now().isoformat()
                })
                
        return changes
        
    def _broadcast_full_attendance(self, username: str, data: Dict):
        """Broadcast full attendance data to client"""
        attendance_list = []
        
        for subject_name, subject_data in data.get('attendanceData', {}).items():
            attendance_list.append({
                'subject': subject_name,
                'present': subject_data.get('present', 0),
                'absent': subject_data.get('absent', 0),
                'total': subject_data.get('total', 0),
                'percentage': subject_data.get('percentage', 0),
                'status': 'present' if subject_data.get('percentage', 0) >= 75 else 'low'
            })
            
        self.socketio.emit('attendance_full_update', {
            'username': username,
            'attendance': attendance_list,
            'timestamp': datetime.now().isoformat()
        })
        
        logger.info(f"📤 Sent full attendance to {username}")
        
    def _broadcast_changes(self, username: str, changes: List[Dict]):
        """Broadcast attendance changes to connected clients"""
        for change in changes:
            self.socketio.emit('attendance_change', {
                'username': username,
                'subject': change['subject'],
                'status': change['status'],
                'old_percentage': change['old_percentage'],
                'new_percentage': change['new_percentage'],
                'timestamp': change['timestamp'],
                'message': f"{change['subject']}: Marked {change['status'].upper()}"
            })
            
            logger.info(f"📢 Broadcast: {username} - {change['subject']} - {change['status']}")
            
    def get_status(self) -> Dict:
        """Get monitoring status"""
        return {
            'is_running': self.is_running,
            'monitored_count': len(self.monitored_students),
            'students': list(self.monitored_students.keys()),
            'poll_interval': self.poll_interval
        }
