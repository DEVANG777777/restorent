from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from database import get_db
from helpers import (
    check_login_rate_limit,
    clear_login_failures,
    current_user,
    is_local_request,
    log_activity,
    login_required,
    normalize_email,
    record_login_failure,
)

auth_bp = Blueprint('auth', __name__)

_ROLE_HOME = {
    'master_admin': 'main.dashboard',
    'manager': 'main.dashboard',
    'waiter': 'waiter.index',
    'chef': 'kitchen.index',
    'cashier': 'cashier.index',
}


def _clear_user_cache():
    request._sr_user_checked = False
    request._sr_current_user = None


def _set_user_session(user):
    csrf = session.get('_csrf_token')
    session.clear()
    if csrf:
        session['_csrf_token'] = csrf
    session['user'] = {
        'id': int(user['id']),
        'name': user['name'],
        'email': user['email'],
        'role': user['role'],
    }
    _clear_user_cache()
    log_activity('LOGIN', f"User logged in: {user['name']} ({user['role']})")


def _role_redirect(role):
    return redirect(url_for(_ROLE_HOME.get(role, 'main.dashboard')))


@auth_bp.route('/')
def index():
    user = current_user()
    if user:
        return _role_redirect(user.get('role'))
    return redirect(url_for('auth.login'))


@auth_bp.route('/quick_login/<role>')
def quick_login(role):
    """Auto-login active account for localhost multi-tab startup without password."""
    if not is_local_request():
        return redirect(url_for('auth.login'))

    db = get_db()
    user = db.execute(
        'SELECT * FROM users WHERE role = ? AND status = "active" ORDER BY id LIMIT 1',
        (role,),
    ).fetchone()
    if not user:
        return redirect(url_for('auth.login'))

    _set_user_session(user)
    return _role_redirect(user['role'])


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    existing = current_user()
    if existing:
        return _role_redirect(existing.get('role'))

    db = get_db()
    error = ''
    email = ''
    local_only = is_local_request()

    if request.method == 'POST':
        quick_user_id = request.form.get('quick_user_id', '').strip()
        email = normalize_email(request.form.get('email', ''))
        password = request.form.get('password', '')
        rate_key = f"{request.remote_addr or 'unknown'}|{email or quick_user_id}"

        allowed, retry_sec = check_login_rate_limit(rate_key)
        if not allowed:
            error = f'Too many failed login attempts. Try again in {retry_sec} seconds.'
        else:
            try:
                user = None
                if quick_user_id:
                    if local_only:
                        try:
                            uid = int(quick_user_id)
                        except ValueError:
                            uid = 0
                        if uid > 0:
                            user = db.execute(
                                'SELECT * FROM users WHERE id = ? AND status = "active" LIMIT 1',
                                (uid,),
                            ).fetchone()
                    else:
                        error = 'Quick login is disabled over Wi-Fi. Enter email and password.'
                elif email:
                    candidate = db.execute(
                        'SELECT * FROM users WHERE LOWER(email) = ? AND status = "active" LIMIT 1',
                        (email,),
                    ).fetchone()
                    if local_only:
                        # On localhost (Desktop App / start_server.bat), allow blank password or verify if entered
                        if candidate and (password == '' or check_password_hash(candidate['password'], password)):
                            user = candidate
                    else:
                        # On remote LAN/Wi-Fi requests, strictly require verified non-default password
                        if candidate and password and check_password_hash(candidate['password'], password):
                            if check_password_hash(candidate['password'], 'password'):
                                error = 'Default password cannot be used over Wi-Fi. Change password on the main PC first.'
                            else:
                                user = candidate
                else:
                    error = 'Please select an account or enter your email.' if local_only else 'Please enter email and password.'

                if user:
                    clear_login_failures(rate_key)
                    _set_user_session(user)
                    return _role_redirect(user['role'])

                record_login_failure(rate_key)
                if not error:
                    log_activity('LOGIN_FAILED', f'Failed login attempt for email: {email or quick_user_id}')
                    error = 'Invalid login details.'
            except Exception:
                error = 'Database error. Please restart the server.'

    quick_users = []
    if local_only:
        quick_users = db.execute(
            """
            SELECT id, name, email, role
            FROM users
            WHERE status = "active"
            ORDER BY CASE role
                WHEN 'master_admin' THEN 1
                WHEN 'manager' THEN 2
                WHEN 'waiter' THEN 3
                WHEN 'chef' THEN 4
                WHEN 'cashier' THEN 5
                ELSE 6
            END, name
            """
        ).fetchall()

    return render_template('login.html', error=error, email=email, quick_users=quick_users, is_local=local_only)


@auth_bp.route('/change_password', methods=['GET', 'POST'])
@login_required
def change_password():
    user = current_user()
    if request.method == 'POST':
        current_pw = request.form.get('current_password', '')
        new_pw = request.form.get('new_password', '')
        confirm_pw = request.form.get('confirm_password', '')

        db = get_db()
        row = db.execute('SELECT id, password FROM users WHERE id = ? LIMIT 1', (user['id'],)).fetchone()
        if not row or not check_password_hash(row['password'], current_pw):
            flash('Current password is incorrect.', 'error')
        elif len(new_pw) < 6:
            flash('New password must be at least 6 characters.', 'error')
        elif new_pw == 'password':
            flash('Please choose a password other than the default "password".', 'error')
        elif new_pw != confirm_pw:
            flash('New password and confirmation do not match.', 'error')
        else:
            db.execute(
                'UPDATE users SET password = ? WHERE id = ?',
                (generate_password_hash(new_pw), user['id']),
            )
            db.commit()
            log_activity('PASSWORD_CHANGED', f"Password updated for {user['name']}")
            flash('Password updated successfully.', 'success')
            return _role_redirect(user.get('role'))

    return render_template('change_password.html', page_title='Change Password')


@auth_bp.route('/logout')
def logout():
    log_activity('LOGOUT', 'User logged out.')
    session.clear()
    _clear_user_cache()
    return redirect(url_for('auth.login'))
