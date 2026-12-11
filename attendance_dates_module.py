"""
Permissions (with Dates) & Subject Absent Dates Module.
Provides file-backed storage and Flask Blueprint endpoints for tracking
permission dates and subject-wise absent dates, plus GEMS date-history sync.
"""

from flask import Blueprint, request, jsonify
from datetime import datetime, timedelta
import json
import os
import secrets
import threading

dates_bp = Blueprint('attendance_dates', __name__)

_DATA_LOCK = threading.Lock()
_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_DATA_FILE = os.path.join(_BASE_DIR, 'data', 'attendance_dates.json')
_gems_client_ref = None


def init_dates_module(gems_client):
    """Attach the shared GemsAPIClient instance for date-wise GEMS syncing."""
    global _gems_client_ref
    _gems_client_ref = gems_client


def _normalize_user_id(user_id):
    uid = str(user_id or 'default_student').strip()
    return uid if uid else 'default_student'


def _load_store():
    if not os.path.exists(_DATA_FILE):
        return {}
    try:
        with open(_DATA_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_store(store):
    os.makedirs(os.path.dirname(_DATA_FILE), exist_ok=True)
    with open(_DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(store, f, indent=2)


def _get_user_bucket(store, user_id):
    uid = _normalize_user_id(user_id)
    if uid not in store or not isinstance(store[uid], dict):
        store[uid] = {'permissions': [], 'absents': [], 'presents': []}
    store[uid].setdefault('permissions', [])
    store[uid].setdefault('absents', [])
    store[uid].setdefault('presents', [])
    return store[uid]


def _permission_applies_to_subject(perm, subject_code):
    if not subject_code or subject_code.upper() == 'ALL':
        return True
    target = subject_code.strip().upper()
    if perm.get('all_subjects'):
        return True
    p_code = str(perm.get('subject_code', '')).strip().upper()
    if p_code in ('', 'ALL') and perm.get('all_subjects'):
        return True
    if p_code == target:
        return True
    codes = [str(c).strip().upper() for c in perm.get('subject_codes', [])]
    return target in codes


def _date_in_permission_range(target_date, perm):
    start_d = str(perm.get('date', '')).strip()
    end_d = str(perm.get('end_date') or start_d).strip()
    if not start_d or not target_date:
        return False
    return start_d <= target_date <= end_d


def record_absent_date(user_id, subject_code, subject_name, date_str, time_str='', reason='Marked Absent', source='manual', faculty=''):
    """Persist an absent date entry for a specific subject (used by manual logs & /api/attendance/mark)."""
    with _DATA_LOCK:
        store = _load_store()
        bucket = _get_user_bucket(store, user_id)

        entry = {
            'id': f"abs_{secrets.token_hex(4)}",
            'date': str(date_str).strip(),
            'subject_code': str(subject_code).strip(),
            'subject_name': str(subject_name or subject_code).strip(),
            'time': str(time_str or '').strip(),
            'faculty': str(faculty or '').strip(),
            'reason': str(reason or 'Marked Absent').strip(),
            'source': source,
            'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        bucket['absents'].append(entry)
        bucket['absents'].sort(key=lambda x: (x.get('date', ''), x.get('created_at', '')), reverse=True)
        _save_store(store)
        return entry


def record_present_date(user_id, subject_code, subject_name, date_str, time_str='', faculty='', source='manual'):
    """Persist a present date entry for a specific subject."""
    with _DATA_LOCK:
        store = _load_store()
        bucket = _get_user_bucket(store, user_id)

        entry = {
            'id': f"prs_{secrets.token_hex(4)}",
            'date': str(date_str).strip(),
            'subject_code': str(subject_code).strip(),
            'subject_name': str(subject_name or subject_code).strip(),
            'time': str(time_str or '').strip(),
            'faculty': str(faculty or '').strip(),
            'source': source,
            'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        bucket['presents'].append(entry)
        bucket['presents'].sort(key=lambda x: (x.get('date', ''), x.get('created_at', '')), reverse=True)
        _save_store(store)
        return entry


def remove_absent_date_by_key(user_id, subject_code, date_str):
    """Remove the most recent matching absent date record (used by /api/attendance/undo)."""
    with _DATA_LOCK:
        store = _load_store()
        bucket = _get_user_bucket(store, user_id)
        target_code = str(subject_code).strip().upper()
        target_date = str(date_str).strip()
        for idx, item in enumerate(bucket['absents']):
            if str(item.get('subject_code', '')).strip().upper() == target_code and item.get('date') == target_date:
                removed = bucket['absents'].pop(idx)
                _save_store(store)
                return removed
        return None


def remove_present_date_by_key(user_id, subject_code, date_str):
    """Remove the most recent matching present date record (used by /api/attendance/undo)."""
    with _DATA_LOCK:
        store = _load_store()
        bucket = _get_user_bucket(store, user_id)
        target_code = str(subject_code).strip().upper()
        target_date = str(date_str).strip()
        for idx, item in enumerate(bucket['presents']):
            if str(item.get('subject_code', '')).strip().upper() == target_code and item.get('date') == target_date:
                removed = bucket['presents'].pop(idx)
                _save_store(store)
                return removed
        return None


def _build_subject_dates_payload(bucket, subject_code=''):
    target_code = str(subject_code or '').strip()
    filter_by_subject = bool(target_code and target_code.upper() != 'ALL')

    if filter_by_subject:
        absents = [
            dict(a) for a in bucket['absents']
            if str(a.get('subject_code', '')).strip().upper() == target_code.upper()
        ]
        presents = [
            dict(pr) for pr in bucket.get('presents', [])
            if str(pr.get('subject_code', '')).strip().upper() == target_code.upper()
        ]
    else:
        absents = [dict(a) for a in bucket['absents']]
        presents = [dict(pr) for pr in bucket.get('presents', [])]

    permissions = [
        dict(p) for p in bucket['permissions']
        if _permission_applies_to_subject(p, target_code)
    ]

    # Mark absent records covered by an approved/matching permission on that date
    covered_count = 0
    for abs_rec in absents:
        abs_date = abs_rec.get('date', '')
        abs_code = abs_rec.get('subject_code', '')
        matching_perm = next(
            (
                p for p in bucket['permissions']
                if _date_in_permission_range(abs_date, p) and _permission_applies_to_subject(p, abs_code)
            ),
            None
        )
        if matching_perm:
            abs_rec['has_permission'] = True
            abs_rec['permission_info'] = {
                'id': matching_perm['id'],
                'permission_type': matching_perm.get('permission_type', 'Permission'),
                'reason': matching_perm.get('reason', ''),
                'status': matching_perm.get('status', 'approved')
            }
            covered_count += 1
        else:
            abs_rec['has_permission'] = False

    absents.sort(key=lambda x: x.get('date', ''), reverse=True)
    permissions.sort(key=lambda x: x.get('date', ''), reverse=True)
    presents.sort(key=lambda x: x.get('date', ''), reverse=True)

    faculty_name = ''
    for rec in absents + presents + permissions:
        if rec.get('faculty'):
            faculty_name = rec['faculty']
            break

    timeline = []
    for a in absents:
        timeline.append({
            'kind': 'absent',
            'date': a.get('date', ''),
            'subject_code': a.get('subject_code', ''),
            'subject_name': a.get('subject_name', ''),
            'faculty': a.get('faculty', ''),
            'title': f"Absent: {a.get('subject_name') or a.get('subject_code')}",
            'detail': a.get('reason', 'Marked Absent'),
            'time': a.get('time', ''),
            'has_permission': a.get('has_permission', False),
            'source': a.get('source', 'manual'),
            'id': a.get('id')
        })
    for p in permissions:
        date_label = p.get('date', '')
        if p.get('end_date') and p.get('end_date') != p.get('date'):
            date_label = f"{p.get('date')} to {p.get('end_date')}"
        timeline.append({
            'kind': 'permission',
            'date': p.get('date', ''),
            'date_range': date_label,
            'subject_code': 'ALL' if p.get('all_subjects') else p.get('subject_code', ''),
            'subject_name': 'All Subjects (Full Day)' if p.get('all_subjects') else p.get('subject_name', ''),
            'faculty': p.get('faculty', ''),
            'title': f"Permission ({p.get('permission_type', 'OD')})",
            'detail': p.get('reason', ''),
            'hours': p.get('hours', 'Full Day'),
            'status': p.get('status', 'approved'),
            'source': p.get('source', 'manual'),
            'id': p.get('id')
        })
    for pr in presents:
        timeline.append({
            'kind': 'present',
            'date': pr.get('date', ''),
            'subject_code': pr.get('subject_code', ''),
            'subject_name': pr.get('subject_name', ''),
            'faculty': pr.get('faculty', ''),
            'title': f"Present: {pr.get('subject_name') or pr.get('subject_code')}",
            'detail': f"Marked Present by {pr.get('faculty') or 'Faculty'}",
            'time': pr.get('time', ''),
            'source': pr.get('source', 'gems'),
            'id': pr.get('id')
        })

    timeline.sort(key=lambda x: x.get('date', ''), reverse=True)

    return {
        'subject_code': target_code or 'ALL',
        'faculty_name': faculty_name,
        'absent_dates': absents,
        'permission_dates': permissions,
        'present_dates': presents,
        'absent_count': len(absents),
        'permission_count': len(permissions),
        'present_count': len(presents),
        'covered_absent_count': covered_count,
        'timeline': timeline
    }


# ==================== PERMISSIONS MODULE ENDPOINTS ====================

@dates_bp.route('/api/permissions', methods=['GET'])
def list_permissions():
    """Get permission dates for a student, optionally filtered by specific subject."""
    user_id = request.args.get('user_id', 'default_student')
    subject_code = request.args.get('subject_code', '').strip()

    with _DATA_LOCK:
        store = _load_store()
        bucket = _get_user_bucket(store, user_id)
        items = [
            p for p in bucket['permissions']
            if _permission_applies_to_subject(p, subject_code)
        ]
        items.sort(key=lambda x: x.get('date', ''), reverse=True)

    return jsonify({
        'success': True,
        'permissions': items,
        'count': len(items)
    }), 200


@dates_bp.route('/api/permissions', methods=['POST'])
def add_permission():
    """Add a permission record with date(s) and optional specific subject."""
    data = request.get_json() or {}
    user_id = data.get('user_id', 'default_student')
    date_str = str(data.get('date', '')).strip()
    end_date_str = str(data.get('end_date') or date_str).strip()
    all_subjects = bool(data.get('all_subjects', False))
    subject_code = str(data.get('subject_code', '')).strip()
    subject_name = str(data.get('subject_name', '')).strip()

    if not date_str:
        return jsonify({'success': False, 'error': 'Permission date is required'}), 400
    if end_date_str < date_str:
        return jsonify({'success': False, 'error': 'End date cannot be before start date'}), 400
    if not all_subjects and not subject_code:
        all_subjects = True

    entry = {
        'id': f"perm_{secrets.token_hex(4)}",
        'date': date_str,
        'end_date': end_date_str,
        'all_subjects': all_subjects,
        'subject_code': 'ALL' if all_subjects else subject_code,
        'subject_name': 'All Subjects (Full Day)' if all_subjects else (subject_name or subject_code),
        'permission_type': str(data.get('permission_type') or 'On-Duty (OD)').strip(),
        'hours': str(data.get('hours') or 'Full Day').strip(),
        'reason': str(data.get('reason') or 'Official Permission').strip(),
        'status': str(data.get('status') or 'approved').strip().lower(),
        'source': 'manual',
        'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    }

    with _DATA_LOCK:
        store = _load_store()
        bucket = _get_user_bucket(store, user_id)
        bucket['permissions'].append(entry)
        bucket['permissions'].sort(key=lambda x: x.get('date', ''), reverse=True)
        _save_store(store)

    return jsonify({'success': True, 'permission': entry, 'message': 'Permission saved with date'}), 201


@dates_bp.route('/api/permissions/<perm_id>', methods=['PUT'])
def update_permission(perm_id):
    """Update a permission record (status, reason, type, or dates)."""
    data = request.get_json() or {}
    user_id = data.get('user_id', 'default_student')

    with _DATA_LOCK:
        store = _load_store()
        bucket = _get_user_bucket(store, user_id)
        target = next((p for p in bucket['permissions'] if p.get('id') == perm_id), None)
        if not target:
            return jsonify({'success': False, 'error': 'Permission record not found'}), 404

        for field in ('status', 'permission_type', 'reason', 'hours', 'date', 'end_date'):
            if field in data and data[field] is not None:
                target[field] = str(data[field]).strip()
        if 'all_subjects' in data:
            target['all_subjects'] = bool(data['all_subjects'])
        if 'subject_code' in data:
            target['subject_code'] = str(data['subject_code']).strip()
        if 'subject_name' in data:
            target['subject_name'] = str(data['subject_name']).strip()

        _save_store(store)

    return jsonify({'success': True, 'permission': target}), 200


@dates_bp.route('/api/permissions/<perm_id>', methods=['DELETE'])
def delete_permission(perm_id):
    """Delete a permission record."""
    user_id = request.args.get('user_id') or (request.get_json(silent=True) or {}).get('user_id', 'default_student')

    with _DATA_LOCK:
        store = _load_store()
        bucket = _get_user_bucket(store, user_id)
        before = len(bucket['permissions'])
        bucket['permissions'] = [p for p in bucket['permissions'] if p.get('id') != perm_id]
        if len(bucket['permissions']) == before:
            return jsonify({'success': False, 'error': 'Permission record not found'}), 404
        _save_store(store)

    return jsonify({'success': True, 'message': 'Permission deleted'}), 200


# ==================== SUBJECT ABSENT DATES MODULE ENDPOINTS ====================

@dates_bp.route('/api/absents', methods=['GET'])
def list_absents():
    """Get absent dates for a student, optionally filtered by specific subject."""
    user_id = request.args.get('user_id', 'default_student')
    subject_code = request.args.get('subject_code', '').strip()

    with _DATA_LOCK:
        store = _load_store()
        bucket = _get_user_bucket(store, user_id)
        payload = _build_subject_dates_payload(bucket, subject_code)

    return jsonify({
        'success': True,
        'absents': payload['absent_dates'],
        'count': payload['absent_count'],
        'covered_count': payload['covered_absent_count']
    }), 200


@dates_bp.route('/api/absents', methods=['POST'])
def add_absent():
    """Log an absent date for a specific subject."""
    data = request.get_json() or {}
    user_id = data.get('user_id', 'default_student')
    date_str = str(data.get('date', '')).strip()
    subject_code = str(data.get('subject_code', '')).strip()
    subject_name = str(data.get('subject_name', '')).strip()
    time_str = str(data.get('time', '')).strip()
    reason = str(data.get('reason') or 'Absent').strip()

    if not date_str or not subject_code:
        return jsonify({'success': False, 'error': 'Subject and date are required'}), 400

    entry = record_absent_date(
        user_id=user_id,
        subject_code=subject_code,
        subject_name=subject_name or subject_code,
        date_str=date_str,
        time_str=time_str,
        reason=reason,
        source='manual'
    )
    return jsonify({'success': True, 'absent': entry, 'message': 'Absent date logged'}), 201


@dates_bp.route('/api/absents/<abs_id>', methods=['DELETE'])
def delete_absent(abs_id):
    """Delete an absent date record."""
    user_id = request.args.get('user_id') or (request.get_json(silent=True) or {}).get('user_id', 'default_student')

    with _DATA_LOCK:
        store = _load_store()
        bucket = _get_user_bucket(store, user_id)
        before = len(bucket['absents'])
        bucket['absents'] = [a for a in bucket['absents'] if a.get('id') != abs_id]
        if len(bucket['absents']) == before:
            return jsonify({'success': False, 'error': 'Absent record not found'}), 404
        _save_store(store)

    return jsonify({'success': True, 'message': 'Absent date deleted'}), 200


# ==================== COMBINED SPECIFIC-SUBJECT DATES & GEMS SYNC ====================

@dates_bp.route('/api/subject-dates', methods=['GET'])
def get_subject_dates():
    """Get BOTH permission dates and absent dates for a specific subject (or all subjects)."""
    user_id = request.args.get('user_id', 'default_student')
    subject_code = request.args.get('subject_code', '').strip()

    with _DATA_LOCK:
        store = _load_store()
        bucket = _get_user_bucket(store, user_id)
        payload = _build_subject_dates_payload(bucket, subject_code)

    return jsonify({'success': True, **payload}), 200


@dates_bp.route('/api/gems/sync-dates', methods=['POST'])
def sync_gems_dates():
    """Scan GEMS date-wise records and merge discovered absent and permission dates."""
    if _gems_client_ref is None:
        return jsonify({'success': False, 'error': 'GEMS client not initialized'}), 500

    data = request.get_json() or {}
    username = str(data.get('username', '')).strip()
    password = str(data.get('password', '')).strip()
    user_id = str(data.get('user_id') or username or 'default_student').strip()
    start_date = data.get('start_date')
    end_date = data.get('end_date')
    days_back = int(data.get('days_back') or 30)

    if not username or not password:
        return jsonify({'success': False, 'error': 'GEMS username and password are required to sync date history'}), 400

    scan_result = _gems_client_ref.scan_date_wise_attendance(
        username=username,
        password=password,
        start_date_str=start_date,
        end_date_str=end_date,
        days_back=days_back
    )

    if not scan_result.get('success'):
        return jsonify(scan_result), 400

    added_absents = 0
    added_permissions = 0
    added_presents = 0

    with _DATA_LOCK:
        store = _load_store()
        bucket = _get_user_bucket(store, user_id)

        existing_abs_keys = {
            (a.get('date'), str(a.get('subject_code', '')).upper(), a.get('time', ''))
            for a in bucket['absents']
        }
        for rec in scan_result.get('absent_dates', []):
            key = (rec['date'], rec['subject_code'].upper(), rec.get('time', ''))
            if key not in existing_abs_keys:
                bucket['absents'].append({
                    'id': f"abs_{secrets.token_hex(4)}",
                    **rec,
                    'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                })
                existing_abs_keys.add(key)
                added_absents += 1

        existing_perm_keys = {
            (p.get('date'), str(p.get('subject_code', '')).upper(), p.get('hours', ''))
            for p in bucket['permissions']
        }
        for rec in scan_result.get('permission_dates', []):
            key = (rec['date'], rec['subject_code'].upper(), rec.get('hours', ''))
            if key not in existing_perm_keys:
                bucket['permissions'].append({
                    'id': f"perm_{secrets.token_hex(4)}",
                    **rec,
                    'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                })
                existing_perm_keys.add(key)
                added_permissions += 1

        existing_prs_keys = {
            (pr.get('date'), str(pr.get('subject_code', '')).upper(), pr.get('time', ''))
            for pr in bucket['presents']
        }
        for rec in scan_result.get('present_dates', []):
            key = (rec['date'], rec['subject_code'].upper(), rec.get('time', ''))
            if key not in existing_prs_keys:
                bucket['presents'].append({
                    'id': f"prs_{secrets.token_hex(4)}",
                    **rec,
                    'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                })
                existing_prs_keys.add(key)
                added_presents += 1

        bucket['absents'].sort(key=lambda x: x.get('date', ''), reverse=True)
        bucket['permissions'].sort(key=lambda x: x.get('date', ''), reverse=True)
        bucket['presents'].sort(key=lambda x: x.get('date', ''), reverse=True)
        _save_store(store)
        payload = _build_subject_dates_payload(bucket, '')

    return jsonify({
        'success': True,
        'scanned_days': scan_result['scanned_days'],
        'start_date': scan_result['start_date'],
        'end_date': scan_result['end_date'],
        'present_classes_found': scan_result.get('present_classes_found', len(scan_result.get('present_dates', []))),
        'newly_added_absents': added_absents,
        'newly_added_permissions': added_permissions,
        'newly_added_presents': added_presents,
        **payload
    }), 200


@dates_bp.route('/api/demo-data', methods=['GET'])
def get_demo_data():
    """Return instant demo student data and seed sample permission/absent/present dates so any visitor can explore easily."""
    demo_uid = 'DEMO_STUDENT'
    today = datetime.now().date()
    d_minus_1 = (today - timedelta(days=1)).strftime('%Y-%m-%d')
    d_minus_2 = (today - timedelta(days=2)).strftime('%Y-%m-%d')
    d_minus_4 = (today - timedelta(days=4)).strftime('%Y-%m-%d')
    d_minus_6 = (today - timedelta(days=6)).strftime('%Y-%m-%d')

    with _DATA_LOCK:
        store = _load_store()
        bucket = _get_user_bucket(store, demo_uid)
        if not bucket['absents'] and not bucket['permissions'] and not bucket['presents']:
            bucket['permissions'] = [
                {
                    'id': 'perm_demo_01',
                    'date': d_minus_2,
                    'end_date': d_minus_2,
                    'all_subjects': False,
                    'subject_code': '23CST102',
                    'subject_name': 'Database Management Systems',
                    'permission_type': 'On-Duty (OD)',
                    'hours': '10:15 AM - 12:15 PM',
                    'faculty': 'Prof. M. Anitha',
                    'reason': 'Smart India Hackathon Pitching OD',
                    'status': 'approved',
                    'source': 'demo',
                    'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                },
                {
                    'id': 'perm_demo_02',
                    'date': d_minus_6,
                    'end_date': d_minus_6,
                    'all_subjects': True,
                    'subject_code': 'ALL',
                    'subject_name': 'All Subjects (Full Day)',
                    'permission_type': 'Medical Leave',
                    'hours': 'Full Day',
                    'faculty': '',
                    'reason': 'Dental Checkup Permission',
                    'status': 'approved',
                    'source': 'demo',
                    'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                }
            ]
            bucket['absents'] = [
                {
                    'id': 'abs_demo_01',
                    'date': d_minus_2,
                    'subject_code': '23CST102',
                    'subject_name': 'Database Management Systems',
                    'time': '10:15 AM - 11:15 AM',
                    'faculty': 'Prof. M. Anitha',
                    'reason': 'Marked Absent by Faculty (Covered by Hackathon OD)',
                    'source': 'demo',
                    'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                },
                {
                    'id': 'abs_demo_02',
                    'date': d_minus_4,
                    'subject_code': '23CST103',
                    'subject_name': 'Operating Systems',
                    'time': '01:30 PM - 02:30 PM',
                    'faculty': 'Dr. R. Kiran',
                    'reason': 'Missed afternoon lecture',
                    'source': 'demo',
                    'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                }
            ]
            bucket['presents'] = [
                {
                    'id': 'prs_demo_01',
                    'date': d_minus_1,
                    'subject_code': '23CST101',
                    'subject_name': 'Compiler Design',
                    'time': '09:15 AM - 10:15 AM',
                    'faculty': 'Dr. K. Srinivas',
                    'source': 'demo',
                    'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                },
                {
                    'id': 'prs_demo_02',
                    'date': d_minus_1,
                    'subject_code': '23CST102',
                    'subject_name': 'Database Management Systems',
                    'time': '10:15 AM - 11:15 AM',
                    'faculty': 'Prof. M. Anitha',
                    'source': 'demo',
                    'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                },
                {
                    'id': 'prs_demo_03',
                    'date': d_minus_1,
                    'subject_code': '23CST103',
                    'subject_name': 'Operating Systems',
                    'time': '01:30 PM - 02:30 PM',
                    'faculty': 'Dr. R. Kiran',
                    'source': 'demo',
                    'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                }
            ]
            _save_store(store)

    demo_subjects = [
        {
            'code': '23CST101',
            'subjectName': 'Compiler Design',
            'name': 'Compiler Design',
            'attended': 31,
            'conducted': 36,
            'total': 36,
            'percentage': 86.11,
            'safe_bunks': 5,
            'facultyName': 'Dr. K. Srinivas'
        },
        {
            'code': '23CST102',
            'subjectName': 'Database Management Systems',
            'name': 'Database Management Systems',
            'attended': 26,
            'conducted': 35,
            'total': 35,
            'percentage': 74.29,
            'safe_bunks': 0,
            'facultyName': 'Prof. M. Anitha'
        },
        {
            'code': '23CST103',
            'subjectName': 'Operating Systems',
            'name': 'Operating Systems',
            'attended': 21,
            'conducted': 31,
            'total': 31,
            'percentage': 67.74,
            'safe_bunks': 0,
            'facultyName': 'Dr. R. Kiran'
        },
        {
            'code': '23CST104',
            'subjectName': 'Computer Networks',
            'name': 'Computer Networks',
            'attended': 29,
            'conducted': 34,
            'total': 34,
            'percentage': 85.29,
            'safe_bunks': 4,
            'facultyName': 'Dr. P. Lakshmi'
        },
        {
            'code': '23CST105',
            'subjectName': 'Software Engineering',
            'name': 'Software Engineering',
            'attended': 24,
            'conducted': 30,
            'total': 30,
            'percentage': 80.0,
            'safe_bunks': 2,
            'facultyName': 'Prof. S. Divya'
        }
    ]

    total_att = sum(s['attended'] for s in demo_subjects)
    total_cond = sum(s['conducted'] for s in demo_subjects)
    overall_pct = round((total_att / total_cond) * 100, 2) if total_cond else 0.0

    return jsonify({
        'success': True,
        'demo': True,
        'student': {
            'name': 'Demo Student (MITS CSE)',
            'usn': demo_uid,
            'branch': 'Computer Science & Engineering',
            'semester': 'V'
        },
        'attendance': demo_subjects,
        'overallAttendance': {
            'attended': total_att,
            'conducted': total_cond,
            'percentage': overall_pct
        },
        'overallWithTT': {
            'attended': total_att + 10,
            'conducted': total_cond + 12,
            'percentage': round(((total_att + 10) / (total_cond + 12)) * 100, 2)
        },
        'todaysClasses': [
            {
                'code': '23CST101',
                'subjectName': 'Compiler Design',
                'facultyName': 'Dr. K. Srinivas',
                'time': '09:15 AM - 10:15 AM',
                'status': 'P'
            },
            {
                'code': '23CST102',
                'subjectName': 'Database Management Systems',
                'facultyName': 'Prof. M. Anitha',
                'time': '10:15 AM - 11:15 AM',
                'status': 'A'
            },
            {
                'code': '23CST103',
                'subjectName': 'Operating Systems',
                'facultyName': 'Dr. R. Kiran',
                'time': '01:30 PM - 02:30 PM',
                'status': 'NC'
            },
            {
                'code': '23CST104',
                'subjectName': 'Computer Networks',
                'facultyName': 'Dr. P. Lakshmi',
                'time': '02:30 PM - 03:30 PM',
                'status': 'NC'
            }
        ],
        'weather': {
            'condition': 'Sunny',
            'temp': 29,
            'rain': 10,
            'icon': '01d'
        },
        'holiday': None,
        'ai_message': 'Demo Mode active! Tap any subject card to inspect its Permission, Absent & Faculty Present dates.'
    }), 200
