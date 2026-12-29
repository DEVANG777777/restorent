from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from database import get_db
from helpers import can_access, format_dt, log_activity, login_required, parse_ts, role_required, sync_table_status

kitchen_bp = Blueprint('kitchen', __name__, url_prefix='/kitchen')


@kitchen_bp.route('/', methods=['GET', 'POST'])
@login_required
@role_required('master_admin', 'manager', 'chef')
def index():
    db = get_db()
    if request.method == 'POST':
        try:
            order_id = int(request.form.get('order_id', 0))
        except ValueError:
            order_id = 0
        status = request.form.get('status', 'preparing')
        if status not in ('preparing', 'served', 'cancelled'):
            status = 'preparing'

        try:
            order = db.execute(
                'SELECT id, table_id, status, discount, tax FROM orders WHERE id = ? AND status IN ("pending", "preparing", "served", "bill_pending") LIMIT 1',
                (order_id,),
            ).fetchone()
            if order:
                if status == 'preparing':
                    # Only advance unserved items; preserve items already served!
                    db.execute(
                        'UPDATE order_items SET status = "preparing" WHERE order_id = ? AND status = "pending"',
                        (order_id,),
                    )
                    if order['status'] == 'pending':
                        db.execute('UPDATE orders SET status = "preparing" WHERE id = ?', (order_id,))
                    msg = 'Order marked as preparing.'

                elif status == 'served':
                    db.execute(
                        'UPDATE order_items SET status = "served" WHERE order_id = ? AND status != "served"',
                        (order_id,),
                    )
                    next_order_status = 'bill_pending' if order['status'] == 'bill_pending' else 'served'
                    db.execute('UPDATE orders SET status = ? WHERE id = ?', (next_order_status, order_id))
                    msg = 'Order marked as served.'

                else:  # cancelled
                    served_cnt_row = db.execute(
                        'SELECT COUNT(*) FROM order_items WHERE order_id = ? AND status = "served"',
                        (order_id,),
                    ).fetchone()
                    served_cnt = int(served_cnt_row[0]) if served_cnt_row else 0

                    if served_cnt == 0:
                        db.execute('UPDATE orders SET status = "cancelled" WHERE id = ?', (order_id,))
                        sync_table_status(order['table_id'])
                        msg = 'Order cancelled.'
                    else:
                        # Cancel only unserved add-on items; never erase already served food from bill
                        db.execute('DELETE FROM order_items WHERE order_id = ? AND status != "served"', (order_id,))
                        sub_row = db.execute(
                            'SELECT COALESCE(SUM(line_total), 0) FROM order_items WHERE order_id = ?',
                            (order_id,),
                        ).fetchone()
                        subtotal = round(float(sub_row[0]), 2) if sub_row else 0.0
                        total = round(max(0.0, subtotal - float(order['discount']) + float(order['tax'])), 2)
                        kept_status = 'bill_pending' if order['status'] == 'bill_pending' else 'served'
                        db.execute(
                            'UPDATE orders SET subtotal = ?, total = ?, status = ? WHERE id = ?',
                            (subtotal, total, kept_status, order_id),
                        )
                        sync_table_status(order['table_id'])
                        msg = 'Unserved items cancelled; served food kept on bill.'

                db.commit()
                log_activity('KITCHEN_STATUS', f"Order #{order_id}: {msg} ({status.upper()})")
                flash(msg, 'success')
        except Exception:
            db.rollback()
            flash('Unable to update order status.', 'error')

        return redirect(url_for('kitchen.index'))

    orders = db.execute(
        """
        SELECT orders.*, restaurant_tables.table_number, users.name AS waiter_name
        FROM orders
        INNER JOIN restaurant_tables ON restaurant_tables.id = orders.table_id
        INNER JOIN users ON users.id = orders.waiter_id
        WHERE (
            orders.status IN ("pending", "preparing")
            OR (
                orders.status = "bill_pending"
                AND EXISTS (
                    SELECT 1 FROM order_items oi
                    WHERE oi.order_id = orders.id AND oi.status != "served"
                )
            )
        )
        ORDER BY orders.created_at ASC
        """
    ).fetchall()

    order_cards = []
    for order in orders:
        items = db.execute('SELECT * FROM order_items WHERE order_id = ? ORDER BY id', (order['id'],)).fetchall()
        order_cards.append({
            'id': order['id'],
            'order_number': order['order_number'],
            'table_number': order['table_number'],
            'status': order['status'],
            'waiter_name': order['waiter_name'],
            'notes': order['notes'],
            'ordered_at': parse_ts(order['created_at']),
            'items': items,
        })

    return render_template('kitchen/index.html', page_title='Kitchen Panel', orders=order_cards)


@kitchen_bp.route('/item_status', methods=['POST'])
@login_required
@role_required('master_admin', 'manager', 'chef')
def item_status():
    try:
        item_id = int(request.form.get('item_id', 0))
    except ValueError:
        item_id = 0
    status = request.form.get('status', '')
    if not item_id or status not in ('pending', 'preparing', 'served'):
        return jsonify({'ok': False, 'msg': 'Invalid input'})

    try:
        db = get_db()
        db.execute('UPDATE order_items SET status = ? WHERE id = ?', (status, item_id))
        db.commit()
        return jsonify({'ok': True, 'status': status})
    except Exception:
        return jsonify({'ok': False, 'msg': 'DB error'})


@kitchen_bp.route('/kot')
@login_required
@role_required('master_admin', 'manager', 'chef', 'waiter')
def kot():
    try:
        order_id = int(request.args.get('order_id', 0))
    except ValueError:
        order_id = 0

    db = get_db()
    order = db.execute(
        """
        SELECT orders.*, restaurant_tables.table_number, users.name AS waiter_name
        FROM orders
        INNER JOIN restaurant_tables ON restaurant_tables.id = orders.table_id
        INNER JOIN users ON users.id = orders.waiter_id
        WHERE orders.id = ?
        LIMIT 1
        """,
        (order_id,),
    ).fetchone()

    if not order:
        flash('Order not found.', 'error')
        return redirect(url_for('kitchen.index') if can_access(['chef']) else url_for('waiter.index'))

    items = db.execute('SELECT * FROM order_items WHERE order_id = ? ORDER BY id', (order_id,)).fetchall()
    order_time = format_dt(order['created_at'], '%d-%m-%Y %I:%M %p')
    back_url = (
        url_for('kitchen.index')
        if can_access(['chef'])
        else url_for('waiter.order', table_id=int(order['table_id']))
    )

    return render_template(
        'kitchen/kot.html',
        order=order,
        items=items,
        order_time=order_time,
        back_url=back_url,
        page_title=f"KOT {order['order_number']}",
    )
