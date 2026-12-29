import math
from flask import Blueprint, flash, redirect, render_template, request, url_for
from database import get_db
from helpers import format_dt, log_activity, login_required, money, role_required

cashier_bp = Blueprint('cashier', __name__, url_prefix='/cashier')


@cashier_bp.route('/', methods=['GET', 'POST'])
@login_required
@role_required('master_admin', 'manager', 'cashier')
def index():
    db = get_db()
    if request.method == 'POST':
        action = request.form.get('action', '')
        try:
            order_id = int(request.form.get('order_id', 0))
        except ValueError:
            order_id = 0

        try:
            order = db.execute('SELECT * FROM orders WHERE id = ? LIMIT 1', (order_id,)).fetchone()
            if not order:
                flash('Order not found.', 'error')
                return redirect(url_for('cashier.index'))

            if action == 'bill':
                discount = max(0.0, float(request.form.get('discount') or 0))
                tax = max(0.0, float(request.form.get('tax') or 0))
                total = round(max(0.0, float(order['subtotal']) - discount + tax), 2)
                db.execute(
                    'UPDATE orders SET discount = ?, tax = ?, total = ?, status = "bill_pending" WHERE id = ?',
                    (discount, tax, total, order_id),
                )
                db.execute('UPDATE restaurant_tables SET status = "bill_pending" WHERE id = ?', (order['table_id'],))
                db.commit()
                flash('Bill generated.', 'success')

            elif action == 'pay':
                mode = request.form.get('payment_mode', 'cash')
                if mode not in ('cash', 'upi', 'card'):
                    mode = 'cash'
                amount = float(order['total'] if float(order['total']) > 0 else order['subtotal'])
                db.execute(
                    'INSERT INTO payments (order_id, amount, payment_mode) VALUES (?, ?, ?)',
                    (order_id, amount, mode),
                )
                db.execute('UPDATE orders SET status = "paid", total = ? WHERE id = ?', (amount, order_id))
                db.execute(
                    'UPDATE order_items SET status = "served" WHERE order_id = ? AND status != "served"',
                    (order_id,),
                )
                db.execute('UPDATE restaurant_tables SET status = "free" WHERE id = ?', (order['table_id'],))
                db.commit()
                log_activity(
                    'PAYMENT',
                    f"Payment of {money(amount)} received for Order #{order_id} via {mode.upper()}",
                )
                flash('Payment completed and table is free.', 'success')
        except Exception:
            db.rollback()
            flash('Unable to process bill.', 'error')

        return redirect(url_for('cashier.index'))

    orders = db.execute(
        """
        SELECT orders.*, restaurant_tables.table_number, users.name AS waiter_name
        FROM orders
        INNER JOIN restaurant_tables ON restaurant_tables.id = orders.table_id
        INNER JOIN users ON users.id = orders.waiter_id
        WHERE orders.status IN ("pending", "preparing", "served", "bill_pending")
        ORDER BY orders.created_at ASC
        """
    ).fetchall()

    order_cards = []
    for order in orders:
        items = db.execute('SELECT * FROM order_items WHERE order_id = ? ORDER BY id', (order['id'],)).fetchall()
        effective_total = float(order['total']) if float(order['total']) > 0 else float(order['subtotal'])
        order_cards.append({
            'id': order['id'],
            'order_number': order['order_number'],
            'table_number': order['table_number'],
            'status': order['status'],
            'subtotal': float(order['subtotal']),
            'discount': float(order['discount']),
            'tax': float(order['tax']),
            'total': float(order['total']),
            'effective_total': effective_total,
            'items': items,
        })

    return render_template('cashier/index.html', page_title='Billing', orders=order_cards)


