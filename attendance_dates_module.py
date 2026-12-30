"""
Permissions (with Dates) & Subject Absent Dates Module.
Provides file-backed storage and Flask Blueprint endpoints for tracking
permission dates and subject-wise absent dates, plus GEMS date-history sync.
"""

from flask import Blueprint, request, jsonify
from datetime import datetime, timedelta
import json
import os
import re
import secrets
import sqlite3
import threading
import zlib

dates_bp = Blueprint('attendance_dates', __name__)

_DATA_LOCK = threading.RLock()
_USER_LOCKS = [threading.RLock() for _ in range(64)]
_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_DATA_DIR = os.environ.get('DATA_DIR', '').strip() or os.path.join(_BASE_DIR, 'data')
_DATA_FILE = os.path.join(_DATA_DIR, 'attendance_dates.json')
_DB_FILE = os.path.join(_DATA_DIR, 'attendance_tracker.db')
_gems_client_ref = None
_PG_INIT_DONE = False
_PG_POOL = None
_PG_POOL_URL = ''
_PG_POOL_LOCK = threading.Lock()


def _get_database_url():
    url = os.environ.get('DATABASE_URL', '').strip()
    if url.lower().startswith('psql '):
        url = url[5:].strip()
    if (url.startswith("'") and url.endswith("'")) or (url.startswith('"') and url.endswith('"')):
        url = url[1:-1].strip()
    if url.startswith('postgres://'):
        url = 'postgresql://' + url[len('postgres://'):]
    return url


def _connect_pg_candidates(conn_fn, db_url):
    candidates = [db_url]
    stripped_cb = re.sub(r'([?&])channel_binding=[^&]*&?', r'\1', db_url).rstrip('?&')
    if stripped_cb != db_url:
        candidates.append(stripped_cb)
    if 'sslmode=' not in db_url and '.' in db_url.split('@')[-1].split('/')[0].split(':')[0]:
        sep = '&' if '?' in db_url else '?'
        candidates.insert(0, f"{db_url}{sep}sslmode=require")
    for cand in candidates:
        try:
            return conn_fn(cand, connect_timeout=8), cand
        except Exception:
            continue
    return None, None


def _get_pg_conn():
    """Return (conn, driver, from_pool) using ThreadedConnectionPool when available for high concurrency."""
    global _PG_POOL, _PG_POOL_URL, _PG_INIT_DONE
    db_url = _get_database_url()
    if not db_url:
        return None, None, False

    try:
        import psycopg
        pg_driver = 'psycopg3'
        conn, _ = _connect_pg_candidates(psycopg.connect, db_url)
        return conn, pg_driver, False
    except ImportError:
        pass

    try:
        import psycopg2
    except ImportError:
        return None, None, False

    pg_pool_mod = getattr(psycopg2, 'pool', None)
    if pg_pool_mod is not None and hasattr(pg_pool_mod, 'ThreadedConnectionPool'):
        with _PG_POOL_LOCK:
            if _PG_POOL is not None and _PG_POOL_URL != db_url:
                try:
                    _PG_POOL.closeall()
                except Exception:
                    pass
                _PG_POOL = None
                _PG_INIT_DONE = False
            if _PG_POOL is None:
                probe_conn, working_dsn = _connect_pg_candidates(psycopg2.connect, db_url)
                if probe_conn is None:
                    return None, None, False
                try:
                    probe_conn.close()
                except Exception:
                    pass
                try:
                    max_conns = max(4, min(int(os.environ.get('PG_POOL_MAX', '15') or 15), 40))
                    _PG_POOL = pg_pool_mod.ThreadedConnectionPool(1, max_conns, dsn=working_dsn, connect_timeout=8)
                    _PG_POOL_URL = db_url
                except Exception:
                    _PG_POOL = None
        if _PG_POOL is not None:
            try:
                conn = _PG_POOL.getconn()
                if getattr(conn, 'closed', 0):
                    _PG_POOL.putconn(conn, close=True)
                    conn = _PG_POOL.getconn()
                return conn, 'psycopg2', True
            except Exception:
                pass

    conn, _ = _connect_pg_candidates(psycopg2.connect, db_url)
    return conn, 'psycopg2', False


def _release_pg_conn(conn, from_pool=False, broken=False):
    if conn is None:
        return
    if from_pool and _PG_POOL is not None:
        try:
            _PG_POOL.putconn(conn, close=bool(broken or getattr(conn, 'closed', 0)))
            return
        except Exception:
            pass
    try:
        conn.close()
    except Exception:
        pass


def get_storage_info():
    """Describe active persistence backend so UI and diagnostics report durability honestly."""
    db_url = _get_database_url()
    if db_url:
        conn, driver, from_pool = _get_pg_conn()
        if conn is not None:
            _release_pg_conn(conn, from_pool=from_pool, broken=False)
            return {
                'backend': 'postgresql',
                'driver': driver,
                'pooled': from_pool,
                'persistent_across_deploys': True,
                'label': 'PostgreSQL Cloud DB (Permanent across redeploys & sleeps)'
            }
        return {
            'backend': 'ephemeral_sqlite',
            'persistent_across_deploys': False,
            'label': 'DATABASE_URL unreachable/driver missing — using local SQLite fallback'
        }
    if os.environ.get('DATA_DIR', '').strip():
        return {
            'backend': 'persistent_disk',
            'persistent_across_deploys': True,
            'label': f'Persistent Disk SQLite ({_DATA_DIR})'
        }
    return {
        'backend': 'ephemeral_sqlite',
        'persistent_across_deploys': False,
        'label': 'Container SQLite + Auto-Browser Backup (Add DATABASE_URL on Render for cloud DB)'
    }


def init_dates_module(gems_client):
    """Attach the shared GemsAPIClient instance for date-wise GEMS syncing and pre-warm DB pool."""
    global _gems_client_ref
    _gems_client_ref = gems_client
    if _get_database_url():
        def _warm_pool():
            try:
                conn, _, from_pool = _get_pg_conn()
                if conn is not None:
                    _ensure_pg_table(conn)
                    _release_pg_conn(conn, from_pool=from_pool, broken=False)
            except Exception:
                pass
        threading.Thread(target=_warm_pool, daemon=True, name='pg-pool-warmup').start()


def _normalize_user_id(user_id):
    uid = str(user_id or 'default_student').strip()
    return uid if uid else 'default_student'


def _get_user_lock(user_id):
    """Return a deterministic per-user RLock so unrelated users never block each other."""
    uid_norm = _normalize_user_id(user_id).upper().encode('utf-8')
    return _USER_LOCKS[zlib.crc32(uid_norm) % len(_USER_LOCKS)]


