#!/usr/bin/env python3
"""
Flask app with GEMS API integration - BUNK AI v2.0
Features: Weather, Holidays, XP System, Telugu AI Bunk Advisor, Faculty Rating, Argument System
"""

from flask import Flask, render_template, request, jsonify
import sys
import os
import requests
import random
from datetime import datetime, timedelta
from collections import defaultdict

# Import the working GEMS API client
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from gems_api_working import GemsAPIClient

# Import Argument System
from argument_system.argument_routes import argument_bp

app = Flask(__name__)

# Register Argument System Blueprint
app.register_blueprint(argument_bp)

# Create GEMS API client instance
gems_client = GemsAPIClient()

# OpenWeather API (you can get free key at openweathermap.org)
OPENWEATHER_API_KEY = "your_api_key_here"  # Get free at openweathermap.org
OPENWEATHER_BASE_URL = "https://api.openweathermap.org/data/2.5/weather"

# XP Storage (in production, use database)
user_xp_data = defaultdict(lambda: {"level": 1, "xp": 0, "streak": 0, "last_attendance": None})

@app.route('/')
def index():
    """Serve the luxury login page"""
    return render_template('luxury-login.html')

@app.route('/portal')
def portal():
    """Serve the luxury portal - Main UI"""
    return render_template('luxury-portal.html')

@app.route('/api/gems-scrape', methods=['POST'])
def api_gems_scrape():
    """
    API endpoint to scrape attendance using GEMS API
    Fast method (5-10 seconds) instead of Playwright (30-60 seconds)
    """
    try:
        data = request.get_json()
        username = data.get('username', '').strip()
        password = data.get('password', '').strip()
        
        if not username or not password:
            return jsonify({
                'success': False,
                'error': 'Username and password are required'
            }), 400
        
        print(f"\n{'='*70}")
        print(f"🔐 Login attempt for: {username}")
        print(f"{'='*70}")
        
        # Use the working GEMS API client
        result = gems_client.scrape_full_data(username, password)
        
        if result:
            # Enhance with AI features
            result = enhance_with_ai_features(result, username)
            print(f"✅ Login successful for {username}")
            return jsonify(result), 200
        else:
            print(f"❌ Login failed for {username}")
            return jsonify({
                'success': False,
                'error': 'Invalid credentials. Please check your username and password.\n\nCommon issues:\n• Wrong password\n• Caps Lock is ON\n• Extra spaces in username/password\n• Account locked (try GEMS app first)'
            }), 401
            
    except Exception as e:
        print(f"Error in API scrape: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'error': f'Server error: {str(e)}'
        }), 500

def enhance_with_ai_features(result, username):
    """Enhance attendance data with AI features: Weather, Holidays, XP, Bunk Advice"""
    
    # Get weather for Guntur (MITS location)
    weather = get_weather("Guntur")
    result['weather'] = weather
    
    # Check if today is a holiday
    holiday = check_holiday()
    result['holiday'] = holiday
    
    # Calculate XP and level
    xp_data = calculate_xp(username, result['overallAttendance']['percentage'])
    result['xp'] = xp_data
    
    # Generate AI bunk advice
    bunk_advice = generate_bunk_advice(
        result['overallAttendance']['percentage'],
        weather,
        holiday
    )
    result['ai_message'] = bunk_advice
    
    # Calculate safe bunks for each subject
    for subject in result['attendance']:
        subject['safe_bunks'] = calculate_safe_bunks(
            subject['attended'],
            subject['conducted']
        )
    
    return result

def get_weather(city="Guntur"):
    """Fetch current weather using OpenWeatherMap API"""
    try:
        # If no API key, return mock data
        if OPENWEATHER_API_KEY == "your_api_key_here":
            return {
                "condition": random.choice(["Sunny", "Cloudy", "Rainy", "Clear"]),
                "temp": random.randint(24, 35),
                "rain": random.randint(0, 100),
                "icon": "01d"
            }
        
        params = {
            "q": city,
            "appid": OPENWEATHER_API_KEY,
            "units": "metric"
        }
        
        response = requests.get(OPENWEATHER_BASE_URL, params=params, timeout=5)
        if response.status_code == 200:
            data = response.json()
            return {
                "condition": data['weather'][0]['main'],
                "temp": int(data['main']['temp']),
                "rain": int(data.get('rain', {}).get('1h', 0) * 100),  # Convert to percentage
                "icon": data['weather'][0]['icon']
            }
    except Exception as e:
        print(f"Weather API error: {e}")
    
    # Fallback to mock data
    return {
        "condition": "Sunny",
        "temp": 28,
        "rain": 0,
        "icon": "01d"
    }

def check_holiday():
    """Check if today is a holiday (2nd Saturday or national holiday)"""
    today = datetime.now()
    
    # Check for second Saturday
    if today.weekday() == 5:  # Saturday
        # Get week number of the month
        week_of_month = (today.day - 1) // 7 + 1
        if week_of_month == 2:
            return "Second Saturday"
    
    # National holidays (add more as needed)
    holidays = {
        (1, 26): "Republic Day",
        (8, 15): "Independence Day",
        (10, 2): "Gandhi Jayanti",
        (11, 1): "Diwali",  # Approximate
        (12, 25): "Christmas"
    }
    
    holiday_name = holidays.get((today.month, today.day))
    if holiday_name:
        return holiday_name
    
    # Check for Sunday
    if today.weekday() == 6:
        return "Sunday"
    
    return None

def calculate_safe_bunks(attended, total, threshold=75):
    """Calculate how many classes can be safely bunked"""
    if total == 0:
        return 0
    
    current_percentage = (attended / total) * 100
    
    if current_percentage < threshold:
        return 0  # Can't bunk any
    
    # Calculate safe bunks
    safe_bunks = 0
    temp_attended = attended
    temp_total = total
    
    while True:
        temp_total += 1
        new_percentage = (temp_attended / temp_total) * 100
        if new_percentage >= threshold:
            safe_bunks += 1
        else:
            break
    
    return safe_bunks

