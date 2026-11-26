"""
Argument Management System
For student debates, discussions, and collaborative learning
"""

from .models import Argument, ArgumentVote
from .argument_manager import ArgumentManager
from .argument_routes import argument_bp

__all__ = ['Argument', 'ArgumentVote', 'ArgumentManager', 'argument_bp']