@cashier_bp.route('/print_bill')
@login_required
@role_required('master_admin', 'manager', 'cashier')
def print_bill():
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
        return redirect(url_for('cashier.index'))

    items = db.execute('SELECT * FROM order_items WHERE order_id = ? ORDER BY id', (order_id,)).fetchall()
    payments = db.execute('SELECT * FROM payments WHERE order_id = ? ORDER BY id', (order_id,)).fetchall()
    order_date = format_dt(order['created_at'], '%d/%m/%Y %H:%M')
    effective_total = float(order['total']) if float(order['total']) > 0 else float(order['subtotal'])

    return render_template(
        'cashier/print_bill.html',
        order=order,
        items=items,
        payments=payments,
        order_date=order_date,
        effective_total=effective_total,
    )


@cashier_bp.route('/split_bill', methods=['GET', 'POST'])
@login_required
@role_required('master_admin', 'manager', 'cashier')
def split_bill():
    db = get_db()
    raw_order_id = request.args.get('order_id') or request.form.get('order_id') or '0'
    try:
        order_id = int(raw_order_id)
    except ValueError:
        order_id = 0

    order = db.execute(
        """
        SELECT orders.*, restaurant_tables.table_number
        FROM orders
        INNER JOIN restaurant_tables ON restaurant_tables.id = orders.table_id
        WHERE orders.id = ?
        AND orders.status IN ("pending", "preparing", "served", "bill_pending")
        LIMIT 1
        """,
        (order_id,),
    ).fetchone()

    if not order:
        flash('Order not found.', 'error')
        return redirect(url_for('cashier.index'))

    page_title = f"Split Bill - Table {order['table_number']}"
    total = float(order['total']) if float(order['total']) > 0 else float(order['subtotal'])

    raw_parts = request.form.get('parts') or request.args.get('parts') or '2'
    try:
        parts = int(raw_parts)
    except ValueError:
        parts = 2
    if parts not in (2, 3):
        parts = 2

    if request.method == 'POST' and request.form.get('action') == 'pay_split':
        try:
            if order['status'] != 'bill_pending':
                db.execute(
                    'UPDATE orders SET total = ?, status = "bill_pending" WHERE id = ?',
                    (total, order_id),
                )

            base_amount = math.floor((total / parts) * 100) / 100
            remaining = total
            for part in range(1, parts + 1):
                amount = remaining if part == parts else base_amount
                remaining = round(remaining - amount, 2)
                mode = request.form.get(f'payment_mode[{part}]', 'cash')
                if mode not in ('cash', 'upi', 'card'):
                    mode = 'cash'
                db.execute(
                    'INSERT INTO payments (order_id, amount, payment_mode) VALUES (?, ?, ?)',
                    (order_id, amount, mode),
                )

            db.execute('UPDATE orders SET status = "paid", total = ? WHERE id = ?', (total, order_id))
            db.execute(
                'UPDATE order_items SET status = "served" WHERE order_id = ? AND status != "served"',
                (order_id,),
            )
            db.execute('UPDATE restaurant_tables SET status = "free" WHERE id = ?', (order['table_id'],))
            db.commit()

            log_activity('PAYMENT', f"Split payment of {money(total)} ({parts} parts) completed for Order #{order_id}")
            flash('Split payment completed.', 'success')
            return redirect(url_for('cashier.index'))
        except Exception:
            db.rollback()
            flash('Unable to complete split payment.', 'error')
            return redirect(url_for('cashier.split_bill', order_id=order_id, parts=parts))

    items = db.execute('SELECT * FROM order_items WHERE order_id = ? ORDER BY id', (order_id,)).fetchall()
    base_amount = math.floor((total / parts) * 100) / 100
    split_amounts = {}
    remaining = total
    for part in range(1, parts + 1):
        amount = remaining if part == parts else base_amount
        split_amounts[part] = amount
        remaining = round(remaining - amount, 2)

    return render_template(
        'cashier/split_bill.html',
        page_title=page_title,
        order=order,
        order_id=order_id,
        items=items,
        total=total,
        parts=parts,
        split_amounts=split_amounts,
    )