def predict_after_bunk(attended, total, planned_bunks):
    """Predict attendance percentage after bunking"""
    if total == 0:
        return 0.0
    
    new_total = total + planned_bunks
    return round((attended / new_total) * 100, 2)

def calculate_xp(username, attendance_percentage):
    """Calculate XP, level, and streak"""
    user_data = user_xp_data[username]
    
    # Base XP on attendance
    if attendance_percentage >= 90:
        user_data['xp'] = max(user_data['xp'], 500)
        user_data['level'] = 5
    elif attendance_percentage >= 80:
        user_data['xp'] = max(user_data['xp'], 300)
        user_data['level'] = 4
    elif attendance_percentage >= 75:
        user_data['xp'] = max(user_data['xp'], 200)
        user_data['level'] = 3
    elif attendance_percentage >= 65:
        user_data['xp'] = max(user_data['xp'], 100)
        user_data['level'] = 2
    else:
        user_data['level'] = 1
    
    # Mock streak (in production, track actual attendance days)
    user_data['streak'] = random.randint(0, 15)
    
    return {
        "level": user_data['level'],
        "xp": user_data['xp'],
        "streak": user_data['streak'],
        "next_level_xp": user_data['level'] * 100
    }

def generate_bunk_advice(attendance, weather, holiday):
    """Generate Telugu-style meme bunk advice"""
    
    # Holiday messages
    if holiday:
        messages = [
            f"🎉 {holiday} ra bro! College eh ledu, chill chesko!",
            f"😎 {holiday} - Govt holiday ante mana lucky day!",
            f"✨ {holiday} vachindi - Full relax mode ON!"
        ]
        return random.choice(messages)
    
    # Rainy weather
    if weather['rain'] > 60:
        messages = [
            "☔ Baarish vachindhi ra legend! Go sleep 😴",
            "🌧️ Heavy rain boss, bunk justified 100% 😂",
            "💦 Rainy day - Stay home, chai & pakoda time!"
        ]
        return random.choice(messages)
    
    # Low attendance - must attend
    if attendance < 70:
        messages = [
            "😭 Bro 70% kinda unnav! Compulsory attend cheyyi!",
            "💀 Danger zone ra! Detention loading... attend avvu!",
            "🚨 Alert! 70% kinda - Dean office ki pilavochu!"
        ]
        return random.choice(messages)
    
    # Medium attendance - be careful
    if attendance < 75:
        messages = [
            "😬 75% ki just below unnav - careful ga undu!",
            "⚠️ Edge lo unnav bro, oka class attend avvu safe ga!",
            "😅 73-74% range - play safe, bunk cheyyaku today!"
        ]
        return random.choice(messages)
    
    # Good attendance - can bunk carefully
    if attendance < 80:
        messages = [
            "😎 75%+ unnav, but madhyam ga undu - smart bunk okay!",
            "✅ Decent attendance bro, calculated risk theesuko!",
            "🎯 Safe zone lo unnav - one bunk okay, but careful!"
        ]
        return random.choice(messages)
    
    # Excellent attendance - free to bunk
    messages = [
        "🔥 80%+ attendance! Bro nuvvu legend! Safe ga bunk chesko!",
        "😂 Attendance devudu prasannam ga unnadu! Enjoy the day!",
        "⚡ Boss level attendance! One day rest emo theesuko!",
        "👑 King mode ON! 80%+ ante full freedom!"
    ]
    return random.choice(messages)

@app.route('/health')
def health():
    """Health check endpoint"""
    return jsonify({'status': 'healthy', 'method': 'GEMS API'}), 200

@app.route('/api/bunk-calc', methods=['POST'])
def bunk_calculator():
    """Calculate predicted attendance after bunking"""
    try:
        data = request.get_json()
        attended = data.get('attended')
        total = data.get('conducted')
        planned_bunks = data.get('planned_bunks', 1)
        
        predicted = predict_after_bunk(attended, total, planned_bunks)
        safe_bunks = calculate_safe_bunks(attended, total)
        
        return jsonify({
            'current': round((attended / total * 100), 2),
            'predicted': predicted,
            'safe_bunks': safe_bunks,
            'is_safe': predicted >= 75
        }), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/bunk-advice', methods=['POST'])
def bunk_advice():
    """Get AI bunk advice based on attendance and weather"""
    try:
        data = request.get_json()
        attendance = data.get('attendance', 75)
        city = data.get('city', 'Guntur')
        
        weather = get_weather(city)
        holiday = check_holiday()
        advice = generate_bunk_advice(attendance, weather, holiday)
        
        return jsonify({
            'message': advice,
            'weather': weather,
            'holiday': holiday
        }), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/xp-update', methods=['POST'])
