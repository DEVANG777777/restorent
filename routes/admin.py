import io
import ipaddress
import math
import os
from datetime import date, datetime
from urllib.parse import urlencode, urlparse, urlunparse
import qrcode
from flask import Blueprint, flash, jsonify, redirect, render_template, request, send_file, session, url_for
from werkzeug.security import generate_password_hash
from database import get_db
from helpers import (
    count_rows,
    csv_download_response,
    current_user,
    first_day_of_month,
    format_dt,
    get_lan_ip,
    last_day_of_month,
    login_required,
    normalize_email,
    parse_iso_date,
    parse_nonneg_float,
    role_required,
    sign_qr_table,
)

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')


@admin_bp.route('/users', methods=['GET', 'POST'])
@login_required
@role_required('master_admin')
def users():
    db = get_db()
    roles = ['master_admin', 'manager', 'waiter', 'chef', 'cashier']

    if request.method == 'POST':
        action = request.form.get('action', '')
        try:
            if action == 'create':
                name = request.form.get('name', '').strip()
                email = normalize_email(request.form.get('email', ''))
                role = request.form.get('role', '')
                password = request.form.get('password', '')

                if not name or not email or not password or role not in roles:
                    flash('Please fill all user details correctly.', 'error')
                elif len(password) < 6:
                    flash('Password must be at least 6 characters.', 'error')
                elif db.execute('SELECT id FROM users WHERE LOWER(email) = ? LIMIT 1', (email,)).fetchone():
                    flash('Email address is already in use.', 'error')
                else:
                    db.execute(
                        'INSERT INTO users (name, email, password, role) VALUES (?, ?, ?, ?)',
                        (name, email, generate_password_hash(password), role),
                    )
                    db.commit()
                    flash('User created successfully.', 'success')

            elif action == 'update':
                user_id = int(request.form.get('user_id', 0) or 0)
                name = request.form.get('name', '').strip()
                email = normalize_email(request.form.get('email', ''))
                role = request.form.get('role', '')
                new_password = request.form.get('password', '')

                if user_id <= 0 or not name or not email or role not in roles:
                    flash('Please fill all user details correctly.', 'error')
                elif current_user()['id'] == user_id and role != current_user()['role']:
                    flash('You cannot change your own role.', 'error')
                elif len(new_password) > 0 and len(new_password) < 6:
                    flash('Password must be at least 6 characters.', 'error')
                elif db.execute('SELECT id FROM users WHERE LOWER(email) = ? AND id != ? LIMIT 1', (email, user_id)).fetchone():
                    flash('Email address is already in use.', 'error')
                else:
                    existing_target = db.execute('SELECT role, status FROM users WHERE id = ? LIMIT 1', (user_id,)).fetchone()
                    other_admins = count_rows(
                        'SELECT COUNT(*) FROM users WHERE role = "master_admin" AND status = "active" AND id != ?',
                        (user_id,),
                    )
                    if existing_target and existing_target['role'] == 'master_admin' and role != 'master_admin' and other_admins == 0:
                        flash('At least one active Master Admin must remain in the system.', 'error')
                    else:
                        if new_password:
                            db.execute(
                                'UPDATE users SET name = ?, email = ?, role = ?, password = ? WHERE id = ?',
                                (name, email, role, generate_password_hash(new_password), user_id),
                            )
                        else:
                            db.execute(
                                'UPDATE users SET name = ?, email = ?, role = ? WHERE id = ?',
                                (name, email, role, user_id),
                            )
                        db.commit()
                        if current_user()['id'] == user_id:
                            user_sess = dict(session['user'])
                            user_sess['name'] = name
                            user_sess['email'] = email
                            user_sess['role'] = role
                            session['user'] = user_sess
                        flash('User updated successfully.', 'success')

            elif action == 'status':
                user_id = int(request.form.get('user_id', 0) or 0)
                status = 'active' if request.form.get('status') == 'active' else 'inactive'
                if current_user()['id'] == user_id:
                    flash('You cannot deactivate your own account.', 'error')
                else:
                    target_u = db.execute('SELECT role FROM users WHERE id = ? LIMIT 1', (user_id,)).fetchone()
                    other_admins = count_rows(
                        'SELECT COUNT(*) FROM users WHERE role = "master_admin" AND status = "active" AND id != ?',
                        (user_id,),
                    )
                    if status == 'inactive' and target_u and target_u['role'] == 'master_admin' and other_admins == 0:
                        flash('Cannot deactivate the last active Master Admin.', 'error')
                    else:
                        db.execute('UPDATE users SET status = ? WHERE id = ?', (status, user_id))
                        db.commit()
                        flash('User status updated.', 'success')
        except Exception:
            db.rollback()
            flash('Unable to save user. Email may already exist.', 'error')

        return redirect(url_for('admin.users'))

    edit_user = None
    try:
        edit_id = int(request.args.get('edit_id', 0) or 0)
    except ValueError:
        edit_id = 0
    if edit_id > 0:
        edit_user = db.execute('SELECT * FROM users WHERE id = ? LIMIT 1', (edit_id,)).fetchone()

    all_users = db.execute('SELECT * FROM users ORDER BY role, name').fetchall()
    return render_template(
        'admin/users.html',
        page_title='User Management',
        roles=roles,
        edit_user=edit_user,
        users=all_users,
    )


