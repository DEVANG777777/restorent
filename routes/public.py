import hmac
import secrets
from flask import Blueprint, redirect, render_template, request, session, url_for
from database import get_db
from helpers import log_activity, sync_table_status

public_bp = Blueprint('public', __name__, url_prefix='/public')

MAX_QR_ITEM_QTY = 20


@public_bp.route('/menu', methods=['GET', 'POST'])
def menu():
    db = get_db()
    try:
        table_id = int(request.args.get('table_id', 0))
    except ValueError:
        table_id = 0
    table_param = (request.args.get('table') or request.args.get('table_number') or '').strip()

    table = None
    if table_id > 0:
        table = db.execute('SELECT * FROM restaurant_tables WHERE id = ? LIMIT 1', (table_id,)).fetchone()
    if not table and table_param:
        table = db.execute('SELECT * FROM restaurant_tables WHERE table_number = ? LIMIT 1', (table_param,)).fetchone()
    if table:
        table_id = int(table['id'])

    order_success = request.args.get('ordered') == '1'
    order_error = ''

    if table and request.method == 'POST' and request.form.get('action') == 'self_order':
        submitted_nonce = request.form.get('order_nonce', '').strip()
        expected_nonce = session.get('qr_order_nonce', '')
        if not expected_nonce or not submitted_nonce or not hmac.compare_digest(expected_nonce, submitted_nonce):
            order_error = 'Order form expired or already submitted. Please review the menu and submit again if needed.'
        else:
            notes = request.form.get('notes', '').strip()
            selected = {}
            qty_exceeded = False
            for key, val in request.form.items():
                if key.startswith('items[') and key.endswith(']'):
                    try:
                        item_id = int(key[6:-1])
                        qty = int(val)
                        if qty > MAX_QR_ITEM_QTY:
                            qty_exceeded = True
                            break
                        if qty > 0:
                            selected[item_id] = qty
                    except ValueError:
                        continue

            if qty_exceeded:
                order_error = f'Maximum {MAX_QR_ITEM_QTY} units per item allowed via QR menu. Please ask a waiter for bulk orders.'
            elif not selected:
                order_error = 'Please select at least one item.'
            else:
                placeholders = ','.join(['?'] * len(selected))
                valid_items = db.execute(
                    f"""
                    SELECT menu_items.*
                    FROM menu_items
                    INNER JOIN categories ON categories.id = menu_items.category_id
                    WHERE menu_items.id IN ({placeholders})
                    AND menu_items.is_available = 1
                    AND categories.status = "active"
                    """,
                    tuple(selected.keys()),
                ).fetchall()

                if not valid_items:
                    order_error = 'Selected items are currently unavailable.'
                else:
                    try:
                        existing = db.execute(
                            """
                            SELECT id, status, discount, tax
                            FROM orders
                            WHERE table_id = ?
                            AND status IN ("pending", "preparing", "served", "bill_pending")
                            ORDER BY id DESC
                            LIMIT 1
                            """,
                            (table_id,),
                        ).fetchone()

                        if existing:
                            order_id = int(existing['id'])
                            existing_discount = float(existing['discount'])
                            existing_tax = float(existing['tax'])
                            next_status = 'bill_pending' if existing['status'] == 'bill_pending' else 'pending'
                            if notes:
                                db.execute(
                                    'UPDATE orders SET notes = COALESCE(NULLIF(?, ""), notes) WHERE id = ?',
                                    (notes, order_id),
                                )
                        else:
                            waiter = db.execute(
                                """
                                SELECT id FROM users
                                WHERE status = "active"
                                AND role IN ("waiter", "manager", "master_admin")
                                ORDER BY CASE role
                                    WHEN "waiter" THEN 1
                                    WHEN "manager" THEN 2
                                    ELSE 3
                                END, id
                                LIMIT 1
                                """
                            ).fetchone()
                            waiter_id = int(waiter['id']) if waiter else 1
                            order_number = 'QR-' + secrets.token_hex(3).upper()
                            cur = db.execute(
                                'INSERT INTO orders (order_number, table_id, waiter_id, status, notes) VALUES (?, ?, ?, "pending", ?)',
                                (order_number, table_id, waiter_id, notes),
                            )
                            order_id = int(cur.lastrowid)
                            existing_discount = 0.0
                            existing_tax = 0.0
                            next_status = 'pending'

                        for menu_item in valid_items:
                            item_id = int(menu_item['id'])
                            qty = selected[item_id]
                            line = round(float(menu_item['price']) * qty, 2)
                            db.execute(
                                """
                                INSERT INTO order_items (order_id, menu_item_id, item_name, quantity, price, line_total)
                                VALUES (?, ?, ?, ?, ?, ?)
                                """,
                                (order_id, item_id, menu_item['item_name'], qty, menu_item['price'], line),
                            )

                        subtotal_row = db.execute(
                            'SELECT COALESCE(SUM(line_total), 0) FROM order_items WHERE order_id = ?',
                            (order_id,),
                        ).fetchone()
                        subtotal = round(float(subtotal_row[0]), 2) if subtotal_row else 0.0
                        total = round(max(0.0, subtotal - existing_discount + existing_tax), 2)
                        db.execute(
                            """
                            UPDATE orders
                            SET subtotal = ?, total = ?, status = ?
                            WHERE id = ?
                            """,
                            (subtotal, total, next_status, order_id),
                        )
                        sync_table_status(table_id)
                        db.commit()

                        session.pop('qr_order_nonce', None)
                        log_activity(
                            'ORDER_PLACED',
                            f"QR self-order placed for Table {table['table_number']} | Order #{order_id} | Items: {len(valid_items)}",
                        )
                        return redirect(url_for('public.menu', table_id=table_id, ordered=1))
                    except Exception:
                        db.rollback()
                        order_error = 'Unable to place order. Please call the waiter.'

    qr_nonce = secrets.token_hex(12)
    session['qr_order_nonce'] = qr_nonce

    top_items = []
    try:
        top_rows = db.execute(
            'SELECT menu_item_id, SUM(quantity) AS total_qty FROM order_items GROUP BY menu_item_id ORDER BY total_qty DESC LIMIT 3'
        ).fetchall()
        top_items = [int(r['menu_item_id']) for r in top_rows]
    except Exception:
        pass

    menu_rows = db.execute(
        """
        SELECT menu_items.*, categories.name AS category_name
        FROM menu_items
        INNER JOIN categories ON categories.id = menu_items.category_id
        WHERE menu_items.is_available = 1 AND categories.status = "active"
        ORDER BY categories.name, menu_items.item_name
        """
    ).fetchall()

    page_title = f"Menu - Table {table['table_number']}" if table else 'Menu'
    return render_template(
        'public/menu.html',
        page_title=page_title,
        table=table,
        table_id=table_id,
        menu=menu_rows,
        top_items=top_items,
        order_success=order_success,
        order_error=order_error,
        qr_nonce=qr_nonce,
        max_qr_qty=MAX_QR_ITEM_QTY,
    )