def xp_update():
    """Update XP based on action"""
    try:
        data = request.get_json()
        username = data.get('username')
        action = data.get('action')  # 'attend', 'safe_bunk', 'unsafe_bunk'
        
        user_data = user_xp_data[username]
        
        if action == 'attend':
            user_data['xp'] += 10
            message = "Respect ✊ +10 XP"
        elif action == 'safe_bunk':
            user_data['xp'] += 5
            message = "Smart bunk bro 😎 +5 XP"
        elif action == 'unsafe_bunk':
            user_data['xp'] -= 10
            message = "Attendance devudu kopam padutadu 💀 -10 XP"
        else:
            message = "Unknown action"
        
        # Update level based on XP
        user_data['level'] = (user_data['xp'] // 50) + 1
        
        return jsonify({
            'xp': user_data['xp'],
            'level': user_data['level'],
            'streak': user_data['streak'],
            'message': message
        }), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 400

# ========================================
# 🎯 INTERACTIVE ATTENDANCE MARKING SYSTEM
# ========================================

# In-memory storage for user attendance modifications (use DB in production)
user_attendance_cache = defaultdict(lambda: defaultdict(dict))
attendance_history = defaultdict(list)

@app.route('/api/attendance/mark', methods=['POST'])
def mark_attendance():
    """
    Mark attendance for a specific class (Present/Absent)
    Implements optimistic UI pattern with instant calculations
    """
    try:
        data = request.get_json()
        user_id = data.get('user_id')
        subject_code = data.get('subject_code')
        date = data.get('date')
        status = data.get('status')  # 'present' or 'absent'
        
        if not all([user_id, subject_code, date, status]):
            return jsonify({
                'ok': False,
                'error': 'Missing required fields'
            }), 400
        
        # Check if already marked for this date
        cache_key = f"{subject_code}_{date}"
        if cache_key in user_attendance_cache[user_id]:
            return jsonify({
                'ok': False,
                'error': 'Already marked for this date',
                'conflict': True
            }), 409
        
        # Get current attendance data from cache or API
        if user_id not in user_attendance_cache or not user_attendance_cache[user_id]:
            return jsonify({
                'ok': False,
                'error': 'Please refresh attendance data first'
            }), 400
        
        # Find the subject in cache
        subject_cache = user_attendance_cache[user_id].get('subjects', {})
        if subject_code not in subject_cache:
            return jsonify({
                'ok': False,
                'error': 'Subject not found'
            }), 404
        
        # Update subject attendance
        subject = subject_cache[subject_code]
        subject['total'] += 1
        
        if status == 'present':
            subject['attended'] += 1
        
        subject['percentage'] = round((subject['attended'] / subject['total']) * 100, 2)
        
        # Recalculate overall attendance
        overall = recalc_overall_attendance(user_id)
        
        # Get weather and holiday for AI message
        weather = get_weather("Guntur")
        holiday = check_holiday()
        ai_message = generate_bunk_advice(overall['percentage'], weather, holiday)
        
        # Calculate subject-specific advice
        subject_advice = get_subject_specific_advice(subject)
        
        # Calculate impact score
        impact_score = calculate_impact_score(subject, overall)
        
        # Store in history for undo
        attendance_history[user_id].append({
            'timestamp': datetime.now().isoformat(),
            'subject_code': subject_code,
            'date': date,
            'status': status,
            'previous_state': {
                'attended': subject['attended'] - (1 if status == 'present' else 0),
                'total': subject['total'] - 1
            }
        })
        
        # Mark in cache
        user_attendance_cache[user_id][cache_key] = {
            'subject_code': subject_code,
            'date': date,
            'status': status,
            'timestamp': datetime.now().isoformat()
        }
        
        return jsonify({
            'ok': True,
            'subject': {
                'code': subject_code,
                'name': subject.get('name', subject_code),
                'attended': subject['attended'],
                'total': subject['total'],
                'percentage': subject['percentage'],
                'safe_bunks': calculate_safe_bunks(subject['attended'], subject['total']),
                'impact_score': impact_score,
                'advice': subject_advice
            },
            'overall': overall,
            'delta': calculate_delta(subject, status),
            'ai_message': ai_message,
            'weather': weather,
            'holiday': holiday,
            'timestamp': datetime.now().isoformat(),
            'can_undo': True,
            'undo_expires_in': 10  # seconds
        }), 200
        
    except Exception as e:
        print(f"Error marking attendance: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'ok': False,
            'error': str(e)
        }), 500

@app.route('/api/attendance/undo', methods=['POST'])
def undo_attendance():
    """Undo the last attendance marking"""
    try:
        data = request.get_json()
        user_id = data.get('user_id')
        
        if not user_id:
            return jsonify({'ok': False, 'error': 'User ID required'}), 400
        
        # Get last action from history
        if not attendance_history[user_id]:
            return jsonify({'ok': False, 'error': 'No action to undo'}), 400
        
        last_action = attendance_history[user_id].pop()
        
        # Check if expired (10 seconds)
        action_time = datetime.fromisoformat(last_action['timestamp'])
        if (datetime.now() - action_time).seconds > 10:
            return jsonify({
                'ok': False,
                'error': 'Undo expired (>10 seconds)'
            }), 400
        
        # Restore previous state
        subject_code = last_action['subject_code']
        subject_cache = user_attendance_cache[user_id].get('subjects', {})
        
        if subject_code in subject_cache:
            subject = subject_cache[subject_code]
            subject['attended'] = last_action['previous_state']['attended']
            subject['total'] = last_action['previous_state']['total']
            subject['percentage'] = round((subject['attended'] / subject['total']) * 100, 2)
        
        # Remove from cache
        cache_key = f"{last_action['subject_code']}_{last_action['date']}"
        if cache_key in user_attendance_cache[user_id]:
            del user_attendance_cache[user_id][cache_key]
        
        # Recalculate overall
        overall = recalc_overall_attendance(user_id)
        
        return jsonify({
            'ok': True,
            'message': 'Undo successful! Bro tappu tappindi 😅',
            'subject': {
                'code': subject_code,
                'attended': subject['attended'],
                'total': subject['total'],
                'percentage': subject['percentage']
            },
            'overall': overall
        }), 200
        
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500