@admin_bp.route('/tables', methods=['GET', 'POST'])
@login_required
@role_required('master_admin', 'manager')
def tables():
    db = get_db()
    if request.method == 'POST':
        action = request.form.get('action', '')
        try:
            if action == 'create':
                table_number = int(request.form.get('table_number', 0) or 0)
                capacity = max(1, int(request.form.get('capacity', 4) or 4))
                if table_number <= 0:
                    flash('Enter a valid table number.', 'error')
                else:
                    db.execute(
                        'INSERT INTO restaurant_tables (table_number, capacity) VALUES (?, ?)',
                        (table_number, capacity),
                    )
                    db.commit()
                    flash('Table added successfully.', 'success')

            elif action == 'update':
                table_id = int(request.form.get('table_id', 0) or 0)
                capacity = max(1, int(request.form.get('capacity', 4) or 4))
                status = request.form.get('status', 'free')
                if status not in ('free', 'occupied', 'bill_pending'):
                    status = 'free'
                active_cnt = count_rows(
                    'SELECT COUNT(*) FROM orders WHERE table_id = ? AND status IN ("pending", "preparing", "served", "bill_pending")',
                    (table_id,),
                )
                if status == 'free' and active_cnt > 0:
                    flash('Cannot mark table as Free while active orders exist.', 'error')
                else:
                    db.execute(
                        'UPDATE restaurant_tables SET capacity = ?, status = ? WHERE id = ?',
                        (capacity, status, table_id),
                    )
                    db.commit()
                    flash('Table updated.', 'success')
        except Exception:
            db.rollback()
            flash('Unable to save table. Table number may already exist.', 'error')

        return redirect(url_for('admin.tables'))

    all_tables = db.execute('SELECT * FROM restaurant_tables ORDER BY table_number').fetchall()
    return render_template('admin/tables.html', page_title='Table Management', tables=all_tables)


@admin_bp.route('/menu', methods=['GET', 'POST'])
@login_required
@role_required('master_admin', 'manager')
def menu():
    db = get_db()
    if request.method == 'POST':
        action = request.form.get('action', '')
        try:
            if action == 'category':
                name = request.form.get('name', '').strip()
                if not name:
                    flash('Category name is required.', 'error')
                else:
                    db.execute('INSERT INTO categories (name) VALUES (?)', (name,))
                    db.commit()
                    flash('Category added.', 'success')

            elif action == 'category_update':
                category_id = int(request.form.get('category_id', 0) or 0)
                name = request.form.get('name', '').strip()
                if category_id <= 0 or not name:
                    flash('Category name is required.', 'error')
                else:
                    db.execute('UPDATE categories SET name = ? WHERE id = ?', (name, category_id))
                    db.commit()
                    flash('Category updated.', 'success')

            elif action == 'category_status':
                category_id = int(request.form.get('category_id', 0) or 0)
                status = 'active' if request.form.get('status') == 'active' else 'inactive'
                db.execute('UPDATE categories SET status = ? WHERE id = ?', (status, category_id))
                db.commit()
                flash('Category status updated.', 'success')

            elif action == 'category_delete':
                category_id = int(request.form.get('category_id', 0) or 0)
                linked_items = count_rows('SELECT COUNT(*) FROM menu_items WHERE category_id = ?', (category_id,))
                if linked_items > 0:
                    flash('Category cannot be deleted because menu items are linked.', 'error')
                else:
                    db.execute('DELETE FROM categories WHERE id = ?', (category_id,))
                    db.commit()
                    flash('Category deleted.', 'success')

            elif action == 'item':
                category_id = int(request.form.get('category_id', 0) or 0)
                item_name = request.form.get('item_name', '').strip()
                price = parse_nonneg_float(request.form.get('price', ''))
                is_veg = 1 if request.form.get('is_veg', '1') == '1' else 0
                if category_id <= 0 or not item_name or price is None or price <= 0:
                    flash('Please enter valid item details.', 'error')
                else:
                    db.execute(
                        'INSERT INTO menu_items (category_id, item_name, price, is_veg) VALUES (?, ?, ?, ?)',
                        (category_id, item_name, price, is_veg),
                    )
                    db.commit()
                    flash('Menu item added.', 'success')

            elif action == 'item_status':
                item_id = int(request.form.get('item_id', 0) or 0)
                is_available = int(request.form.get('is_available', 0) or 0)
                db.execute('UPDATE menu_items SET is_available = ? WHERE id = ?', (is_available, item_id))
                db.commit()
                flash('Item availability updated.', 'success')

            elif action == 'item_veg':
                item_id = int(request.form.get('item_id', 0) or 0)
                is_veg = 1 if str(request.form.get('is_veg', '1')) == '1' else 0
                db.execute('UPDATE menu_items SET is_veg = ? WHERE id = ?', (is_veg, item_id))
                db.commit()
                flash('Item dietary type updated.', 'success')

            elif action == 'item_update':
                item_id = int(request.form.get('item_id', 0) or 0)
                category_id = int(request.form.get('category_id', 0) or 0)
                item_name = request.form.get('item_name', '').strip()
                price = parse_nonneg_float(request.form.get('price', ''))
                is_veg = 1 if str(request.form.get('is_veg', '1')) == '1' else 0
                if item_id <= 0 or category_id <= 0 or not item_name or price is None or price <= 0:
                    flash('Please enter valid menu item details.', 'error')
                else:
                    db.execute(
                        'UPDATE menu_items SET category_id = ?, item_name = ?, price = ?, is_veg = ? WHERE id = ?',
                        (category_id, item_name, price, is_veg, item_id),
                    )
                    db.commit()
                    flash('Menu item updated.', 'success')
        except Exception:
            db.rollback()
            flash('Unable to save menu details.', 'error')

        return redirect(url_for('admin.menu'))

    edit_category = None
    edit_item = None
    try:
        edit_category_id = int(request.args.get('edit_category_id', 0) or 0)
    except ValueError:
        edit_category_id = 0
    try:
        edit_item_id = int(request.args.get('edit_item_id', 0) or 0)
    except ValueError:
        edit_item_id = 0
    if edit_category_id > 0:
        edit_category = db.execute('SELECT * FROM categories WHERE id = ? LIMIT 1', (edit_category_id,)).fetchone()
    if edit_item_id > 0:
        edit_item = db.execute('SELECT * FROM menu_items WHERE id = ? LIMIT 1', (edit_item_id,)).fetchone()

    categories = db.execute('SELECT * FROM categories ORDER BY name').fetchall()
    items = db.execute(
        """
        SELECT menu_items.*, categories.name AS category_name
        FROM menu_items
        INNER JOIN categories ON categories.id = menu_items.category_id
        ORDER BY categories.name, menu_items.item_name
        """
    ).fetchall()

    return render_template(
        'admin/menu.html',
        page_title='Menu Management',
        edit_category=edit_category,
        edit_item=edit_item,
        categories=categories,
        items=items,
    )


