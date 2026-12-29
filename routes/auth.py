from flask import Blueprint, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash
from database import get_db
from helpers import current_user, log_activity

auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/')
def index():
    if current_user():
        return redirect(url_for('main.dashboard'))
    return redirect(url_for('auth.login'))


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user():
        return redirect(url_for('main.dashboard'))

    db = get_db()
    error = ''
    email = ''

    if request.method == 'POST':
        quick_user_id = request.form.get('quick_user_id', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')

        try:
            user = None
            if quick_user_id:
                try:
                    uid = int(quick_user_id)
                except ValueError:
                    uid = 0
                if uid > 0:
                    user = db.execute(
                        'SELECT * FROM users WHERE id = ? AND status = "active" LIMIT 1',
                        (uid,),
                    ).fetchone()
            elif email:
                candidate = db.execute(
                    'SELECT * FROM users WHERE email = ? AND status = "active" LIMIT 1',
                    (email,),
                ).fetchone()
                # Allow passwordless login when password is left blank; verify if entered
                if candidate and (password == '' or check_password_hash(candidate['password'], password)):
                    user = candidate
            else:
                error = 'Please select an account or enter your email.'

            if user:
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
                log_activity('LOGIN', f"User logged in: {user['name']} ({user['role']})")
                return redirect(url_for('main.dashboard'))

            if not error:
                log_activity('LOGIN_FAILED', f'Failed login attempt for email: {email or quick_user_id}')
                error = 'Invalid login details.'
        except Exception:
            error = 'Database error. Please restart the server.'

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

    return render_template('login.html', error=error, email=email, quick_users=quick_users)


@auth_bp.route('/logout')
def logout():
    log_activity('LOGOUT', 'User logged out.')
    session.clear()
    return redirect(url_for('auth.login'))