@app.route('/api/attendance/simulate', methods=['POST'])
def simulate_bunks():
    """
    Simulate what-if scenarios for multiple bunks
    Returns predictions without modifying actual data
    """
    try:
        data = request.get_json()
        user_id = data.get('user_id')
        scenarios = data.get('scenarios', [])  # [{'subject_code': 'X', 'bunks': 2}, ...]
        
        if not user_id or not scenarios:
            return jsonify({'ok': False, 'error': 'Invalid request'}), 400
        
        subject_cache = user_attendance_cache[user_id].get('subjects', {})
        results = []
        
        for scenario in scenarios:
            subject_code = scenario['subject_code']
            bunks = scenario.get('bunks', 1)
            
            if subject_code not in subject_cache:
                continue
            
            subject = subject_cache[subject_code]
            current_percent = subject['percentage']
            
            # Simulate bunks
            new_total = subject['total'] + bunks
            new_percent = round((subject['attended'] / new_total) * 100, 2)
            
            delta = new_percent - current_percent
            is_safe = new_percent >= 75
            
            results.append({
                'subject_code': subject_code,
                'name': subject.get('name', subject_code),
                'current_percentage': current_percent,
                'predicted_percentage': new_percent,
                'delta': round(delta, 2),
                'bunks_planned': bunks,
                'is_safe': is_safe,
                'risk_level': 'safe' if is_safe else 'danger',
                'advice': get_simulation_advice(current_percent, new_percent, is_safe)
            })
        
        # Calculate overall impact
        total_attended = sum(s['attended'] for s in subject_cache.values())
        total_classes = sum(s['total'] for s in subject_cache.values())
        total_bunks = sum(s.get('bunks', 0) for s in scenarios)
        
        new_overall_total = total_classes + total_bunks
        new_overall_percent = round((total_attended / new_overall_total) * 100, 2)
        current_overall = round((total_attended / total_classes) * 100, 2)
        
        return jsonify({
            'ok': True,
            'simulations': results,
            'overall_impact': {
                'current': current_overall,
                'predicted': new_overall_percent,
                'delta': round(new_overall_percent - current_overall, 2),
                'total_bunks': total_bunks,
                'is_safe': new_overall_percent >= 75
            }
        }), 200
        
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500

