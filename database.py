import sqlite3
from datetime import date
from flask import current_app, g
from werkzeug.security import generate_password_hash


def get_db():
    """Return per-request SQLite database connection with Row factory and FK enabled."""
    if 'db' not in g:
        conn = sqlite3.connect(current_app.config['DB_PATH'])
        conn.row_factory = sqlite3.Row
        conn.execute('PRAGMA foreign_keys = ON;')
        g.db = conn
    return g.db


def close_db(exception=None):
    """Close the per-request SQLite database connection."""
    conn = g.pop('db', None)
    if conn is not None:
        conn.close()


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('master_admin', 'manager', 'waiter', 'chef', 'cashier')),
    status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active', 'inactive')),
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS restaurant_tables (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    table_number INTEGER NOT NULL UNIQUE,
    capacity INTEGER NOT NULL DEFAULT 4,
    status TEXT NOT NULL DEFAULT 'free' CHECK(status IN ('free', 'occupied', 'bill_pending')),
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active', 'inactive'))
);

CREATE TABLE IF NOT EXISTS menu_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id INTEGER NOT NULL,
    item_name TEXT NOT NULL,
    price REAL NOT NULL,
    is_available INTEGER NOT NULL DEFAULT 1,
    is_veg INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (category_id) REFERENCES categories(id) ON UPDATE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_menu_items_category ON menu_items(category_id);

CREATE TABLE IF NOT EXISTS staff (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    role TEXT NOT NULL,
    phone TEXT DEFAULT NULL,
    joining_date TEXT NOT NULL,
    basic_salary REAL NOT NULL DEFAULT 0.0,
    status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active', 'inactive')),
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_number TEXT NOT NULL UNIQUE,
    table_id INTEGER NOT NULL,
    waiter_id INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending', 'preparing', 'served', 'bill_pending', 'paid', 'cancelled')),
    subtotal REAL NOT NULL DEFAULT 0.0,
    discount REAL NOT NULL DEFAULT 0.0,
    tax REAL NOT NULL DEFAULT 0.0,
    total REAL NOT NULL DEFAULT 0.0,
    notes TEXT DEFAULT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (table_id) REFERENCES restaurant_tables(id) ON UPDATE CASCADE,
    FOREIGN KEY (waiter_id) REFERENCES users(id) ON UPDATE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_orders_table ON orders(table_id);
CREATE INDEX IF NOT EXISTS idx_orders_waiter ON orders(waiter_id);
CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);

CREATE TRIGGER IF NOT EXISTS trg_orders_updated_at
AFTER UPDATE ON orders
FOR EACH ROW
WHEN NEW.updated_at = OLD.updated_at
BEGIN
    UPDATE orders SET updated_at = datetime('now', 'localtime') WHERE id = OLD.id;
END;

CREATE TABLE IF NOT EXISTS order_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL,
    menu_item_id INTEGER NOT NULL,
    item_name TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    price REAL NOT NULL,
    line_total REAL NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending', 'preparing', 'served')),
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (menu_item_id) REFERENCES menu_items(id) ON UPDATE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_order_items_order ON order_items(order_id);
CREATE INDEX IF NOT EXISTS idx_order_items_menu_item ON order_items(menu_item_id);

CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL,
    amount REAL NOT NULL,
    payment_mode TEXT NOT NULL CHECK(payment_mode IN ('cash', 'upi', 'card')),
    paid_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (order_id) REFERENCES orders(id) ON UPDATE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_payments_order ON payments(order_id);

CREATE TABLE IF NOT EXISTS attendance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    staff_id INTEGER NOT NULL,
    attendance_date TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('present', 'absent', 'half_day', 'leave')),
    overtime_hours REAL NOT NULL DEFAULT 0.0,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE(staff_id, attendance_date),
    FOREIGN KEY (staff_id) REFERENCES staff(id) ON DELETE CASCADE ON UPDATE CASCADE
);

