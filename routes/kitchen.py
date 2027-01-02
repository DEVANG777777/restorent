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
        if status not in ('preparing', 'served', 'cancelled', 'cancel_item'):
            status = 'preparing'

        try:
            order = db.execute(
                'SELECT id, table_id, status, discount, tax FROM orders WHERE id = ? AND status IN ("pending", "preparing", "served", "bill_pending", "paid") LIMIT 1',
                (order_id,),
            ).fetchone()
            if order:
                if status == 'preparing':
                    # Only advance pending items; preserve items already served!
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
                    if order['status'] not in ('bill_pending', 'paid'):
                        db.execute('UPDATE orders SET status = "served" WHERE id = ?', (order_id,))
                    sync_table_status(order['table_id'])
                    msg = 'Order marked as served.'

                elif status == 'cancel_item':
                    try:
                        item_id = int(request.form.get('item_id', 0))
                    except ValueError:
                        item_id = 0
                    if order['status'] == 'paid':
                        flash('Cannot cancel items on an already paid order.', 'error')
                        return redirect(url_for('kitchen.index'))
                    cur = db.execute(
                        'DELETE FROM order_items WHERE id = ? AND order_id = ? AND status != "served"',
                        (item_id, order_id),
                    )
                    if cur.rowcount == 0:
                        flash('Served or missing item cannot be cancelled.', 'error')
                        return redirect(url_for('kitchen.index'))
                    rem_count_row = db.execute(
                        'SELECT COUNT(*), COALESCE(SUM(line_total), 0) FROM order_items WHERE order_id = ?',
                        (order_id,),
                    ).fetchone()
                    rem_count = int(rem_count_row[0]) if rem_count_row else 0
                    if rem_count == 0:
                        db.execute('UPDATE orders SET subtotal = 0, total = 0, status = "cancelled" WHERE id = ?', (order_id,))
                        sync_table_status(order['table_id'])
                        msg = 'Last item cancelled; order closed.'
                    else:
                        subtotal = round(float(rem_count_row[1]), 2)
                        kept_discount = min(float(order['discount']), subtotal)
                        total = round(max(0.0, subtotal - kept_discount + float(order['tax'])), 2)
                        unserved_rem = db.execute(
                            'SELECT COUNT(*) FROM order_items WHERE order_id = ? AND status != "served"',
                            (order_id,),
                        ).fetchone()[0]
                        next_st = order['status'] if order['status'] == 'bill_pending' else ('preparing' if unserved_rem > 0 else 'served')
                        db.execute(
                            'UPDATE orders SET subtotal = ?, discount = ?, total = ?, status = ? WHERE id = ?',
                            (subtotal, kept_discount, total, next_st, order_id),
                        )
                        sync_table_status(order['table_id'])
                        msg = 'Unserved item cancelled.'

                else:  # cancelled
                    if order['status'] == 'paid':
                        flash('Paid orders cannot be cancelled from Kitchen.', 'error')
                        return redirect(url_for('kitchen.index'))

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
                        db.execute('DELETE FROM order_items WHERE order_id = ? AND status != "served"', (order_id,))
                        sub_row = db.execute(
                            'SELECT COALESCE(SUM(line_total), 0) FROM order_items WHERE order_id = ?',
                            (order_id,),
                        ).fetchone()
                        subtotal = round(float(sub_row[0]), 2) if sub_row else 0.0
                        kept_discount = min(float(order['discount']), subtotal)
                        total = round(max(0.0, subtotal - kept_discount + float(order['tax'])), 2)
                        kept_status = 'bill_pending' if order['status'] == 'bill_pending' else 'served'
                        db.execute(
                            'UPDATE orders SET subtotal = ?, discount = ?, total = ?, status = ? WHERE id = ?',
                            (subtotal, kept_discount, total, kept_status, order_id),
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
        SELECT orders.*, restaurant_tables.table_number, users.name AS waiter_name,
            COALESCE(
                (SELECT MIN(oi.created_at) FROM order_items oi WHERE oi.order_id = orders.id AND oi.status != "served"),
                orders.created_at
            ) AS active_ordered_at
        FROM orders
        INNER JOIN restaurant_tables ON restaurant_tables.id = orders.table_id
        INNER JOIN users ON users.id = orders.waiter_id
        WHERE (
            orders.status IN ("pending", "preparing")
            OR (
                orders.status IN ("bill_pending", "paid")
                AND EXISTS (
                    SELECT 1 FROM order_items oi
                    WHERE oi.order_id = orders.id AND oi.status != "served"
                )
            )
        )
        ORDER BY active_ordered_at ASC, orders.created_at ASC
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
            'ordered_at': parse_ts(order['active_ordered_at']),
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
        return jsonify({'ok': False, 'msg': 'Invalid input'}), 400

    try:
        db = get_db()
        row = db.execute(
            """
            SELECT oi.id, oi.order_id, oi.status AS item_status, o.status AS order_status, o.table_id
            FROM order_items oi
            INNER JOIN orders o ON o.id = oi.order_id
            WHERE oi.id = ?
            LIMIT 1
            """,
            (item_id,),
        ).fetchone()
        if not row:
            return jsonify({'ok': False, 'msg': 'Item not found'}), 404
        if row['order_status'] == 'cancelled':
            return jsonify({'ok': False, 'msg': 'Cancelled order cannot be updated.'}), 400
        if row['order_status'] == 'paid' and row['item_status'] == 'served' and status != 'served':
            return jsonify({'ok': False, 'msg': 'Served items of a paid order cannot be reverted.'}), 400

        db.execute('UPDATE order_items SET status = ? WHERE id = ?', (status, item_id))

        all_items = db.execute('SELECT status FROM order_items WHERE order_id = ?', (row['order_id'],)).fetchall()
        statuses = [r['status'] for r in all_items]
        all_served = bool(statuses and all(s == 'served' for s in statuses))
        next_order_status = row['order_status']
        if all_served:
            if row['order_status'] in ('pending', 'preparing'):
                next_order_status = 'served'
                db.execute('UPDATE orders SET status = "served" WHERE id = ?', (row['order_id'],))
        elif any(s in ('preparing', 'served') for s in statuses) and row['order_status'] == 'pending':
            next_order_status = 'preparing'
            db.execute('UPDATE orders SET status = "preparing" WHERE id = ?', (row['order_id'],))

        table_status = sync_table_status(row['table_id'])
        db.commit()
        return jsonify({
            'ok': True,
            'status': status,
            'order_status': next_order_status,
            'all_served': all_served,
            'table_status': table_status,
        })
    except Exception:
        return jsonify({'ok': False, 'msg': 'DB error'}), 500


@kitchen_bp.route('/kot')
@login_required
@role_required('master_admin', 'manager', 'chef', 'waiter')
def kot():
    try:
        order_id = int(request.args.get('order_id', 0))
    except ValueError:
        order_id = 0
    show_all = request.args.get('all') == '1'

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

    all_items = db.execute('SELECT * FROM order_items WHERE order_id = ? ORDER BY id', (order_id,)).fetchall()
    unserved_items = [i for i in all_items if i['status'] != 'served']
    has_served_hidden = False
    if not show_all and unserved_items and len(unserved_items) < len(all_items):
        items = unserved_items
        has_served_hidden = True
    else:
        items = all_items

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
        has_served_hidden=has_served_hidden,
        show_all=show_all,
        page_title=f"KOT {order['order_number']}",
    )
