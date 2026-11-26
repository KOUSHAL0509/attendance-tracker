"""
Argument Manager - Business Logic for Argument Management System
"""

from typing import List, Dict, Any, Optional
from .models import (
    Argument, ArgumentVote, 
    get_all_arguments, get_argument_by_id, add_argument,
    get_arguments_by_student, get_vote, add_vote, remove_vote
)


class ArgumentManager:
    """Manages all argument operations"""
    
    def __init__(self):
        pass
    
    def create_argument(self, student_id: str, student_name: str, 
                       topic: str, stance: str, details: str, 
                       category: str = 'General') -> Dict[str, Any]:
        """
        Create a new argument
        
        Args:
            student_id: Student's ID/USN
            student_name: Student's name
            topic: Debate topic
            stance: 'For', 'Against', or 'Neutral'
            details: Detailed argument text
            category: Category of debate
            
        Returns:
            Dictionary with success status and argument data
        """
        try:
            # Validate inputs
            if not all([student_id, student_name, topic, stance, details]):
                return {
                    'success': False,
                    'error': 'All fields are required'
                }
            
            if stance not in ['For', 'Against', 'Neutral']:
                return {
                    'success': False,
                    'error': 'Invalid stance. Must be For, Against, or Neutral'
                }
            
            # Create argument
            argument = Argument(
                student_id=student_id,
                student_name=student_name,
                topic=topic,
                stance=stance,
                details=details,
                category=category
            )
            
            # Save to storage
            add_argument(argument)
            
            return {
                'success': True,
                'message': 'Argument created successfully',
                'argument': argument.to_dict()
            }
            
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }
    
    def get_all_arguments(self, filter_by: Optional[str] = None, 
                         filter_value: Optional[str] = None) -> Dict[str, Any]:
        """
        Get all arguments with optional filtering
        
        Args:
            filter_by: Field to filter by ('category', 'status', 'stance')
            filter_value: Value to filter for
            
        Returns:
            Dictionary with arguments list
        """
        try:
            arguments = get_all_arguments()
            
            # Apply filters
            if filter_by and filter_value:
                if filter_by == 'category':
                    arguments = [a for a in arguments if a.category == filter_value]
                elif filter_by == 'status':
                    arguments = [a for a in arguments if a.status == filter_value]
                elif filter_by == 'stance':
                    arguments = [a for a in arguments if a.stance == filter_value]
            
            # Sort by score (upvotes - downvotes) and then by timestamp
            arguments.sort(key=lambda x: (x.upvotes - x.downvotes, x.timestamp), reverse=True)
            
            return {
                'success': True,
                'arguments': [arg.to_dict() for arg in arguments],
                'count': len(arguments)
            }
            
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }
    
    def get_student_arguments(self, student_id: str) -> Dict[str, Any]:
        """
        Get all arguments by a specific student
        
        Args:
            student_id: Student's ID/USN
            
        Returns:
            Dictionary with student's arguments
        """
        try:
            arguments = get_arguments_by_student(student_id)
            arguments.sort(key=lambda x: x.timestamp, reverse=True)
            
            return {
                'success': True,
                'arguments': [arg.to_dict() for arg in arguments],
                'count': len(arguments)
            }
            
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }
    
    def vote_argument(self, argument_id: int, student_id: str, 
                     vote_type: str) -> Dict[str, Any]:
        """
        Vote on an argument (upvote or downvote)
        
        Args:
            argument_id: ID of argument to vote on
            student_id: Student's ID/USN
            vote_type: 'upvote' or 'downvote'
            
        Returns:
            Dictionary with success status
        """
        try:
            # Validate vote type
            if vote_type not in ['upvote', 'downvote']:
                return {
                    'success': False,
                    'error': 'Invalid vote type. Must be upvote or downvote'
                }
            
            # Get argument
            argument = get_argument_by_id(argument_id)
            if not argument:
                return {
                    'success': False,
                    'error': 'Argument not found'
                }
            
            # Check if student already voted
            existing_vote = get_vote(argument_id, student_id)
            
            if existing_vote:
                # If same vote type, remove vote (toggle off)
                if existing_vote.vote_type == vote_type:
                    remove_vote(argument_id, student_id)
                    if vote_type == 'upvote':
                        argument.upvotes -= 1
                    else:
                        argument.downvotes -= 1
                    
                    return {
                        'success': True,
                        'message': 'Vote removed',
                        'action': 'removed',
                        'new_score': argument.upvotes - argument.downvotes
                    }
                else:
                    # Change vote type
                    remove_vote(argument_id, student_id)
                    if existing_vote.vote_type == 'upvote':
                        argument.upvotes -= 1
                        argument.downvotes += 1
                    else:
                        argument.downvotes -= 1
                        argument.upvotes += 1
                    
                    vote = ArgumentVote(argument_id, student_id, vote_type)
                    add_vote(vote)
                    
                    return {
                        'success': True,
                        'message': 'Vote changed',
                        'action': 'changed',
                        'new_score': argument.upvotes - argument.downvotes
                    }
            else:
                # New vote
                vote = ArgumentVote(argument_id, student_id, vote_type)
                add_vote(vote)
                
                if vote_type == 'upvote':
                    argument.upvotes += 1
                else:
                    argument.downvotes += 1
                
                return {
                    'success': True,
                    'message': 'Vote recorded',
                    'action': 'added',
                    'new_score': argument.upvotes - argument.downvotes
                }
                
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }
    
    def add_reply(self, argument_id: int, student_id: str, 
                 student_name: str, reply_text: str) -> Dict[str, Any]:
        """
        Add a reply to an argument
        
        Args:
            argument_id: ID of argument to reply to
            student_id: Student's ID/USN
            student_name: Student's name
            reply_text: Reply content
            
        Returns:
            Dictionary with success status
        """
        try:
            argument = get_argument_by_id(argument_id)
            if not argument:
                return {
                    'success': False,
                    'error': 'Argument not found'
                }
            
            argument.add_reply(student_id, student_name, reply_text)
            
            return {
                'success': True,
                'message': 'Reply added successfully',
                'reply_count': len(argument.replies)
            }
            
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }
    
    def update_argument_status(self, argument_id: int, status: str) -> Dict[str, Any]:
        """
        Update argument status
        
        Args:
            argument_id: ID of argument to update
            status: New status ('active', 'closed', 'resolved')
            
        Returns:
            Dictionary with success status
        """
        try:
            if status not in ['active', 'closed', 'resolved']:
                return {
                    'success': False,
                    'error': 'Invalid status'
                }
            
            argument = get_argument_by_id(argument_id)
            if not argument:
                return {
                    'success': False,
                    'error': 'Argument not found'
                }
            
            argument.status = status
            
            return {
                'success': True,
                'message': f'Argument status updated to {status}'
            }
            
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        Get overall argument statistics
        
        Returns:
            Dictionary with statistics
        """
        try:
            arguments = get_all_arguments()
            
            total_arguments = len(arguments)
            active_arguments = len([a for a in arguments if a.status == 'active'])
            
            # Count by category
            category_counts = {}
            for arg in arguments:
                category_counts[arg.category] = category_counts.get(arg.category, 0) + 1
            
            # Count by stance
            stance_counts = {}
            for arg in arguments:
                stance_counts[arg.stance] = stance_counts.get(arg.stance, 0) + 1
            
            # Top arguments by score
            top_arguments = sorted(arguments, 
                                 key=lambda x: x.upvotes - x.downvotes, 
                                 reverse=True)[:5]
            
            return {
                'success': True,
                'statistics': {
                    'total_arguments': total_arguments,
                    'active_arguments': active_arguments,
                    'closed_arguments': len([a for a in arguments if a.status == 'closed']),
                    'resolved_arguments': len([a for a in arguments if a.status == 'resolved']),
                    'category_breakdown': category_counts,
                    'stance_breakdown': stance_counts,
                    'top_arguments': [arg.to_dict() for arg in top_arguments]
                }
            }
            
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }
