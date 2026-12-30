import secrets
from flask import Blueprint, redirect, render_template, request, url_for
from database import get_db
from helpers import (
    append_order_note,
    consume_request_nonce,
    is_lan_or_local_request,
    is_local_request,
    log_activity,
    sync_table_status,
    verify_qr_table,
)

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
    sig = (request.args.get('sig') or request.form.get('sig') or '').strip()

    table = None
    if table_id > 0:
        table = db.execute('SELECT * FROM restaurant_tables WHERE id = ? LIMIT 1', (table_id,)).fetchone()
    if not table and table_param:
        table = db.execute('SELECT * FROM restaurant_tables WHERE table_number = ? LIMIT 1', (table_param,)).fetchone()
    if table:
        table_id = int(table['id'])

    order_success = request.args.get('ordered') == '1'
    order_error = ''
    qr_valid = True

    if not is_lan_or_local_request():
        qr_valid = False
        order_error = 'QR ordering is only available while connected to the restaurant Wi-Fi.'
    elif table and (not is_local_request() or sig):
        if not verify_qr_table(table_id, sig):
            qr_valid = False
            order_error = 'Invalid or expired table QR link. Please scan the table QR code directly at the restaurant.'

    bill_locked = False
    if table and qr_valid:
        bill_row = db.execute(
            'SELECT id FROM orders WHERE table_id = ? AND status = "bill_pending" LIMIT 1',
            (table_id,),
        ).fetchone()
        if bill_row:
            bill_locked = True

    if table and qr_valid and request.method == 'POST' and request.form.get('action') == 'self_order':
        submitted_nonce = request.form.get('order_nonce', '').strip()
        if bill_locked:
            order_error = 'Bill has already been generated for this table. Please ask the waiter to add more items.'
        elif not consume_request_nonce(submitted_nonce):
            order_error = 'Order already submitted or form expired. Please refresh and try again.'
        else:
            db.commit()  # Persist consumed nonce immediately so parallel submits cannot reuse it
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

                if len(valid_items) != len(selected):
                    order_error = 'One or more selected items are currently unavailable. Please review the menu and try again.'
                else:
                    try:
                        existing = db.execute(
                            """
                            SELECT id, status, discount, tax, notes
                            FROM orders
                            WHERE table_id = ?
                            AND status IN ("pending", "preparing", "served", "bill_pending")
                            ORDER BY id DESC
                            LIMIT 1
                            """,
                            (table_id,),
                        ).fetchone()

                        if existing and existing['status'] == 'bill_pending':
                            order_error = 'Bill has already been generated for this table. Please ask the waiter.'
                        else:
                            if existing:
                                order_id = int(existing['id'])
                                existing_discount = float(existing['discount'])
                                existing_tax = float(existing['tax'])
                                merged_notes = append_order_note(existing['notes'], notes)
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
                                merged_notes = notes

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
                                SET subtotal = ?, total = ?, status = "pending", notes = ?
                                WHERE id = ?
                                """,
                                (subtotal, total, merged_notes, order_id),
                            )
                            sync_table_status(table_id)
                            db.commit()

                            log_activity(
                                'ORDER_PLACED',
                                f"QR self-order placed for Table {table['table_number']} | Order #{order_id} | Items: {len(valid_items)}",
                            )
                            redir_params = {'table_id': table_id, 'ordered': 1}
                            if sig:
                                redir_params['sig'] = sig
                            return redirect(url_for('public.menu', **redir_params))
                    except Exception:
                        db.rollback()
                        order_error = 'Unable to place order. Please call the waiter.'

    qr_nonce = secrets.token_hex(12)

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
        qr_valid=qr_valid,
        bill_locked=bill_locked,
        sig=sig,
        max_qr_qty=MAX_QR_ITEM_QTY,
    )