@app.route('/api/attendance/cache', methods=['POST'])
def cache_attendance():
    """
    Cache attendance data for a user (called after initial scrape)
    This enables the marking system to work
    """
    try:
        data = request.get_json()
        user_id = data.get('user_id')
        attendance = data.get('attendance', [])
        
        if not user_id or not attendance:
            return jsonify({'ok': False, 'error': 'Invalid data'}), 400
        
        # Store subjects in cache
        subject_cache = {}
        for subject in attendance:
            subject_cache[subject['code']] = {
                'code': subject['code'],
                'name': subject.get('subjectName', subject.get('name', subject['code'])),
                'attended': subject['attended'],
                'total': subject['conducted'],
                'percentage': round((subject['attended'] / subject['conducted'] * 100), 2) if subject['conducted'] > 0 else 0
            }
        
        user_attendance_cache[user_id]['subjects'] = subject_cache
        
        return jsonify({
            'ok': True,
            'message': 'Attendance cached successfully',
            'subjects_count': len(subject_cache)
        }), 200
        
    except Exception as e:
        print(f"Cache error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'ok': False, 'error': str(e)}), 500

@app.route('/api/attendance/impact-scores', methods=['POST'])
def get_impact_scores():
    """Calculate impact scores for all subjects"""
    try:
        data = request.get_json()
        user_id = data.get('user_id')
        
        if not user_id:
            return jsonify({'ok': False, 'error': 'User ID required'}), 400
        
        subject_cache = user_attendance_cache[user_id].get('subjects', {})
        overall = recalc_overall_attendance(user_id)
        
        scores = []
        for code, subject in subject_cache.items():
            impact = calculate_impact_score(subject, overall)
            scores.append({
                'subject_code': code,
                'name': subject.get('name', code),
                'impact_score': impact,
                'percentage': subject['percentage'],
                'safe_bunks': calculate_safe_bunks(subject['attended'], subject['total'])
            })
        
        # Sort by impact score (highest first)
        scores.sort(key=lambda x: x['impact_score'], reverse=True)
        
        return jsonify({
            'ok': True,
            'impact_scores': scores,
            'highest_impact': scores[0] if scores else None
        }), 200
        
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500

# Helper functions

def recalc_overall_attendance(user_id):
    """Recalculate overall attendance from cached subjects using average of percentages method"""
    subject_cache = user_attendance_cache[user_id].get('subjects', {})
    
    if not subject_cache:
        return {
            'percentage': 0,
            'attended': 0,
            'total': 0,
            'percentage_no_tt': 0,
            'attended_no_tt': 0,
            'total_no_tt': 0
        }
    
    # Calculate overall WITH TT (including all subjects)
    # Method: Average of all subject percentages
    all_percentages = []
    total_attended = 0
    total_classes = 0
    
    for code, subject in subject_cache.items():
        subject_percent = (subject['attended'] / subject['total'] * 100) if subject['total'] > 0 else 0
        all_percentages.append(subject_percent)
        total_attended += subject['attended']
        total_classes += subject['total']
    
    overall_percent = round(sum(all_percentages) / len(all_percentages), 2) if all_percentages else 0
    
    # Calculate overall WITHOUT TT (excluding TT/Aptitude/Soft Skills)
    # Method: Average of non-TT subject percentages
    other_percentages = []
    total_attended_no_tt = 0
    total_classes_no_tt = 0
    
    for code, subject in subject_cache.items():
        if code.upper() not in ['TECHNICALTRAINING', 'APTITUDE', 'SOFTSKILLS']:
            subject_percent = (subject['attended'] / subject['total'] * 100) if subject['total'] > 0 else 0
            other_percentages.append(subject_percent)
            total_attended_no_tt += subject['attended']
            total_classes_no_tt += subject['total']
    
    overall_no_tt = round(sum(other_percentages) / len(other_percentages), 2) if other_percentages else 0
    
    return {
        'percentage': overall_percent,
        'attended': total_attended,
        'total': total_classes,
        'percentage_no_tt': overall_no_tt,
        'attended_no_tt': total_attended_no_tt,
        'total_no_tt': total_classes_no_tt
    }

def calculate_impact_score(subject, overall):
    """
    Calculate how much one class in this subject affects overall %
    Higher frequency subjects have higher impact
    """
    if overall['total'] == 0:
        return 0.0
    
    # Impact = (1 / total_overall_classes) * 100
    # Scaled by subject frequency
    base_impact = (1 / overall['total']) * 100
    frequency_factor = subject['total'] / overall['total']
    
    impact = base_impact * (1 + frequency_factor * 2)
    return round(impact, 3)

def calculate_delta(subject, status):
    """Calculate percentage delta from marking"""
    old_total = subject['total'] - 1
    old_attended = subject['attended'] - (1 if status == 'present' else 0)
    
    old_percent = (old_attended / old_total * 100) if old_total > 0 else 0
    new_percent = subject['percentage']
    
    return round(new_percent - old_percent, 2)

def get_subject_specific_advice(subject):
    """Get advice specific to subject's status"""
    percent = subject['percentage']
    safe_bunks = calculate_safe_bunks(subject['attended'], subject['total'])
    
    if percent >= 85:
        return f"🔥 Boss level! {safe_bunks} bunks safe ra"
    elif percent >= 75:
        return f"😎 Safe zone - {safe_bunks} bunks okay"
    elif percent >= 70:
        return "⚠️ Careful bro, edge lo unnav"
    else:
        return "😭 Danger! Compulsory attend"

def get_simulation_advice(current, predicted, is_safe):
    """Get advice for simulation"""
    if not is_safe:
        return "❌ Risky! Don't bunk - you'll drop below 75%"
    elif predicted >= 80:
        return "✅ Safe ra bro! Go ahead"
    elif predicted >= 75:
        return "😬 Just safe - think twice"
    else:
        return "🚨 Don't risk it!"

@app.route('/api/weekly-planner', methods=['POST'])
def weekly_planner():
    """
    Calculate weekly attendance plan
    Input: last_attendance_date, current attendance data
    Output: Weekly classes, how many to attend, how many can bunk
    """
    try:
        data = request.get_json()
        attendance_list = data.get('attendance', [])
        last_attendance_date = data.get('last_attendance_date')  # Format: "YYYY-MM-DD"
        target_percentage = data.get('target_percentage', 75)
        
        if not last_attendance_date:
            # Default to today if not provided
            last_attendance_date = datetime.now().strftime('%Y-%m-%d')
        
        # Parse the date
        last_date = datetime.strptime(last_attendance_date, '%Y-%m-%d')
        
        # Get current week (Monday to Friday)
        today = datetime.now()
        current_weekday = today.weekday()  # 0=Monday, 6=Sunday
        
        # Calculate week start (Monday) and end (Friday)
        week_start = today - timedelta(days=current_weekday)
        week_end = week_start + timedelta(days=4)  # Friday
        
        # Sample timetable (6 periods per day, Monday to Friday)
        # In production, this should come from GEMS API or database
        timetable = {
            'Monday': [
                {'period': 1, 'time': '09:00', 'subject': 'UHV', 'code': '23HUM101'},
                {'period': 2, 'time': '10:00', 'subject': 'DBMS', 'code': '23CST102'},
                {'period': 3, 'time': '11:00', 'subject': 'MAT108', 'code': '23MAT108'},
                {'period': 4, 'time': '12:00', 'subject': 'Python', 'code': '23CST601'},
                {'period': 5, 'time': '14:00', 'subject': 'CST101', 'code': '23CST101'},
                {'period': 6, 'time': '15:00', 'subject': 'TT', 'code': 'TECHNICALTRAINING'}
            ],
            'Tuesday': [
                {'period': 1, 'time': '09:00', 'subject': 'DBMS', 'code': '23CST102'},
                {'period': 2, 'time': '10:00', 'subject': 'CST103', 'code': '23CST103'},
                {'period': 3, 'time': '11:00', 'subject': 'Java Lab', 'code': '23CST201'},
                {'period': 4, 'time': '12:00', 'subject': 'Java Lab', 'code': '23CST201'},
                {'period': 5, 'time': '14:00', 'subject': 'MAT108', 'code': '23MAT108'},
                {'period': 6, 'time': '15:00', 'subject': 'HUM102', 'code': '23HUM102'}
            ],
            'Wednesday': [
                {'period': 1, 'time': '09:00', 'subject': 'Python', 'code': '23CST601'},
                {'period': 2, 'time': '10:00', 'subject': 'CST202', 'code': '23CST202'},
                {'period': 3, 'time': '11:00', 'subject': 'UHV', 'code': '23HUM101'},
                {'period': 4, 'time': '12:00', 'subject': 'DBMS', 'code': '23CST102'},
                {'period': 5, 'time': '14:00', 'subject': 'CST101', 'code': '23CST101'},
                {'period': 6, 'time': '15:00', 'subject': 'TT', 'code': 'TECHNICALTRAINING'}
            ],
            'Thursday': [
                {'period': 1, 'time': '09:00', 'subject': 'MAT108', 'code': '23MAT108'},
                {'period': 2, 'time': '10:00', 'subject': 'HUM102', 'code': '23HUM102'},
                {'period': 3, 'time': '11:00', 'subject': 'Python Lab', 'code': '23CST601'},
                {'period': 4, 'time': '12:00', 'subject': 'Python Lab', 'code': '23CST601'},
                {'period': 5, 'time': '14:00', 'subject': 'CST103', 'code': '23CST103'},
                {'period': 6, 'time': '15:00', 'subject': 'DBMS', 'code': '23CST102'}
            ],
            'Friday': [
                {'period': 1, 'time': '09:00', 'subject': 'CST202', 'code': '23CST202'},
                {'period': 2, 'time': '10:00', 'subject': 'CST101', 'code': '23CST101'},
                {'period': 3, 'time': '11:00', 'subject': 'UHV', 'code': '23HUM101'},
                {'period': 4, 'time': '12:00', 'subject': 'Python', 'code': '23CST601'},
                {'period': 5, 'time': '14:00', 'subject': 'HUM102', 'code': '23HUM102'},
                {'period': 6, 'time': '15:00', 'subject': 'TT', 'code': 'TECHNICALTRAINING'}
            ]
        }
        
        # Calculate classes remaining this week
        weekly_classes = []
        total_classes_this_week = 0
        classes_by_subject = defaultdict(int)
        
        days_of_week = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
        
        for day_name in days_of_week:
            day_date = week_start + timedelta(days=days_of_week.index(day_name))
            
            # Only include classes from last_attendance_date onwards
            if day_date < last_date:
                continue
            
            # Only include future or today's remaining classes
            for period in timetable.get(day_name, []):
                class_time = datetime.strptime(f"{day_date.strftime('%Y-%m-%d')} {period['time']}", '%Y-%m-%d %H:%M')
                
                if class_time >= last_date:
                    weekly_classes.append({
                        'day': day_name,
                        'date': day_date.strftime('%Y-%m-%d'),
                        'time': period['time'],
                        'period': period['period'],
                        'subject': period['subject'],
                        'code': period['code']
                    })
                    total_classes_this_week += 1
                    classes_by_subject[period['code']] += 1
        
        # Calculate attendance requirements for each subject
        attendance_plan = []
        total_must_attend = 0
        total_can_bunk = 0
        
        for subject in attendance_list:
            code = subject['code']
            current_attended = subject['attended']
            current_total = subject['conducted']
            current_percent = subject['percentage']
            
            # How many classes this week for this subject?
            classes_this_week = classes_by_subject.get(code, 0)
            
            if classes_this_week == 0:
                continue
            
            # Calculate: to reach target%, how many must attend?
            must_attend = 0
            new_total = current_total + classes_this_week
            
            # Find minimum classes to attend to reach target
            for attend in range(classes_this_week + 1):
                new_attended = current_attended + attend
                new_percent = (new_attended / new_total) * 100
                
                if new_percent >= target_percentage:
                    must_attend = attend
                    break
            else:
                # Even attending all won't reach target
                must_attend = classes_this_week
            
            can_bunk = classes_this_week - must_attend
            
            # Calculate what percentage will be if follow plan
            projected_attended = current_attended + must_attend
            projected_percent = (projected_attended / new_total) * 100
            
            attendance_plan.append({
                'subject': subject['subjectName'],
                'code': code,
                'current_percent': round(current_percent, 2),
                'current_stats': f"{current_attended}/{current_total}",
                'classes_this_week': classes_this_week,
                'must_attend': must_attend,
                'can_bunk': can_bunk,
                'projected_percent': round(projected_percent, 2),
                'projected_stats': f"{projected_attended}/{new_total}",
                'status': 'safe' if projected_percent >= target_percentage else 'danger'
            })
            
            total_must_attend += must_attend
            total_can_bunk += can_bunk
        
        # Overall summary
        summary = {
            'week_range': f"{week_start.strftime('%b %d')} - {week_end.strftime('%b %d, %Y')}",
            'total_classes': total_classes_this_week,
            'must_attend': total_must_attend,
            'can_bunk': total_can_bunk,
            'attendance_rate_needed': round((total_must_attend / total_classes_this_week * 100) if total_classes_this_week > 0 else 0, 1)
        }
        
        return jsonify({
            'success': True,
            'summary': summary,
            'weekly_classes': weekly_classes,
            'attendance_plan': sorted(attendance_plan, key=lambda x: x['must_attend'], reverse=True),
            'last_attendance_date': last_attendance_date
        })
        
    except Exception as e:
        print(f"Error in weekly planner: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/today-bunk-advisor', methods=['POST'])
def today_bunk_advisor():
    """
    Smart bunking advisor for TODAY's classes
    Shows which classes you CAN bunk and which you MUST attend
    Uses ACTUAL today's classes from GEMS API
    """
    try:
        data = request.get_json()
        attendance_list = data.get('attendance', [])
        todays_classes_raw = data.get('todaysClasses', [])
        
        # Get today's info
        today = datetime.now()
        day_name = today.strftime('%A')
        
        # Parse today's classes from GEMS API format
        # GEMS format: {subjectName, code, facultyName, attPercentage, time, roomNo, status}
        todays_classes = []
        for i, cls in enumerate(todays_classes_raw, 1):
            # Convert time from "HH:MM:SS" to "HH:MM AM/PM"
            time_str = cls.get('time', '00:00:00')
            try:
                time_obj = datetime.strptime(time_str, '%H:%M:%S')
                formatted_time = time_obj.strftime('%I:%M %p')
            except:
                formatted_time = time_str
            
            todays_classes.append({
                'period': i,
                'time': formatted_time,
                'subject': cls.get('subjectName', 'Unknown'),
                'code': cls.get('code', 'UNKNOWN'),
                'faculty': cls.get('facultyName', 'Unknown'),
                'room': cls.get('roomNo', ''),
                'gems_status': cls.get('status', 'NC')  # NC = Not Conducted/Not Updated
            })
        
        if not todays_classes:
            return jsonify({
                'success': True,
                'day': day_name,
                'classes': [],
                'summary': {
                    'total': 0,
                    'can_bunk': 0,
                    'must_attend': 0,
                    'message': '🎉 No classes today! Enjoy your day off.'
                }
            })
        
        # Create subject lookup
        subject_lookup = {s['code']: s for s in attendance_list}
        
        # Analyze each class
        analyzed_classes = []
        can_bunk_count = 0
        must_attend_count = 0
        
        for cls in todays_classes:
            code = cls['code']
            subject = subject_lookup.get(code)
            
            if not subject:
                # Subject not found in attendance (maybe new subject)
                # Use GEMS status for attendance status
                gems_status = cls.get('gems_status', 'NC').upper()
                # Handle both single letters (P/A/NC) and full words (Present/Absent)
                if gems_status == 'P' or gems_status == 'PRESENT':
                    attendance_status = 'present'
                    status_text = 'Present'
                elif gems_status == 'A' or gems_status == 'ABSENT':
                    attendance_status = 'absent'
                    status_text = 'Absent'
                else:  # NC or Not Conducted or empty
                    attendance_status = 'not_updated'
                    status_text = 'Not Updated'
                
                analyzed_classes.append({
                    **cls,
                    'recommendation': 'unknown',
                    'can_bunk': False,
                    'reason': 'Subject not found in attendance data',
                    'current_percent': 0,
                    'after_bunk_percent': 0,
                    'impact': 0,
                    'attendance_status': attendance_status,
                    'status_text': status_text
                })
                continue
            
            current_attended = subject['attended']
            current_total = subject['conducted']
            current_percent = subject['percentage']
            
            # Determine attendance status from GEMS status field
            # GEMS status can be: P/Present, A/Absent, NC/Not Conducted/empty
            gems_status = cls.get('gems_status', 'NC').upper()
            # Handle both single letters (P/A/NC) and full words (Present/Absent)
            if gems_status == 'P' or gems_status == 'PRESENT':
                attendance_status = 'present'
                status_text = 'Present'
            elif gems_status == 'A' or gems_status == 'ABSENT':
                attendance_status = 'absent'
                status_text = 'Absent'
            else:  # NC or Not Conducted or empty
                attendance_status = 'not_updated'
                status_text = 'Not Updated'
            
            # Calculate what happens if you BUNK this class
            after_bunk_attended = current_attended  # No change (you're absent)
            after_bunk_total = current_total + 1
            after_bunk_percent = (after_bunk_attended / after_bunk_total) * 100 if after_bunk_total > 0 else 0
            
            # Calculate what happens if you ATTEND this class
            after_attend_attended = current_attended + 1
            after_attend_total = current_total + 1
            after_attend_percent = (after_attend_attended / after_attend_total) * 100 if after_attend_total > 0 else 0
            
            # Impact calculation
            impact = current_percent - after_bunk_percent
            
            # Determine recommendation
            if after_bunk_percent >= 75:
                # Safe to bunk - still above 75%
                recommendation = 'can_bunk'
                can_bunk = True
                reason = f'✅ Safe! After bunk: {after_bunk_percent:.1f}% (still above 75%)'
                emoji = '✅'
                can_bunk_count += 1
            elif current_percent >= 75 and after_bunk_percent >= 70:
                # Risky but manageable
                recommendation = 'risky'
                can_bunk = True
                reason = f'⚠️ Risky! After bunk: {after_bunk_percent:.1f}% (drops but recoverable)'
                emoji = '⚠️'
                can_bunk_count += 1
            else:
                # Must attend - critical for 75%
                recommendation = 'must_attend'
                can_bunk = False
                reason = f'🚨 MUST ATTEND! After bunk: {after_bunk_percent:.1f}% (too low)'
                emoji = '🚨'
                must_attend_count += 1
            
            analyzed_classes.append({
                **cls,
                'subject_name': subject.get('subjectName', cls['subject']),
                'recommendation': recommendation,
                'can_bunk': can_bunk,
                'reason': reason,
                'emoji': emoji,
                'current_percent': round(current_percent, 1),
                'after_bunk_percent': round(after_bunk_percent, 1),
                'after_attend_percent': round(after_attend_percent, 1),
                'impact': round(impact, 2),
                'current_stats': f"{current_attended}/{current_total}",
                'priority': 'low' if can_bunk else 'high',
                'attendance_status': attendance_status,  # present, absent, not_updated
                'status_text': status_text  # For display
            })
        
        # Generate summary message
        if can_bunk_count == len(todays_classes):
            summary_message = f'🎉 Great day! You can safely bunk all {can_bunk_count} classes today.'
        elif must_attend_count == len(todays_classes):
            summary_message = f'📚 Important day! You must attend all {must_attend_count} classes.'
        else:
            summary_message = f'⚖️ Mixed day: Attend {must_attend_count}, can bunk {can_bunk_count} classes.'
        
        return jsonify({
            'success': True,
            'day': day_name,
            'date': today.strftime('%d %B %Y'),
            'classes': analyzed_classes,
            'summary': {
                'total': len(todays_classes),
                'can_bunk': can_bunk_count,
                'must_attend': must_attend_count,
                'message': summary_message
            }
        })
        
    except Exception as e:
        print(f"Error in today bunk advisor: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

# ==================== FACULTY RATING SYSTEM ====================

# In-memory storage for faculty ratings (in production, use a database)
faculty_ratings = []
next_rating_id = 1

# Faculty data structure
faculty_database = {}

@app.route('/api/faculty/get-from-attendance', methods=['POST'])
def get_faculty_from_attendance():
    """Extract faculty information from student's attendance data"""
    try:
        data = request.get_json()
        attendance = data.get('attendance', [])
        
        # Extract unique faculty from subjects
        faculty_list = []
        seen = set()
        
        for subject in attendance:
            subject_name = subject.get('subjectName', '')
            subject_code = subject.get('code', '')
            
            # Create a faculty entry (in real scenario, this would come from GEMS)
            # For now, we'll create placeholder faculty based on subject
            if subject_name and subject_code not in seen:
                faculty_list.append({
                    'id': subject_code,
                    'name': f'Faculty of {subject_name}',
                    'subject': subject_name,
                    'subject_code': subject_code,
                    'department': 'CST',  # Can be extracted from student data
                    'average_rating': 0,
                    'total_ratings': 0
                })
                seen.add(subject_code)
        
        # Calculate existing ratings for each faculty
        for faculty in faculty_list:
            faculty_ratings_list = [r for r in faculty_ratings if r['faculty_id'] == faculty['id']]
            if faculty_ratings_list:
                avg_rating = sum(r['rating'] for r in faculty_ratings_list) / len(faculty_ratings_list)
                faculty['average_rating'] = round(avg_rating, 1)
                faculty['total_ratings'] = len(faculty_ratings_list)
        
        return jsonify({
            'success': True,
            'faculty': faculty_list
        })
        
    except Exception as e:
        print(f"Error getting faculty from attendance: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/faculty/rate', methods=['POST'])
def rate_faculty():
    """Submit a rating for a faculty member"""
    global next_rating_id
    
    try:
        data = request.get_json()
        faculty_id = data.get('faculty_id')
        student_id = data.get('student_id')
        rating = data.get('rating')
        comment = data.get('comment', '')
        
        if not faculty_id or not student_id or not rating:
            return jsonify({
                'success': False,
                'error': 'Missing required fields'
            }), 400
        
        if rating < 1 or rating > 10:
            return jsonify({
                'success': False,
                'error': 'Rating must be between 1 and 10'
            }), 400
        
        # Check if student already rated this faculty
        existing_rating = next((r for r in faculty_ratings 
                               if r['faculty_id'] == faculty_id and r['student_id'] == student_id), None)
        
        if existing_rating:
            # Update existing rating
            existing_rating['rating'] = rating
            existing_rating['comment'] = comment
            existing_rating['timestamp'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            message = 'Rating updated successfully!'
        else:
            # Add new rating
            new_rating = {
                'id': next_rating_id,
                'faculty_id': faculty_id,
                'student_id': student_id,
                'rating': rating,
                'comment': comment,
                'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
            faculty_ratings.append(new_rating)
            next_rating_id += 1
            message = 'Rating submitted successfully!'
        
        return jsonify({
            'success': True,
            'message': message
        })
        
    except Exception as e:
        print(f"Error submitting rating: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/faculty/rankings', methods=['GET'])
def get_faculty_rankings():
    """Get ranked list of all faculty"""
    try:
        # Calculate ratings for all faculty
        faculty_stats = {}
        
        for rating in faculty_ratings:
            faculty_id = rating['faculty_id']
            if faculty_id not in faculty_stats:
                faculty_stats[faculty_id] = {
                    'ratings': [],
                    'total': 0,
                    'sum': 0
                }
            faculty_stats[faculty_id]['ratings'].append(rating)
            faculty_stats[faculty_id]['total'] += 1
            faculty_stats[faculty_id]['sum'] += rating['rating']
        
        # Build ranked list
        ranked_faculty = []
        for faculty_id, stats in faculty_stats.items():
            avg_rating = stats['sum'] / stats['total'] if stats['total'] > 0 else 0
            
            # Get faculty info (from database or create placeholder)
            faculty_info = faculty_database.get(faculty_id, {
                'id': faculty_id,
                'name': f'Faculty {faculty_id}',
                'subject': 'Unknown',
                'department': 'Unknown'
            })
            
            ranked_faculty.append({
                'faculty_id': faculty_id,
                'name': faculty_info.get('name', f'Faculty {faculty_id}'),
                'subject': faculty_info.get('subject', 'Unknown'),
                'department': faculty_info.get('department', 'Unknown'),
                'average_rating': round(avg_rating, 1),
                'total_ratings': stats['total']
            })
        
        # Sort by average rating (descending)
        ranked_faculty.sort(key=lambda x: x['average_rating'], reverse=True)
        
        return jsonify({
            'success': True,
            'rankings': ranked_faculty
        })
        
    except Exception as e:
        print(f"Error getting rankings: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/faculty/my-ratings', methods=['POST'])
def get_my_ratings():
    """Get all ratings submitted by a student"""
    try:
        data = request.get_json()
        student_id = data.get('student_id')
        
        if not student_id:
            return jsonify({
                'success': False,
                'error': 'Student ID required'
            }), 400
        
        # Get all ratings by this student
        my_ratings = [r for r in faculty_ratings if r['student_id'] == student_id]
        
        # Sort by timestamp (most recent first)
        my_ratings.sort(key=lambda x: x['timestamp'], reverse=True)
        
        return jsonify({
            'success': True,
            'ratings': my_ratings
        })
        
    except Exception as e:
        print(f"Error getting my ratings: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/faculty/reviews', methods=['POST'])
def get_faculty_reviews():
    """Get all reviews for a specific faculty"""
    try:
        data = request.get_json()
        faculty_id = data.get('faculty_id')
        
        if not faculty_id:
            return jsonify({
                'success': False,
                'error': 'Faculty ID required'
            }), 400
        
        # Get all ratings for this faculty
        reviews = [r for r in faculty_ratings if r['faculty_id'] == faculty_id]
        
        # Sort by timestamp (most recent first)
        reviews.sort(key=lambda x: x['timestamp'], reverse=True)
        
        # Calculate statistics
        if reviews:
            avg_rating = sum(r['rating'] for r in reviews) / len(reviews)
            rating_distribution = {i: 0 for i in range(1, 11)}
            for r in reviews:
                rating_distribution[r['rating']] += 1
        else:
            avg_rating = 0
            rating_distribution = {i: 0 for i in range(1, 11)}
        
        return jsonify({
            'success': True,
            'reviews': reviews,
            'stats': {
                'average_rating': round(avg_rating, 1),
                'total_reviews': len(reviews),
                'distribution': rating_distribution
            }
        })
        
    except Exception as e:
        print(f"Error getting reviews: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

# ==================== END FACULTY RATING SYSTEM ====================

if __name__ == '__main__':
    print("\n" + "=" * 70)
    print("🚀 Starting MITS Attendance Tracker with GEMS API")
    print("=" * 70)
    print("\n📍 Open in browser: http://localhost:5000")
    print("\n⚡ Using FAST GEMS API (5-10 seconds)")
    print("✅ No Playwright needed!")
    print("\n" + "=" * 70 + "\n")
    
    app.run(debug=True, host='0.0.0.0', port=5000)
