"""
QR-Based Dynamic Attendance System
Teacher starts a session → generates dynamic QR → students scan → mark attendance
"""

from flask import Blueprint, request, jsonify
import secrets
import time
from datetime import datetime

qr_bp = Blueprint('qr_attendance', __name__, url_prefix='/api/qr')

# In-memory session storage
qr_sessions = {}

TOKEN_VALIDITY_SECONDS = 30  # Token changes every 30 seconds


class QRSession:
    def __init__(self, class_name, subject, teacher_id='teacher_01'):
        self.session_id = secrets.token_hex(8)
        self.class_name = class_name
        self.subject = subject
        self.teacher_id = teacher_id
        self.active = True
        self.created_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        self.current_token = secrets.token_hex(6)
        self.token_created_at = time.time()
        self.students = []  # list of { roll_no, marked_at }

    def refresh_token(self):
        """Generate a new token if current one expired"""
        if time.time() - self.token_created_at >= TOKEN_VALIDITY_SECONDS:
            self.current_token = secrets.token_hex(6)
            self.token_created_at = time.time()
        return self.current_token

    def validate_token(self, token):
        """Check if provided token matches current (allow small grace period)"""
        # Refresh first
        age = time.time() - self.token_created_at
        # Allow current token + a 5 second grace after expiry
        if token == self.current_token and age < TOKEN_VALIDITY_SECONDS + 5:
            return True
        return False

    def mark_student(self, roll_no):
        """Mark a student present"""
        # Check if already marked
        for s in self.students:
            if s['roll_no'] == roll_no:
                return False, 'Already marked present'
        self.students.append({
            'roll_no': roll_no,
            'marked_at': datetime.now().strftime('%H:%M:%S')
        })
        return True, 'Attendance marked successfully'

    def to_dict(self):
        return {
            'session_id': self.session_id,
            'class_name': self.class_name,
            'subject': self.subject,
            'active': self.active,
            'created_at': self.created_at,
            'student_count': len(self.students),
            'students': self.students
        }


@qr_bp.route('/start-session', methods=['POST'])
def start_session():
    """Teacher starts a new QR attendance session"""
    try:
        data = request.get_json()
        class_name = data.get('class_name', 'Class')
        subject = data.get('subject', 'Subject')
        teacher_id = data.get('teacher_id', 'teacher_01')

        session = QRSession(class_name, subject, teacher_id)
        qr_sessions[session.session_id] = session

        return jsonify({
            'success': True,
            'session_id': session.session_id,
            'message': f'Session started for {class_name} - {subject}'
        }), 201
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@qr_bp.route('/token/<session_id>', methods=['GET'])
def get_token(session_id):
    """Get current dynamic token for QR code generation"""
    session = qr_sessions.get(session_id)
    if not session:
        return jsonify({'success': False, 'error': 'Session not found'}), 404
    if not session.active:
        return jsonify({'success': False, 'error': 'Session ended'}), 400

    token = session.refresh_token()
    ttl = max(0, int(TOKEN_VALIDITY_SECONDS - (time.time() - session.token_created_at)))

    return jsonify({
        'success': True,
        'token': token,
        'ttl': ttl,
        'session_id': session_id,
        'student_count': len(session.students)
    }), 200


@qr_bp.route('/mark', methods=['POST'])
def mark_attendance():
    """Student marks attendance via QR scan"""
    try:
        data = request.get_json()
        session_id = data.get('session_id')
        token = data.get('token')
        roll_no = data.get('roll_no', '').strip().upper()

        if not session_id or not token or not roll_no:
            return jsonify({'success': False, 'error': 'Missing required fields'}), 400

        session = qr_sessions.get(session_id)
        if not session:
            return jsonify({'success': False, 'error': 'Session not found'}), 404
        if not session.active:
            return jsonify({'success': False, 'error': 'This attendance session has ended'}), 400

        if not session.validate_token(token):
            return jsonify({'success': False, 'error': 'QR code expired. Please scan the latest QR code.'}), 400

        success, msg = session.mark_student(roll_no)
        if not success:
            return jsonify({'success': False, 'error': msg}), 400

        return jsonify({
            'success': True,
            'message': msg,
            'class_name': session.class_name,
            'subject': session.subject,
            'roll_no': roll_no
        }), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@qr_bp.route('/session-status/<session_id>', methods=['GET'])
def session_status(session_id):
    """Get current session status and marked students"""
    session = qr_sessions.get(session_id)
    if not session:
        return jsonify({'success': False, 'error': 'Session not found'}), 404

    return jsonify({
        'success': True,
        'session': session.to_dict()
    }), 200


@qr_bp.route('/stop-session', methods=['POST'])
def stop_session():
    """Teacher ends the session"""
    try:
        data = request.get_json()
        session_id = data.get('session_id')

        session = qr_sessions.get(session_id)
        if not session:
            return jsonify({'success': False, 'error': 'Session not found'}), 404

        session.active = False

        return jsonify({
            'success': True,
            'message': 'Session ended',
            'total_marked': len(session.students),
            'students': session.students
        }), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500
