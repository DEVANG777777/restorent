<?php

require_once __DIR__ . '/../includes/helpers.php';
require_login();
require_role(['master_admin', 'manager', 'waiter']);

$page_title = 'QR Menu';
$scheme = (!empty($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off') ? 'https' : 'http';
$host = $_SERVER['HTTP_HOST'] ?? 'localhost';
$tables = db()->query('SELECT * FROM restaurant_tables ORDER BY table_number')->fetchAll();

include __DIR__ . '/../includes/header.php';
?>

<h1 class="page-title">QR Menu</h1>

<section class="card">
    <p>Customer table પરથી menu જોવા માટે આ QR code scan કરી શકે છે.</p>
    <p><strong>Note:</strong> Phone માટે આ page PC IP address થી open કરો, જેમ કે <code>http://10.20.244.184/restorent/admin/qr_menu.php</code>.</p>
</section>

<?php if (!$tables): ?>
    <section class="card" style="margin-top: 18px;">
        <p class="empty-state">No tables found.</p>
    </section>
<?php else: ?>
    <section class="grid grid-4" style="margin-top: 18px;">
        <?php foreach ($tables as $table): ?>
            <?php
            $menu_url = $scheme . '://' . $host . app_path('public/menu.php?table_id=' . $table['id']);
            $qr_url = 'https://api.qrserver.com/v1/create-qr-code/?size=180x180&data=' . urlencode($menu_url);
            ?>
            <div class="card qr-card">
                <h2><?php echo e($table['table_number']); ?></h2>
                <img src="<?php echo e($qr_url); ?>" alt="QR menu for table <?php echo e($table['table_number']); ?>">
                <a class="btn btn-light" href="<?php echo e($menu_url); ?>" target="_blank">Open Menu</a>
            </div>
        <?php endforeach; ?>
    </section>
<?php endif; ?>

<?php include __DIR__ . '/../includes/footer.php'; ?>
