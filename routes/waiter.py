import secrets
from datetime import datetime
from flask import Blueprint, flash, redirect, render_template, request, url_for
from database import get_db
from helpers import (
    append_order_note,
    consume_request_nonce,
    current_user,
    log_activity,
    login_required,
    order_payable_total,
    parse_ts,
    role_required,
    sign_qr_table,
    sync_table_status,
)

waiter_bp = Blueprint('waiter', __name__, url_prefix='/waiter')


@waiter_bp.route('/')
@login_required
@role_required('master_admin', 'manager', 'waiter')
def index():
    db = get_db()
    tables = db.execute('SELECT * FROM restaurant_tables ORDER BY table_number').fetchall()
    table_cards = []
    for table in tables:
        active_order = db.execute(
            """
            SELECT id, order_number, status, subtotal, discount, tax, total, created_at
            FROM orders
            WHERE table_id = ?
            AND status IN ("pending", "preparing", "served", "bill_pending")
            ORDER BY id DESC
            LIMIT 1
            """,
            (table['id'],),
        ).fetchone()
        table_total = order_payable_total(active_order) if active_order else 0.0
        order_ts = parse_ts(active_order['created_at']) if active_order else 0
        table_cards.append({
            'id': table['id'],
            'table_number': table['table_number'],
            'status': table['status'],
            'table_total': table_total,
            'order_ts': order_ts,
        })

    return render_template('waiter/index.html', page_title='Waiter Panel', tables=table_cards)


@waiter_bp.route('/order', methods=['GET', 'POST'])
@login_required
@role_required('master_admin', 'manager', 'waiter')
def order():
    db = get_db()
    raw_table_id = request.args.get('table_id') or request.form.get('table_id') or '0'
    try:
        table_id = int(raw_table_id)
    except ValueError:
        table_id = 0
    table_param = (request.args.get('table') or request.args.get('table_number') or '').strip()

    table = None
    if table_id > 0:
        table = db.execute('SELECT * FROM restaurant_tables WHERE id = ? LIMIT 1', (table_id,)).fetchone()
    if not table and table_param:
        table = db.execute('SELECT * FROM restaurant_tables WHERE table_number = ? LIMIT 1', (table_param,)).fetchone()

    if not table:
        flash('Table not found.', 'error')
        return redirect(url_for('waiter.index'))

    table_id = int(table['id'])
    page_title = f"Table {table['table_number']} Order"

    if request.method == 'POST':
        order_nonce = request.form.get('order_nonce', '').strip()
        if order_nonce and not consume_request_nonce(order_nonce):
            flash('Duplicate order submission ignored.', 'error')
            return redirect(url_for('waiter.order', table_id=table_id))

        notes = request.form.get('notes', '').strip()
        selected = {}
        for key, val in request.form.items():
            if key.startswith('items[') and key.endswith(']'):
                try:
                    item_id = int(key[6:-1])
                    qty = int(val)
                    if qty > 0:
                        selected[item_id] = qty
                except ValueError:
                    continue

        if not selected:
            flash('Select at least one menu item.', 'error')
            return redirect(url_for('waiter.order', table_id=table_id))

        try:
            placeholders = ','.join(['?'] * len(selected))
            menu_items = db.execute(
                f"""
                SELECT menu_items.*, categories.status AS category_status
                FROM menu_items
                INNER JOIN categories ON categories.id = menu_items.category_id
                WHERE menu_items.id IN ({placeholders})
                AND menu_items.is_available = 1
                AND categories.status = "active"
                """,
                tuple(selected.keys()),
            ).fetchall()

            if len(menu_items) != len(selected):
                found_ids = {int(m['id']) for m in menu_items}
                missing_ids = [str(mid) for mid in selected if mid not in found_ids]
                db.rollback()
                flash(f"Some selected items are no longer available (IDs: {', '.join(missing_ids)}). Please refresh menu.", 'error')
                return redirect(url_for('waiter.order', table_id=table_id))

            existing_order = db.execute(
                """
                SELECT * FROM orders
                WHERE table_id = ?
                AND status IN ("pending", "preparing", "served", "bill_pending")
                ORDER BY id DESC
                LIMIT 1
                """,
                (table_id,),
            ).fetchone()

            if existing_order:
                order_id = int(existing_order['id'])
                existing_discount = float(existing_order['discount'])
                existing_tax = float(existing_order['tax'])
                next_status = 'bill_pending' if existing_order['status'] == 'bill_pending' else 'pending'
                merged_notes = append_order_note(existing_order['notes'], notes)
            else:
                order_number = 'ORD' + datetime.now().strftime('%y%m%d%H%M%S') + str(secrets.randbelow(900) + 100)
                cur = db.execute(
                    'INSERT INTO orders (order_number, table_id, waiter_id, notes) VALUES (?, ?, ?, ?)',
                    (order_number, table_id, current_user()['id'], notes),
                )
                order_id = int(cur.lastrowid)
                existing_discount = 0.0
                existing_tax = 0.0
                next_status = 'pending'
                merged_notes = notes

            for menu_item in menu_items:
                qty = selected[int(menu_item['id'])]
                line_total = round(qty * float(menu_item['price']), 2)
                db.execute(
                    """
                    INSERT INTO order_items (order_id, menu_item_id, item_name, quantity, price, line_total)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (order_id, menu_item['id'], menu_item['item_name'], qty, menu_item['price'], line_total),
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
                SET subtotal = ?, total = ?, status = ?, notes = ?
                WHERE id = ?
                """,
                (subtotal, total, next_status, merged_notes, order_id),
            )
            sync_table_status(table_id)
            db.commit()

            log_activity('ORDER_PLACED', f"Order placed for Table {table['table_number']} | Order #{order_id} | Items: {len(selected)}")
            flash('Order sent to kitchen.', 'success')
        except Exception:
            db.rollback()
            flash('Unable to place order.', 'error')

        return redirect(url_for('waiter.order', table_id=table_id))

    active_order = db.execute(
        """
        SELECT * FROM orders
        WHERE table_id = ?
        AND status IN ("pending", "preparing", "served", "bill_pending")
        ORDER BY id DESC
        LIMIT 1
        """,
        (table_id,),
    ).fetchone()

    order_items = []
    if active_order:
        order_items = db.execute(
            'SELECT * FROM order_items WHERE order_id = ? ORDER BY id DESC',
            (active_order['id'],),
        ).fetchall()

    menu = db.execute(
        """
        SELECT menu_items.*, categories.name AS category_name
        FROM menu_items
        INNER JOIN categories ON categories.id = menu_items.category_id
        WHERE menu_items.is_available = 1
        AND categories.status = "active"
        ORDER BY categories.name, menu_items.item_name
        """
    ).fetchall()

    return render_template(
        'waiter/order.html',
        page_title=page_title,
        table=table,
        table_id=table_id,
        active_order=active_order,
        order_items=order_items,
        menu=menu,
        order_nonce=secrets.token_hex(12),
        qr_sig=sign_qr_table(table_id),
    )
