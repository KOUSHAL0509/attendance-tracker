"""
Database Models for Event Management System
Multi-role system: Admin, Coordinator, Student
"""

from datetime import datetime
from typing import Dict, Any, List, Optional

# In-memory storage (upgrade to SQLAlchemy for production)
users_storage = []
events_storage = []
registrations_storage = []
payments_storage = []
audit_logs_storage = []

next_user_id = 1
next_event_id = 1
next_registration_id = 1
next_payment_id = 1
next_audit_id = 1


class User:
    """User model - Admin, Coordinator, or Student"""
    
    def __init__(self, username: str, password: str, role: str, 
                 full_name: str, email: str, phone: str = None):
        global next_user_id
        self.id = next_user_id
        next_user_id += 1
        
        self.username = username
        self.password = password  # Should be hashed in production
        self.role = role  # 'admin', 'coordinator', 'student'
        self.full_name = full_name
        self.email = email
        self.phone = phone
        self.created_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        self.is_active = True
        
    def to_dict(self, include_password=False) -> Dict[str, Any]:
        data = {
            'id': self.id,
            'username': self.username,
            'role': self.role,
            'full_name': self.full_name,
            'email': self.email,
            'phone': self.phone,
            'created_at': self.created_at,
            'is_active': self.is_active
        }
        if include_password:
            data['password'] = self.password
        return data


class Event:
    """Event model"""
    
    def __init__(self, name: str, description: str, entry_fee: float,
                 coordinator_id: int, venue: str, event_date: str,
                 max_participants: int = None, category: str = 'General',
                 credit_value: int = 1, department: str = 'All',
                 banner_url: str = None, qr_url: str = None):
        global next_event_id
        self.id = next_event_id
        next_event_id += 1
        
        self.name = name
        self.description = description
        self.entry_fee = entry_fee  # 0 for free events
        self.coordinator_id = coordinator_id
        self.venue = venue
        self.event_date = event_date
        self.max_participants = max_participants
        self.category = category
        self.created_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        self.status = 'upcoming'  # 'upcoming', 'ongoing', 'completed', 'cancelled'
        self.image_url = banner_url
        self.qr_url = qr_url
        self.credit_value = credit_value
        self.department = department
        self.total_revenue = 0.0
        self.participants_count = 0
        
    def to_dict(self) -> Dict[str, Any]:
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'entry_fee': self.entry_fee,
            'is_free': self.entry_fee == 0,
            'coordinator_id': self.coordinator_id,
            'venue': self.venue,
            'event_date': self.event_date,
            'max_participants': self.max_participants,
            'category': self.category,
            'departments': self.department,
            'credit_value': self.credit_value,
            'banner_url': self.image_url,
            'qr_url': self.qr_url,
            'created_at': self.created_at,
            'status': self.status,
            'total_revenue': self.total_revenue,
            'participants_count': self.participants_count,
            'spots_available': (self.max_participants - self.participants_count) if self.max_participants else None
        }


class Registration:
    """Event registration model"""
    
    def __init__(self, student_id: int, event_id: int, utr_number: str = None):
        global next_registration_id
        self.id = next_registration_id
        next_registration_id += 1
        
        self.student_id = student_id
        self.event_id = event_id
        self.utr_number = utr_number
        self.registered_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        # Status: pending (waiting for approval), approved (ready to attend), rejected
        self.approval_status = 'pending' if utr_number else 'approved' 
        self.payment_status = 'pending' if utr_number else 'completed'
        self.payment_id = None
        self.attendance_marked = False
        self.marked_by = None
        self.attended_at = None
        self.credit_awarded = False
        self.ticket_number = f"TKT{next_registration_id:06d}"
        
    def to_dict(self) -> Dict[str, Any]:
        return {
            'id': self.id,
            'student_id': self.student_id,
            'event_id': self.event_id,
            'utr_number': self.utr_number,
            'registered_at': self.registered_at,
            'approval_status': self.approval_status,
            'payment_status': self.payment_status,
            'payment_id': self.payment_id,
            'attendance_marked': self.attendance_marked,
            'marked_by': self.marked_by,
            'attended_at': self.attended_at,
            'credit_awarded': self.credit_awarded,
            'ticket_number': self.ticket_number
        }


class CoordinatorAccess:
    """Temporary access for event coordinators"""
    
    def __init__(self, event_id: int, username: str, pin: str, expires_at: datetime):
        self.event_id = event_id
        self.username = username
        self.pin = pin  # In production, hash this
        self.expires_at = expires_at
        self.created_at = datetime.now()
        self.is_active = True

    def is_valid(self) -> bool:
        return self.is_active and datetime.now() < self.expires_at

    def to_dict(self) -> Dict[str, Any]:
        return {
            'event_id': self.event_id,
            'username': self.username,
            'expires_at': self.expires_at.isoformat(),
            'is_active': self.is_active
        }

# Storage for coordinator access
coordinator_access_storage = []

def add_coordinator_access(access: CoordinatorAccess):
    coordinator_access_storage.append(access)
    return access

def get_coordinator_access(username: str) -> Optional[CoordinatorAccess]:
    for access in coordinator_access_storage:
        if access.username == username and access.is_valid():
            return access
    return None

