import calendar
import csv
import hashlib
import hmac
import io
import ipaddress
import math
import secrets
import socket
import threading
import time
from datetime import datetime
from functools import wraps
from flask import Response, current_app, flash, jsonify, redirect, request, session, url_for
from markupsafe import Markup, escape
from database import get_db


def csrf_token():
    """Return or generate the per-session CSRF token."""
    if not session.get('_csrf_token'):
        session['_csrf_token'] = secrets.token_hex(32)
    return session['_csrf_token']


def csrf_field():
    """Return an HTML hidden input containing the CSRF token."""
    return Markup('<input type="hidden" name="_csrf_token" value="') + escape(csrf_token()) + Markup('">')


def verify_csrf():
    """Validate CSRF token on POST requests; returns a response on failure or None."""
    if request.method == 'POST':
        token = request.form.get('_csrf_token') or request.headers.get('X-CSRF-Token', '')
        session_token = session.get('_csrf_token', '')
        if not token or not session_token or not hmac.compare_digest(session_token, token):
            is_ajax = (
                request.path == '/kitchen/item_status'
                or request.headers.get('X-Requested-With') == 'XMLHttpRequest'
            )
            if is_ajax:
                return jsonify({'ok': False, 'msg': 'Security validation failed (Invalid CSRF token).'}), 403
            flash('Security validation failed (Invalid CSRF token). Please try again.', 'error')
            if current_user():
                return redirect(url_for('main.dashboard'))
            return redirect(request.referrer or url_for('auth.login'))
    return None


def is_local_request():
    """Return True only for direct loopback requests (Desktop App, start_server.bat, localhost)."""
    forwarded = request.headers.get('X-Forwarded-For', '').strip()
    if forwarded:
        return False
    remote = (request.remote_addr or '').strip()
    return remote in ('127.0.0.1', '::1', '::ffff:127.0.0.1', 'localhost')


def _is_private_or_loopback_ip(ip_str):
    """Return True only for valid loopback, private LAN, or link-local IP addresses."""
    clean = (ip_str or '').strip()
    if not clean:
        return False
    if '%' in clean:
        clean = clean.split('%', 1)[0]
    try:
        addr = ipaddress.ip_address(clean)
    except ValueError:
        return False
    if getattr(addr, 'ipv4_mapped', None):
        addr = addr.ipv4_mapped
    return bool(addr.is_loopback or addr.is_private or addr.is_link_local)


def is_lan_or_local_request():
    """Return True only when request originates from localhost or restaurant LAN Wi-Fi."""
    remote = (request.remote_addr or '').strip()
    if not _is_private_or_loopback_ip(remote):
        return False
    forwarded = request.headers.get('X-Forwarded-For', '').strip()
    if forwarded:
        for hop in forwarded.split(','):
            if not _is_private_or_loopback_ip(hop.strip()):
                return False
    return True


def current_user():
    """Return the active logged-in user dictionary verified against the database, or None."""
    if getattr(request, '_sr_user_checked', False):
        return getattr(request, '_sr_current_user', None)

    sess_user = session.get('user')
    if not sess_user or not sess_user.get('id'):
        request._sr_user_checked = True
        request._sr_current_user = None
        return None

    try:
        row = get_db().execute(
            'SELECT id, name, email, role, status FROM users WHERE id = ? LIMIT 1',
            (int(sess_user['id']),),
        ).fetchone()
    except Exception:
        request._sr_user_checked = True
        request._sr_current_user = None
        return None

    if not row or row['status'] != 'active':
        session.pop('user', None)
        request._sr_user_checked = True
        request._sr_current_user = None
        return None

    fresh = {
        'id': int(row['id']),
        'name': row['name'],
        'email': row['email'],
        'role': row['role'],
    }
    if sess_user != fresh:
        session['user'] = fresh
    request._sr_user_checked = True
    request._sr_current_user = fresh
    return fresh


