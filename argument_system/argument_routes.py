"""
Flask Routes for Argument Management System
"""

from flask import Blueprint, request, jsonify
from .argument_manager import ArgumentManager

# Create Blueprint
argument_bp = Blueprint('argument', __name__, url_prefix='/api/arguments')

# Initialize manager
manager = ArgumentManager()


@argument_bp.route('/create', methods=['POST'])
def create_argument():
    """
    Create a new argument
    
    POST /api/arguments/create
    Body: {
        "student_id": "STUDENT_ID",
        "student_name": "Student Name",
        "topic": "Should AI replace teachers?",
        "stance": "Against",
        "details": "AI lacks emotional intelligence...",
        "category": "Technical"
    }
    """
    try:
        data = request.get_json()
        
        result = manager.create_argument(
            student_id=data.get('student_id'),
            student_name=data.get('student_name'),
            topic=data.get('topic'),
            stance=data.get('stance'),
            details=data.get('details'),
            category=data.get('category', 'General')
        )
        
        return jsonify(result), 200 if result['success'] else 400
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@argument_bp.route('/list', methods=['GET'])
def list_arguments():
    """
    Get all arguments with optional filtering
    
    GET /api/arguments/list?filter_by=category&filter_value=Technical
    """
    try:
        filter_by = request.args.get('filter_by')
        filter_value = request.args.get('filter_value')
        
        result = manager.get_all_arguments(filter_by, filter_value)
        
        return jsonify(result), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@argument_bp.route('/my-arguments', methods=['POST'])
def my_arguments():
    """
    Get all arguments by a specific student
    
    POST /api/arguments/my-arguments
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
                'error': 'student_id is required'
            }), 400
        
        result = manager.get_student_arguments(student_id)
        
        return jsonify(result), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@argument_bp.route('/vote', methods=['POST'])
def vote_argument():
    """
    Vote on an argument
    
    POST /api/arguments/vote
    Body: {
        "argument_id": 1,
        "student_id": "24691A28C9",
        "vote_type": "upvote"
    }
    """
    try:
        data = request.get_json()
        
        result = manager.vote_argument(
            argument_id=data.get('argument_id'),
            student_id=data.get('student_id'),
            vote_type=data.get('vote_type')
        )
        
        return jsonify(result), 200 if result['success'] else 400
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@argument_bp.route('/reply', methods=['POST'])
def reply_argument():
    """
    Add a reply to an argument
    
    POST /api/arguments/reply
    Body: {
        "argument_id": 1,
        "student_id": "STUDENT_ID",
        "student_name": "Student Name",
        "reply_text": "I disagree because..."
    }
    """
    try:
        data = request.get_json()
        
        result = manager.add_reply(
            argument_id=data.get('argument_id'),
            student_id=data.get('student_id'),
            student_name=data.get('student_name'),
            reply_text=data.get('reply_text')
        )
        
        return jsonify(result), 200 if result['success'] else 400
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@argument_bp.route('/update-status', methods=['POST'])
def update_status():
    """
    Update argument status
    
    POST /api/arguments/update-status
    Body: {
        "argument_id": 1,
        "status": "closed"
    }
    """
    try:
        data = request.get_json()
        
        result = manager.update_argument_status(
            argument_id=data.get('argument_id'),
            status=data.get('status')
        )
        
        return jsonify(result), 200 if result['success'] else 400
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@argument_bp.route('/statistics', methods=['GET'])
def statistics():
    """
    Get argument statistics
    
    GET /api/arguments/statistics
    """
    try:
        result = manager.get_statistics()
        
        return jsonify(result), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


# Health check
@argument_bp.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({
        'success': True,
        'message': 'Argument Management System is running'
    }), 200