class Payment:
    """Payment transaction model"""
    
    def __init__(self, registration_id: int, amount: float, 
                 payment_method: str = 'razorpay'):
        global next_payment_id
        self.id = next_payment_id
        next_payment_id += 1
        
        self.registration_id = registration_id
        self.amount = amount
        self.payment_method = payment_method
        self.razorpay_order_id = None
        self.razorpay_payment_id = None
        self.razorpay_signature = None
        self.status = 'created'  # 'created', 'pending', 'success', 'failed'
        self.created_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        self.completed_at = None
        self.failure_reason = None
        
    def to_dict(self) -> Dict[str, Any]:
        return {
            'id': self.id,
            'registration_id': self.registration_id,
            'amount': self.amount,
            'payment_method': self.payment_method,
            'razorpay_order_id': self.razorpay_order_id,
            'razorpay_payment_id': self.razorpay_payment_id,
            'status': self.status,
            'created_at': self.created_at,
            'completed_at': self.completed_at,
            'failure_reason': self.failure_reason
        }


class AuditLog:
    """Audit log for tracking all system actions"""
    
    def __init__(self, user_id: int, action: str, detail: str, 
                 resource_type: str = None, resource_id: int = None):
        global next_audit_id
        self.id = next_audit_id
        next_audit_id += 1
        
        self.user_id = user_id
        self.action = action
        self.detail = detail
        self.resource_type = resource_type
        self.resource_id = resource_id
        self.timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        self.ip_address = None
        
    def to_dict(self) -> Dict[str, Any]:
        return {
            'id': self.id,
            'user_id': self.user_id,
            'action': self.action,
            'detail': self.detail,
            'resource_type': self.resource_type,
            'resource_id': self.resource_id,
            'timestamp': self.timestamp,
            'ip_address': self.ip_address
        }


# Database Helper Functions
def add_user(user: User) -> User:
    """Add user to storage"""
    users_storage.append(user)
    return user


def get_user_by_username(username: str) -> Optional[User]:
    """Get user by username"""
    for user in users_storage:
        if user.username == username:
            return user
    return None


def get_user_by_id(user_id: int) -> Optional[User]:
    """Get user by ID"""
    for user in users_storage:
        if user.id == user_id:
            return user
    return None


def get_users_by_role(role: str) -> List[User]:
    """Get all users with specific role"""
    return [u for u in users_storage if u.role == role]


def add_event(event: Event) -> Event:
    """Add event to storage"""
    events_storage.append(event)
    return event


def get_event_by_id(event_id: int) -> Optional[Event]:
    """Get event by ID"""
    for event in events_storage:
        if event.id == event_id:
            return event
    return None


def get_all_events() -> List[Event]:
    """Get all events"""
    return events_storage


def get_events_by_coordinator(coordinator_id: int) -> List[Event]:
    """Get events assigned to a coordinator"""
    return [e for e in events_storage if e.coordinator_id == coordinator_id]


def add_registration(registration: Registration) -> Registration:
    """Add registration to storage"""
    registrations_storage.append(registration)
    return registration


def get_registration_by_id(registration_id: int) -> Optional[Registration]:
    """Get registration by ID"""
    for reg in registrations_storage:
        if reg.id == registration_id:
            return reg
    return None


def get_registrations_by_event(event_id: int) -> List[Registration]:
    """Get all registrations for an event"""
    return [r for r in registrations_storage if r.event_id == event_id]


def get_registrations_by_student(student_id: int) -> List[Registration]:
    """Get all registrations by a student"""
    return [r for r in registrations_storage if r.student_id == student_id]


def get_registration_by_student_event(student_id: int, event_id: int) -> Optional[Registration]:
    """Check if student already registered for event"""
    for reg in registrations_storage:
        if reg.student_id == student_id and reg.event_id == event_id:
            return reg
    return None


def add_payment(payment: Payment) -> Payment:
    """Add payment to storage"""
    payments_storage.append(payment)
    return payment


def get_payment_by_id(payment_id: int) -> Optional[Payment]:
    """Get payment by ID"""
    for payment in payments_storage:
        if payment.id == payment_id:
            return payment
    return None


def get_payment_by_razorpay_order(order_id: str) -> Optional[Payment]:
    """Get payment by Razorpay order ID"""
    for payment in payments_storage:
        if payment.razorpay_order_id == order_id:
            return payment
    return None


def add_audit_log(log: AuditLog) -> AuditLog:
    """Add audit log entry"""
    audit_logs_storage.append(log)
    return log


def get_audit_logs(user_id: int = None, limit: int = 100) -> List[AuditLog]:
    """Get audit logs with optional user filter"""
    logs = audit_logs_storage
    if user_id:
        logs = [log for log in logs if log.user_id == user_id]
    return sorted(logs, key=lambda x: x.timestamp, reverse=True)[:limit]


def check_utr_exists(utr: str) -> bool:
    """Check if a UTR number already exists in registrations (duplication detection)"""
    if not utr:
        return False
    for reg in registrations_storage:
        if reg.utr_number and reg.utr_number == utr:
            return True
    return False


def get_event_stats() -> Dict[str, Any]:
    """Get aggregate stats across all events"""
    total_events = len(events_storage)
    total_registrations = len(registrations_storage)
    total_revenue = sum(e.total_revenue for e in events_storage)
    total_credits_awarded = sum(1 for r in registrations_storage if r.credit_awarded)
    total_attended = sum(1 for r in registrations_storage if r.attendance_marked)
    pending_approvals = sum(1 for r in registrations_storage if r.approval_status == 'pending')
    return {
        'total_events': total_events,
        'total_registrations': total_registrations,
        'total_revenue': total_revenue,
        'total_credits_awarded': total_credits_awarded,
        'total_attended': total_attended,
        'pending_approvals': pending_approvals
    }


# For SQLAlchemy migration (production):
"""
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    phone = db.Column(db.String(20))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
"""
