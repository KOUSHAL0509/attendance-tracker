"""
Database Models for Argument Management System
"""

from datetime import datetime
from typing import Dict, Any

# Using in-memory storage for now (upgrade to SQLAlchemy in production)
arguments_storage = []
votes_storage = []
next_argument_id = 1
next_vote_id = 1


class Argument:
    """Model for student arguments/debates"""
    
    def __init__(self, student_id: str, student_name: str, topic: str, 
                 stance: str, details: str, category: str = 'General'):
        global next_argument_id
        self.id = next_argument_id
        next_argument_id += 1
        
        self.student_id = student_id
        self.student_name = student_name
        self.topic = topic
        self.stance = stance  # 'For', 'Against', 'Neutral'
        self.details = details
        self.category = category  # 'Technical', 'Social', 'Academic', 'General'
        self.timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        self.status = 'active'  # 'active', 'closed', 'resolved'
        self.upvotes = 0
        self.downvotes = 0
        self.replies = []
        
    def to_dict(self) -> Dict[str, Any]:
        """Convert argument to dictionary"""
        return {
            'id': self.id,
            'student_id': self.student_id,
            'student_name': self.student_name,
            'topic': self.topic,
            'stance': self.stance,
            'details': self.details,
            'category': self.category,
            'timestamp': self.timestamp,
            'status': self.status,
            'upvotes': self.upvotes,
            'downvotes': self.downvotes,
            'score': self.upvotes - self.downvotes,
            'replies': self.replies,
            'reply_count': len(self.replies)
        }
    
    def add_reply(self, student_id: str, student_name: str, reply_text: str):
        """Add a reply to this argument"""
        reply = {
            'student_id': student_id,
            'student_name': student_name,
            'text': reply_text,
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        self.replies.append(reply)


class ArgumentVote:
    """Model for argument votes"""
    
    def __init__(self, argument_id: int, student_id: str, vote_type: str):
        global next_vote_id
        self.id = next_vote_id
        next_vote_id += 1
        
        self.argument_id = argument_id
        self.student_id = student_id
        self.vote_type = vote_type  # 'upvote' or 'downvote'
        self.timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert vote to dictionary"""
        return {
            'id': self.id,
            'argument_id': self.argument_id,
            'student_id': self.student_id,
            'vote_type': self.vote_type,
            'timestamp': self.timestamp
        }


# In-memory database functions
def get_all_arguments():
    """Get all arguments from storage"""
    return arguments_storage


def get_argument_by_id(argument_id: int):
    """Get specific argument by ID"""
    for arg in arguments_storage:
        if arg.id == argument_id:
            return arg
    return None


def add_argument(argument: Argument):
    """Add argument to storage"""
    arguments_storage.append(argument)
    return argument


def get_arguments_by_student(student_id: str):
    """Get all arguments by a specific student"""
    return [arg for arg in arguments_storage if arg.student_id == student_id]


def get_vote(argument_id: int, student_id: str):
    """Get existing vote by student for an argument"""
    for vote in votes_storage:
        if vote.argument_id == argument_id and vote.student_id == student_id:
            return vote
    return None


def add_vote(vote: ArgumentVote):
    """Add vote to storage"""
    votes_storage.append(vote)
    return vote


def remove_vote(argument_id: int, student_id: str):
    """Remove a vote"""
    global votes_storage
    votes_storage = [v for v in votes_storage 
                    if not (v.argument_id == argument_id and v.student_id == student_id)]


# For SQLAlchemy migration (future):
"""
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

class Argument(db.Model):
    __tablename__ = 'arguments'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.String(50), nullable=False)
    student_name = db.Column(db.String(100), nullable=False)
    topic = db.Column(db.String(255), nullable=False)
    stance = db.Column(db.String(50), nullable=False)
    details = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(50), default='General')
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(20), default='active')
    upvotes = db.Column(db.Integer, default=0)
    downvotes = db.Column(db.Integer, default=0)
    
    votes = db.relationship('ArgumentVote', backref='argument', lazy=True, cascade='all, delete-orphan')


class ArgumentVote(db.Model):
    __tablename__ = 'argument_votes'
    
    id = db.Column(db.Integer, primary_key=True)
    argument_id = db.Column(db.Integer, db.ForeignKey('arguments.id'), nullable=False)
    student_id = db.Column(db.String(50), nullable=False)
    vote_type = db.Column(db.String(20), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
"""
