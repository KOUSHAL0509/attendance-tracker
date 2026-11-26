"""
Flask Routes for Event Management System
Handles events, registrations, and payments
"""

from flask import Blueprint, request, jsonify
from .models import (
    Event, Registration, Payment, AuditLog, CoordinatorAccess,
    add_event, get_event_by_id, get_all_events,
    add_registration, get_registration_by_student_event, get_registrations_by_student,
    get_registrations_by_event, get_registration_by_id,
    add_payment, get_payment_by_razorpay_order, get_payment_by_id,
    add_audit_log,
    add_coordinator_access, get_coordinator_access,
    check_utr_exists, get_event_stats
)
import os
import random
from datetime import datetime, timedelta

# Create Blueprint
event_bp = Blueprint('events', __name__, url_prefix='/api/events')

# Razorpay configuration (use environment variables in production)
RAZORPAY_KEY_ID = os.getenv('RAZORPAY_KEY_ID', 'rzp_test_your_key_id')
RAZORPAY_KEY_SECRET = os.getenv('RAZORPAY_KEY_SECRET', 'your_secret_key')


@event_bp.route('/list', methods=['GET'])
def list_events():
    """
    Get all available events
    
    GET /api/events/list
    Query params:
        - status: filter by status (upcoming, ongoing, completed)
        - category: filter by category
    """
    try:
        status = request.args.get('status', 'upcoming')
        category = request.args.get('category', None)
        
        events = get_all_events()
        
        # Filter by status
        if status:
            events = [e for e in events if e.status == status]
        
        # Filter by category
        if category:
            events = [e for e in events if e.category == category]
        
        # Sort by event date
        events.sort(key=lambda x: x.event_date, reverse=False)
        
        return jsonify({
            'success': True,
            'events': [event.to_dict() for event in events],
            'count': len(events)
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@event_bp.route('/<int:event_id>', methods=['GET'])
def get_event(event_id):
    """
    Get event details by ID
    
    GET /api/events/<event_id>
    """
    try:
        event = get_event_by_id(event_id)
        
        if not event:
            return jsonify({
                'success': False,
                'error': 'Event not found'
            }), 404
        
        return jsonify({
            'success': True,
            'event': event.to_dict()
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@event_bp.route('/register', methods=['POST'])
def register_event():
    """
    Register student for an event
    
    POST /api/events/register
    Body: {
        "student_id": "24691A28C9",
        "event_id": 1,
        "utr_number": "1234567890" (optional/required based on payment)
    }
    """
    try:
        data = request.get_json()
        student_id = data.get('student_id')
        event_id = data.get('event_id')
        utr_number = data.get('utr_number')
        
        if not student_id or not event_id:
            return jsonify({
                'success': False,
                'error': 'Student ID and Event ID are required'
            }), 400
        
        # Get event
        event = get_event_by_id(event_id)
        if not event:
            return jsonify({
                'success': False,
                'error': 'Event not found'
            }), 404
        
        # Check if already registered
        existing_reg = get_registration_by_student_event(student_id, event_id)
        if existing_reg:
            return jsonify({
                'success': False,
                'error': 'Already registered for this event'
            }), 400
        
        # Check if event is full
        if event.max_participants and event.participants_count >= event.max_participants:
            return jsonify({
                'success': False,
                'error': 'Event is full'
            }), 400
            
        # Check payment requirement
        if event.entry_fee > 0 and not utr_number:
             return jsonify({
                'success': False,
                'error': 'Payment required: Please provide UTR number'
            }), 400
        
        # UTR duplication detection
        if utr_number and check_utr_exists(utr_number):
            return jsonify({
                'success': False,
                'error': 'This UTR number has already been used. Please provide a unique transaction reference.'
            }), 400
        
        # Create registration
        registration = Registration(student_id=student_id, event_id=event_id, utr_number=utr_number)
        
        # If event is free, mark payment as completed
        if event.entry_fee == 0:
            registration.payment_status = 'completed'
            registration.approval_status = 'approved'
            event.participants_count += 1
        
        # Save registration
        add_registration(registration)
        
        # Log action
        add_audit_log(AuditLog(
            user_id=student_id,
            action='register_event',
            detail=f'Registered for event: {event.name}',
            resource_type='event',
            resource_id=event.id
        ))
        
        return jsonify({
            'success': True,
            'message': 'Registration successful!' if event.entry_fee == 0 else 'Registration Pending Approval',
            'registration': registration.to_dict(),
            'requires_approval': event.entry_fee > 0
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@event_bp.route('/payment/verify', methods=['POST'])
def verify_payment():
    """
    Verify Razorpay payment
    
    POST /api/events/payment/verify
    Body: {
        "student_id": "24691A28C9",
        "event_id": 1,
        "razorpay_payment_id": "pay_xxx",
        "razorpay_order_id": "order_xxx",
        "razorpay_signature": "xxx"
    }
    """
    try:
        data = request.get_json()
        student_id = data.get('student_id')
        event_id = data.get('event_id')
        razorpay_payment_id = data.get('razorpay_payment_id')
        razorpay_order_id = data.get('razorpay_order_id')
        razorpay_signature = data.get('razorpay_signature')
        
        if not all([student_id, event_id, razorpay_payment_id, razorpay_order_id]):
            return jsonify({
                'success': False,
                'error': 'Missing required fields'
            }), 400
        
        # Get payment record
        payment = get_payment_by_razorpay_order(razorpay_order_id)
        if not payment:
            return jsonify({
                'success': False,
                'error': 'Payment record not found'
            }), 404
        
        # In production, verify signature with Razorpay
        # import hmac
        # import hashlib
        # generated_signature = hmac.new(
        #     RAZORPAY_KEY_SECRET.encode(),
        #     f'{razorpay_order_id}|{razorpay_payment_id}'.encode(),
        #     hashlib.sha256
        # ).hexdigest()
        # 
        # if generated_signature != razorpay_signature:
        #     return jsonify({'success': False, 'error': 'Invalid signature'}), 400
        
        # Update payment status
        payment.razorpay_payment_id = razorpay_payment_id
        payment.razorpay_signature = razorpay_signature
        payment.status = 'success'
        payment.completed_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        # Update registration
        registration = get_registration_by_student_event(student_id, event_id)
        if registration:
            registration.payment_status = 'completed'
            registration.payment_id = payment.id
            
            # Update event stats
            event = get_event_by_id(event_id)
            if event:
                event.participants_count += 1
                event.total_revenue += payment.amount
        
        # Log action
        add_audit_log(AuditLog(
            user_id=student_id,
            action='payment_success',
            detail=f'Payment successful for event ID: {event_id}',
            resource_type='payment',
            resource_id=payment.id
        ))
        
        return jsonify({
            'success': True,
            'message': 'Payment verified successfully!',
            'registration': registration.to_dict() if registration else None
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@event_bp.route('/my-registrations', methods=['POST'])
def my_registrations():
    """
    Get student's event registrations
    
    POST /api/events/my-registrations
    Body: {
        "student_id": "24691A28C9"
    }
    """
    try:
        data = request.get_json()
        student_id = data.get('student_id')
        
        if not student_id:
            return jsonify({
                'success': False,
                'error': 'Student ID required'
            }), 400
        
        registrations = get_registrations_by_student(student_id)
        
        # Enrich with event details
        result = []
        for reg in registrations:
            event = get_event_by_id(reg.event_id)
            if event:
                reg_dict = reg.to_dict()
                reg_dict['event'] = event.to_dict()
                result.append(reg_dict)
        
        return jsonify({
            'success': True,
            'registrations': result,
            'count': len(result)
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@event_bp.route('/create', methods=['POST'])
def create_event():
    """
    Create new event (Admin/Coordinator only)
    
    POST /api/events/create
    Body: {
        "name": "Tech Fest 2025",
        "description": "Annual technical festival",
        "entry_fee": 100,
        "coordinator_id": 1,
        "venue": "Main Auditorium",
        "event_date": "2025-12-15",
        "max_participants": 200,
        "category": "Technical"
    }
    """
    try:
        data = request.get_json()
        
        required_fields = ['name', 'description', 'entry_fee', 'coordinator_id', 'venue', 'event_date']
        for field in required_fields:
            if field not in data:
                return jsonify({
                    'success': False,
                    'error': f'Missing required field: {field}'
                }), 400
        
        event = Event(
            name=data['name'],
            description=data['description'],
            entry_fee=float(data['entry_fee']),
            coordinator_id=data['coordinator_id'],
            venue=data['venue'],
            event_date=data['event_date'],
            max_participants=int(data['max_participants']) if data.get('max_participants') else None,
            category=data.get('category', 'General'),
            credit_value=int(data.get('credit_value', 1)),
            department=data.get('department', 'All'),
            banner_url=data.get('banner_url'),
            qr_url=data.get('qr_url')
        )
        
        add_event(event)
        
        # Log action
        add_audit_log(AuditLog(
            user_id=data['coordinator_id'],
            action='create_event',
            detail=f'Created event: {event.name}',
            resource_type='event',
            resource_id=event.id
        ))
        
        return jsonify({
            'success': True,
            'message': 'Event created successfully',
            'event': event.to_dict()
        }), 201
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@event_bp.route('/coordinator/login', methods=['POST'])
def coordinator_login():
    """
    Login for event coordinator with temporary credentials
    
    POST /api/events/coordinator/login
    Body: { "username": "evt_123", "pin": "123456" }
    """
    try:
        data = request.get_json()
        username = data.get('username')
        pin = data.get('pin')
        
        access = get_coordinator_access(username)
        
        if not access or access.pin != pin:
            return jsonify({'success': False, 'error': 'Invalid credentials or expired'}), 401
            
        return jsonify({
            'success': True,
            'message': 'Login successful',
            'access': access.to_dict()
        }), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@event_bp.route('/mark-attendance', methods=['POST'])
def mark_attendance():
    """
    Mark student attendance for event (Co-coordinator only)
    
    POST /api/events/mark-attendance
    Body: { "student_id": "...", "event_id": 1, "coordinator_username": "..." }
    """
    try:
        data = request.get_json()
        student_id = data.get('student_id')
        event_id = data.get('event_id')
        coord_username = data.get('coordinator_username')
        
        # Verify coordinator
        access = get_coordinator_access(coord_username)
        if not access or access.event_id != int(event_id):
            return jsonify({'success': False, 'error': 'Unauthorized coordinator'}), 401
            
        registration = get_registration_by_student_event(student_id, event_id)
        if not registration:
            return jsonify({'success': False, 'error': 'Registration not found'}), 404
            
        if registration.approval_status != 'approved':
             return jsonify({'success': False, 'error': 'Registration not approved'}), 400

        # Mark attendance
        registration.attendance_marked = True
        registration.attended_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        registration.marked_by = coord_username
        
        # Award Credit (This logic should trigger the attendance boost)
        # For now, we flag it. In a real DB, we'd trigger a stored procedure or service
        registration.credit_awarded = True
        
        return jsonify({
            'success': True, 
            'message': 'Attendance marked & Credit Awarded',
            'registration': registration.to_dict()
        }), 200
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@event_bp.route('/registrations/<int:event_id>', methods=['GET'])
def get_event_registrations(event_id):
    """Get all registrations for an event (HOD/Coordinator)"""
    try:
        regs = get_registrations_by_event(event_id)
        return jsonify({
            'success': True,
            'registrations': [r.to_dict() for r in regs]
        }), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@event_bp.route('/approve-registration', methods=['POST'])
def approve_registration():
    """
    Approve/Reject registration (HOD)
    
    POST /api/events/approve-registration
    Body: { "registration_id": 1, "status": "approved" }
    """
    try:
        data = request.get_json()
        reg_id = data.get('registration_id')
        status = data.get('status') # 'approved' or 'rejected'
        
        # In a real app, verify HOD session here
        
        from .models import get_registration_by_id
        reg = get_registration_by_id(reg_id)
        
        if not reg:
            return jsonify({'success': False, 'error': 'Registration not found'}), 404
            
        reg.approval_status = status
        
        return jsonify({
            'success': True,
            'message': f'Registration {status}',
            'registration': reg.to_dict()
        }), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@event_bp.route('/create-coordinator', methods=['POST'])
def create_coordinator():
    """
    Generate temp login for coordinator (HOD)
    
    POST /api/events/create-coordinator
    Body: { "event_id": 1, "username": "temp_user", "pin": "1234", "hours": 6 }
    """
    try:
        data = request.get_json()
        event_id = data.get('event_id')
        username = data.get('username')
        pin = data.get('pin')
        hours = data.get('hours', 6)
        
        expires_at = datetime.now() + timedelta(hours=int(hours))
        
        access = CoordinatorAccess(event_id, username, pin, expires_at)
        add_coordinator_access(access)
        
        return jsonify({
            'success': True,
            'access': access.to_dict()
        }), 201
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@event_bp.route('/bulk-approve', methods=['POST'])
def bulk_approve():
    """
    Bulk approve/reject registrations (HOD)
    
    POST /api/events/bulk-approve
    Body: { "registration_ids": [1, 2, 3], "status": "approved" }
    """
    try:
        data = request.get_json()
        reg_ids = data.get('registration_ids', [])
        status = data.get('status', 'approved')
        
        updated = []
        for reg_id in reg_ids:
            reg = get_registration_by_id(reg_id)
            if reg and reg.approval_status == 'pending':
                reg.approval_status = status
                if status == 'approved':
                    event = get_event_by_id(reg.event_id)
                    if event:
                        event.participants_count += 1
                updated.append(reg.to_dict())
        
        return jsonify({
            'success': True,
            'message': f'{len(updated)} registrations {status}',
            'updated': updated
        }), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@event_bp.route('/stats', methods=['GET'])
def event_stats():
    """Get aggregate event statistics"""
    try:
        stats = get_event_stats()
        return jsonify({'success': True, **stats}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@event_bp.route('/teacher/analytics', methods=['GET'])
def teacher_analytics():
    """
    Get teacher analytics data - class stats, risk intelligence, event impact.
    Uses simulated demo data combined with real event stats.
    """
    try:
        # Simulated student data for demo
        demo_students = [
            {'name': 'Rahul Varma', 'id': '24691A0501', 'attendance': 62.5, 'total': 80, 'attended': 50},
            {'name': 'Sneha Reddy', 'id': '24691A0512', 'attendance': 68.0, 'total': 80, 'attended': 54},
            {'name': 'Karthik R.', 'id': '24691A0545', 'attendance': 58.0, 'total': 80, 'attended': 46},
            {'name': 'Priya Sharma', 'id': '24691A0518', 'attendance': 82.5, 'total': 80, 'attended': 66},
            {'name': 'Arjun Nair', 'id': '24691A0533', 'attendance': 91.0, 'total': 80, 'attended': 73},
            {'name': 'Divya Patel', 'id': '24691A0507', 'attendance': 73.0, 'total': 80, 'attended': 58},
            {'name': 'Mohammed Ali', 'id': '24691A0541', 'attendance': 77.5, 'total': 80, 'attended': 62},
            {'name': 'Ananya Das', 'id': '24691A0550', 'attendance': 85.0, 'total': 80, 'attended': 68},
            {'name': 'Vikram Singh', 'id': '24691A0522', 'attendance': 64.0, 'total': 80, 'attended': 51},
            {'name': 'Lakshmi K.', 'id': '24691A0560', 'attendance': 88.5, 'total': 80, 'attended': 71},
            {'name': 'Ravi Teja', 'id': '24691A0515', 'attendance': 70.0, 'total': 80, 'attended': 56},
            {'name': 'Meera Joshi', 'id': '24691A0528', 'attendance': 79.0, 'total': 80, 'attended': 63},
        ]
        
        # Compute risk categorization
        for s in demo_students:
            pct = s['attendance']
            if pct < 65:
                s['risk'] = 'critical'
            elif pct < 75:
                s['risk'] = 'moderate'
            else:
                s['risk'] = 'safe'
            # Classes needed to reach 75%
            needed = 0
            att, tot = s['attended'], s['total']
            while (att / tot) * 100 < 75 and needed < 100:
                att += 1
                tot += 1
                needed += 1
            s['classes_needed'] = needed if s['attendance'] < 75 else 0
            # If attend next class
            s['if_attend'] = round(((s['attended'] + 1) / (s['total'] + 1)) * 100, 1)
            # If skip next class
            s['if_skip'] = round((s['attended'] / (s['total'] + 1)) * 100, 1)
        
        total_students = len(demo_students)
        avg_attendance = round(sum(s['attendance'] for s in demo_students) / total_students, 1)
        below_75 = sum(1 for s in demo_students if s['attendance'] < 75)
        critical = sum(1 for s in demo_students if s['attendance'] < 65)
        
        # Real event stats
        events = get_all_events()
        from .models import registrations_storage
        event_impact = []
        for ev in events:
            regs = [r for r in registrations_storage if r.event_id == ev.id]
            attended = sum(1 for r in regs if r.attendance_marked)
            credits_given = sum(1 for r in regs if r.credit_awarded)
            event_impact.append({
                'name': ev.name,
                'date': ev.event_date,
                'total_participants': len(regs),
                'attended': attended,
                'credits_given': credits_given,
                'credit_value': ev.credit_value,
                'students_saved': min(credits_given, below_75),
                'boost_pct': round(credits_given * ev.credit_value * 0.3, 1)
            })
        
        # Subject-wise data for charts
        subjects = [
            {'name': 'Data Structures', 'code': 'CS301', 'avg': 74},
            {'name': 'DBMS', 'code': 'CS302', 'avg': 78},
            {'name': 'OS', 'code': 'CS303', 'avg': 71},
            {'name': 'Computer Networks', 'code': 'CS304', 'avg': 80},
            {'name': 'Software Eng.', 'code': 'CS305', 'avg': 83},
            {'name': 'Maths III', 'code': 'MA301', 'avg': 69},
        ]
        
        # Weekly trend
        weekly_trend = [72, 74, 71, 76, 78, 75, 77, 79]
        
        return jsonify({
            'success': True,
            'overview': {
                'total_students': total_students,
                'avg_attendance': avg_attendance,
                'below_75': below_75,
                'critical': critical,
                'event_participation': get_event_stats()['total_attended']
            },
            'students': demo_students,
            'subjects': subjects,
            'weekly_trend': weekly_trend,
            'event_impact': event_impact
        }), 200
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500