CREATE TABLE IF NOT EXISTS salary_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    staff_id INTEGER NOT NULL,
    salary_month TEXT NOT NULL,
    basic_salary REAL NOT NULL,
    present_days REAL NOT NULL DEFAULT 0.0,
    paid_leave_days REAL DEFAULT NULL,
    leave_days REAL NOT NULL DEFAULT 0.0,
    overtime_amount REAL NOT NULL DEFAULT 0.0,
    bonus REAL NOT NULL DEFAULT 0.0,
    advance REAL NOT NULL DEFAULT 0.0,
    deductions REAL NOT NULL DEFAULT 0.0,
    extra_deductions REAL DEFAULT NULL,
    net_salary REAL NOT NULL DEFAULT 0.0,
    status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending', 'paid')),
    paid_at TEXT DEFAULT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE(staff_id, salary_month),
    FOREIGN KEY (staff_id) REFERENCES staff(id) ON DELETE CASCADE ON UPDATE CASCADE
);

CREATE TABLE IF NOT EXISTS activity_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER DEFAULT NULL,
    user_name TEXT DEFAULT NULL,
    role TEXT DEFAULT NULL,
    action TEXT NOT NULL,
    description TEXT DEFAULT NULL,
    ip_address TEXT DEFAULT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE INDEX IF NOT EXISTS idx_activity_user ON activity_logs(user_id);
CREATE INDEX IF NOT EXISTS idx_activity_created ON activity_logs(created_at);

CREATE TABLE IF NOT EXISTS request_nonces (
    nonce TEXT PRIMARY KEY,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
"""


def init_db():
    """Initialize SQLite schema and seed default demo records if empty."""
    conn = get_db()
    conn.executescript(SCHEMA_SQL)

    sal_cols = {row['name'] for row in conn.execute('PRAGMA table_info(salary_records)').fetchall()}
    altered = False
    if 'paid_leave_days' not in sal_cols:
        conn.execute('ALTER TABLE salary_records ADD COLUMN paid_leave_days REAL DEFAULT NULL')
        altered = True
    if 'extra_deductions' not in sal_cols:
        conn.execute('ALTER TABLE salary_records ADD COLUMN extra_deductions REAL DEFAULT NULL')
        altered = True
    if altered:
        conn.commit()

    user_count = conn.execute('SELECT COUNT(*) FROM users').fetchone()[0]
    if user_count == 0:
        default_hash = generate_password_hash('password')
        users_seed = [
            ('Master Admin', 'admin@restaurant.test', default_hash, 'master_admin'),
            ('Manager', 'manager@restaurant.test', default_hash, 'manager'),
            ('Waiter One', 'waiter@restaurant.test', default_hash, 'waiter'),
            ('Kitchen Chef', 'kitchen@restaurant.test', default_hash, 'chef'),
            ('Cashier', 'cashier@restaurant.test', default_hash, 'cashier'),
        ]
        conn.executemany(
            'INSERT INTO users (name, email, password, role) VALUES (?, ?, ?, ?)',
            users_seed,
        )

        tables_seed = [
            (1, 4), (2, 4), (3, 4), (4, 4), (5, 4),
            (6, 6), (7, 6), (8, 2), (9, 2), (10, 8),
        ]
        conn.executemany(
            'INSERT INTO restaurant_tables (table_number, capacity) VALUES (?, ?)',
            tables_seed,
        )

        categories_seed = [
            ('Punjabi',), ('Chinese',), ('Pizza',), ('Drinks',), ('Dessert',),
        ]
        conn.executemany('INSERT INTO categories (name) VALUES (?)', categories_seed)

        menu_seed = [
            (1, 'Paneer Butter Masala', 180.00),
            (1, 'Butter Roti', 25.00),
            (1, 'Dal Fry', 120.00),
            (2, 'Manchurian Dry', 140.00),
            (2, 'Hakka Noodles', 130.00),
            (3, 'Margherita Pizza', 160.00),
            (3, 'Cheese Burst Pizza', 240.00),
            (4, 'Cold Coffee', 90.00),
            (4, 'Fresh Lime Soda', 60.00),
            (5, 'Chocolate Brownie', 110.00),
        ]
        conn.executemany(
            'INSERT INTO menu_items (category_id, item_name, price) VALUES (?, ?, ?)',
            menu_seed,
        )

        today_str = date.today().isoformat()
        staff_seed = [
            ('Rahul Waiter', 'Waiter', '9876543210', today_str, 12000.00),
            ('Amit Chef', 'Chef', '9876543211', today_str, 18000.00),
            ('Neha Cashier', 'Cashier', '9876543212', today_str, 15000.00),
        ]
        conn.executemany(
            'INSERT INTO staff (full_name, role, phone, joining_date, basic_salary) VALUES (?, ?, ?, ?, ?)',
            staff_seed,
        )
        conn.commit()