def login_required(view):
    """Redirect unauthenticated visitors to the login page."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user():
            return redirect(url_for('auth.login'))
        return view(*args, **kwargs)
    return wrapped


def can_access(roles):
    """Check if the current user holds one of the allowed roles (master_admin bypasses)."""
    user = current_user()
    if not user:
        return False
    if user.get('role') == 'master_admin':
        return True
    if isinstance(roles, str):
        roles = [roles]
    return user.get('role') in roles


def role_required(*roles):
    """Restrict access to users holding any of the given roles."""
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not current_user():
                return redirect(url_for('auth.login'))
            if not can_access(list(roles)):
                flash('You do not have permission to open this page.', 'error')
                return redirect(url_for('main.dashboard'))
            return view(*args, **kwargs)
        return wrapped
    return decorator


def money(amount):
    """Format a numeric amount in Rs. with two decimal places."""
    return f'Rs. {float(amount or 0):,.2f}'


def role_label(role):
    """Return human-readable label for a system role."""
    labels = {
        'master_admin': 'Master Admin',
        'manager': 'Manager',
        'waiter': 'Waiter',
        'chef': 'Kitchen/Chef',
        'cashier': 'Cashier',
    }
    return labels.get(role, str(role).capitalize())


def table_status_label(status):
    """Return human-readable label for a table status."""
    labels = {
        'free': 'Free',
        'occupied': 'Occupied',
        'bill_pending': 'Bill Pending',
    }
    return labels.get(status, str(status).capitalize())


def order_status_label(status):
    """Return human-readable label for an order or item status."""
    labels = {
        'pending': 'Pending',
        'preparing': 'Preparing',
        'served': 'Served',
        'bill_pending': 'Bill Pending',
        'paid': 'Paid',
        'cancelled': 'Cancelled',
    }
    return labels.get(status, str(status).capitalize())


def badge_class(status):
    """Map status keys to CSS badge utility classes."""
    classes = {
        'active': 'badge-success',
        'inactive': 'badge-muted',
        'free': 'badge-success',
        'occupied': 'badge-warning',
        'bill_pending': 'badge-danger',
        'pending': 'badge-warning',
        'preparing': 'badge-info',
        'served': 'badge-success',
        'paid': 'badge-success',
        'cancelled': 'badge-muted',
        'present': 'badge-success',
        'absent': 'badge-danger',
        'half_day': 'badge-warning',
        'leave': 'badge-info',
    }
    return classes.get(status, 'badge-muted')


def count_rows(sql, params=()):
    """Execute a COUNT(*) query and return integer scalar result."""
    row = get_db().execute(sql, params).fetchone()
    return int(row[0]) if row else 0


def first_day_of_month(month_str):
    """Convert YYYY-MM string to YYYY-MM-01, defaulting to current month on invalid input."""
    try:
        dt = datetime.strptime(month_str.strip() + '-01', '%Y-%m-%d')
        return dt.strftime('%Y-%m-01')
    except Exception:
        return datetime.now().strftime('%Y-%m-01')


def last_day_of_month(month_start_str):
    """Return YYYY-MM-DD for the last day of the month given YYYY-MM-01."""
    dt = datetime.strptime(month_start_str, '%Y-%m-%d')
    last_day = calendar.monthrange(dt.year, dt.month)[1]
    return dt.replace(day=last_day).strftime('%Y-%m-%d')


def parse_ts(dt_str):
    """Parse SQLite local datetime string into Unix epoch integer seconds."""
    if not dt_str:
        return 0
    for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d'):
        try:
            return int(datetime.strptime(str(dt_str)[:19], fmt).timestamp())
        except ValueError:
            continue
    return 0


def format_dt(dt_str, fmt='%d/%m/%Y %H:%M:%S'):
    """Format SQLite datetime string using strftime."""
    if not dt_str:
        return ''
    for in_fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d'):
        try:
            return datetime.strptime(str(dt_str)[:19], in_fmt).strftime(fmt)
        except ValueError:
            continue
    return str(dt_str)


def parse_nonneg_float(raw, default=None, cap=None):
    """Parse a finite non-negative float cleanly, rejecting NaN, Inf, and negatives."""
    if raw is None or str(raw).strip() == '':
        return default
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(val) or val < 0:
        return None
    if cap is not None and val > cap:
        return None
    return val


def parse_iso_date(raw, fallback=None):
    """Validate strict YYYY-MM-DD string; returns (date_str, is_valid)."""
    text = (raw or '').strip()
    if not text:
        return fallback, True
    try:
        return datetime.strptime(text, '%Y-%m-%d').strftime('%Y-%m-%d'), True
    except ValueError:
        return fallback, False


def normalize_email(raw):
    """Return canonical trimmed lowercase email string."""
    return (raw or '').strip().lower()


def fetch_active_menu_items(selected_ids):
    """Return active, available menu_items rows matching integer selected_ids."""
    want = {int(i) for i in selected_ids}
    if not want:
        return []
    rows = get_db().execute(
        """
        SELECT menu_items.*, categories.status AS category_status
        FROM menu_items
        INNER JOIN categories ON categories.id = menu_items.category_id
        WHERE menu_items.is_available = 1
        AND categories.status = "active"
        """
    ).fetchall()
    return [r for r in rows if int(r['id']) in want]


def csv_download_response(filename, rows):
    """Build a formula-safe downloadable CSV response."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    for row in rows:
        safe_row = []
        for cell in row:
            text = '' if cell is None else str(cell)
            if text and text[0] in ('=', '+', '-', '@', '\t', '\r'):
                text = "'" + text
            safe_row.append(text)
        writer.writerow(safe_row)
    return Response(
        buf.getvalue().encode('utf-8-sig'),
        mimetype='text/csv; charset=utf-8',
        headers={'Content-Disposition': f'attachment; filename="{filename}"'},
    )


def log_activity(action, description=''):
    """Silently log user actions to activity_logs table."""
    try:
        user = current_user()
        user_id = int(user['id']) if user else None
        name = user['name'] if user else 'Guest'
        role = user['role'] if user else None
        ip = request.remote_addr or 'unknown'
        db = get_db()
        db.execute(
            'INSERT INTO activity_logs (user_id, user_name, role, action, description, ip_address) VALUES (?, ?, ?, ?, ?, ?)',
            (user_id, name, role, action, description, ip),
        )
        db.commit()
    except Exception:
        # Silent — never break the app due to logging failure
        pass