@admin_bp.route('/staff', methods=['GET', 'POST'])
@login_required
@role_required('master_admin', 'manager')
def staff():
    db = get_db()
    if request.method == 'POST':
        action = request.form.get('action', '')
        try:
            if action == 'create':
                full_name = request.form.get('full_name', '').strip()
                role = request.form.get('role', '').strip()
                phone = request.form.get('phone', '').strip()
                joining_date, ok_join = parse_iso_date(request.form.get('joining_date'), fallback=date.today().isoformat())
                basic_salary = parse_nonneg_float(request.form.get('basic_salary', ''))

                if not full_name or not role or not ok_join or basic_salary is None:
                    flash('Please enter valid staff details and date.', 'error')
                else:
                    db.execute(
                        """
                        INSERT INTO staff (full_name, role, phone, joining_date, basic_salary)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (full_name, role, phone, joining_date, basic_salary),
                    )
                    db.commit()
                    flash('Staff member added.', 'success')

            elif action == 'update':
                staff_id = int(request.form.get('staff_id', 0) or 0)
                full_name = request.form.get('full_name', '').strip()
                role = request.form.get('role', '').strip()
                phone = request.form.get('phone', '').strip()
                joining_date, ok_join = parse_iso_date(request.form.get('joining_date'), fallback=date.today().isoformat())
                basic_salary = parse_nonneg_float(request.form.get('basic_salary', ''))

                if staff_id <= 0 or not full_name or not role or not ok_join or basic_salary is None:
                    flash('Please enter valid staff details and date.', 'error')
                else:
                    db.execute(
                        """
                        UPDATE staff
                        SET full_name = ?, role = ?, phone = ?, joining_date = ?, basic_salary = ?
                        WHERE id = ?
                        """,
                        (full_name, role, phone, joining_date, basic_salary, staff_id),
                    )
                    db.commit()
                    flash('Staff details updated.', 'success')

            elif action == 'status':
                staff_id = int(request.form.get('staff_id', 0) or 0)
                status = 'active' if request.form.get('status') == 'active' else 'inactive'
                db.execute('UPDATE staff SET status = ? WHERE id = ?', (status, staff_id))
                db.commit()
                flash('Staff status updated.', 'success')
        except Exception:
            db.rollback()
            flash('Unable to save staff details.', 'error')

        return redirect(url_for('admin.staff'))

    edit_staff = None
    try:
        edit_staff_id = int(request.args.get('edit_id', 0) or 0)
    except ValueError:
        edit_staff_id = 0
    if edit_staff_id > 0:
        edit_staff = db.execute('SELECT * FROM staff WHERE id = ? LIMIT 1', (edit_staff_id,)).fetchone()

    staff_list = db.execute('SELECT * FROM staff ORDER BY status, full_name').fetchall()
    return render_template(
        'admin/staff.html',
        page_title='Staff Management',
        staff=staff_list,
        edit_staff=edit_staff,
        today=date.today().isoformat(),
    )


@admin_bp.route('/attendance', methods=['GET', 'POST'])
@login_required
@role_required('master_admin', 'manager')
def attendance():
    db = get_db()
    raw_get_date = (request.args.get('date') or '').strip()
    try:
        att_date = datetime.strptime(raw_get_date, '%Y-%m-%d').strftime('%Y-%m-%d') if raw_get_date else date.today().isoformat()
    except ValueError:
        att_date = date.today().isoformat()
        flash('Invalid date format. Showing today.', 'error')

    if request.method == 'POST':
        raw_post_date = (request.form.get('attendance_date') or '').strip()
        try:
            att_date = datetime.strptime(raw_post_date, '%Y-%m-%d').strftime('%Y-%m-%d')
        except ValueError:
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return jsonify({'ok': False, 'msg': 'Invalid attendance date.'}), 400
            flash('Invalid attendance date.', 'error')
            return redirect(url_for('admin.attendance'))
        statuses = {}
        overtimes = {}

        for key, val in request.form.items():
            if key.startswith('status[') and key.endswith(']'):
                try:
                    sid = int(key[7:-1])
                    statuses[sid] = val
                except ValueError:
                    continue
            elif key.startswith('overtime_hours[') and key.endswith(']'):
                try:
                    sid = int(key[15:-1])
                    ot_val = parse_nonneg_float(val or 0, default=0.0, cap=24.0)
                    if ot_val is not None:
                        overtimes[sid] = ot_val
                except ValueError:
                    continue

        att_month_start = first_day_of_month(att_date[:7])
        paid_sids = {
            int(r['staff_id'])
            for r in db.execute(
                'SELECT staff_id FROM salary_records WHERE salary_month = ? AND status = "paid"',
                (att_month_start,),
            ).fetchall()
        }
        blocked_paid = []

        try:
            for sid, status in statuses.items():
                if status != '' and status not in ('present', 'absent', 'half_day', 'leave'):
                    continue
                ot = overtimes.get(sid, 0.0)
                if sid in paid_sids:
                    prev_att = db.execute(
                        'SELECT status, overtime_hours FROM attendance WHERE staff_id = ? AND attendance_date = ? LIMIT 1',
                        (sid, att_date),
                    ).fetchone()
                    prev_status = prev_att['status'] if prev_att else ''
                    prev_ot = float(prev_att['overtime_hours']) if prev_att else 0.0
                    if status == prev_status and (status == '' or abs(ot - prev_ot) <= 0.01):
                        continue
                    s_row = db.execute('SELECT full_name FROM staff WHERE id = ? LIMIT 1', (sid,)).fetchone()
                    blocked_paid.append(s_row['full_name'] if s_row else f'Staff #{sid}')
                    continue
                if status == '':
                    db.execute(
                        'DELETE FROM attendance WHERE staff_id = ? AND attendance_date = ?',
                        (sid, att_date),
                    )
                    continue
                db.execute(
                    """
                    INSERT INTO attendance (staff_id, attendance_date, status, overtime_hours)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(staff_id, attendance_date) DO UPDATE SET
                        status = excluded.status,
                        overtime_hours = excluded.overtime_hours
                    """,
                    (sid, att_date, status, ot),
                )
            db.commit()
            if blocked_paid and len(statuses) == 1:
                msg_lock = f"Attendance locked: salary already Paid for {', '.join(blocked_paid)}."
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return jsonify({'ok': False, 'msg': msg_lock}), 400
                flash(msg_lock, 'error')
                return redirect(url_for('admin.attendance', date=att_date))
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return jsonify({'ok': True})
            if blocked_paid:
                flash(f"Saved others, but locked for already Paid salary: {', '.join(blocked_paid)}.", 'error')
            else:
                flash('Attendance saved.', 'success')
        except Exception:
            db.rollback()
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return jsonify({'ok': False}), 500
            flash('Unable to save attendance.', 'error')

        return redirect(url_for('admin.attendance', date=att_date))

    staff_rows = db.execute(
        """
        SELECT staff.*, attendance.status AS attendance_status, attendance.overtime_hours
        FROM staff
        LEFT JOIN attendance
            ON attendance.staff_id = staff.id
            AND attendance.attendance_date = ?
        WHERE staff.status = "active"
        ORDER BY staff.full_name
        """,
        (att_date,),
    ).fetchall()

    return render_template(
        'admin/attendance.html',
        page_title='Attendance',
        date=att_date,
        today=date.today().isoformat(),
        staff=staff_rows,
    )


def _salary_summary(staff_id, month_str):
    start = first_day_of_month(month_str)
    end = last_day_of_month(start)
    row = get_db().execute(
        """
        SELECT
            COUNT(*) AS marked_days,
            COALESCE(SUM(CASE
                WHEN status = "present" THEN 1
                WHEN status = "half_day" THEN 0.5
                ELSE 0
            END), 0) AS present_days,
            COALESCE(SUM(CASE
                WHEN status = "leave" THEN 1
                ELSE 0
            END), 0) AS paid_leave_days,
            COALESCE(SUM(CASE
                WHEN status = "absent" THEN 1
                WHEN status = "half_day" THEN 0.5
                ELSE 0
            END), 0) AS unpaid_days,
            COALESCE(SUM(overtime_hours), 0) AS overtime_hours
        FROM attendance
        WHERE staff_id = ?
        AND attendance_date BETWEEN ? AND ?
        """,
        (staff_id, start, end),
    ).fetchone()
    present_days = float(row['present_days']) if row else 0.0
    paid_leave_days = float(row['paid_leave_days']) if row else 0.0
    unpaid_days = float(row['unpaid_days']) if row else 0.0
    return {
        'marked_days': int(row['marked_days']) if row else 0,
        'present_days': present_days,
        'paid_leave_days': paid_leave_days,
        'unpaid_days': unpaid_days,
        'leave_days': unpaid_days,
        'paid_days': present_days + paid_leave_days,
        'overtime_hours': float(row['overtime_hours']) if row else 0.0,
    }


def _earned_basic(monthly_basic, summary):
    """Compute earned basic pay on 26-day basis counting Present + Paid Leave days."""
    if summary['marked_days'] <= 0:
        return 0.0
    return round((float(monthly_basic) / 26.0) * min(26.0, summary['paid_days']), 2)


def _recover_extra_deduction(record, monthly_basic):
    """Extract manual Extra Deductions without re-including legacy leave deductions."""
    if not record:
        return 0.0
    keys = record.keys()
    if 'extra_deductions' in keys and record['extra_deductions'] is not None:
        return round(float(record['extra_deductions']), 2)
    recorded_ded = float(record['deductions'] or 0)
    recorded_leave = float(record['leave_days'] or 0)
    recorded_basic = float(record['basic_salary'] or 0)
    if recorded_leave > 0 and abs(recorded_basic - float(monthly_basic)) < 0.01:
        old_leave_ded = round((float(monthly_basic) / 26.0) * recorded_leave, 2)
        if recorded_ded >= old_leave_ded - 0.01:
            return round(max(0.0, recorded_ded - old_leave_ded), 2)
    return round(recorded_ded, 2)


def _is_salary_stale(record, summary, monthly_basic):
    """Return True if a pending salary record no longer matches current attendance/basic pay."""
    if not record or record['status'] == 'paid':
        return False
    keys = record.keys()
    stored_paid_leave = (
        float(record['paid_leave_days'])
        if ('paid_leave_days' in keys and record['paid_leave_days'] is not None)
        else None
    )
    if stored_paid_leave is None:
        return True
    expected_ot = round(summary['overtime_hours'] * 50, 2)
    expected_basic = _earned_basic(monthly_basic, summary)
    return (
        abs(float(record['present_days']) - summary['present_days']) > 0.01
        or abs(float(record['leave_days']) - summary['unpaid_days']) > 0.01
        or abs(stored_paid_leave - summary['paid_leave_days']) > 0.01
        or abs(float(record['overtime_amount']) - expected_ot) > 0.01
        or abs(float(record['basic_salary']) - expected_basic) > 0.01
    )


@admin_bp.route('/salary', methods=['GET', 'POST'])
@login_required
@role_required('master_admin', 'manager')
def salary():
    db = get_db()
    raw_month = request.args.get('month') or datetime.now().strftime('%Y-%m')
    month_start = first_day_of_month(raw_month)
    month = month_start[:7]

    if request.method == 'POST':
        action = request.form.get('action', '')
        raw_post_month = request.form.get('month') or datetime.now().strftime('%Y-%m')
        month_start = first_day_of_month(raw_post_month)
        month = month_start[:7]

        try:
            if action == 'generate':
                staff_id = int(request.form.get('staff_id', 0) or 0)
                bonus = parse_nonneg_float(request.form.get('bonus'), default=0.0)
                advance = parse_nonneg_float(request.form.get('advance'), default=0.0)
                extra_deductions = parse_nonneg_float(request.form.get('deductions'), default=0.0)
                if bonus is None or advance is None or extra_deductions is None:
                    flash('Enter valid finite numbers for bonus, advance, and deductions.', 'error')
                    return redirect(url_for('admin.salary', month=month))

                existing_rec = db.execute(
                    'SELECT status FROM salary_records WHERE staff_id = ? AND salary_month = ? LIMIT 1',
                    (staff_id, month_start),
                ).fetchone()
                if existing_rec and existing_rec['status'] == 'paid':
                    flash('Paid salary is locked and cannot be recalculated.', 'error')
                    return redirect(url_for('admin.salary', month=month))

                staff_row = db.execute('SELECT * FROM staff WHERE id = ? LIMIT 1', (staff_id,)).fetchone()
                if not staff_row:
                    flash('Staff member not found.', 'error')
                    return redirect(url_for('admin.salary', month=month))

                summary = _salary_summary(staff_id, month)
                monthly_basic = float(staff_row['basic_salary'])
                present_days = summary['present_days']
                paid_leave_days = summary['paid_leave_days']
                leave_days = summary['unpaid_days']
                overtime_amount = round(summary['overtime_hours'] * 50, 2)
                earned_basic = _earned_basic(monthly_basic, summary)
                extra_ded = round(extra_deductions, 2)
                deductions = extra_ded
                net_salary = round(max(0.0, earned_basic + overtime_amount + bonus - advance - deductions), 2)

                db.execute(
                    """
                    INSERT INTO salary_records
                        (staff_id, salary_month, basic_salary, present_days, paid_leave_days, leave_days, overtime_amount, bonus, advance, deductions, extra_deductions, net_salary, status, paid_at)
                    VALUES
                        (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, "pending", NULL)
                    ON CONFLICT(staff_id, salary_month) DO UPDATE SET
                        basic_salary = excluded.basic_salary,
                        present_days = excluded.present_days,
                        paid_leave_days = excluded.paid_leave_days,
                        leave_days = excluded.leave_days,
                        overtime_amount = excluded.overtime_amount,
                        bonus = excluded.bonus,
                        advance = excluded.advance,
                        deductions = excluded.deductions,
                        extra_deductions = excluded.extra_deductions,
                        net_salary = excluded.net_salary,
                        status = "pending",
                        paid_at = NULL
                    """,
                    (
                        staff_id,
                        month_start,
                        earned_basic,
                        present_days,
                        paid_leave_days,
                        leave_days,
                        overtime_amount,
                        bonus,
                        advance,
                        deductions,
                        extra_ded,
                        net_salary,
                    ),
                )
                db.commit()
                if summary['marked_days'] == 0:
                    flash('No attendance marked this month; earned basic pay is Rs. 0.00.', 'success')
                else:
                    flash('Salary calculated.', 'success')

            elif action == 'paid':
                staff_id = int(request.form.get('staff_id', 0) or 0)
                existing_rec = db.execute(
                    'SELECT * FROM salary_records WHERE staff_id = ? AND salary_month = ? LIMIT 1',
                    (staff_id, month_start),
                ).fetchone()
                staff_row = db.execute('SELECT * FROM staff WHERE id = ? LIMIT 1', (staff_id,)).fetchone()
                if not existing_rec or not staff_row:
                    flash('Please calculate salary first.', 'error')
                    return redirect(url_for('admin.salary', month=month))
                if existing_rec['status'] == 'paid':
                    flash('Salary is already marked as paid.', 'success')
                    return redirect(url_for('admin.salary', month=month))
                summary = _salary_summary(staff_id, month)
                if _is_salary_stale(existing_rec, summary, float(staff_row['basic_salary'])):
                    flash('Attendance or basic pay changed since last calculation. Please click Calculate before marking Paid.', 'error')
                    return redirect(url_for('admin.salary', month=month))
                db.execute(
                    """
                    UPDATE salary_records
                    SET status = "paid", paid_at = datetime('now', 'localtime')
                    WHERE staff_id = ? AND salary_month = ?
                    """,
                    (staff_id, month_start),
                )
                db.commit()
                flash('Salary marked as paid.', 'success')
        except Exception:
            db.rollback()
            flash('Unable to process salary.', 'error')

        return redirect(url_for('admin.salary', month=month))

    month_start = first_day_of_month(month)
    month_end = last_day_of_month(month_start)
    staff_list = db.execute(
        """
        SELECT * FROM staff
        WHERE status = "active"
           OR id IN (SELECT staff_id FROM salary_records WHERE salary_month = ?)
           OR id IN (SELECT staff_id FROM attendance WHERE attendance_date BETWEEN ? AND ?)
        ORDER BY status, full_name
        """,
        (month_start, month_start, month_end),
    ).fetchall()
    staff_cards = []
    for row in staff_list:
        summary = _salary_summary(row['id'], month)
        record = db.execute(
            'SELECT * FROM salary_records WHERE staff_id = ? AND salary_month = ? LIMIT 1',
            (row['id'], month_start),
        ).fetchone()
        monthly_basic = float(row['basic_salary'])
        extra_deduction = _recover_extra_deduction(record, monthly_basic)
        is_stale = _is_salary_stale(record, summary, monthly_basic)
        staff_cards.append({
            'row': row,
            'summary': summary,
            'record': record,
            'extra_deduction': extra_deduction,
            'is_stale': is_stale,
        })

    return render_template('admin/salary.html', page_title='Salary Management', month=month, staff_cards=staff_cards)


@admin_bp.route('/salary/export')
@login_required
@role_required('master_admin', 'manager')
def salary_export():
    db = get_db()
    month_start = first_day_of_month(request.args.get('month') or datetime.now().strftime('%Y-%m'))
    month = month_start[:7]
    month_end = last_day_of_month(month_start)
    staff_list = db.execute(
        """
        SELECT * FROM staff
        WHERE status = "active"
           OR id IN (SELECT staff_id FROM salary_records WHERE salary_month = ?)
           OR id IN (SELECT staff_id FROM attendance WHERE attendance_date BETWEEN ? AND ?)
        ORDER BY status, full_name
        """,
        (month_start, month_start, month_end),
    ).fetchall()

    rows = [[
        'Staff Name', 'Role', 'Staff Status', 'Month', 'Monthly Basic',
        'Marked Days', 'Present Days', 'Paid Leave Days', 'Absent/Unpaid Days',
        'Overtime Hours', 'Earned Basic', 'Overtime Amount', 'Bonus',
        'Advance', 'Extra Deductions', 'Net Salary', 'Payroll Status', 'Paid At',
    ]]
    for row in staff_list:
        summary = _salary_summary(row['id'], month)
        rec = db.execute(
            'SELECT * FROM salary_records WHERE staff_id = ? AND salary_month = ? LIMIT 1',
            (row['id'], month_start),
        ).fetchone()
        rows.append([
            row['full_name'],
            row['role'],
            row['status'],
            month,
            f"{float(row['basic_salary']):.2f}",
            summary['marked_days'],
            summary['present_days'],
            summary['paid_leave_days'],
            summary['unpaid_days'],
            summary['overtime_hours'],
            f"{float(rec['basic_salary']):.2f}" if rec else '0.00',
            f"{float(rec['overtime_amount']):.2f}" if rec else '0.00',
            f"{float(rec['bonus']):.2f}" if rec else '0.00',
            f"{float(rec['advance']):.2f}" if rec else '0.00',
            f"{float(rec['deductions']):.2f}" if rec else '0.00',
            f"{float(rec['net_salary']):.2f}" if rec else '0.00',
            rec['status'] if rec else 'not_calculated',
            (rec['paid_at'] or '') if rec else '',
        ])
    return csv_download_response(f'smart_restaurant_salary_{month}.csv', rows)


def _is_loopback_or_unspecified(hostname):
    clean = (hostname or '').strip().lower()
    if clean in ('127.0.0.1', 'localhost', '::1'):
        return True
    try:
        ip = ipaddress.ip_address(clean)
        return bool(ip.is_loopback or ip.is_unspecified)
    except ValueError:
        return False


def _qr_base_url():
    """Resolve a phone-reachable base URL (preferring validated override or LAN IP over localhost)."""
    explicit = (request.args.get('host') or os.environ.get('APP_PUBLIC_URL') or '').strip().rstrip('/')
    if explicit:
        if '://' not in explicit:
            explicit = f'{request.scheme}://{explicit}'
        parsed_exp = urlparse(explicit)
        if parsed_exp.scheme in ('http', 'https') and parsed_exp.netloc and not parsed_exp.username and not parsed_exp.password:
            return urlunparse((parsed_exp.scheme, parsed_exp.netloc, parsed_exp.path.rstrip('/'), '', '', '')).rstrip('/')

    raw_base = request.host_url.rstrip('/')
    parsed = urlparse(raw_base)
    hostname = (parsed.hostname or '').lower()
    if _is_loopback_or_unspecified(hostname):
        lan_ip = get_lan_ip()
        if lan_ip:
            netloc = f'{lan_ip}:{parsed.port}' if parsed.port else lan_ip
            return urlunparse((parsed.scheme, netloc, '', '', '', '')).rstrip('/')
    return raw_base


@admin_bp.route('/qr_menu')
@login_required
@role_required('master_admin', 'manager', 'waiter')
def qr_menu():
    tables_rows = get_db().execute('SELECT * FROM restaurant_tables ORDER BY table_number').fetchall()
    raw_host_arg = request.args.get('host', '').strip()
    if raw_host_arg:
        probe = raw_host_arg if '://' in raw_host_arg else f'{request.scheme}://{raw_host_arg}'
        p_probe = urlparse(probe)
        if p_probe.scheme not in ('http', 'https') or not p_probe.netloc:
            flash('Invalid host URL ignored. Enter a valid IP:Port or http(s) URL.', 'error')
            raw_host_arg = ''
    base_url = _qr_base_url()
    lan_ip = get_lan_ip()
    raw_host = (urlparse(request.host_url).hostname or '').lower()
    is_localhost = raw_host in ('127.0.0.1', 'localhost', '::1')
    host_override = raw_host_arg or None
    qr_cards = []
    for t in tables_rows:
        sig = sign_qr_table(t['id'])
        menu_url = f"{base_url}/public/menu?table_id={t['id']}&sig={sig}"
        qr_img_url = url_for('admin.qr_code', table_id=t['id'], host=host_override)
        qr_cards.append({
            'id': t['id'],
            'table_number': t['table_number'],
            'menu_url': menu_url,
            'qr_img_url': qr_img_url,
        })
    return render_template(
        'admin/qr_menu.html',
        page_title='QR Menu',
        tables=qr_cards,
        host_url=base_url,
        lan_ip=lan_ip,
        is_localhost=is_localhost,
        host_override=host_override or '',
    )


@admin_bp.route('/qr_code/<int:table_id>.png')
@login_required
@role_required('master_admin', 'manager', 'waiter')
def qr_code(table_id):
    exists = get_db().execute('SELECT id FROM restaurant_tables WHERE id = ? LIMIT 1', (table_id,)).fetchone()
    if not exists:
        return 'Table not found', 404
    base_url = _qr_base_url()
    sig = sign_qr_table(table_id)
    menu_url = f"{base_url}/public/menu?table_id={table_id}&sig={sig}"
    qr = qrcode.QRCode(version=1, box_size=6, border=2)
    qr.add_data(menu_url)
    qr.make(fit=True)
    buf = io.BytesIO()
    try:
        img = qr.make_image(fill_color='black', back_color='white').resize((180, 180))
        img.save(buf, format='PNG')
        buf.seek(0)
        return send_file(buf, mimetype='image/png')
    except Exception:
        from qrcode.image.svg import SvgPathImage
        svg_img = qr.make_image(image_factory=SvgPathImage)
        svg_img.save(buf)
        buf.seek(0)
        return send_file(buf, mimetype='image/svg+xml')


@admin_bp.route('/activity_log')
@login_required
@role_required('master_admin', 'manager')
def activity_log():
    db = get_db()
    filter_action = request.args.get('action', '').strip()
    filter_user = request.args.get('user', '').strip()
    filter_date, ok_filter_date = parse_iso_date(request.args.get('date'), fallback='')
    if not ok_filter_date:
        flash('Invalid date filter ignored.', 'error')
    try:
        page = max(1, int(request.args.get('page', 1) or 1))
    except ValueError:
        page = 1

    per_page = 30
    filter_user_like = f'%{filter_user}%' if filter_user else ''

    total_rows = count_rows(
        """
        SELECT COUNT(*) FROM activity_logs
        WHERE (? = '' OR action = ?)
          AND (? = '' OR user_name LIKE ?)
          AND (? = '' OR DATE(created_at) = ?)
        """,
        (filter_action, filter_action, filter_user, filter_user_like, filter_date, filter_date),
    )
    total_pages = int(math.ceil(total_rows / per_page)) if total_rows > 0 else 0
    if total_pages > 0 and page > total_pages:
        page = total_pages
    offset = (page - 1) * per_page

    rows = db.execute(
        """
        SELECT * FROM activity_logs
        WHERE (? = '' OR action = ?)
          AND (? = '' OR user_name LIKE ?)
          AND (? = '' OR DATE(created_at) = ?)
        ORDER BY created_at DESC, id DESC
        LIMIT ? OFFSET ?
        """,
        (filter_action, filter_action, filter_user, filter_user_like, filter_date, filter_date, per_page, offset),
    ).fetchall()

    actions = [
        r[0]
        for r in db.execute('SELECT DISTINCT action FROM activity_logs ORDER BY action').fetchall()
    ]

    action_icons = {
        'LOGIN': {'icon': 'key', 'class': 'badge-success'},
        'LOGIN_FAILED': {'icon': 'block', 'class': 'badge-danger'},
        'LOGOUT': {'icon': 'logout', 'class': 'badge-muted'},
        'PASSWORD_CHANGED': {'icon': 'lock_reset', 'class': 'badge-info'},
        'ORDER_PLACED': {'icon': 'shopping_cart', 'class': 'badge-info'},
        'BILL_GENERATED': {'icon': 'receipt_long', 'class': 'badge-info'},
        'PAYMENT': {'icon': 'payments', 'class': 'badge-success'},
        'KITCHEN_STATUS': {'icon': 'soup_kitchen', 'class': 'badge-warning'},
    }

    logs = []
    for r in rows:
        ai = action_icons.get(r['action'], {'icon': 'edit_note', 'class': 'badge-muted'})
        logs.append({
            'formatted_time': format_dt(r['created_at'], '%d/%m/%Y %H:%M:%S'),
            'action': r['action'],
            'icon': ai['icon'],
            'badge_cls': ai['class'],
            'user_name': r['user_name'],
            'role': r['role'],
            'description': r['description'],
            'ip_address': r['ip_address'],
        })

    def _page_url(p_num):
        q = urlencode({
            'action': filter_action,
            'user': filter_user,
            'date': filter_date,
            'page': p_num,
        })
        return url_for('admin.activity_log') + '?' + q

    pagination_links = []
    if total_pages > 1:
        visible_pages = sorted(
            {1, total_pages}
            | set(range(max(1, page - 2), min(total_pages, page + 2) + 1))
        )
        prev_p = None
        for p in visible_pages:
            if prev_p is not None and p - prev_p > 1:
                pagination_links.append({'page': None, 'ellipsis': True, 'url': ''})
            pagination_links.append({'page': p, 'ellipsis': False, 'url': _page_url(p)})
            prev_p = p

    return render_template(
        'admin/activity_log.html',
        page_title='Activity Log',
        filter_action=filter_action,
        filter_user=filter_user,
        filter_date=filter_date,
        page=page,
        total_rows=total_rows,
        total_pages=total_pages,
        logs=logs,
        actions=actions,
        pagination_links=pagination_links,
        prev_url=_page_url(page - 1) if page > 1 else '',
        next_url=_page_url(page + 1) if page < total_pages else '',
    )
