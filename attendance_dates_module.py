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
    matched_key = next((k for k in store if k.upper() == uid.upper()), uid)
    if matched_key not in store or not isinstance(store[matched_key], dict):
        store[matched_key] = {
            'permissions': [],
            'absents': [],
            'presents': [],
            'sync_meta': {},
            'gems_subject_summary': {},
            'last_snapshot': {}
        }
    store[matched_key].setdefault('permissions', [])
    store[matched_key].setdefault('absents', [])
    store[matched_key].setdefault('presents', [])
    store[matched_key].setdefault('sync_meta', {})
    store[matched_key].setdefault('gems_subject_summary', {})
    store[matched_key].setdefault('last_snapshot', {})
    return store[matched_key]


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

    # Reconcile date-stamped records against cumulative GEMS attended/conducted totals
    all_absents_list = bucket.get('absents', [])
    all_perms_list = bucket.get('permissions', [])
    all_presents_list = bucket.get('presents', [])
    summary_map = bucket.get('gems_subject_summary', {}) or {}
    by_subject = {}
    total_att = 0
    total_cond = 0
    total_gems_missed = 0

    all_codes = set(summary_map.keys())
    for rec in all_absents_list + all_presents_list:
        c = str(rec.get('subject_code', '')).strip().upper()
        if c:
            all_codes.add(c)

    for code_upper in sorted(all_codes):
        meta = summary_map.get(code_upper, {})
        att = int(meta.get('attended', 0) or 0)
        cond = int(meta.get('conducted', 0) or 0)
        gems_missed = max(0, cond - att) if cond > 0 else 0
        s_abs = sum(1 for a in all_absents_list if str(a.get('subject_code', '')).strip().upper() == code_upper)
        s_perm = sum(1 for p in all_perms_list if _permission_applies_to_subject(p, code_upper))
        s_pres = sum(1 for pr in all_presents_list if str(pr.get('subject_code', '')).strip().upper() == code_upper)
        by_subject[code_upper] = {
            'subject_code': meta.get('subject_code', code_upper),
            'subject_name': meta.get('subject_name', ''),
            'attended': att,
            'conducted': cond,
            'percentage': float(meta.get('percentage', 0) or 0),
            'gems_missed_classes': gems_missed,
            'dated_absent_count': s_abs,
            'dated_permission_count': s_perm,
            'dated_present_count': s_pres,
            'undated_missed_count': max(0, gems_missed - s_abs)
        }
        if cond > 0:
            total_att += att
            total_cond += cond
            total_gems_missed += gems_missed

    subject_recon = by_subject.get(target_code.upper()) if filter_by_subject else None
    overall_recon = {
        'total_attended': total_att,
        'total_conducted': total_cond,
        'total_gems_missed': total_gems_missed,
        'total_dated_absents': len(all_absents_list),
        'total_dated_permissions': len(all_perms_list),
        'total_undated_missed': max(0, total_gems_missed - len(all_absents_list))
    }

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
        'timeline': timeline,
        'reconciliation': {
            'subject': subject_recon,
            'overall': overall_recon,
            'by_subject': by_subject
        },
        'sync_meta': dict(bucket.get('sync_meta') or {})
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
        'faculty': str(data.get('faculty') or '').strip(),
        'reason': str(data.get('reason') or 'Official Permission').strip(),
        'status': str(data.get('status') or 'approved').strip().lower(),
        'source': str(data.get('source') or 'manual').strip().lower(),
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


