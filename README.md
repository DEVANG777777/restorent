# Smart Restaurant Management System (Python / Flask + SQLite)

A complete full-stack Restaurant POS, Management Web & Native Desktop Application built with **Python 3.12**, **Flask**, **SQLite**, **PyWebView**, **Jinja2 Templates**, **Vanilla ES6 JavaScript**, **Dual Themes (Warm Cream + Tomato / Charcoal + Red)**, and offline **Google Material Symbols Rounded** icons.

---

## Key Features

1. **Native Desktop App (`desktop_app.pyw`)**: Runs as a standalone Windows desktop app via `pywebview` with custom app icon, header zoom controls (`Ctrl +` / `Ctrl -` / `Ctrl 0`, default `60%` on desktop), `F11` Fullscreen toggle, and `Cream` / `Charcoal` theme switcher.
2. **5-Tab Local Browser Workflow (`start_server.bat`) + 1-Click Login**: Launching `start_server.bat` on `127.0.0.1` automatically opens **5 independent browser tabs** logged in as Master Admin, Manager, Waiter, Kitchen/Chef, and Cashier simultaneously without password. On localhost (`/login`), 1-click cards log straight in; **on remote Wi-Fi clients (`lan_server.bat`), valid staff passwords are strictly enforced**.
3. **Waiter Mobile POS**: Tap-to-order menu with instant quantity counters, live item search, Veg/Non-Veg filter, real-time table occupancy timers (>45m warning), and discount/tax preservation across add-on orders.
4. **Kitchen Display System (KDS)**: Auto-refreshing display of active & add-on items, order-age color coding, AJAX item-level status ticks, served-food protection during partial cancels or new add-ons, and printable KOT.
5. **Cashier POS & Billing**: Discount/tax billing with activity audit logging, 80mm thermal print receipt (`Print`/`Back` buttons hidden cleanly when printing), live cash change calculator, and 2-part/3-part split bill payment with duplicate-payment protection.
6. **Touchless Customer QR Menu**: Offline-ready QR codes generated directly via Python (`qrcode` + `Pillow`) using LAN IP instead of `127.0.0.1`, per-item quantity limits (max 20 per QR order), duplicate-refresh protection (PRG + nonce), and Veg/Non-Veg menu management.
7. **Staff HR, Attendance & Payroll**: Quick one-click attendance buttons with verified error handling, overtime tracking, automated monthly salary calculation (paid salaries are locked against accidental recalculation), and printable salary slips.
8. **Security & User Management**: Password hashing (`Werkzeug`), random persistent `.secret_key`, live active-user session enforcement, last-admin protection, `Change Password` page (`/change_password`), automatic CSRF protection, `HttpOnly`/`SameSite=Lax` sessions, and paginated Activity Log.

---

## How to Run

### Option A: Desktop App Mode
Double-click the **`Smart Restaurant`** shortcut or run:
```bash
pythonw desktop_app.pyw
```
Includes 1-click role login and `Warm Cream` / `Charcoal Dark` theme switcher.

### Option B: 5-Tab Local Browser Mode (Admin, Manager, Waiter, Kitchen, Cashier)
Double-click **`start_server.bat`** (or run `python app.py --open-tabs`) on Windows. Five separate role tabs open automatically on `http://127.0.0.1:5000`.

### Option C: Restaurant Wi-Fi Mode (For Customer Phone QR Scanning)
Double-click **`lan_server.bat`** (binds `0.0.0.0:5000` with `FLASK_DEBUG=0`). Customer phones on the same Wi-Fi can scan the table QR codes to open `/public/menu`. Staff logging in from another Wi-Fi device must enter a valid password (change default `password` via **Password** in the header or **Users**).

---

## Default Seed Accounts

On `localhost` (`127.0.0.1`), 1-click login is enabled for convenience. When serving over Wi-Fi (`lan_server.bat`), change default passwords immediately (`password` is only for initial first-time setup):

| Role | Email |
| :--- | :--- |
| **Master Admin** | `admin@restaurant.test` |
| **Manager** | `manager@restaurant.test` |
| **Waiter** | `waiter@restaurant.test` |
| **Kitchen Chef** | `kitchen@restaurant.test` |
| **Cashier** | `cashier@restaurant.test` |
