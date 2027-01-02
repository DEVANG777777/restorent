import os
import re
from datetime import datetime
from flask import Flask, request, send_from_directory, url_for
from flask.sessions import SecureCookieSessionInterface
from config import Config
from database import close_db, init_db
from helpers import (
    badge_class,
    can_access,
    csrf_field,
    csrf_token,
    current_user,
    money,
    order_status_label,
    role_label,
    table_status_label,
    verify_csrf,
)
from routes.admin import admin_bp
from routes.auth import auth_bp
from routes.cashier import cashier_bp
from routes.kitchen import kitchen_bp
from routes.main import main_bp
from routes.public import public_bp
from routes.waiter import waiter_bp


_TAB_PATH_RE = re.compile(r'^/tab/([a-z0-9_-]{1,20})(/.*)?$')


class _TabSlotMiddleware:
    """Map /tab/<slot>/... to SCRIPT_NAME=/tab/<slot> for isolated multi-tab sessions."""

    def __init__(self, wsgi_app):
        self.wsgi_app = wsgi_app

    def __call__(self, environ, start_response):
        path_info = environ.get('PATH_INFO', '')
        match = _TAB_PATH_RE.match(path_info)
        if match:
            slot = match.group(1)
            rest = match.group(2) or '/'
            environ['SCRIPT_NAME'] = environ.get('SCRIPT_NAME', '').rstrip('/') + f'/tab/{slot}'
            environ['PATH_INFO'] = rest
            environ['SR_TAB_SLOT'] = slot
        return self.wsgi_app(environ, start_response)


class _SlotSessionInterface(SecureCookieSessionInterface):
    """Use separate cookie names & paths per /tab/<slot> so 5 roles stay logged in together."""

    def get_cookie_name(self, app):
        try:
            slot = request.environ.get('SR_TAB_SLOT')
            if slot:
                return f'sr_session_{slot}'
        except RuntimeError:
            pass
        return super().get_cookie_name(app)

    def get_cookie_path(self, app):
        try:
            slot = request.environ.get('SR_TAB_SLOT')
            if slot:
                return f'/tab/{slot}'
        except RuntimeError:
            pass
        return super().get_cookie_path(app)


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    app.session_interface = _SlotSessionInterface()
    app.wsgi_app = _TabSlotMiddleware(app.wsgi_app)

    # Register blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(waiter_bp)
    app.register_blueprint(kitchen_bp)
    app.register_blueprint(cashier_bp)
    app.register_blueprint(public_bp)

    @app.route('/favicon.ico')
    def favicon():
        return send_from_directory(
            os.path.join(app.root_path, 'static'),
            'app_icon.ico',
            mimetype='image/vnd.microsoft.icon',
        )

    @app.before_request
    def _csrf_protect():
        return verify_csrf()

    @app.after_request
    def _security_headers(response):
        response.headers['X-Frame-Options'] = 'SAMEORIGIN'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-XSS-Protection'] = '1; mode=block'
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        return response

    @app.context_processor
    def _inject_globals():
        nav_items = [
            {'label': 'Dashboard',  'icon': 'dashboard',        'endpoint': 'main.dashboard',     'roles': ['manager', 'waiter', 'chef', 'cashier']},
            {'label': 'Users',      'icon': 'group',            'endpoint': 'admin.users',        'roles': ['master_admin']},
            {'label': 'Tables',     'icon': 'table_restaurant', 'endpoint': 'admin.tables',       'roles': ['master_admin', 'manager']},
            {'label': 'Menu',       'icon': 'restaurant_menu',  'endpoint': 'admin.menu',         'roles': ['master_admin', 'manager']},
            {'label': 'Staff',      'icon': 'badge',            'endpoint': 'admin.staff',        'roles': ['master_admin', 'manager']},
            {'label': 'Attendance', 'icon': 'calendar_month',   'endpoint': 'admin.attendance',   'roles': ['master_admin', 'manager']},
            {'label': 'Salary',     'icon': 'payments',         'endpoint': 'admin.salary',       'roles': ['master_admin', 'manager']},
            {'label': 'Waiter',     'icon': 'smartphone',       'endpoint': 'waiter.index',       'roles': ['master_admin', 'manager', 'waiter']},
            {'label': 'QR Menu',    'icon': 'qr_code_2',        'endpoint': 'admin.qr_menu',      'roles': ['master_admin', 'manager', 'waiter']},
            {'label': 'Kitchen',    'icon': 'soup_kitchen',     'endpoint': 'kitchen.index',      'roles': ['master_admin', 'manager', 'chef']},
            {'label': 'Billing',    'icon': 'point_of_sale',    'endpoint': 'cashier.index',      'roles': ['master_admin', 'manager', 'cashier']},
            {'label': 'Reports',    'icon': 'trending_up',      'endpoint': 'main.reports',       'roles': ['master_admin', 'manager', 'cashier']},
            {'label': 'Activity',   'icon': 'list_alt',         'endpoint': 'admin.activity_log', 'roles': ['master_admin', 'manager']},
        ]
        return {
            'user': current_user(),
            'can_access': can_access,
            'csrf_token': csrf_token,
            'csrf_field': csrf_field,
            'money': money,
            'role_label': role_label,
            'table_status_label': table_status_label,
            'order_status_label': order_status_label,
            'badge_class': badge_class,
            'nav_items': nav_items,
            'current_endpoint': request.endpoint,
            'current_year': datetime.now().year,
        }

    app.teardown_appcontext(close_db)

    with app.app_context():
        init_db()

    return app


app = create_app()

def _open_five_role_tabs(port):
    """Wait until Flask is listening on localhost, then open 5 independent role tabs in browser."""
    import http.client
    import threading
    import time
    import webbrowser

    def _worker():
        base = f'http://127.0.0.1:{port}'
        deadline = time.time() + 15.0
        while time.time() < deadline:
            conn = None
            try:
                conn = http.client.HTTPConnection('127.0.0.1', port, timeout=1)
                conn.request('GET', '/login')
                conn.getresponse().read()
                break
            except Exception:
                time.sleep(0.15)
            finally:
                if conn is not None:
                    conn.close()
        else:
            return

        urls = [
            f'{base}/tab/admin/quick_login/master_admin',
            f'{base}/tab/manager/quick_login/manager',
            f'{base}/tab/waiter/quick_login/waiter',
            f'{base}/tab/kitchen/quick_login/chef',
            f'{base}/tab/cashier/quick_login/cashier',
        ]
        for idx, url in enumerate(urls):
            webbrowser.open_new_tab(url)
            time.sleep(1.0 if idx == 0 else 0.3)

    threading.Thread(target=_worker, daemon=True).start()


if __name__ == '__main__':
    import sys

    host = os.environ.get('FLASK_HOST', '127.0.0.1')
    port = int(os.environ.get('FLASK_PORT', '5000'))
    debug = os.environ.get('FLASK_DEBUG', '0') == '1'
    if '--open-tabs' in sys.argv:
        _open_five_role_tabs(port)
    app.run(host=host, port=port, debug=debug)
