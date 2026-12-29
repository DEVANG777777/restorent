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
                'SELECT table_id, status FROM orders WHERE id = ? AND status IN ("pending", "preparing", "served") LIMIT 1',
                (order_id,),
            ).fetchone()
            if order:
                db.execute('UPDATE orders SET status = ? WHERE id = ?', (status, order_id))
                if status != 'cancelled':
                    db.execute('UPDATE order_items SET status = ? WHERE order_id = ?', (status, order_id))
                else:
                    sync_table_status(order['table_id'])
                db.commit()
                log_activity('KITCHEN_STATUS', f"Order #{order_id} marked as {status.upper()}")
                flash('Order status updated.', 'success')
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
        WHERE orders.status IN ("pending", "preparing", "served")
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
    )
