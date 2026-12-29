# 🍽️ Smart Restaurant Management System (Python / Flask + SQLite)

A complete, full-stack Restaurant POS, Management Web & Native Desktop Application built with **Python 3.12**, **Flask**, **SQLite**, **PyWebView**, **Jinja2 Templates**, **Vanilla ES6 JavaScript**, and custom **Classic & Pastel Red Responsive CSS**.

---

## 🌟 Key Features

1. **🖥️ Native Desktop App (`desktop_app.pyw`)**: Runs as a standalone Windows desktop app via `pywebview` with custom app icon, header zoom controls (`Ctrl +` / `Ctrl -` / `Ctrl 0`, default `60%` on desktop), and `F11` Fullscreen toggle.
2. **🔓 1-Click Passwordless Login**: Instant one-click login cards for Master Admin, Manager, Waiter, Kitchen Chef, and Cashier (plus optional email login).
3. **📱 Waiter Mobile POS**: Tap-to-order menu with instant quantity counters, live item search, Veg/Non-Veg filter, and real-time table occupancy timers (>45m warning).
4. **🍳 Kitchen Display System (KDS)**: Live 30-second countdown & auto-refresh, order-age color coding (🟢 <10m, ⚠️ 10-20m, 🔴 >20m), AJAX item-level status ticks, and printable KOT.
5. **💳 Cashier POS & Billing**: Discount/tax billing, 80mm thermal print receipt, live cash change calculator, and 2-part/3-part split bill payment.
6. **📲 Touchless Customer QR Menu**: Offline-ready QR codes generated directly via Python (`qrcode` + `Pillow`), mobile self-ordering, and top-3 bestseller badges.
7. **👥 Staff HR, Attendance & Payroll**: Quick one-click attendance buttons, overtime tracking, automated monthly salary calculation, and printable salary slips.
8. **🔒 Enterprise Security & Audit Log**: Password hashing (`Werkzeug`), automatic CSRF protection, `HttpOnly`/`SameSite=Lax` sessions, HTTP security headers, and searchable Activity Log with pagination.
9. **📈 Live Dashboard & Reports**: 7-day revenue SVG bar chart, daily sales report, top selling items, and waiter performance table.

---

## 🛠️ Technology Stack

- **Backend**: Python 3.12, Flask 3.1 (Blueprints architecture)
- **Desktop GUI**: PyWebView (`desktop_app.pyw`)
- **Database**: SQLite 3 (`smart_restaurant.db` — auto-created & auto-seeded on first run)
- **QR Generation**: `qrcode` + `Pillow` (works 100% offline)
- **Frontend**: Jinja2 HTML5, CSS3 Custom Properties, Vanilla ES6 JS

---

## 🚀 How to Run (Zero-XAMPP Setup)

### Option A: Desktop App Mode (Recommended — Native Window)
Double-click the **`Smart Restaurant`** shortcut on your **Desktop**, or run:
```bash
pythonw desktop_app.pyw
```
*(Opens as a standalone desktop application window without browser address bars or terminal console!)*

### Option B: Web Browser / LAN Mode (For Phone QR Menu)
1. Install dependencies (one-time):
   ```bash
   pip install -r requirements.txt
   ```
2. Run the Flask server:
   ```bash
   python app.py
   ```
   *(Or double-click `start_server.bat` on Windows)*
3. Open in your browser:
   ```
   http://127.0.0.1:5000
   ```

---

## 🔑 Demo Credentials

Use **1-Click Login** on the login page (no password needed), or sign in with email (password optional; default password is **`password`**):

| Role | Email |
| :--- | :--- |
| **Master Admin** | `admin@restaurant.test` |
| **Manager** | `manager@restaurant.test` |
| **Waiter** | `waiter@restaurant.test` |
| **Kitchen Chef** | `kitchen@restaurant.test` |
| **Cashier** | `cashier@restaurant.test` |
