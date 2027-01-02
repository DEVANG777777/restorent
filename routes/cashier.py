import math
from flask import Blueprint, flash, redirect, render_template, request, url_for
from database import get_db
from helpers import (
    format_dt,
    log_activity,
    login_required,
    money,
    order_payable_total,
    parse_nonneg_float,
    role_required,
    sync_table_status,
)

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

            if order['status'] in ('paid', 'cancelled'):
                flash('This order is already paid or cancelled.', 'error')
                return redirect(url_for('cashier.index'))

            if action == 'bill':
                expected_raw = request.form.get('expected_total')
                if expected_raw is not None and expected_raw != '':
                    try:
                        if abs(float(expected_raw) - order_payable_total(order)) > 0.01:
                            flash('Order items changed after this page loaded. Review updated bill first.', 'error')
                            return redirect(url_for('cashier.index'))
                    except ValueError:
                        pass
                discount = parse_nonneg_float(request.form.get('discount'), default=0.0)
                tax = parse_nonneg_float(request.form.get('tax'), default=0.0)
                if discount is None or tax is None:
                    flash('Enter valid finite numbers for discount and tax.', 'error')
                    return redirect(url_for('cashier.index'))
                subtotal = round(float(order['subtotal']), 2)
                if discount > subtotal:
                    flash('Discount cannot exceed order subtotal.', 'error')
                    return redirect(url_for('cashier.index'))
                total = round(max(0.0, subtotal - discount + tax), 2)
                cur = db.execute(
                    """
                    UPDATE orders
                    SET discount = ?, tax = ?, total = ?, status = "bill_pending"
                    WHERE id = ? AND status IN ("pending", "preparing", "served", "bill_pending")
                    """,
                    (discount, tax, total, order_id),
                )
                if cur.rowcount == 0:
                    db.rollback()
                    flash('Order is already closed.', 'error')
                    return redirect(url_for('cashier.index'))
                sync_table_status(order['table_id'])
                db.commit()
                log_activity(
                    'BILL_GENERATED',
                    f"Bill for Order #{order_id} | Subtotal: {money(order['subtotal'])} | Discount: {money(discount)} | Tax: {money(tax)} | Total: {money(total)}",
                )
                flash('Bill generated.', 'success')

            elif action == 'pay':
                mode = request.form.get('payment_mode', 'cash')
                if mode not in ('cash', 'upi', 'card'):
                    mode = 'cash'
                amount = order_payable_total(order)
                expected_raw = request.form.get('expected_total')
                if expected_raw is not None and expected_raw != '':
                    try:
                        if abs(float(expected_raw) - amount) > 0.01:
                            flash('Order total changed after this page loaded. Review updated bill before paying.', 'error')
                            return redirect(url_for('cashier.index'))
                    except ValueError:
                        pass
                cur = db.execute(
                    """
                    UPDATE orders
                    SET status = "paid", total = ?
                    WHERE id = ? AND status IN ("pending", "preparing", "served", "bill_pending")
                    """,
                    (amount, order_id),
                )
                if cur.rowcount == 0:
                    db.rollback()
                    flash('This order has already been paid or cancelled.', 'error')
                    return redirect(url_for('cashier.index'))

                db.execute(
                    'INSERT INTO payments (order_id, amount, payment_mode) VALUES (?, ?, ?)',
                    (order_id, amount, mode),
                )
                new_table_status = sync_table_status(order['table_id'])
                db.commit()
                disc_note = f" | Discount: {money(order['discount'])}" if float(order['discount']) > 0 else ''
                log_activity(
                    'PAYMENT',
                    f"Payment of {money(amount)} received for Order #{order_id} via {mode.upper()}{disc_note}",
                )
                if new_table_status == 'free':
                    flash('Payment completed and table is free.', 'success')
                else:
                    flash('Payment completed. Table remains occupied for remaining orders/items.', 'success')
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
        effective_total = order_payable_total(order)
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
    effective_total = order_payable_total(order)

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
        flash('Order not found or already paid.', 'error')
        return redirect(url_for('cashier.index'))

    page_title = f"Split Bill - Table {order['table_number']}"
    total = order_payable_total(order)

    raw_parts = request.form.get('parts') or request.args.get('parts') or '2'
    try:
        parts = int(raw_parts)
    except ValueError:
        parts = 2
    if parts not in (2, 3):
        parts = 2

    if request.method == 'POST' and request.form.get('action') == 'pay_split':
        try:
            expected_raw = request.form.get('expected_total')
            if expected_raw is not None and expected_raw != '':
                try:
                    if abs(float(expected_raw) - total) > 0.01:
                        flash('Order total changed after this page loaded. Review updated bill before paying.', 'error')
                        return redirect(url_for('cashier.index'))
                except ValueError:
                    pass
            cur = db.execute(
                """
                UPDATE orders
                SET status = "paid", total = ?
                WHERE id = ? AND status IN ("pending", "preparing", "served", "bill_pending")
                """,
                (total, order_id),
            )
            if cur.rowcount == 0:
                db.rollback()
                flash('Order has already been paid or cancelled.', 'error')
                return redirect(url_for('cashier.index'))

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

            sync_table_status(order['table_id'])
            db.commit()

            disc_note = f" | Discount: {money(order['discount'])}" if float(order['discount']) > 0 else ''
            log_activity('PAYMENT', f"Split payment of {money(total)} ({parts} parts) completed for Order #{order_id}{disc_note}")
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
