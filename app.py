import os
from datetime import datetime
from flask import Flask, request, send_from_directory, url_for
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


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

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
            {'label': 'Dashboard',  'icon': '📊', 'endpoint': 'main.dashboard',       'roles': ['manager', 'waiter', 'chef', 'cashier']},
            {'label': 'Users',      'icon': '👥', 'endpoint': 'admin.users',          'roles': ['master_admin']},
            {'label': 'Tables',     'icon': '🪑', 'endpoint': 'admin.tables',         'roles': ['master_admin', 'manager']},
            {'label': 'Menu',       'icon': '🍽️', 'endpoint': 'admin.menu',           'roles': ['master_admin', 'manager']},
            {'label': 'Staff',      'icon': '👔', 'endpoint': 'admin.staff',          'roles': ['master_admin', 'manager']},
            {'label': 'Attendance', 'icon': '📅', 'endpoint': 'admin.attendance',     'roles': ['master_admin', 'manager']},
            {'label': 'Salary',     'icon': '💵', 'endpoint': 'admin.salary',         'roles': ['master_admin', 'manager']},
            {'label': 'Waiter',     'icon': '📱', 'endpoint': 'waiter.index',         'roles': ['master_admin', 'manager', 'waiter']},
            {'label': 'QR Menu',    'icon': '📲', 'endpoint': 'admin.qr_menu',        'roles': ['master_admin', 'manager', 'waiter']},
            {'label': 'Kitchen',    'icon': '🍳', 'endpoint': 'kitchen.index',        'roles': ['master_admin', 'manager', 'chef']},
            {'label': 'Billing',    'icon': '💳', 'endpoint': 'cashier.index',        'roles': ['master_admin', 'manager', 'cashier']},
            {'label': 'Reports',    'icon': '📈', 'endpoint': 'main.reports',         'roles': ['master_admin', 'manager', 'cashier']},
            {'label': 'Activity',   'icon': '📋', 'endpoint': 'admin.activity_log',   'roles': ['master_admin', 'manager']},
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

if __name__ == '__main__':
    host = os.environ.get('FLASK_HOST', '127.0.0.1')
    port = int(os.environ.get('FLASK_PORT', '5000'))
    debug = os.environ.get('FLASK_DEBUG', '0') == '1'
    app.run(host=host, port=port, debug=debug)