def merge_gems_date_records(user_id, absent_records, permission_records, present_records):
    """Merge GEMS-fetched absent, permission, and present records into user store and reconcile stale slots."""
    added_absents = 0
    added_permissions = 0
    added_presents = 0

    incoming_present_keys = {
        (r['date'], str(r.get('subject_code', '')).upper(), r.get('time', ''))
        for r in (present_records or [])
    }
    incoming_absent_keys = {
        (r['date'], str(r.get('subject_code', '')).upper(), r.get('time', ''))
        for r in (absent_records or [])
    }

    with _DATA_LOCK:
        store = _load_store()
        bucket = _get_user_bucket(store, user_id)

        # Reconcile when faculty updates an existing GEMS slot (e.g., A -> P or P -> A)
        if incoming_present_keys:
            bucket['absents'] = [
                a for a in bucket['absents']
                if not (
                    a.get('source') == 'gems'
                    and (a.get('date'), str(a.get('subject_code', '')).upper(), a.get('time', '')) in incoming_present_keys
                )
            ]
        if incoming_absent_keys:
            bucket['presents'] = [
                pr for pr in bucket['presents']
                if not (
                    pr.get('source') == 'gems'
                    and (pr.get('date'), str(pr.get('subject_code', '')).upper(), pr.get('time', '')) in incoming_absent_keys
                )
            ]

        # Remove snapshot placeholders if exact GEMS date-wise records arrive for same (date, code)
        incoming_day_codes = {
            (r['date'], str(r.get('subject_code', '')).upper())
            for r in (absent_records or []) + (present_records or [])
        }
        if incoming_day_codes:
            bucket['absents'] = [
                a for a in bucket['absents']
                if not (
                    a.get('source') == 'gems_snapshot'
                    and (a.get('date'), str(a.get('subject_code', '')).upper()) in incoming_day_codes
                )
            ]

        existing_abs_keys = {
            (a.get('date'), str(a.get('subject_code', '')).upper(), a.get('time', ''))
            for a in bucket['absents']
        }
        for rec in (absent_records or []):
            key = (rec['date'], str(rec.get('subject_code', '')).upper(), rec.get('time', ''))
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
        for rec in (permission_records or []):
            key = (rec['date'], str(rec.get('subject_code', '')).upper(), rec.get('hours', ''))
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
        for rec in (present_records or []):
            key = (rec['date'], str(rec.get('subject_code', '')).upper(), rec.get('time', ''))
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

    return added_absents, added_permissions, added_presents, payload


def record_gems_attendance_snapshot(user_id, attendance_list):
    """Store GEMS cumulative subject totals (attended/conducted) and auto-log exact dates when missed classes increase."""
    if not user_id or not attendance_list:
        return {'detected_absents': 0, 'total_gems_missed': 0}

    iso_today = datetime.now().strftime('%Y-%m-%d')
    now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    detected_absents = 0
    total_gems_missed = 0

    with _DATA_LOCK:
        store = _load_store()
        bucket = _get_user_bucket(store, user_id)
        summary_map = bucket['gems_subject_summary']
        last_snap = bucket['last_snapshot']

        existing_day_codes = {
            (a.get('date'), str(a.get('subject_code', '')).strip().upper())
            for a in bucket['absents']
        }

        for subj in (attendance_list or []):
            code = str(subj.get('code', '')).strip()
            if not code:
                continue
            code_upper = code.upper()
            name = str(subj.get('subjectName') or subj.get('name') or code).strip()
            try:
                att = int(subj.get('attended', 0))
                cond = int(subj.get('conducted', subj.get('total', 0)))
                pct = float(subj.get('percentage', 0))
            except (TypeError, ValueError):
                continue

            missed = max(0, cond - att)
            total_gems_missed += missed

            summary_map[code_upper] = {
                'subject_code': code,
                'subject_name': name,
                'attended': att,
                'conducted': cond,
                'percentage': round(pct, 2),
                'missed_classes': missed,
                'updated_at': now_str
            }

            prev = last_snap.get(code_upper)
            if prev and cond > int(prev.get('conducted', 0)):
                delta_c = cond - int(prev.get('conducted', 0))
                delta_a = max(0, att - int(prev.get('attended', 0)))
                delta_missed = max(0, delta_c - delta_a)
                if delta_missed > 0 and (iso_today, code_upper) not in existing_day_codes:
                    bucket['absents'].append({
                        'id': f"abs_{secrets.token_hex(4)}",
                        'date': iso_today,
                        'subject_code': code,
                        'subject_name': name,
                        'time': 'Detected on Sync',
                        'faculty': '',
                        'reason': f'GEMS attendance count dropped (+{delta_missed} missed class of {delta_c} held)',
                        'source': 'gems_snapshot',
                        'created_at': now_str
                    })
                    existing_day_codes.add((iso_today, code_upper))
                    detected_absents += 1

            last_snap[code_upper] = {
                'attended': att,
                'conducted': cond,
                'date': iso_today
            }

        bucket['absents'].sort(key=lambda x: x.get('date', ''), reverse=True)
        _save_store(store)

    return {'detected_absents': detected_absents, 'total_gems_missed': total_gems_missed}