def _get_sqlite_conn():
    os.makedirs(os.path.dirname(_DB_FILE), exist_ok=True)
    conn = sqlite3.connect(_DB_FILE, timeout=15)
    conn.execute('PRAGMA journal_mode=WAL;')
    conn.execute('''
        CREATE TABLE IF NOT EXISTS user_date_stores (
            user_key TEXT PRIMARY KEY,
            payload TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    ''')
    return conn


def _load_json_fallback():
    if not os.path.exists(_DATA_FILE):
        return {}
    try:
        with open(_DATA_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _ensure_pg_table(conn):
    global _PG_INIT_DONE
    if not _PG_INIT_DONE:
        with conn.cursor() as cur:
            cur.execute('''
                CREATE TABLE IF NOT EXISTS user_date_stores (
                    user_key TEXT PRIMARY KEY,
                    payload TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            ''')
            cur.execute('''
                CREATE INDEX IF NOT EXISTS idx_user_date_stores_upper
                ON user_date_stores (UPPER(user_key))
            ''')
        conn.commit()
        _PG_INIT_DONE = True


class _TrackedStore(dict):
    """Dict subclass tracking modified user keys so concurrent workers never overwrite other users."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._dirty_keys = set()


def _load_sqlite_store():
    """Load persisted user date stores from SQLite (auto-migrating legacy JSON if needed)."""
    try:
        conn = _get_sqlite_conn()
        try:
            rows = conn.execute('SELECT user_key, payload FROM user_date_stores').fetchall()
            if not rows and os.path.exists(_DATA_FILE):
                legacy = _load_json_fallback()
                if legacy:
                    now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    for k, v in legacy.items():
                        if isinstance(v, dict):
                            conn.execute(
                                'INSERT OR REPLACE INTO user_date_stores (user_key, payload, updated_at) VALUES (?, ?, ?)',
                                (k, json.dumps(v), now_str)
                            )
                    conn.commit()
                    return _TrackedStore(legacy)
                return _TrackedStore()
            store = _TrackedStore()
            for user_key, payload_txt in rows:
                try:
                    parsed = json.loads(payload_txt)
                    if isinstance(parsed, dict):
                        store[user_key] = parsed
                except Exception:
                    continue
            return store
        finally:
            conn.close()
    except Exception:
        return _TrackedStore(_load_json_fallback())


def _load_store():
    """Load persisted user date stores from PostgreSQL (if configured) or SQLite/JSON."""
    pg_conn, _, from_pool = _get_pg_conn()
    if pg_conn is not None:
        broken = False
        try:
            _ensure_pg_table(pg_conn)
            with pg_conn.cursor() as cur:
                cur.execute('SELECT user_key, payload FROM user_date_stores')
                rows = cur.fetchall()
            if not rows:
                local_seed = _load_sqlite_store()
                if local_seed:
                    now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    with pg_conn.cursor() as cur:
                        for k, v in local_seed.items():
                            if isinstance(v, dict):
                                cur.execute(
                                    'INSERT INTO user_date_stores (user_key, payload, updated_at) '
                                    'VALUES (%s, %s, %s) ON CONFLICT (user_key) DO UPDATE SET '
                                    'payload = EXCLUDED.payload, updated_at = EXCLUDED.updated_at',
                                    (k, json.dumps(v), now_str)
                                )
                    pg_conn.commit()
                    return _TrackedStore(local_seed)
                return _TrackedStore()
            store = _TrackedStore()
            for user_key, payload_txt in rows:
                try:
                    parsed = json.loads(payload_txt)
                    if isinstance(parsed, dict):
                        store[user_key] = parsed
                except Exception:
                    continue
            return store
        except Exception:
            broken = True
        finally:
            _release_pg_conn(pg_conn, from_pool=from_pool, broken=broken)
    return _load_sqlite_store()


def _load_sqlite_user_row(uid):
    """Fetch a single student's bucket from local SQLite or legacy JSON fallback."""
    try:
        conn = _get_sqlite_conn()
        try:
            row = conn.execute(
                'SELECT user_key, payload FROM user_date_stores WHERE UPPER(user_key) = UPPER(?) LIMIT 1',
                (uid,)
            ).fetchone()
            if row:
                try:
                    parsed = json.loads(row[1])
                    if isinstance(parsed, dict):
                        return _TrackedStore({row[0]: parsed})
                except Exception:
                    return _TrackedStore()
            if os.path.exists(_DATA_FILE):
                legacy = _load_json_fallback()
                matched_key = next((k for k in legacy if k.upper() == uid.upper()), None)
                if matched_key and isinstance(legacy[matched_key], dict):
                    return _TrackedStore({matched_key: legacy[matched_key]})
            return _TrackedStore()
        finally:
            conn.close()
    except Exception:
        legacy = _load_json_fallback()
        matched_key = next((k for k in legacy if k.upper() == uid.upper()), None)
        if matched_key and isinstance(legacy[matched_key], dict):
            return _TrackedStore({matched_key: legacy[matched_key]})
        return _TrackedStore()


def _load_user_store(user_id):
    """O(1) single-user load from PostgreSQL (or SQLite/JSON) so hundreds of users never load each other's rows."""
    uid = _normalize_user_id(user_id)
    pg_conn, _, from_pool = _get_pg_conn()
    if pg_conn is not None:
        broken = False
        try:
            _ensure_pg_table(pg_conn)
            with pg_conn.cursor() as cur:
                cur.execute(
                    'SELECT user_key, payload FROM user_date_stores WHERE UPPER(user_key) = UPPER(%s) LIMIT 1',
                    (uid,)
                )
                row = cur.fetchone()
            if row:
                try:
                    parsed = json.loads(row[1])
                    if isinstance(parsed, dict):
                        return _TrackedStore({row[0]: parsed})
                except Exception:
                    return _TrackedStore()
            local_user = _load_sqlite_user_row(uid)
            if local_user:
                now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                with pg_conn.cursor() as cur:
                    for k, v in local_user.items():
                        cur.execute(
                            'INSERT INTO user_date_stores (user_key, payload, updated_at) '
                            'VALUES (%s, %s, %s) ON CONFLICT (user_key) DO UPDATE SET '
                            'payload = EXCLUDED.payload, updated_at = EXCLUDED.updated_at',
                            (k, json.dumps(v), now_str)
                        )
                pg_conn.commit()
                return _TrackedStore(local_user)
            return _TrackedStore()
        except Exception:
            broken = True
        finally:
            _release_pg_conn(pg_conn, from_pool=from_pool, broken=broken)
    return _load_sqlite_user_row(uid)


def _save_store(store):
    """Persist modified user buckets to PostgreSQL (or SQLite/JSON when Postgres is inactive)."""
    now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    dirty = getattr(store, '_dirty_keys', None)
    target_keys = [k for k in dirty if k in store] if dirty else list(store.keys())
    if not target_keys:
        return

    pg_conn, _, from_pool = _get_pg_conn()
    pg_wrote = False
    if pg_conn is not None:
        broken = False
        try:
            _ensure_pg_table(pg_conn)
            with pg_conn.cursor() as cur:
                for k in target_keys:
                    cur.execute(
                        'INSERT INTO user_date_stores (user_key, payload, updated_at) '
                        'VALUES (%s, %s, %s) ON CONFLICT (user_key) DO UPDATE SET '
                        'payload = EXCLUDED.payload, updated_at = EXCLUDED.updated_at',
                        (k, json.dumps(store[k]), now_str)
                    )
            pg_conn.commit()
            pg_wrote = True
        except Exception:
            broken = True
        finally:
            _release_pg_conn(pg_conn, from_pool=from_pool, broken=broken)
    if pg_wrote:
        return
    try:
        conn = _get_sqlite_conn()
        try:
            for k in target_keys:
                conn.execute(
                    'INSERT OR REPLACE INTO user_date_stores (user_key, payload, updated_at) VALUES (?, ?, ?)',
                    (k, json.dumps(store[k]), now_str)
                )
            conn.commit()
        finally:
            conn.close()
    except Exception:
        pass
    try:
        os.makedirs(os.path.dirname(_DATA_FILE), exist_ok=True)
        disk_store = _load_json_fallback()
        for k in target_keys:
            disk_store[k] = store[k]
        with open(_DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(disk_store, f, indent=2)
    except Exception:
        pass


def _get_user_bucket(store, user_id):
    uid = _normalize_user_id(user_id)
    matched_key = next((k for k in store if k.upper() == uid.upper()), uid)
    if isinstance(store, _TrackedStore):
        store._dirty_keys.add(matched_key)
    if matched_key not in store or not isinstance(store[matched_key], dict):
        store[matched_key] = {
            'permissions': [],
            'absents': [],
            'presents': [],
            'sync_meta': {},
            'gems_subject_summary': {},
            'last_snapshot': {},
            'timetable': {},
            'past_schedule': {}
        }
    store[matched_key].setdefault('permissions', [])
    store[matched_key].setdefault('absents', [])
    store[matched_key].setdefault('presents', [])
    store[matched_key].setdefault('sync_meta', {})
    store[matched_key].setdefault('gems_subject_summary', {})
    store[matched_key].setdefault('last_snapshot', {})
    store[matched_key].setdefault('timetable', {})
    store[matched_key].setdefault('past_schedule', {})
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
    with _get_user_lock(user_id):
        store = _load_user_store(user_id)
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
    with _get_user_lock(user_id):
        store = _load_user_store(user_id)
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
    with _get_user_lock(user_id):
        store = _load_user_store(user_id)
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
    with _get_user_lock(user_id):
        store = _load_user_store(user_id)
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
        'sync_meta': dict(bucket.get('sync_meta') or {}),
        'storage_info': get_storage_info()
    }


# ==================== PERMISSIONS MODULE ENDPOINTS ====================

@dates_bp.route('/api/permissions', methods=['GET'])
def list_permissions():
    """Get permission dates for a student, optionally filtered by specific subject."""
    user_id = request.args.get('user_id', 'default_student')
    subject_code = request.args.get('subject_code', '').strip()

    with _get_user_lock(user_id):
        store = _load_user_store(user_id)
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

    with _get_user_lock(user_id):
        store = _load_user_store(user_id)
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

    with _get_user_lock(user_id):
        store = _load_user_store(user_id)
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

    with _get_user_lock(user_id):
        store = _load_user_store(user_id)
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

    with _get_user_lock(user_id):
        store = _load_user_store(user_id)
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

    with _get_user_lock(user_id):
        store = _load_user_store(user_id)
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

    with _get_user_lock(user_id):
        store = _load_user_store(user_id)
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

    with _get_user_lock(user_id):
        store = _load_user_store(user_id)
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


def _normalize_time_key(time_str):
    """Normalize '09:00:00', '9:00 AM', '09:00' to canonical 24h 'HH:MM' for matching across endpoints."""
    raw = str(time_str or '').strip().upper()
    if not raw or raw in ('SCHEDULED PERIOD', 'DETECTED ON SYNC', 'FULL DAY', 'CLASS HOUR'):
        return ''
    for fmt in ('%H:%M:%S', '%H:%M', '%I:%M %p', '%I:%M:%S %p', '%I:%M%p'):
        try:
            return datetime.strptime(raw, fmt).strftime('%H:%M')
        except ValueError:
            continue
    return raw.lower()


def _find_scheduled_slots_for_window(bucket, subject_code_upper, after_date_str, up_to_date_str):
    """Find scheduled class slots for a subject between (after_date_str, up_to_date_str] newest-first."""
    slots = []
    try:
        start_dt = datetime.strptime(after_date_str, '%Y-%m-%d').date() + timedelta(days=1) if after_date_str else datetime.strptime(up_to_date_str, '%Y-%m-%d').date()
        end_dt = datetime.strptime(up_to_date_str, '%Y-%m-%d').date()
    except ValueError:
        return slots
    if start_dt > end_dt:
        start_dt = end_dt

    past_sched = bucket.get('past_schedule') or {}
    tt = bucket.get('timetable') or {}
    cur = end_dt
    while cur >= start_dt:
        if cur.weekday() != 6:
            iso_d = cur.strftime('%Y-%m-%d')
            day_name = cur.strftime('%A')
            day_items = past_sched.get(iso_d) or tt.get(day_name) or []
            for p in day_items:
                p_code = str(p.get('subject_code', '')).strip().upper()
                if p_code == subject_code_upper:
                    slots.append({
                        'date': iso_d,
                        'time': str(p.get('time', '')).strip(),
                        'faculty': str(p.get('faculty', '')).strip()
                    })
        cur -= timedelta(days=1)
    return slots


def record_gems_attendance_snapshot(user_id, attendance_list, timetable=None, todays_classes=None):
    """Store GEMS timetable + cumulative totals and auto-log exact dates from scheduled classes when missed count increases."""
    if not user_id or not attendance_list:
        return {'detected_absents': 0, 'total_gems_missed': 0}

    iso_today = datetime.now().strftime('%Y-%m-%d')
    now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    detected_absents = 0
    total_gems_missed = 0

    with _get_user_lock(user_id):
        store = _load_user_store(user_id)
        bucket = _get_user_bucket(store, user_id)
        if isinstance(timetable, dict) and timetable:
            bucket['timetable'] = timetable
        if todays_classes:
            today_slots = []
            for cls in todays_classes:
                c_code = str(cls.get('code') or cls.get('subjectCode') or '').strip()
                if c_code:
                    today_slots.append({
                        'subject_code': c_code,
                        'subject_name': str(cls.get('subjectName') or cls.get('subject') or c_code).strip(),
                        'time': str(cls.get('time') or cls.get('periodTime') or '').strip(),
                        'faculty': str(cls.get('facultyName') or cls.get('faculty') or '').strip(),
                        'status': str(cls.get('status') or cls.get('attStatus') or 'NC').strip().upper()
                    })
            if today_slots:
                bucket['past_schedule'][iso_today] = today_slots

        summary_map = bucket['gems_subject_summary']
        last_snap = bucket['last_snapshot']

        existing_day_slots = {
            (a.get('date'), str(a.get('subject_code', '')).strip().upper(), _normalize_time_key(a.get('time', '')))
            for a in bucket['absents']
        }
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
                prev_date = str(prev.get('date', '')).strip()
                def _in_delta_window(rec_d):
                    d_str = str(rec_d or '').strip()
                    if not prev_date:
                        return d_str == iso_today
                    return (d_str == iso_today) if prev_date == iso_today else (prev_date < d_str <= iso_today)

                already_logged_window = sum(
                    1 for a in bucket['absents']
                    if str(a.get('subject_code', '')).strip().upper() == code_upper and _in_delta_window(a.get('date'))
                )
                need_to_log = max(0, delta_missed - already_logged_window)
                if need_to_log > 0:
                    window_slots = _find_scheduled_slots_for_window(bucket, code_upper, prev_date, iso_today)
                    unmarked_slots = [
                        sl for sl in window_slots
                        if (sl['date'], code_upper, _normalize_time_key(sl['time'])) not in existing_day_slots
                        and not (not _normalize_time_key(sl['time']) and (sl['date'], code_upper) in existing_day_codes)
                        and not any(
                            str(pr.get('subject_code', '')).strip().upper() == code_upper and pr.get('date') == sl['date']
                            and (not _normalize_time_key(sl['time']) or not _normalize_time_key(pr.get('time')) or _normalize_time_key(pr.get('time')) == _normalize_time_key(sl['time']))
                            for pr in bucket['presents']
                        )
                    ]
                    if unmarked_slots and need_to_log >= len(unmarked_slots) and delta_a == 0:
                        for sl in unmarked_slots[:need_to_log]:
                            bucket['absents'].append({
                                'id': f"abs_{secrets.token_hex(4)}",
                                'date': sl['date'],
                                'subject_code': code,
                                'subject_name': name,
                                'time': sl['time'] or 'Scheduled Period',
                                'faculty': sl['faculty'],
                                'reason': 'GEMS attendance dropped during this scheduled class',
                                'source': 'gems_snapshot',
                                'created_at': now_str
                            })
                            existing_day_slots.add((sl['date'], code_upper, _normalize_time_key(sl['time'])))
                            existing_day_codes.add((sl['date'], code_upper))
                            detected_absents += 1
                    elif unmarked_slots:
                        cand_str = ', '.join(f"{sl['date']} ({sl['time'] or 'Class'})" for sl in unmarked_slots[:3])
                        for sl in unmarked_slots[:need_to_log]:
                            bucket['absents'].append({
                                'id': f"abs_{secrets.token_hex(4)}",
                                'date': sl['date'],
                                'subject_code': code,
                                'subject_name': name,
                                'time': sl['time'] or 'Scheduled Period',
                                'faculty': sl['faculty'],
                                'reason': (
                                    'GEMS attendance dropped during this scheduled class'
                                    if delta_a == 0
                                    else f'GEMS missed +{need_to_log} class (scheduled slots since last sync: {cand_str})'
                                ),
                                'source': 'gems_snapshot',
                                'created_at': now_str
                            })
                            existing_day_slots.add((sl['date'], code_upper, _normalize_time_key(sl['time'])))
                            existing_day_codes.add((sl['date'], code_upper))
                            detected_absents += 1
                    elif (iso_today, code_upper) not in existing_day_codes:
                        bucket['absents'].append({
                            'id': f"abs_{secrets.token_hex(4)}",
                            'date': iso_today,
                            'subject_code': code,
                            'subject_name': name,
                            'time': 'Detected on Sync',
                            'faculty': '',
                            'reason': f'GEMS attendance count dropped (+{need_to_log} missed class of {delta_c} held)',
                            'source': 'gems_snapshot',
                            'created_at': now_str
                        })
                        existing_day_codes.add((iso_today, code_upper))
                        detected_absents += 1
                elif delta_missed == 0 and delta_a > 0:
                    existing_prs_slots = {
                        (pr.get('date'), str(pr.get('subject_code', '')).strip().upper(), _normalize_time_key(pr.get('time', '')))
                        for pr in bucket['presents']
                    }
                    already_prs_window = sum(
                        1 for pr in bucket['presents']
                        if str(pr.get('subject_code', '')).strip().upper() == code_upper and _in_delta_window(pr.get('date'))
                    )
                    need_prs = max(0, delta_a - already_prs_window)
                    if need_prs > 0:
                        window_slots = _find_scheduled_slots_for_window(bucket, code_upper, prev_date, iso_today)
                        unmarked_prs_slots = [
                            sl for sl in window_slots
                            if (sl['date'], code_upper, _normalize_time_key(sl['time'])) not in existing_day_slots
                            and (sl['date'], code_upper, _normalize_time_key(sl['time'])) not in existing_prs_slots
                        ]
                        for sl in unmarked_prs_slots[:need_prs]:
                            bucket['presents'].append({
                                'id': f"prs_{secrets.token_hex(4)}",
                                'date': sl['date'],
                                'subject_code': code,
                                'subject_name': name,
                                'time': sl['time'] or 'Scheduled Period',
                                'faculty': sl['faculty'],
                                'source': 'gems_snapshot',
                                'created_at': now_str
                            })
                            existing_prs_slots.add((sl['date'], code_upper, _normalize_time_key(sl['time'])))
                        if not unmarked_prs_slots and not any(
                            pr.get('date') == iso_today and str(pr.get('subject_code', '')).strip().upper() == code_upper
                            for pr in bucket['presents']
                        ):
                            bucket['presents'].append({
                                'id': f"prs_{secrets.token_hex(4)}",
                                'date': iso_today,
                                'subject_code': code,
                                'subject_name': name,
                                'time': 'Detected on Sync',
                                'faculty': '',
                                'source': 'gems_snapshot',
                                'created_at': now_str
                            })

            last_snap[code_upper] = {
                'attended': att,
                'conducted': cond,
                'date': iso_today
            }

        bucket['absents'].sort(key=lambda x: x.get('date', ''), reverse=True)
        bucket['presents'].sort(key=lambda x: x.get('date', ''), reverse=True)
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


def _merge_date_records_into_bucket(bucket, absent_records, permission_records, present_records):
    """Merge GEMS-fetched absent, permission, and present records into an already-locked user bucket."""
    added_absents = 0
    added_permissions = 0
    added_presents = 0
    now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    incoming_present_keys = {
        (r['date'], str(r.get('subject_code', '')).upper(), r.get('time', ''))
        for r in (present_records or [])
    }
    incoming_absent_keys = {
        (r['date'], str(r.get('subject_code', '')).upper(), r.get('time', ''))
        for r in (absent_records or [])
    }
    if incoming_present_keys:
        bucket['absents'] = [
            a for a in bucket['absents']
            if not (a.get('source') == 'gems' and (a.get('date'), str(a.get('subject_code', '')).upper(), a.get('time', '')) in incoming_present_keys)
        ]
    if incoming_absent_keys:
        bucket['presents'] = [
            pr for pr in bucket['presents']
            if not (pr.get('source') == 'gems' and (pr.get('date'), str(pr.get('subject_code', '')).upper(), pr.get('time', '')) in incoming_absent_keys)
        ]
    incoming_day_codes = {
        (r['date'], str(r.get('subject_code', '')).upper())
        for r in (absent_records or []) + (present_records or [])
    }
    if incoming_day_codes:
        bucket['absents'] = [
            a for a in bucket['absents']
            if not (a.get('source') == 'gems_snapshot' and (a.get('date'), str(a.get('subject_code', '')).upper()) in incoming_day_codes)
        ]

    existing_abs_keys = {(a.get('date'), str(a.get('subject_code', '')).upper(), a.get('time', '')) for a in bucket['absents']}
    for rec in (absent_records or []):
        key = (rec['date'], str(rec.get('subject_code', '')).upper(), rec.get('time', ''))
        if key not in existing_abs_keys:
            bucket['absents'].append({'id': f"abs_{secrets.token_hex(4)}", **rec, 'created_at': now_str})
            existing_abs_keys.add(key)
            added_absents += 1

    existing_perm_keys = {(p.get('date'), str(p.get('subject_code', '')).upper(), p.get('hours', '')) for p in bucket['permissions']}
    for rec in (permission_records or []):
        key = (rec['date'], str(rec.get('subject_code', '')).upper(), rec.get('hours', ''))
        if key not in existing_perm_keys:
            bucket['permissions'].append({'id': f"perm_{secrets.token_hex(4)}", **rec, 'created_at': now_str})
            existing_perm_keys.add(key)
            added_permissions += 1

    existing_prs_keys = {(pr.get('date'), str(pr.get('subject_code', '')).upper(), pr.get('time', '')) for pr in bucket['presents']}
    for rec in (present_records or []):
        key = (rec['date'], str(rec.get('subject_code', '')).upper(), rec.get('time', ''))
        if key not in existing_prs_keys:
            bucket['presents'].append({'id': f"prs_{secrets.token_hex(4)}", **rec, 'created_at': now_str})
            existing_prs_keys.add(key)
            added_presents += 1

    return added_absents, added_permissions, added_presents


def save_timetable_for_user(user_id, raw_timetable):
    """Normalize and store weekly timetable for a user if non-empty."""
    if not user_id or raw_timetable is None:
        return
    from gems_api_working import GemsAPIClient
    normalized = GemsAPIClient.normalize_timetable(raw_timetable) if not isinstance(raw_timetable, dict) else raw_timetable
    if not isinstance(normalized, dict) or not normalized:
        return
    with _get_user_lock(user_id):
        store = _load_user_store(user_id)
        bucket = _get_user_bucket(store, user_id)
        if bucket.get('timetable') != normalized:
            bucket['timetable'] = normalized
            _save_store(store)


def sync_scrape_dates_and_snapshot(user_id, attendance_list, timetable=None, todays_classes=None, return_payload=False):
    """Perform today's P/A/OD merge AND GEMS snapshot tracking in a SINGLE DB read/write round-trip per login."""
    if not user_id:
        empty_summary = {'absent_count': 0, 'permission_count': 0, 'present_count': 0, 'covered_absent_count': 0}
        empty_snap = {'detected_absents': 0, 'total_gems_missed': 0}
        return (empty_summary, empty_snap, None) if return_payload else (empty_summary, empty_snap)
    from gems_api_working import GemsAPIClient
    iso_today = datetime.now().strftime('%Y-%m-%d')
    now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    abs_r, perm_r, pres_r = GemsAPIClient.extract_date_records(todays_classes or [], iso_today)

    detected_absents = 0
    total_gems_missed = 0

    with _get_user_lock(user_id):
        store = _load_user_store(user_id)
        bucket = _get_user_bucket(store, user_id)
        had_existing_bucket = json.dumps(bucket, sort_keys=True)

        added_abs, added_perm, added_pres = _merge_date_records_into_bucket(bucket, abs_r, perm_r, pres_r)
        mutated = bool(added_abs or added_perm or added_pres)

        if isinstance(timetable, dict) and timetable and bucket.get('timetable') != timetable:
            bucket['timetable'] = timetable
            mutated = True
        if todays_classes:
            today_slots = []
            for cls in todays_classes:
                c_code = str(cls.get('code') or cls.get('subjectCode') or '').strip()
                if c_code:
                    today_slots.append({
                        'subject_code': c_code,
                        'subject_name': str(cls.get('subjectName') or cls.get('subject') or c_code).strip(),
                        'time': str(cls.get('time') or cls.get('periodTime') or '').strip(),
                        'faculty': str(cls.get('facultyName') or cls.get('faculty') or '').strip(),
                        'status': str(cls.get('status') or cls.get('attStatus') or 'NC').strip().upper()
                    })
            if today_slots and bucket['past_schedule'].get(iso_today) != today_slots:
                bucket['past_schedule'][iso_today] = today_slots
                mutated = True

        summary_map = bucket['gems_subject_summary']
        last_snap = bucket['last_snapshot']
        existing_day_slots = {(a.get('date'), str(a.get('subject_code', '')).strip().upper(), _normalize_time_key(a.get('time', ''))) for a in bucket['absents']}
        existing_day_codes = {(a.get('date'), str(a.get('subject_code', '')).strip().upper()) for a in bucket['absents']}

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
            prev_sum = summary_map.get(code_upper)
            new_pct = round(pct, 2)
            if (
                not prev_sum
                or prev_sum.get('subject_code') != code
                or prev_sum.get('subject_name') != name
                or prev_sum.get('attended') != att
                or prev_sum.get('conducted') != cond
                or prev_sum.get('percentage') != new_pct
            ):
                summary_map[code_upper] = {
                    'subject_code': code,
                    'subject_name': name,
                    'attended': att,
                    'conducted': cond,
                    'percentage': new_pct,
                    'missed_classes': missed,
                    'updated_at': now_str
                }
                mutated = True

            prev = last_snap.get(code_upper)
            if prev and cond > int(prev.get('conducted', 0)):
                delta_c = cond - int(prev.get('conducted', 0))
                delta_a = max(0, att - int(prev.get('attended', 0)))
                delta_missed = max(0, delta_c - delta_a)
                prev_date = str(prev.get('date', '')).strip()

                def _in_delta_window(rec_d):
                    d_str = str(rec_d or '').strip()
                    if not prev_date:
                        return d_str == iso_today
                    return (d_str == iso_today) if prev_date == iso_today else (prev_date < d_str <= iso_today)

                already_logged_window = sum(
                    1 for a in bucket['absents']
                    if str(a.get('subject_code', '')).strip().upper() == code_upper and _in_delta_window(a.get('date'))
                )
                need_to_log = max(0, delta_missed - already_logged_window)
                if need_to_log > 0:
                    window_slots = _find_scheduled_slots_for_window(bucket, code_upper, prev_date, iso_today)
                    unmarked_slots = [
                        sl for sl in window_slots
                        if (sl['date'], code_upper, _normalize_time_key(sl['time'])) not in existing_day_slots
                        and not (not _normalize_time_key(sl['time']) and (sl['date'], code_upper) in existing_day_codes)
                        and not any(
                            str(pr.get('subject_code', '')).strip().upper() == code_upper and pr.get('date') == sl['date']
                            and (not _normalize_time_key(sl['time']) or not _normalize_time_key(pr.get('time')) or _normalize_time_key(pr.get('time')) == _normalize_time_key(sl['time']))
                            for pr in bucket['presents']
                        )
                    ]
                    if unmarked_slots:
                        cand_str = ', '.join(f"{sl['date']} ({sl['time'] or 'Class'})" for sl in unmarked_slots[:3])
                        for sl in unmarked_slots[:need_to_log]:
                            bucket['absents'].append({
                                'id': f"abs_{secrets.token_hex(4)}",
                                'date': sl['date'],
                                'subject_code': code,
                                'subject_name': name,
                                'time': sl['time'] or 'Scheduled Period',
                                'faculty': sl['faculty'],
                                'reason': (
                                    'GEMS attendance dropped during this scheduled class'
                                    if delta_a == 0
                                    else f'GEMS missed +{need_to_log} class (scheduled slots since last sync: {cand_str})'
                                ),
                                'source': 'gems_snapshot',
                                'created_at': now_str
                            })
                            existing_day_slots.add((sl['date'], code_upper, _normalize_time_key(sl['time'])))
                            existing_day_codes.add((sl['date'], code_upper))
                            detected_absents += 1
                    elif (iso_today, code_upper) not in existing_day_codes:
                        bucket['absents'].append({
                            'id': f"abs_{secrets.token_hex(4)}",
                            'date': iso_today,
                            'subject_code': code,
                            'subject_name': name,
                            'time': 'Detected on Sync',
                            'faculty': '',
                            'reason': f'GEMS attendance count dropped (+{need_to_log} missed class of {delta_c} held)',
                            'source': 'gems_snapshot',
                            'created_at': now_str
                        })
                        existing_day_codes.add((iso_today, code_upper))
                        detected_absents += 1
                elif delta_missed == 0 and delta_a > 0:
                    existing_prs_slots = {(pr.get('date'), str(pr.get('subject_code', '')).strip().upper(), _normalize_time_key(pr.get('time', ''))) for pr in bucket['presents']}
                    already_prs_window = sum(
                        1 for pr in bucket['presents']
                        if str(pr.get('subject_code', '')).strip().upper() == code_upper and _in_delta_window(pr.get('date'))
                    )
                    need_prs = max(0, delta_a - already_prs_window)
                    if need_prs > 0:
                        window_slots = _find_scheduled_slots_for_window(bucket, code_upper, prev_date, iso_today)
                        unmarked_prs_slots = [
                            sl for sl in window_slots
                            if (sl['date'], code_upper, _normalize_time_key(sl['time'])) not in existing_day_slots
                            and (sl['date'], code_upper, _normalize_time_key(sl['time'])) not in existing_prs_slots
                        ]
                        for sl in unmarked_prs_slots[:need_prs]:
                            bucket['presents'].append({
                                'id': f"prs_{secrets.token_hex(4)}",
                                'date': sl['date'],
                                'subject_code': code,
                                'subject_name': name,
                                'time': sl['time'] or 'Scheduled Period',
                                'faculty': sl['faculty'],
                                'source': 'gems_snapshot',
                                'created_at': now_str
                            })
                            existing_prs_slots.add((sl['date'], code_upper, _normalize_time_key(sl['time'])))
                        if not unmarked_prs_slots and not any(pr.get('date') == iso_today and str(pr.get('subject_code', '')).strip().upper() == code_upper for pr in bucket['presents']):
                            bucket['presents'].append({
                                'id': f"prs_{secrets.token_hex(4)}",
                                'date': iso_today,
                                'subject_code': code,
                                'subject_name': name,
                                'time': 'Detected on Sync',
                                'faculty': '',
                                'source': 'gems_snapshot',
                                'created_at': now_str
                            })

            if not prev or prev.get('attended') != att or prev.get('conducted') != cond or prev.get('date') != iso_today:
                last_snap[code_upper] = {'attended': att, 'conducted': cond, 'date': iso_today}
                mutated = True

        if mutated or json.dumps(bucket, sort_keys=True) != had_existing_bucket:
            bucket['absents'].sort(key=lambda x: x.get('date', ''), reverse=True)
            bucket['permissions'].sort(key=lambda x: x.get('date', ''), reverse=True)
            bucket['presents'].sort(key=lambda x: x.get('date', ''), reverse=True)
            _save_store(store)

        covered_count = sum(
            1 for a in bucket['absents']
            if any(_date_in_permission_range(a.get('date', ''), p) and _permission_applies_to_subject(p, a.get('subject_code', '')) for p in bucket['permissions'])
        )
        date_summary = {
            'absent_count': len(bucket['absents']),
            'permission_count': len(bucket['permissions']),
            'present_count': len(bucket['presents']),
            'covered_absent_count': covered_count
        }
        snapshot_summary = {'detected_absents': detected_absents, 'total_gems_missed': total_gems_missed}
        dates_payload = _build_subject_dates_payload(bucket, '') if return_payload else None

    if return_payload:
        return date_summary, snapshot_summary, dates_payload
    return date_summary, snapshot_summary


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

    with _get_user_lock(user_id):
        store = _load_user_store(user_id)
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
    with _get_user_lock(user_id):
        store = _load_user_store(user_id)
        bucket = _get_user_bucket(store, user_id)
        incoming_sched = scan_result.get('schedule_by_date') or {}
        if isinstance(incoming_sched, dict) and incoming_sched:
            bucket['past_schedule'].update(incoming_sched)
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

    with _get_user_lock(demo_uid):
        store = _load_user_store(demo_uid)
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

    if student_filter:
        with _get_user_lock(student_filter):
            store = _load_user_store(student_filter)
            items_iter = list(store.items())
    else:
        with _DATA_LOCK:
            store = _load_store()
            items_iter = list(store.items())

    for uid, bucket in items_iter:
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
        'student_ids': sorted(student_ids),
        'storage_info': get_storage_info()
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

    if len(student_ids) == 1:
        sid_lock = _get_user_lock(student_ids[0])
        with sid_lock:
            store = _load_user_store(student_ids[0])
            bucket = _get_user_bucket(store, student_ids[0])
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
            created.append({'student_id': student_ids[0], 'record': entry})
            _save_store(store)
    else:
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

    if target_user:
        with _get_user_lock(target_user):
            store = _load_user_store(target_user)
            bucket = _get_user_bucket(store, target_user)
            before = len(bucket[list_key])
            bucket[list_key] = [r for r in bucket[list_key] if r.get('id') != rec_id]
            deleted = len(bucket[list_key]) < before
            if not deleted:
                return jsonify({'success': False, 'error': 'Record not found'}), 404
            _save_store(store)
    else:
        with _DATA_LOCK:
            store = _load_store()
            deleted = False
            for k, bucket in store.items():
                if not isinstance(bucket, dict):
                    continue
                items = bucket.get(list_key, [])
                new_items = [r for r in items if r.get('id') != rec_id]
                if len(new_items) < len(items):
                    bucket[list_key] = new_items
                    if isinstance(store, _TrackedStore):
                        store._dirty_keys.add(k)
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


# ==================== PAST CLASSES REGISTER & PERMANENT LOGGING ====================

def _match_slot_status(bucket, iso_date, subject_code_upper, time_str):
    """Find stored absent, permission, or present status for a scheduled class slot."""
    t_norm = _normalize_time_key(time_str)
    for a in bucket.get('absents', []):
        if a.get('date') == iso_date and str(a.get('subject_code', '')).strip().upper() == subject_code_upper:
            a_time = _normalize_time_key(a.get('time', ''))
            if not t_norm or not a_time or a_time == t_norm:
                return {
                    'status': 'absent',
                    'record_id': a.get('id'),
                    'reason': a.get('reason', 'Absent'),
                    'source': a.get('source', 'manual')
                }
    for p in bucket.get('permissions', []):
        if _date_in_permission_range(iso_date, p) and _permission_applies_to_subject(p, subject_code_upper):
            p_hrs = _normalize_time_key(p.get('hours', ''))
            if p.get('all_subjects') or not t_norm or not p_hrs or p_hrs == t_norm:
                return {
                    'status': 'permission',
                    'record_id': p.get('id'),
                    'reason': f"{p.get('permission_type', 'OD')}: {p.get('reason', '')}".strip(': '),
                    'source': p.get('source', 'manual')
                }
    for pr in bucket.get('presents', []):
        if pr.get('date') == iso_date and str(pr.get('subject_code', '')).strip().upper() == subject_code_upper:
            pr_time = _normalize_time_key(pr.get('time', ''))
            if not t_norm or not pr_time or pr_time == t_norm:
                return {
                    'status': 'present',
                    'record_id': pr.get('id'),
                    'reason': 'Present',
                    'source': pr.get('source', 'manual')
                }
    return {'status': 'unmarked', 'record_id': None, 'reason': '', 'source': ''}


@dates_bp.route('/api/past-classes', methods=['GET'])
def get_past_classes():
    """Build real past class session dates from GEMS weekly timetable & stored GEMS dashboard schedules."""
    user_id = request.args.get('user_id', 'default_student')
    subject_code = request.args.get('subject_code', 'ALL').strip()
    filter_upper = subject_code.upper() if subject_code else 'ALL'
    try:
        days_back = max(7, min(int(request.args.get('days_back') or 120), 200))
    except ValueError:
        days_back = 120

    with _get_user_lock(user_id):
        store = _load_user_store(user_id)
        bucket = _get_user_bucket(store, user_id)
        past_sched = bucket.get('past_schedule') or {}
        tt = bucket.get('timetable') or {}
        summary_map = bucket.get('gems_subject_summary') or {}
        payload = _build_subject_dates_payload(bucket, '' if filter_upper == 'ALL' else subject_code)

        today = datetime.now().date()
        start_dt = today - timedelta(days=days_back)
        slots = []
        unmarked_count = 0

        cur = today
        while cur >= start_dt:
            if cur.weekday() != 6:
                iso_d = cur.strftime('%Y-%m-%d')
                day_name = cur.strftime('%A')
                day_label = cur.strftime('%a, %d %b %Y')
                if iso_d in past_sched:
                    day_items = past_sched[iso_d]
                    sched_src = 'gems_day'
                elif day_name in tt:
                    day_items = tt[day_name]
                    sched_src = 'gems_timetable'
                else:
                    day_items = []
                    sched_src = ''

                for item in day_items:
                    c_code = str(item.get('subject_code', '')).strip()
                    c_upper = c_code.upper()
                    if not c_upper:
                        continue
                    if filter_upper != 'ALL' and c_upper != filter_upper:
                        continue
                    c_name = str(item.get('subject_name') or summary_map.get(c_upper, {}).get('subject_name') or c_code).strip()
                    c_time = str(item.get('time', '')).strip()
                    c_fac = str(item.get('faculty', '')).strip()
                    st_info = _match_slot_status(bucket, iso_d, c_upper, c_time)
                    if st_info['status'] == 'unmarked':
                        unmarked_count += 1
                    slots.append({
                        'date': iso_d,
                        'day': day_label,
                        'day_name': day_name,
                        'time': c_time,
                        'subject_code': c_code,
                        'subject_name': c_name,
                        'faculty': c_fac,
                        'schedule_source': sched_src,
                        **st_info
                    })
            cur -= timedelta(days=1)

    return jsonify({
        'success': True,
        'subject_code': filter_upper,
        'has_timetable': bool(tt),
        'has_past_schedule': bool(past_sched),
        'total_slots': len(slots),
        'unmarked_count': unmarked_count,
        'slots': slots,
        'reconciliation': payload.get('reconciliation', {})
    }), 200


@dates_bp.route('/api/past-classes/mark', methods=['POST'])
def mark_past_classes():
    """Persist Absent, Permission/OD, Present, or Clear status on one or more past class session dates."""
    data = request.get_json() or {}
    user_id = data.get('user_id', 'default_student')
    action = str(data.get('action', '')).strip().lower()
    items = data.get('items') or []
    reason = str(data.get('reason', '')).strip()
    perm_type = str(data.get('permission_type', 'On-Duty (OD)')).strip() or 'On-Duty (OD)'

    if action not in ('absent', 'permission', 'present', 'clear'):
        return jsonify({'success': False, 'error': 'Invalid action (use absent, permission, present, or clear)'}), 400
    if not isinstance(items, list) or not items:
        return jsonify({'success': False, 'error': 'Select at least one past class slot'}), 400

    now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    updated = 0

    with _get_user_lock(user_id):
        store = _load_user_store(user_id)
        bucket = _get_user_bucket(store, user_id)

        for sl in items:
            date_str = str(sl.get('date', '')).strip()
            code = str(sl.get('subject_code', '')).strip()
            code_upper = code.upper()
            subj_name = str(sl.get('subject_name') or code).strip()
            time_str = str(sl.get('time', '')).strip()
            faculty = str(sl.get('faculty', '')).strip()
            if not date_str or not code:
                continue

            # Clear existing status for this exact slot so toggling never leaves conflicting duplicates
            st_key = _normalize_time_key(time_str)

            def _same_slot(rec_date, rec_code, rec_time):
                if rec_date != date_str or str(rec_code or '').strip().upper() != code_upper:
                    return False
                rt_key = _normalize_time_key(rec_time)
                return (not st_key) or (not rt_key) or (rt_key == st_key)

            bucket['absents'] = [a for a in bucket['absents'] if not _same_slot(a.get('date'), a.get('subject_code'), a.get('time'))]
            bucket['presents'] = [pr for pr in bucket['presents'] if not _same_slot(pr.get('date'), pr.get('subject_code'), pr.get('time'))]
            bucket['permissions'] = [
                p for p in bucket['permissions']
                if not (not p.get('all_subjects') and _same_slot(p.get('date'), p.get('subject_code'), p.get('hours')) and p.get('end_date', p.get('date')) == date_str)
            ]

            if action == 'absent':
                bucket['absents'].append({
                    'id': f"abs_{secrets.token_hex(4)}",
                    'date': date_str,
                    'subject_code': code,
                    'subject_name': subj_name,
                    'time': time_str or 'Class Hour',
                    'faculty': faculty,
                    'reason': reason or 'Absent on scheduled class date',
                    'source': 'past_class_log',
                    'created_at': now_str
                })
            elif action == 'permission':
                bucket['permissions'].append({
                    'id': f"perm_{secrets.token_hex(4)}",
                    'date': date_str,
                    'end_date': date_str,
                    'all_subjects': False,
                    'subject_code': code,
                    'subject_name': subj_name,
                    'permission_type': perm_type,
                    'hours': time_str or 'Class Hour',
                    'faculty': faculty,
                    'reason': reason or f'{perm_type} on scheduled class date',
                    'status': 'approved',
                    'source': 'past_class_log',
                    'created_at': now_str
                })
            elif action == 'present':
                bucket['presents'].append({
                    'id': f"prs_{secrets.token_hex(4)}",
                    'date': date_str,
                    'subject_code': code,
                    'subject_name': subj_name,
                    'time': time_str or 'Class Hour',
                    'faculty': faculty,
                    'source': 'past_class_log',
                    'created_at': now_str
                })
            updated += 1

        bucket['absents'].sort(key=lambda x: x.get('date', ''), reverse=True)
        bucket['permissions'].sort(key=lambda x: x.get('date', ''), reverse=True)
        bucket['presents'].sort(key=lambda x: x.get('date', ''), reverse=True)
        _save_store(store)
        payload = _build_subject_dates_payload(bucket, '')

    return jsonify({'success': True, 'updated': updated, **payload}), 200


@dates_bp.route('/api/storage-status', methods=['GET'])
def storage_status():
    """Report active database persistence mode for student & faculty portals."""
    return jsonify({'success': True, **get_storage_info()}), 200


@dates_bp.route('/api/dates/export', methods=['GET'])
def export_user_dates():
    """Export all persisted dates, schedule history, snapshots, and permissions for backup."""
    user_id = request.args.get('user_id', 'default_student')
    with _get_user_lock(user_id):
        store = _load_user_store(user_id)
        bucket = _get_user_bucket(store, user_id)
    return jsonify({'success': True, 'user_id': user_id, 'data': bucket, 'storage_info': get_storage_info()}), 200


@dates_bp.route('/api/dates/import', methods=['POST'])
def import_user_dates():
    """Restore backed-up absent, permission, present, schedule history, and GEMS snapshot baselines."""
    body = request.get_json() or {}
    user_id = body.get('user_id', 'default_student')
    incoming = body.get('data') or {}
    if not isinstance(incoming, dict):
        return jsonify({'success': False, 'error': 'Invalid backup payload'}), 400

    with _get_user_lock(user_id):
        store = _load_user_store(user_id)
        bucket = _get_user_bucket(store, user_id)
        for key in ('permissions', 'absents', 'presents'):
            if isinstance(incoming.get(key), list):
                existing_ids = {r.get('id') for r in bucket[key] if r.get('id')}
                existing_slots = {
                    (
                        r.get('date', ''),
                        str(r.get('subject_code', '')).strip().upper(),
                        _normalize_time_key(r.get('hours') if key == 'permissions' else r.get('time', ''))
                    )
                    for r in bucket[key]
                }
                for rec in incoming[key]:
                    if not isinstance(rec, dict) or not rec.get('date'):
                        continue
                    slot_sig = (
                        rec.get('date', ''),
                        str(rec.get('subject_code', '')).strip().upper(),
                        _normalize_time_key(rec.get('hours') if key == 'permissions' else rec.get('time', ''))
                    )
                    if rec.get('id') in existing_ids or slot_sig in existing_slots:
                        continue
                    bucket[key].append(rec)
                    if rec.get('id'):
                        existing_ids.add(rec['id'])
                    existing_slots.add(slot_sig)
        if isinstance(incoming.get('timetable'), dict) and incoming['timetable'] and not bucket.get('timetable'):
            bucket['timetable'] = incoming['timetable']
        if isinstance(incoming.get('past_schedule'), dict) and incoming['past_schedule']:
            for d_k, slots_val in incoming['past_schedule'].items():
                if d_k not in bucket['past_schedule'] and isinstance(slots_val, list):
                    bucket['past_schedule'][d_k] = slots_val
        if isinstance(incoming.get('last_snapshot'), dict) and incoming['last_snapshot']:
            for s_k, s_val in incoming['last_snapshot'].items():
                bucket['last_snapshot'].setdefault(s_k, s_val)
        if isinstance(incoming.get('gems_subject_summary'), dict) and incoming['gems_subject_summary']:
            for g_k, g_val in incoming['gems_subject_summary'].items():
                bucket['gems_subject_summary'].setdefault(g_k, g_val)
        if isinstance(incoming.get('sync_meta'), dict) and incoming['sync_meta'] and not bucket.get('sync_meta'):
            bucket['sync_meta'] = incoming['sync_meta']
        bucket['absents'].sort(key=lambda x: x.get('date', ''), reverse=True)
        bucket['permissions'].sort(key=lambda x: x.get('date', ''), reverse=True)
        bucket['presents'].sort(key=lambda x: x.get('date', ''), reverse=True)
        _save_store(store)
        payload = _build_subject_dates_payload(bucket, '')

    return jsonify({'success': True, **payload}), 200
