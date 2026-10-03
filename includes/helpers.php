<?php

require_once __DIR__ . '/config.php';

function e($value)
{
    return htmlspecialchars((string) $value, ENT_QUOTES, 'UTF-8');
}

function is_post()
{
    return $_SERVER['REQUEST_METHOD'] === 'POST';
}

function csrf_token()
{
    if (empty($_SESSION['_csrf_token'])) {
        $_SESSION['_csrf_token'] = bin2hex(random_bytes(32));
    }
    return $_SESSION['_csrf_token'];
}

function csrf_field()
{
    return '<input type="hidden" name="_csrf_token" value="' . e(csrf_token()) . '">';
}

function verify_csrf()
{
    if (is_post()) {
        $token = $_POST['_csrf_token'] ?? '';
        if (!$token || empty($_SESSION['_csrf_token']) || !hash_equals($_SESSION['_csrf_token'], $token)) {
            set_flash('error', 'Security validation failed (Invalid CSRF token). Please try again.');
            redirect('dashboard.php');
        }
    }
}

function redirect($path)
{
    header('Location: ' . app_path($path));
    exit;
}

function current_user()
{
    return isset($_SESSION['user']) ? $_SESSION['user'] : null;
}

function require_login()
{
    if (!current_user()) {
        redirect('login.php');
    }
}

function can_access($roles)
{
    $user = current_user();

    if (!$user) {
        return false;
    }

    if ($user['role'] === 'master_admin') {
        return true;
    }

    if (!is_array($roles)) {
        $roles = [$roles];
    }

    return in_array($user['role'], $roles, true);
}

function require_role($roles)
{
    if (!can_access($roles)) {
        set_flash('error', 'You do not have permission to open this page.');
        redirect('dashboard.php');
    }
}

function set_flash($type, $message)
{
    $_SESSION['flash'] = [
        'type' => $type,
        'message' => $message,
    ];
}

function flash()
{
    if (!isset($_SESSION['flash'])) {
        return null;
    }

    $flash = $_SESSION['flash'];
    unset($_SESSION['flash']);
    return $flash;
}

function money($amount)
{
    return 'Rs. ' . number_format((float) $amount, 2);
}

function role_label($role)
{
    $labels = [
        'master_admin' => 'Master Admin',
        'manager' => 'Manager',
        'waiter' => 'Waiter',
        'chef' => 'Kitchen/Chef',
        'cashier' => 'Cashier',
    ];

    return isset($labels[$role]) ? $labels[$role] : ucfirst((string) $role);
}

function table_status_label($status)
{
    $labels = [
        'free' => 'Free',
        'occupied' => 'Occupied',
        'bill_pending' => 'Bill Pending',
    ];

    return isset($labels[$status]) ? $labels[$status] : ucfirst((string) $status);
}

function order_status_label($status)
{
    $labels = [
        'pending' => 'Pending',
        'preparing' => 'Preparing',
        'served' => 'Served',
        'bill_pending' => 'Bill Pending',
        'paid' => 'Paid',
        'cancelled' => 'Cancelled',
    ];

    return isset($labels[$status]) ? $labels[$status] : ucfirst((string) $status);
}

function badge_class($status)
{
    $classes = [
        'active' => 'badge-success',
        'inactive' => 'badge-muted',
        'free' => 'badge-success',
        'occupied' => 'badge-warning',
        'bill_pending' => 'badge-danger',
        'pending' => 'badge-warning',
        'preparing' => 'badge-info',
        'served' => 'badge-success',
        'paid' => 'badge-success',
        'cancelled' => 'badge-muted',
        'present' => 'badge-success',
        'absent' => 'badge-danger',
        'half_day' => 'badge-warning',
        'leave' => 'badge-info',
    ];

    return isset($classes[$status]) ? $classes[$status] : 'badge-muted';
}

function count_rows($sql, $params = [])
{
    $statement = db()->prepare($sql);
    $statement->execute($params);
    return (int) $statement->fetchColumn();
}

function first_day_of_month($month)
{
    return date('Y-m-01', strtotime($month . '-01'));
}

/**
 * Feature 12: Activity Log
 * Silently log user actions to activity_logs table.
 */
function log_activity($action, $description = '')
{
    try {
        $user    = current_user();
        $user_id = $user ? (int) $user['id'] : null;
        $name    = $user ? $user['name'] : 'Guest';
        $role    = $user ? $user['role'] : null;
        $ip      = $_SERVER['REMOTE_ADDR'] ?? '0.0.0.0';

        $stmt = db()->prepare('
            INSERT INTO activity_logs (user_id, user_name, role, action, description, ip_address)
            VALUES (?, ?, ?, ?, ?, ?)
        ');
        $stmt->execute([$user_id, $name, $role, $action, $description, $ip]);
    } catch (Exception $e) {
        // Silent — never break the app due to logging failure
    }
}
