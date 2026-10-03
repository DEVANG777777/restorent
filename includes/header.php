<?php

require_once __DIR__ . '/helpers.php';
require_login();

$page_title = isset($page_title) ? $page_title : 'Dashboard';
$user = current_user();
$flash = flash();

$nav_items = [
    ['label' => 'Dashboard',    'icon' => '📊', 'href' => 'dashboard.php',          'roles' => ['manager', 'waiter', 'chef', 'cashier']],
    ['label' => 'Users',        'icon' => '👥', 'href' => 'admin/users.php',        'roles' => ['master_admin']],
    ['label' => 'Tables',       'icon' => '🪑', 'href' => 'admin/tables.php',       'roles' => ['master_admin', 'manager']],
    ['label' => 'Menu',         'icon' => '🍽️', 'href' => 'admin/menu.php',         'roles' => ['master_admin', 'manager']],
    ['label' => 'Staff',        'icon' => '👔', 'href' => 'admin/staff.php',        'roles' => ['master_admin', 'manager']],
    ['label' => 'Attendance',   'icon' => '📅', 'href' => 'admin/attendance.php',   'roles' => ['master_admin', 'manager']],
    ['label' => 'Salary',       'icon' => '💵', 'href' => 'admin/salary.php',       'roles' => ['master_admin', 'manager']],
    ['label' => 'Waiter',       'icon' => '📱', 'href' => 'waiter/index.php',       'roles' => ['master_admin', 'manager', 'waiter']],
    ['label' => 'QR Menu',      'icon' => '📲', 'href' => 'admin/qr_menu.php',      'roles' => ['master_admin', 'manager', 'waiter']],
    ['label' => 'Kitchen',      'icon' => '🍳', 'href' => 'kitchen/index.php',      'roles' => ['master_admin', 'manager', 'chef']],
    ['label' => 'Billing',      'icon' => '💳', 'href' => 'cashier/index.php',      'roles' => ['master_admin', 'manager', 'cashier']],
    ['label' => 'Reports',      'icon' => '📈', 'href' => 'reports.php',            'roles' => ['master_admin', 'manager', 'cashier']],
    ['label' => 'Activity',     'icon' => '📋', 'href' => 'admin/activity_log.php', 'roles' => ['master_admin', 'manager']],
];

// Normalized current URI for active tab detection
$current_script_path = str_replace('\\', '/', $_SERVER['SCRIPT_NAME'] ?? '');
?>
<!doctype html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title><?php echo e($page_title); ?> | Smart Restaurant</title>
    <meta name="csrf-token" content="<?php echo e(csrf_token()); ?>">
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=Outfit:wght@500;600;700;800;900&display=swap" rel="stylesheet">
    <link rel="stylesheet" href="<?php echo e(app_path('assets/css/style.css')); ?>?v=2.2">
</head>
<body>
    <header class="app-header">
        <div class="header-brand-wrap">
            <a class="brand" href="<?php echo e(app_path('dashboard.php')); ?>">
                <span class="brand-emblem">🍽️</span>
                <span class="brand-text">Smart<span class="brand-accent">Restaurant</span></span>
            </a>
            <span class="role-pill">
                <span class="role-dot"></span>
                <?php echo e(role_label($user['role'])); ?>
            </span>
        </div>
        
        <div class="user-bar">
            <div class="user-profile">
                <div class="user-avatar"><?php echo strtoupper(substr($user['name'], 0, 1)); ?></div>
                <div class="user-info">
                    <span class="user-name"><?php echo e($user['name']); ?></span>
                    <span class="user-role-label"><?php echo e(role_label($user['role'])); ?></span>
                </div>
            </div>
            <a class="btn-logout" href="<?php echo e(app_path('logout.php')); ?>" title="Logout">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                    <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"></path>
                    <polyline points="16 17 21 12 16 7"></polyline>
                    <line x1="21" y1="12" x2="9" y2="12"></line>
                </svg>
                <span>Logout</span>
            </a>
        </div>
    </header>

    <nav class="app-nav" aria-label="Main navigation">
        <div class="app-nav-inner">
            <?php foreach ($nav_items as $item): ?>
                <?php if (can_access($item['roles'])): ?>
                    <?php 
                    $item_path = str_replace('\\', '/', app_path($item['href']));
                    $is_active = (strpos($current_script_path, $item['href']) !== false);
                    ?>
                    <a href="<?php echo e(app_path($item['href'])); ?>" class="<?php echo $is_active ? 'active' : ''; ?>">
                        <span class="nav-icon"><?php echo $item['icon']; ?></span>
                        <span class="nav-text"><?php echo e($item['label']); ?></span>
                    </a>
                <?php endif; ?>
            <?php endforeach; ?>
        </div>
    </nav>

    <main class="app-main">
        <?php if ($flash): ?>
            <div class="alert alert-<?php echo e($flash['type']); ?>">
                <span class="alert-icon"><?php echo $flash['type'] === 'success' ? '✅' : '⚠️'; ?></span>
                <span class="alert-msg"><?php echo e($flash['message']); ?></span>
            </div>
        <?php endif; ?>
