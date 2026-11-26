"""
Event Management System
For handling college events, registrations, and payments
"""

from .models import (
    Event, Registration, Payment, AuditLog, CoordinatorAccess,
    add_coordinator_access, get_coordinator_access,
    check_utr_exists, get_event_stats
)
from .event_routes import event_bp

__all__ = ['Event', 'Registration', 'Payment', 'AuditLog', 'CoordinatorAccess', 'event_bp',
           'check_utr_exists', 'get_event_stats']
