from datetime import date, timedelta
from flask import Blueprint, flash, render_template, request
from database import get_db
from helpers import can_access, count_rows, csv_download_response, login_required, money, parse_iso_date, role_required

main_bp = Blueprint('main', __name__)


@main_bp.route('/dashboard')
@login_required
def dashboard():
    today_str = date.today().isoformat()
    stats = {
        'tables': 0,
        'active_orders': 0,
        'today_sales': 0.0,
        'staff': 0,
        'paid_orders': 0,
    }
    week_revenue = []

    try:
        db = get_db()
        stats['tables'] = count_rows('SELECT COUNT(*) FROM restaurant_tables')
        stats['active_orders'] = count_rows(
            'SELECT COUNT(*) FROM orders WHERE status IN ("pending", "preparing", "served", "bill_pending")'
        )
        if can_access(['master_admin', 'manager', 'cashier']):
            today_sales_row = db.execute(
                'SELECT COALESCE(SUM(amount), 0) FROM payments WHERE DATE(paid_at) = ?',
                (today_str,),
            ).fetchone()
            stats['today_sales'] = float(today_sales_row[0]) if today_sales_row else 0.0
            stats['paid_orders'] = count_rows(
                'SELECT COUNT(DISTINCT order_id) FROM payments WHERE DATE(paid_at) = ?',
                (today_str,),
            )
        stats['staff'] = count_rows('SELECT COUNT(*) FROM staff WHERE status = "active"')
        if can_access(['master_admin', 'manager', 'cashier']):

            start_date = (date.today() - timedelta(days=6)).isoformat()
            rev_rows = db.execute(
                """
                SELECT DATE(paid_at) AS day, COALESCE(SUM(amount), 0) AS total
                FROM payments
                WHERE DATE(paid_at) >= ?
                GROUP BY DATE(paid_at)
                ORDER BY day ASC
                """,
                (start_date,),
            ).fetchall()
            rev_map = {r['day']: float(r['total']) for r in rev_rows}

            for i in range(6, -1, -1):
                d_obj = date.today() - timedelta(days=i)
                d_str = d_obj.isoformat()
                week_revenue.append({'day': d_obj.strftime('%a'), 'total': rev_map.get(d_str, 0.0)})
    except Exception:
        flash('Database error while loading dashboard.', 'error')

    max_rev = max([r['total'] for r in week_revenue] or [1.0])
    if max_rev <= 0:
        max_rev = 1.0
    chart_h = 120
    bar_w = 36
    gap = 14
    total_w = len(week_revenue) * (bar_w + gap) + gap

    chart_bars = []
    for idx, rev in enumerate(week_revenue):
        x = gap + idx * (bar_w + gap)
        bar_h = int((rev['total'] / max_rev) * chart_h) if rev['total'] > 0 else 2
        bar_h = max(bar_h, 2)
        y = chart_h - bar_h
        fill = 'url(#barGrad)' if rev['total'] > 0 else 'var(--surface-subtle)'
        label = f"Rs. {rev['total']:,.0f}" if rev['total'] > 0 else ''
        chart_bars.append({
            'x': x,
            'y': y,
            'bar_h': bar_h,
            'fill': fill,
            'label': label,
            'day': rev['day'],
        })

    return render_template(
        'dashboard.html',
        page_title='Dashboard',
        stats=stats,
        chart_bars=chart_bars,
        chart_h=chart_h,
        bar_w=bar_w,
        total_w=total_w,
    )


def _reports_payload(report_date):
    db = get_db()
    sales_row = db.execute(
        'SELECT COALESCE(SUM(amount), 0) FROM payments WHERE DATE(paid_at) = ?',
        (report_date,),
    ).fetchone()
    total_sales = float(sales_row[0]) if sales_row else 0.0

    paid_row = db.execute(
        'SELECT COUNT(DISTINCT order_id) FROM payments WHERE DATE(paid_at) = ?',
        (report_date,),
    ).fetchone()
    paid_orders = int(paid_row[0]) if paid_row else 0

    active_orders = count_rows(
        'SELECT COUNT(*) FROM orders WHERE status IN ("pending", "preparing", "served", "bill_pending")'
    )

    top_items = db.execute(
        """
        SELECT order_items.item_name, SUM(order_items.quantity) AS total_qty, SUM(order_items.line_total) AS total_amount
        FROM order_items
        WHERE order_items.order_id IN (SELECT DISTINCT order_id FROM payments WHERE DATE(paid_at) = ?)
        GROUP BY order_items.item_name
        ORDER BY total_qty DESC
        LIMIT 5
        """,
        (report_date,),
    ).fetchall()

    waiter_reports = db.execute(
        """
        SELECT users.name,
            COUNT(CASE WHEN orders.status = "paid" THEN orders.id END) AS order_count,
            COALESCE(SUM(CASE WHEN orders.status = "paid" THEN orders.total ELSE 0 END), 0) AS sales
        FROM users
        LEFT JOIN orders
            ON orders.waiter_id = users.id
            AND DATE(orders.created_at) = ?
            AND orders.order_number NOT LIKE 'QR-%'
        WHERE users.role = "waiter"
        GROUP BY users.id, users.name
        ORDER BY sales DESC, order_count DESC
        """,
        (report_date,),
    ).fetchall()

    qr_report = db.execute(
        """
        SELECT
            COUNT(CASE WHEN status = "paid" THEN id END) AS order_count,
            COALESCE(SUM(CASE WHEN status = "paid" THEN total ELSE 0 END), 0) AS sales
        FROM orders
        WHERE DATE(created_at) = ?
        AND order_number LIKE 'QR-%'
        """,
        (report_date,),
    ).fetchone()
    return total_sales, paid_orders, active_orders, top_items, waiter_reports, qr_report


@main_bp.route('/reports')
@login_required
@role_required('master_admin', 'manager', 'cashier')
def reports():
    report_date, ok_date = parse_iso_date(request.args.get('date'), fallback=date.today().isoformat())
    if not ok_date:
        flash('Invalid report date format. Showing today.', 'error')
    total_sales, paid_orders, active_orders, top_items, waiter_reports, qr_report = _reports_payload(report_date)

    return render_template(
        'reports.html',
        page_title='Reports',
        date=report_date,
        total_sales=total_sales,
        paid_orders=paid_orders,
        active_orders=active_orders,
        top_items=top_items,
        waiter_reports=waiter_reports,
        qr_report=qr_report,
    )


@main_bp.route('/reports/export')
@login_required
@role_required('master_admin', 'manager', 'cashier')
def reports_export():
    report_date, _ = parse_iso_date(request.args.get('date'), fallback=date.today().isoformat())
    total_sales, paid_orders, active_orders, top_items, waiter_reports, qr_report = _reports_payload(report_date)

    rows = [
        ['Smart Restaurant Daily Report', report_date],
        [],
        ['Metric', 'Value'],
        ['Total Sales', money(total_sales)],
        ['Paid Orders', paid_orders],
        ['Active Orders Now', active_orders],
        [],
        ['Top Items', 'Quantity', 'Amount'],
    ]
    for item in top_items:
        rows.append([item['item_name'], item['total_qty'], f"{float(item['total_amount']):.2f}"])
    rows.extend([[], ['Waiter Performance', 'Orders', 'Sales']])
    for w in waiter_reports:
        rows.append([w['name'], w['order_count'], f"{float(w['sales']):.2f}"])
    if qr_report:
        rows.append(['QR Self-Orders', qr_report['order_count'], f"{float(qr_report['sales']):.2f}"])
    return csv_download_response(f'smart_restaurant_report_{report_date}.csv', rows)
