# 🍽️ Smart Restaurant Management System

A modern, full-stack, enterprise-grade restaurant management web application built with **PHP 8.2 (PDO)**, **MySQL / MariaDB**, **Vanilla ES6 JavaScript**, and custom **Red & White Ultra-Luxury Responsive CSS**.

---

## 🌟 Key Features

### 1. 📱 Waiter Mobile POS
- **Touch-Friendly Tap-to-Order**: Instant tap increments quantity (`[ - 1 + ]` counter).
- **Real-Time Menu Search & Veg/Non-Veg Filter**: Instant item search by name or dietary preference.
- **Live Table Occupancy Timer**: Real-time elapsed time display with warning alert for tables occupied >45 minutes.

### 2. 🍳 Kitchen Display System (KDS)
- **Auto-Refresh**: Live 30-second countdown and automatic screen refresh without page reload.
- **Order Age Visuals**: Color-coded borders based on waiting time (🟢 <10m, 🟡 10-20m, 🔴 >20m urgent).
- **Item-Level Ready Tick**: Chefs can mark individual dishes ready via AJAX.
- **KOT Generation**: Printable Kitchen Order Tickets.

### 3. 💳 Cashier POS & Billing
- **Thermal Print Bill (80mm)**: One-click formatted receipt for standard thermal printers.
- **Quick Cash Change Calculator**: Real-time balance calculator when accepting cash.
- **Split Bill Capability**: Split bills seamlessly between multiple payers.

### 4. 📲 Touchless Customer QR Menu
- **Table-Specific QR Codes**: Scan table QR to open digital menu.
- **Customer Self-Order**: Place order directly from phone browser.
- **Bestseller Highlights**: Automatic badge for popular dishes.

### 5. 👥 Staff HR, Attendance & Payroll
- **One-Click Attendance**: Quick buttons for Present, Absent, Half-Day, and Leave.
- **Automated Salary Calculation**: Monthly payroll with basic salary, attendance, overtime, bonuses, advance, and deductions.
- **Printable Salary Slips**: Professional salary vouchers.

### 6. 🔒 Enterprise Security & Audit Log
- **Comprehensive Activity Log**: Audit trail recording user logins, failed attempts, orders, payments, and IP addresses.
- **CSRF Defense**: Automatic CSRF token generation and form injection.
- **Hardened Sessions**: `HttpOnly`, `SameSite=Lax`, and `session_regenerate_id()` protection.
- **Security Headers**: `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`.

---

## 🛠️ Technology Stack

- **Backend**: PHP 8.2 (Object-Oriented PDO)
- **Database**: MySQL / MariaDB (InnoDB, Foreign Key Cascades, UTF8MB4)
- **Frontend**: HTML5, CSS3 Custom Properties (Red & White Luxury Design System), Vanilla ES6 JS
- **Fonts**: Plus Jakarta Sans & Outfit (Google Fonts)
- **Compatibility**: Mobile, Tablet, Desktop, Pos Terminals

---

## 🚀 Local Installation (XAMPP)

1. Clone or extract into `c:\xampp\htdocs\restorent`.
2. Start **Apache** and **MySQL** in XAMPP.
3. Open `http://localhost/phpmyadmin/`, create database `smart_restaurant`, and import `database.sql`.
4. Open `http://localhost/restorent/` in your browser.

---

## 🔑 Demo Credentials

All accounts use password: `password`

| Role | Email |
| :--- | :--- |
| **Master Admin** | `admin@restaurant.test` |
| **Manager** | `manager@restaurant.test` |
| **Waiter** | `waiter@restaurant.test` |
| **Kitchen Chef** | `kitchen@restaurant.test` |
| **Cashier** | `cashier@restaurant.test` |

---

## 📄 License
Academic & Commercial Project. All rights reserved.
