#!/usr/bin/env python3
"""
Render Self-Ping Keep-Alive Module & CLI.

Keeps a Render web service warm by periodically pinging `<RENDER_EXTERNAL_URL>/health`
before Render's 15-minute idle spin-down window, using a cross-worker lock so multiple
Gunicorn workers do not spawn duplicate ping loops.
"""

import argparse
from datetime import datetime
import os
import tempfile
import threading
import time
import requests


_STATE_LOCK = threading.Lock()
_START_LOCK = threading.Lock()
_STOP_EVENT = threading.Event()
_PING_THREAD = None
_LOCK_FD = None

_STATUS = {
    'enabled': False,
    'active': False,
    'worker_pid': None,
    'target_url': '',
    'interval_seconds': 600,
    'ping_count': 0,
    'success_count': 0,
    'failure_count': 0,
    'last_ping_at': '',
    'last_status_code': None,
    'last_error': '',
}


def resolve_ping_target(explicit_url=None):
    """Resolve external health endpoint URL from argument or environment variables."""
    raw = (
        explicit_url
        or os.environ.get('SELF_PING_URL', '').strip()
        or os.environ.get('RENDER_EXTERNAL_URL', '').strip()
        or os.environ.get('APP_URL', '').strip()
    )
    if not raw:
        return ''
    raw = raw.rstrip('/')
    if not raw.startswith(('http://', 'https://')):
        return ''
    if not raw.endswith('/health'):
        raw = f"{raw}/health"
    return raw


def get_ping_interval():
    """Return bounded self-ping interval in seconds (default 600s / 10 min)."""
    raw = os.environ.get('SELF_PING_INTERVAL') or os.environ.get('KEEP_ALIVE_INTERVAL') or '600'
    try:
        secs = int(raw)
    except ValueError:
        secs = 600
    return max(60, min(secs, 840))


def is_self_ping_enabled(explicit_url=None):
    """Determine whether background self-ping should start automatically."""
    disabled_flag = os.environ.get('ENABLE_SELF_PING', '').strip().lower()
    if disabled_flag in ('false', '0', 'no', 'off'):
        return False
    if os.environ.get('DISABLE_SELF_PING', '').strip().lower() in ('true', '1', 'yes', 'on'):
        return False
    return bool(resolve_ping_target(explicit_url))


def _acquire_singleton_process_lock():
    """Ensure only one Gunicorn worker process in the container runs the background ping loop."""
    global _LOCK_FD
    if _LOCK_FD is not None:
        return True
    lock_path = os.path.join(tempfile.gettempdir(), 'attendance_tracker_self_ping.lock')
    try:
        import fcntl
        fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o644)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            os.ftruncate(fd, 0)
            os.write(fd, f"{os.getpid()}\n".encode('utf-8'))
            _LOCK_FD = fd
            return True
        except OSError:
            os.close(fd)
            return False
    except ImportError:
        # Windows / environments without fcntl rely on in-process _START_LOCK + thread check
        return True


def _release_singleton_process_lock():
    global _LOCK_FD
    if _LOCK_FD is not None:
        try:
            import fcntl
            fcntl.flock(_LOCK_FD, fcntl.LOCK_UN)
        except Exception:
            pass
        try:
            os.close(_LOCK_FD)
        except Exception:
            pass
        _LOCK_FD = None


def ping_once(target_url=None, timeout=10):
    """Send a single GET health ping to target_url and update status metrics."""
    url = resolve_ping_target(target_url)
    now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    if not url:
        return {'ok': False, 'status_code': None, 'error': 'No SELF_PING_URL or RENDER_EXTERNAL_URL configured'}

    try:
        res = requests.get(
            url,
            timeout=timeout,
            headers={'User-Agent': 'AttendanceOptimizer-SelfPing/1.0', 'Cache-Control': 'no-cache'}
        )
        ok = 200 <= res.status_code < 400
        with _STATE_LOCK:
            _STATUS['ping_count'] += 1
            _STATUS['last_ping_at'] = now_str
            _STATUS['last_status_code'] = res.status_code
            _STATUS['target_url'] = url
            if ok:
                _STATUS['success_count'] += 1
                _STATUS['last_error'] = ''
            else:
                _STATUS['failure_count'] += 1
                _STATUS['last_error'] = f'HTTP {res.status_code}'
        return {'ok': ok, 'status_code': res.status_code, 'url': url, 'timestamp': now_str}
    except Exception as exc:
        with _STATE_LOCK:
            _STATUS['ping_count'] += 1
            _STATUS['failure_count'] += 1
            _STATUS['last_ping_at'] = now_str
            _STATUS['last_status_code'] = None
            _STATUS['target_url'] = url
            _STATUS['last_error'] = str(exc)
        return {'ok': False, 'status_code': None, 'url': url, 'error': str(exc), 'timestamp': now_str}