def order_payable_total(order):
    """Return exact payable total for an order, preserving 0.00 totals (e.g. 100% discount)."""
    if not order:
        return 0.0
    if order['status'] in ('bill_pending', 'paid'):
        return round(max(0.0, float(order['total'])), 2)
    keys = order.keys()
    subtotal = float(order['subtotal']) if 'subtotal' in keys else 0.0
    discount = float(order['discount']) if 'discount' in keys else 0.0
    tax = float(order['tax']) if 'tax' in keys else 0.0
    return round(max(0.0, subtotal - discount + tax), 2)


def sync_table_status(table_id):
    """Recompute restaurant_tables.status from remaining active orders and unserved paid food."""
    db = get_db()
    active = db.execute(
        """
        SELECT status FROM orders
        WHERE table_id = ? AND status IN ("pending", "preparing", "served", "bill_pending")
        ORDER BY id DESC
        """,
        (table_id,),
    ).fetchall()
    if any(r['status'] == 'bill_pending' for r in active):
        new_status = 'bill_pending'
    elif active:
        new_status = 'occupied'
    else:
        unserved_paid = db.execute(
            """
            SELECT 1 FROM orders o
            INNER JOIN order_items oi ON oi.order_id = o.id
            WHERE o.table_id = ? AND o.status = "paid" AND oi.status != "served"
            LIMIT 1
            """,
            (table_id,),
        ).fetchone()
        new_status = 'occupied' if unserved_paid else 'free'
    db.execute('UPDATE restaurant_tables SET status = ? WHERE id = ?', (new_status, table_id))
    return new_status


def get_lan_ip():
    """Return local LAN IPv4 address for mobile QR scanning, or None if unavailable."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(('8.8.8.8', 80))
            ip = s.getsockname()[0]
            if ip and not ip.startswith('127.'):
                return ip
    except Exception:
        pass
    try:
        ip = socket.gethostbyname(socket.gethostname())
        if ip and not ip.startswith('127.'):
            return ip
    except Exception:
        pass
    return None


def sign_qr_table(table_id):
    """Return a short HMAC signature binding QR menu URLs to a specific table ID."""
    secret = str(current_app.config.get('SECRET_KEY') or '').encode('utf-8')
    msg = f'qr-table:{int(table_id)}'.encode('utf-8')
    return hmac.new(secret, msg, hashlib.sha256).hexdigest()[:16]


def verify_qr_table(table_id, sig):
    """Verify QR table HMAC signature safely in constant time."""
    if not sig or int(table_id or 0) <= 0:
        return False
    expected = sign_qr_table(table_id)
    return hmac.compare_digest(expected, str(sig).strip())


def consume_request_nonce(nonce):
    """Atomically claim a form submission nonce in SQLite to stop double submits."""
    if not nonce or len(nonce) < 8:
        return False
    db = get_db()
    # Clean nonces older than 1 day opportunistically
    db.execute("DELETE FROM request_nonces WHERE created_at < datetime('now', 'localtime', '-1 day')")
    cur = db.execute('INSERT OR IGNORE INTO request_nonces (nonce) VALUES (?)', (str(nonce),))
    return cur.rowcount == 1


def append_order_note(existing_note, new_note):
    """Append a new order note without erasing earlier instructions."""
    old_clean = (existing_note or '').strip()
    new_clean = (new_note or '').strip()
    if not new_clean:
        return old_clean
    if not old_clean:
        return new_clean
    if new_clean.lower() in [part.strip().lower() for part in old_clean.split('|')]:
        return old_clean
    return f'{old_clean} | {new_clean}'


_LOGIN_LOCK = threading.Lock()
_LOGIN_FAILURES = {}


def _prune_login_failures(now, window_sec):
    stale_keys = []
    for k, stamps in _LOGIN_FAILURES.items():
        fresh = [ts for ts in stamps if now - ts < window_sec]
        if fresh:
            _LOGIN_FAILURES[k] = fresh
        else:
            stale_keys.append(k)
    for k in stale_keys:
        _LOGIN_FAILURES.pop(k, None)


def check_login_rate_limit(key, max_attempts=5, window_sec=300):
    """Return (allowed, retry_seconds) for login throttling per (IP, email)."""
    now = time.time()
    with _LOGIN_LOCK:
        _prune_login_failures(now, window_sec)
        stamps = _LOGIN_FAILURES.get(key, [])
        if len(stamps) >= max_attempts:
            retry = int(max(1, window_sec - (now - stamps[0])))
            return False, retry
        return True, 0


def record_login_failure(key, window_sec=300):
    now = time.time()
    with _LOGIN_LOCK:
        _prune_login_failures(now, window_sec)
        stamps = _LOGIN_FAILURES.get(key, [])
        stamps.append(now)
        _LOGIN_FAILURES[key] = stamps


def clear_login_failures(key):
    with _LOGIN_LOCK:
        _LOGIN_FAILURES.pop(key, None)
