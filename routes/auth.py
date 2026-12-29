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
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')

        if not email or not password:
            error = 'Please enter email and password.'
        else:
            try:
                user = db.execute(
                    'SELECT * FROM users WHERE email = ? AND status = "active" LIMIT 1',
                    (email,),
                ).fetchone()

                if user and check_password_hash(user['password'], password):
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

                log_activity('LOGIN_FAILED', f'Failed login attempt for email: {email}')
                error = 'Invalid login details.'
            except Exception:
                error = 'Database error. Please restart the server.'

    return render_template('login.html', error=error, email=email)


@auth_bp.route('/logout')
def logout():
    log_activity('LOGOUT', 'User logged out.')
    session.clear()
    return redirect(url_for('auth.login'))