def start_self_ping(explicit_url=None, interval_seconds=None, initial_delay=30):
    """Start the background self-ping daemon thread once per container when enabled."""
    global _PING_THREAD
    target = resolve_ping_target(explicit_url)
    interval = max(1, int(interval_seconds)) if interval_seconds is not None else get_ping_interval()

    with _STATE_LOCK:
        _STATUS['target_url'] = target
        _STATUS['interval_seconds'] = interval

    if not is_self_ping_enabled(target):
        with _STATE_LOCK:
            _STATUS['enabled'] = False
            _STATUS['active'] = False
        return False

    with _START_LOCK:
        if _PING_THREAD is not None and _PING_THREAD.is_alive():
            return True
        if not _acquire_singleton_process_lock():
            with _STATE_LOCK:
                _STATUS['enabled'] = True
                _STATUS['active'] = False
            return False

        _STOP_EVENT.clear()
        with _STATE_LOCK:
            _STATUS['enabled'] = True
            _STATUS['active'] = True
            _STATUS['worker_pid'] = os.getpid()

        def _loop():
            if initial_delay > 0 and _STOP_EVENT.wait(initial_delay):
                with _STATE_LOCK:
                    _STATUS['active'] = False
                return
            while not _STOP_EVENT.is_set():
                result = ping_once(target)
                if result.get('ok'):
                    print(f"🏓 [SelfPing] {result['status_code']} OK -> {target}")
                else:
                    print(f"⚠️ [SelfPing] Failed -> {target}: {result.get('error')}")
                if _STOP_EVENT.wait(interval):
                    break
            with _STATE_LOCK:
                _STATUS['active'] = False

        _PING_THREAD = threading.Thread(target=_loop, name='render-self-ping', daemon=True)
        _PING_THREAD.start()
        return True


def stop_self_ping():
    """Stop the background self-ping thread cleanly (mainly for tests and graceful shutdown)."""
    global _PING_THREAD
    _STOP_EVENT.set()
    t = _PING_THREAD
    if t is not None and t.is_alive():
        t.join(timeout=2)
    _PING_THREAD = None
    _release_singleton_process_lock()
    with _STATE_LOCK:
        _STATUS['active'] = False


def get_self_ping_status():
    """Return a thread-safe snapshot of self-ping metrics."""
    with _STATE_LOCK:
        return dict(_STATUS)


def main():
    parser = argparse.ArgumentParser(description='Self-ping keep-alive runner for Render.')
    parser.add_argument('--url', help='Target app URL or /health URL (defaults to SELF_PING_URL / RENDER_EXTERNAL_URL)')
    parser.add_argument('--interval', type=int, default=get_ping_interval(), help='Interval in seconds (default 600)')
    parser.add_argument('--once', action='store_true', help='Send a single ping and exit')
    args = parser.parse_args()

    target = resolve_ping_target(args.url)
    if not target:
        print('Error: set SELF_PING_URL or RENDER_EXTERNAL_URL, or pass --url https://your-app.onrender.com')
        raise SystemExit(1)

    if args.once:
        res = ping_once(target)
        print(res)
        raise SystemExit(0 if res.get('ok') else 1)

    print(f"Starting standalone self-ping loop every {args.interval}s -> {target}")
    while True:
        res = ping_once(target)
        print(res)
        time.sleep(max(10, args.interval))


if __name__ == '__main__':
    main()