def sync_todays_classes_from_gems(user_id, todays_classes):
    """Capture today's P, A, and OD/Permission statuses from GEMS todaysClasses directly into storage."""
    from gems_api_working import GemsAPIClient
    iso_today = datetime.now().strftime('%Y-%m-%d')
    abs_r, perm_r, pres_r = GemsAPIClient.extract_date_records(todays_classes or [], iso_today)
    _, _, _, payload = merge_gems_date_records(user_id, abs_r, perm_r, pres_r)
    return {
        'absent_count': payload['absent_count'],
        'permission_count': payload['permission_count'],
        'present_count': payload['present_count'],
        'covered_absent_count': payload['covered_absent_count']
    }


def analyze_today_classes_bunk(todays_classes_raw, attendance_list):
    """Build today's class advisory using real faculty statuses from GEMS dashboard.action."""
    from gems_api_working import GemsAPIClient

    today = datetime.now()
    day_name = today.strftime('%A')
    todays_classes = []

    for i, cls in enumerate(todays_classes_raw or [], 1):
        time_str = str(cls.get('time', '00:00:00')).strip()
        try:
            formatted_time = datetime.strptime(time_str, '%H:%M:%S').strftime('%I:%M %p')
        except ValueError:
            formatted_time = time_str

        raw_status = str(cls.get('status') or cls.get('gems_status') or 'NC').strip()
        todays_classes.append({
            'period': i,
            'time': formatted_time,
            'subject': cls.get('subjectName') or cls.get('subject') or 'Unknown',
            'code': str(cls.get('code') or 'UNKNOWN').strip(),
            'faculty': cls.get('facultyName') or cls.get('faculty') or 'Unknown',
            'room': cls.get('roomNo') or cls.get('room') or '',
            'gems_status': raw_status
        })

    if not todays_classes:
        return {
            'success': True,
            'day': day_name,
            'date': today.strftime('%d %B %Y'),
            'classes': [],
            'summary': {
                'total': 0,
                'can_bunk': 0,
                'must_attend': 0,
                'message': '🎉 No classes today! Enjoy your day off.'
            }
        }

    subject_lookup = {str(s.get('code', '')).strip().upper(): s for s in (attendance_list or [])}
    analyzed_classes = []
    can_bunk_count = 0
    must_attend_count = 0

    for cls in todays_classes:
        code_upper = cls['code'].upper()
        subject = subject_lookup.get(code_upper)
        raw_status = cls['gems_status'].upper()
        kind = GemsAPIClient.classify_gems_status(raw_status)

        if kind == 'present':
            attendance_status = 'present'
            status_text = 'Present'
        elif kind == 'absent':
            attendance_status = 'absent'
            status_text = 'Absent'
        elif kind == 'permission':
            attendance_status = 'permission'
            status_text = f'Permission ({raw_status})'
        else:
            attendance_status = 'not_updated'
            status_text = 'Not Updated'

        if not subject:
            analyzed_classes.append({
                **cls,
                'subject_name': cls['subject'],
                'recommendation': 'unknown',
                'can_bunk': False,
                'reason': 'Subject not found in attendance data',
                'emoji': 'ℹ️',
                'current_percent': 0,
                'after_bunk_percent': 0,
                'after_attend_percent': 0,
                'impact': 0,
                'current_stats': '0/0',
                'priority': 'high',
                'attendance_status': attendance_status,
                'status_text': status_text
            })
            continue

        current_attended = subject.get('attended', 0)
        current_total = subject.get('conducted', subject.get('total', 0))
        current_percent = subject.get('percentage', 0)

        after_bunk_total = current_total + 1
        after_bunk_percent = (current_attended / after_bunk_total) * 100 if after_bunk_total > 0 else 0
        after_attend_percent = ((current_attended + 1) / after_bunk_total) * 100 if after_bunk_total > 0 else 0
        impact = current_percent - after_bunk_percent

        if after_bunk_percent >= 75:
            recommendation = 'can_bunk'
            can_bunk = True
            reason = f'✅ Safe! After bunk: {after_bunk_percent:.1f}% (still above 75%)'
            emoji = '✅'
            can_bunk_count += 1
        elif current_percent >= 75 and after_bunk_percent >= 70:
            recommendation = 'risky'
            can_bunk = True
            reason = f'⚠️ Risky! After bunk: {after_bunk_percent:.1f}% (drops but recoverable)'
            emoji = '⚠️'
            can_bunk_count += 1
        else:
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
            'attendance_status': attendance_status,
            'status_text': status_text
        })

    if can_bunk_count == len(todays_classes):
        summary_message = f'🎉 Great day! You can safely bunk all {can_bunk_count} classes today.'
    elif must_attend_count == len(todays_classes):
        summary_message = f'📚 Important day! You must attend all {must_attend_count} classes.'
    else:
        summary_message = f'⚖️ Mixed day: Attend {must_attend_count}, can bunk {can_bunk_count} classes.'

    return {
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
    }


