# Smart Restaurant Management System

Mini project for restaurant order, billing, staff salary, and master admin management.

## Features

- Master Admin panel with user, table, menu, staff, attendance, salary, and reports.
- Waiter mobile panel for table-wise order taking.
- Kitchen panel for live order status updates.
- KOT print for kitchen order ticket.
- Cashier panel for bill generation and payment.
- Split bill payment in 2 or 3 parts.
- QR menu for customer table menu view.
- Staff attendance and monthly salary calculation.

## Setup

1. Start Apache and MySQL from XAMPP.
2. Open phpMyAdmin.
3. Import `database.sql`.
4. Open `http://localhost/restorent/login.php`.

## Demo Login

All demo users use password: `password`

| Role | Email |
| --- | --- |
| Master Admin | `admin@restaurant.test` |
| Manager | `manager@restaurant.test` |
| Waiter | `waiter@restaurant.test` |
| Kitchen/Chef | `kitchen@restaurant.test` |
| Cashier | `cashier@restaurant.test` |

## Mobile Waiter Demo

Keep the computer and waiter phone on the same Wi-Fi network. Open the project using the computer IP address:

`http://YOUR_PC_IP/restorent/waiter/`

Example:

`http://192.168.1.5/restorent/waiter/`

## Main Modules

- `admin/users.php` - Master admin user management
- `admin/tables.php` - Restaurant table management
- `admin/menu.php` - Category and menu item management
- `waiter/index.php` - Mobile-friendly table selection
- `kitchen/index.php` - Order preparation screen
- `kitchen/kot.php` - Kitchen order ticket print
- `cashier/index.php` - Billing and payment
- `cashier/split_bill.php` - Split payment
- `admin/qr_menu.php` - Table-wise QR menu codes
- `public/menu.php` - Customer digital menu
- `admin/salary.php` - Salary calculation
- `reports.php` - Sales and performance reports