@dates_bp.route('/api/gems/sync-dates', methods=['POST'])
def sync_gems_dates():
    """Scan GEMS date-wise records and merge discovered absent, permission, and present dates."""
    if _gems_client_ref is None:
        return jsonify({'success': False, 'error': 'GEMS client not initialized'}), 500

    data = request.get_json() or {}
    username = str(data.get('username', '')).strip()
    password = str(data.get('password', '')).strip()
    user_id = str(data.get('user_id') or username or 'default_student').strip()
    start_date = data.get('start_date')
    end_date = data.get('end_date')
    mode = str(data.get('mode') or 'full').strip().lower()
    requested_days_back = int(data.get('days_back') or 180)

    if not username or not password:
        return jsonify({'success': False, 'error': 'GEMS username and password are required to sync date history'}), 400

    with _DATA_LOCK:
        store = _load_store()
        bucket = _get_user_bucket(store, user_id)
        sync_meta = bucket.get('sync_meta') or {}
        already_full_synced = bool(
            sync_meta.get('full_sem_synced')
            and int(sync_meta.get('days_with_schedule', 0) or 0) > 0
            and int(sync_meta.get('auth_errors', 0) or 0) == 0
        )

    # Incremental fast refresh: once full semester actually scanned schedule cleanly, auto mode checks recent 7 days
    if mode == 'auto' and already_full_synced and not start_date:
        days_back = 7
        is_incremental = True
    else:
        days_back = requested_days_back
        is_incremental = False

    scan_result = _gems_client_ref.scan_date_wise_attendance(
        username=username,
        password=password,
        start_date_str=start_date,
        end_date_str=end_date,
        days_back=days_back
    )

    if not scan_result.get('success'):
        return jsonify(scan_result), 400

    added_absents, added_permissions, added_presents, payload = merge_gems_date_records(
        user_id=user_id,
        absent_records=scan_result.get('absent_dates', []),
        permission_records=scan_result.get('permission_dates', []),
        present_records=scan_result.get('present_dates', [])
    )

    clean_scan = (
        int(scan_result.get('auth_errors', 0) or 0) == 0
        and int(scan_result.get('network_errors', 0) or 0) == 0
        and int(scan_result.get('days_with_schedule', 0) or 0) > 0
    )
    marked_full = already_full_synced or (
        clean_scan and (
            (not start_date and days_back >= 90)
            or (bool(start_date and end_date and scan_result.get('scanned_days', 0) >= 60))
        )
    )
    with _DATA_LOCK:
        store = _load_store()
        bucket = _get_user_bucket(store, user_id)
        bucket['sync_meta'] = {
            'full_sem_synced': marked_full,
            'last_synced_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'start_date': scan_result['start_date'],
            'end_date': scan_result['end_date'],
            'scanned_days': scan_result.get('scanned_days', 0),
            'days_with_schedule': scan_result.get('days_with_schedule', 0),
            'days_with_faculty_marks': scan_result.get('days_with_faculty_marks', 0),
            'raw_statuses_seen': scan_result.get('raw_statuses_seen', []),
            'auth_errors': scan_result.get('auth_errors', 0),
            'network_errors': scan_result.get('network_errors', 0),
            'api_note': scan_result.get('api_note', '')
        }
        _save_store(store)
        payload = _build_subject_dates_payload(bucket, '')

    return jsonify({
        'success': True,
        'incremental': is_incremental,
        'full_sem_synced': marked_full,
        'scanned_days': scan_result['scanned_days'],
        'days_with_schedule': scan_result.get('days_with_schedule', 0),
        'days_with_faculty_marks': scan_result.get('days_with_faculty_marks', 0),
        'raw_statuses_seen': scan_result.get('raw_statuses_seen', []),
        'auth_errors': scan_result.get('auth_errors', 0),
        'network_errors': scan_result.get('network_errors', 0),
        'api_note': scan_result.get('api_note', ''),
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


# ==================== FACULTY ENTRY & RECORD MANAGEMENT ====================

def _parse_student_ids(raw_ids):
    """Parse student IDs from a list or comma/newline/semicolon-separated string."""
    if isinstance(raw_ids, list):
        candidates = raw_ids
    else:
        candidates = str(raw_ids or '').replace('\n', ',').replace(';', ',').split(',')
    seen = set()
    result = []
    for item in candidates:
        sid = str(item or '').strip()
        if sid and sid.upper() not in seen:
            seen.add(sid.upper())
            result.append(sid)
    return result


@dates_bp.route('/api/faculty/records', methods=['GET'])
def list_faculty_records():
    """Return stored permission, absent, and present dates across students for faculty view/audit."""
    student_filter = request.args.get('student_id', '').strip().upper()
    subject_filter = request.args.get('subject_code', '').strip().upper()
    kind_filter = request.args.get('kind', '').strip().lower()

    records = []
    counts = {'permission': 0, 'absent': 0, 'present': 0}
    student_ids = []

    with _DATA_LOCK:
        store = _load_store()
        for uid, bucket in store.items():
            if not isinstance(bucket, dict):
                continue
            student_ids.append(uid)
            if student_filter and uid.upper() != student_filter:
                continue

            for p in bucket.get('permissions', []):
                if subject_filter and subject_filter != 'ALL' and not _permission_applies_to_subject(p, subject_filter):
                    continue
                counts['permission'] += 1
                if kind_filter and kind_filter not in ('all', 'permission'):
                    continue
                date_label = p.get('date', '')
                if p.get('end_date') and p.get('end_date') != p.get('date'):
                    date_label = f"{p.get('date')} to {p.get('end_date')}"
                records.append({
                    'id': p.get('id'),
                    'kind': 'permission',
                    'student_id': uid,
                    'date': p.get('date', ''),
                    'date_range': date_label,
                    'subject_code': 'ALL' if p.get('all_subjects') else p.get('subject_code', ''),
                    'subject_name': 'All Subjects (Full Day)' if p.get('all_subjects') else p.get('subject_name', ''),
                    'faculty': p.get('faculty', ''),
                    'detail': f"{p.get('permission_type', 'OD')} • {p.get('reason', '')}".strip(' •'),
                    'time': p.get('hours', 'Full Day'),
                    'status': p.get('status', 'approved'),
                    'source': p.get('source', 'faculty'),
                    'created_at': p.get('created_at', '')
                })

            for a in bucket.get('absents', []):
                code = str(a.get('subject_code', '')).upper()
                if subject_filter and subject_filter != 'ALL' and code != subject_filter:
                    continue
                counts['absent'] += 1
                if kind_filter and kind_filter not in ('all', 'absent'):
                    continue
                records.append({
                    'id': a.get('id'),
                    'kind': 'absent',
                    'student_id': uid,
                    'date': a.get('date', ''),
                    'date_range': a.get('date', ''),
                    'subject_code': a.get('subject_code', ''),
                    'subject_name': a.get('subject_name', ''),
                    'faculty': a.get('faculty', ''),
                    'detail': a.get('reason', 'Marked Absent by Faculty'),
                    'time': a.get('time', ''),
                    'status': 'absent',
                    'source': a.get('source', 'faculty'),
                    'created_at': a.get('created_at', '')
                })

            for pr in bucket.get('presents', []):
                code = str(pr.get('subject_code', '')).upper()
                if subject_filter and subject_filter != 'ALL' and code != subject_filter:
                    continue
                counts['present'] += 1
                if kind_filter and kind_filter not in ('all', 'present'):
                    continue
                records.append({
                    'id': pr.get('id'),
                    'kind': 'present',
                    'student_id': uid,
                    'date': pr.get('date', ''),
                    'date_range': pr.get('date', ''),
                    'subject_code': pr.get('subject_code', ''),
                    'subject_name': pr.get('subject_name', ''),
                    'faculty': pr.get('faculty', ''),
                    'detail': f"Marked Present by {pr.get('faculty') or 'Faculty'}",
                    'time': pr.get('time', ''),
                    'status': 'present',
                    'source': pr.get('source', 'faculty'),
                    'created_at': pr.get('created_at', '')
                })

    records.sort(key=lambda x: (x.get('date', ''), x.get('created_at', '')), reverse=True)
    return jsonify({
        'success': True,
        'records': records,
        'total': len(records),
        'counts': counts,
        'student_ids': sorted(student_ids)
    }), 200


@dates_bp.route('/api/faculty/records', methods=['POST'])
def create_faculty_records():
    """Faculty endpoint to store Permission, Absent, or Present dates for one or more students."""
    data = request.get_json() or {}
    student_ids = _parse_student_ids(data.get('student_ids') or data.get('student_id') or data.get('user_id'))
    record_type = str(data.get('record_type') or 'permission').strip().lower()
    date_str = str(data.get('date') or '').strip()
    end_date_str = str(data.get('end_date') or date_str).strip()
    all_subjects = bool(data.get('all_subjects', False))
    subject_code = str(data.get('subject_code') or '').strip()
    subject_name = str(data.get('subject_name') or '').strip()
    faculty_name = str(data.get('faculty_name') or data.get('faculty') or 'Faculty').strip()
    time_str = str(data.get('time') or data.get('hours') or '').strip()
    reason = str(data.get('reason') or '').strip()
    permission_type = str(data.get('permission_type') or 'On-Duty (OD)').strip()
    status = str(data.get('status') or 'approved').strip().lower()

    if not student_ids:
        return jsonify({'success': False, 'error': 'Please enter at least one Student Roll No / ID'}), 400
    if not date_str:
        return jsonify({'success': False, 'error': 'Date is required'}), 400
    if record_type not in ('permission', 'absent', 'present'):
        return jsonify({'success': False, 'error': 'Invalid record_type (must be permission, absent, or present)'}), 400

    if record_type == 'permission':
        if end_date_str < date_str:
            return jsonify({'success': False, 'error': 'End date cannot be before start date'}), 400
        if not all_subjects and (not subject_code or subject_code.upper() == 'ALL'):
            all_subjects = True
    else:
        if not subject_code or subject_code.upper() == 'ALL':
            return jsonify({'success': False, 'error': 'A specific subject code is required for absent or present records'}), 400

    created = []
    now_ts = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    with _DATA_LOCK:
        store = _load_store()
        for sid in student_ids:
            bucket = _get_user_bucket(store, sid)
            if record_type == 'permission':
                entry = {
                    'id': f"perm_{secrets.token_hex(4)}",
                    'date': date_str,
                    'end_date': end_date_str,
                    'all_subjects': all_subjects,
                    'subject_code': 'ALL' if all_subjects else subject_code,
                    'subject_name': 'All Subjects (Full Day)' if all_subjects else (subject_name or subject_code),
                    'permission_type': permission_type,
                    'hours': time_str or 'Full Day',
                    'faculty': faculty_name,
                    'reason': reason or f'{permission_type} granted by {faculty_name}',
                    'status': status,
                    'source': 'faculty',
                    'created_at': now_ts
                }
                bucket['permissions'].append(entry)
                bucket['permissions'].sort(key=lambda x: x.get('date', ''), reverse=True)
            elif record_type == 'absent':
                entry = {
                    'id': f"abs_{secrets.token_hex(4)}",
                    'date': date_str,
                    'subject_code': subject_code,
                    'subject_name': subject_name or subject_code,
                    'time': time_str,
                    'faculty': faculty_name,
                    'reason': reason or f'Marked Absent by {faculty_name}',
                    'source': 'faculty',
                    'created_at': now_ts
                }
                bucket['absents'].append(entry)
                bucket['absents'].sort(key=lambda x: x.get('date', ''), reverse=True)
            else:
                entry = {
                    'id': f"prs_{secrets.token_hex(4)}",
                    'date': date_str,
                    'subject_code': subject_code,
                    'subject_name': subject_name or subject_code,
                    'time': time_str,
                    'faculty': faculty_name,
                    'source': 'faculty',
                    'created_at': now_ts
                }
                bucket['presents'].append(entry)
                bucket['presents'].sort(key=lambda x: x.get('date', ''), reverse=True)
            created.append({'student_id': sid, 'record': entry})

        _save_store(store)

    return jsonify({
        'success': True,
        'created_count': len(created),
        'student_ids': student_ids,
        'records': created,
        'message': f"Saved {record_type} date for {len(student_ids)} student(s)"
    }), 201


@dates_bp.route('/api/faculty/records/<kind>/<rec_id>', methods=['DELETE'])
def delete_faculty_record(kind, rec_id):
    """Allow faculty to delete a stored permission, absent, or present record."""
    kind = kind.strip().lower()
    list_key = {'permission': 'permissions', 'absent': 'absents', 'present': 'presents'}.get(kind)
    if not list_key:
        return jsonify({'success': False, 'error': 'Invalid record kind'}), 400

    target_user = (request.args.get('user_id') or '').strip()

    with _DATA_LOCK:
        store = _load_store()
        deleted = False
        if target_user:
            bucket = _get_user_bucket(store, target_user)
            before = len(bucket[list_key])
            bucket[list_key] = [r for r in bucket[list_key] if r.get('id') != rec_id]
            deleted = len(bucket[list_key]) < before
        else:
            for bucket in store.values():
                if not isinstance(bucket, dict):
                    continue
                items = bucket.get(list_key, [])
                new_items = [r for r in items if r.get('id') != rec_id]
                if len(new_items) < len(items):
                    bucket[list_key] = new_items
                    deleted = True
                    break

        if not deleted:
            return jsonify({'success': False, 'error': 'Record not found'}), 404
        _save_store(store)

    return jsonify({'success': True, 'message': 'Record deleted'}), 200


@dates_bp.route('/api/faculty/analytics', methods=['GET'])
def get_faculty_analytics():
    """Return class analytics + live faculty-entered permission/absent/present counts."""
    with _DATA_LOCK:
        store = _load_store()
        perm_count = sum(len(b.get('permissions', [])) for b in store.values() if isinstance(b, dict))
        abs_count = sum(len(b.get('absents', [])) for b in store.values() if isinstance(b, dict))
        prs_count = sum(len(b.get('presents', [])) for b in store.values() if isinstance(b, dict))

    students = [
        {'id': '23691A0501', 'name': 'Aarav Sharma', 'attendance': 88.2, 'if_attend': 89.5, 'if_skip': 85.4, 'classes_needed': 0, 'risk': 'safe'},
        {'id': '23691A0502', 'name': 'Divya Reddy', 'attendance': 72.4, 'if_attend': 74.1, 'if_skip': 69.8, 'classes_needed': 4, 'risk': 'moderate'},
        {'id': '23691A0503', 'name': 'Karthikeya V', 'attendance': 61.8, 'if_attend': 63.9, 'if_skip': 59.1, 'classes_needed': 11, 'risk': 'critical'},
        {'id': '23691A0504', 'name': 'Sneha Patel', 'attendance': 79.5, 'if_attend': 80.9, 'if_skip': 77.2, 'classes_needed': 0, 'risk': 'safe'},
        {'id': '23691A0505', 'name': 'Rohit Kumar', 'attendance': 68.0, 'if_attend': 70.1, 'if_skip': 65.5, 'classes_needed': 7, 'risk': 'moderate'},
        {'id': 'DEMO_STUDENT', 'name': 'Demo Student (MITS CSE)', 'attendance': 79.0, 'if_attend': 79.6, 'if_skip': 78.3, 'classes_needed': 0, 'risk': 'safe'},
    ]
    below_75 = sum(1 for s in students if s['attendance'] < 75)
    critical = sum(1 for s in students if s['attendance'] < 65)
    avg_att = round(sum(s['attendance'] for s in students) / len(students), 1)

    return jsonify({
        'success': True,
        'overview': {
            'total_students': len(students),
            'avg_attendance': avg_att,
            'below_75': below_75,
            'critical': critical,
            'permissions_entered': perm_count,
            'absents_entered': abs_count,
            'presents_entered': prs_count,
        },
        'subjects': [
            {'code': '23CST101', 'name': 'Compiler Design', 'avg': 84},
            {'code': '23CST102', 'name': 'DBMS', 'avg': 74},
            {'code': '23CST103', 'name': 'Operating Systems', 'avg': 68},
            {'code': '23CST104', 'name': 'Computer Networks', 'avg': 85},
            {'code': '23CST105', 'name': 'Software Engg', 'avg': 80},
        ],
        'weekly_trend': [74.2, 76.0, 75.1, 77.8, 78.4, avg_att],
        'students': students
    }), 200
