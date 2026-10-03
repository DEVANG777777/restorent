<?php

require_once __DIR__ . '/includes/helpers.php';
require_login();

$page_title = 'Dashboard';
$stats = [
    'tables'        => 0,
    'active_orders' => 0,
    'today_sales'   => 0,
    'staff'         => 0,
    'paid_orders'   => 0,
];

// Feature 14: Last 7 days revenue data
$week_revenue = [];

try {
    $stats['tables']        = count_rows('SELECT COUNT(*) FROM restaurant_tables');
    $stats['active_orders'] = count_rows('SELECT COUNT(*) FROM orders WHERE status IN ("pending", "preparing", "served", "bill_pending")');
    $stats['today_sales']   = (float) db()->query('SELECT COALESCE(SUM(amount), 0) FROM payments WHERE DATE(paid_at) = CURDATE()')->fetchColumn();
    $stats['staff']         = count_rows('SELECT COUNT(*) FROM staff WHERE status = "active"');
    $stats['paid_orders']   = count_rows('SELECT COUNT(DISTINCT order_id) FROM payments WHERE DATE(paid_at) = CURDATE()');

    // Feature 14: 7-day revenue
    $rev_stmt = db()->query('
        SELECT DATE(paid_at) AS day, COALESCE(SUM(amount),0) AS total
        FROM payments
        WHERE paid_at >= DATE_SUB(CURDATE(), INTERVAL 6 DAY)
        GROUP BY DATE(paid_at)
        ORDER BY day ASC
    ');
    $rev_rows = $rev_stmt->fetchAll();
    $rev_map  = [];
    foreach ($rev_rows as $r) $rev_map[$r['day']] = (float) $r['total'];
    for ($i = 6; $i >= 0; $i--) {
        $d = date('Y-m-d', strtotime("-$i days"));
        $week_revenue[] = ['day' => date('D', strtotime($d)), 'total' => $rev_map[$d] ?? 0];
    }
} catch (PDOException $exception) {
    set_flash('error', 'Database not ready. Import database.sql in phpMyAdmin first.');
}

include __DIR__ . '/includes/header.php';
?>

<h1 class="page-title">Dashboard</h1>

<!-- Feature 9: Live Stats (auto-refresh every 60s) -->
<section class="grid grid-4">
    <div class="card stat">
        <span>Total Tables</span>
        <strong><?php echo e($stats['tables']); ?></strong>
    </div>
    <div class="card stat">
        <span>Active Orders</span>
        <strong id="liveActiveOrders"><?php echo e($stats['active_orders']); ?></strong>
    </div>
    <div class="card stat live-sales-card">
        <span>Today Sales 💰</span>
        <strong id="liveTodaySales"><?php echo e(money($stats['today_sales'])); ?></strong>
        <small id="livePaidOrders" style="color:var(--muted);font-size:12px;"><?php echo e($stats['paid_orders']); ?> orders paid</small>
    </div>
    <div class="card stat">
        <span>Active Staff</span>
        <strong><?php echo e($stats['staff']); ?></strong>
    </div>
</section>

<!-- Feature 14: 7-Day Revenue Bar Chart -->
<?php if (can_access(['master_admin', 'manager'])): ?>
<section class="card" style="margin-top:18px;">
    <h2 style="margin-bottom:14px;">📈 Last 7 Days Revenue</h2>
    <?php
    $max_rev = max(array_column($week_revenue, 'total') ?: [1]);
    $chart_h = 120;
    $bar_w   = 36;
    $gap     = 14;
    $total_w = count($week_revenue) * ($bar_w + $gap) + $gap;
    ?>
    <div style="overflow-x:auto;">
    <svg width="<?php echo $total_w; ?>" height="<?php echo $chart_h + 40; ?>" xmlns="http://www.w3.org/2000/svg">
        <?php foreach ($week_revenue as $i => $rev):
            $x      = $gap + $i * ($bar_w + $gap);
            $bar_h  = $max_rev > 0 ? (int)(($rev['total'] / $max_rev) * $chart_h) : 2;
            $y      = $chart_h - $bar_h;
            $fill   = $rev['total'] > 0 ? 'url(#barGrad)' : '#fff1f2';
            $label  = $rev['total'] > 0 ? '₹' . number_format($rev['total'], 0) : '';
        ?>
            <defs>
                <linearGradient id="barGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stop-color="#e11d48" />
                    <stop offset="100%" stop-color="#be123c" />
                </linearGradient>
            </defs>
            <rect x="<?php echo $x; ?>" y="<?php echo $y; ?>" width="<?php echo $bar_w; ?>" height="<?php echo max($bar_h, 2); ?>" fill="<?php echo $fill; ?>" rx="6"/>
            <text x="<?php echo $x + $bar_w / 2; ?>" y="<?php echo $y - 6; ?>" text-anchor="middle" font-size="10" fill="#e11d48" font-weight="800" font-family="'Outfit', sans-serif"><?php echo $label; ?></text>
            <text x="<?php echo $x + $bar_w / 2; ?>" y="<?php echo $chart_h + 18; ?>" text-anchor="middle" font-size="12" fill="#64748b" font-weight="700" font-family="'Plus Jakarta Sans', sans-serif"><?php echo $rev['day']; ?></text>
        <?php endforeach; ?>
        <line x1="0" y1="<?php echo $chart_h; ?>" x2="<?php echo $total_w; ?>" y2="<?php echo $chart_h; ?>" stroke="#fecdd3" stroke-width="1.5"/>
    </svg>
    </div>
</section>
<?php endif; ?>

<section class="grid grid-3" style="margin-top: 18px;">
    <?php if (can_access(['master_admin', 'manager', 'waiter'])): ?>
        <a class="card" href="<?php echo e(app_path('waiter/index.php')); ?>">
            <h2>Waiter Mobile Panel</h2>
            <p>Open table buttons and take table-wise customer orders.</p>
        </a>
    <?php endif; ?>

    <?php if (can_access(['master_admin', 'manager', 'chef'])): ?>
        <a class="card" href="<?php echo e(app_path('kitchen/index.php')); ?>">
            <h2>Kitchen Panel</h2>
            <p>View new orders and update preparing or served status.</p>
        </a>
    <?php endif; ?>

    <?php if (can_access(['master_admin', 'manager', 'cashier'])): ?>
        <a class="card" href="<?php echo e(app_path('cashier/index.php')); ?>">
            <h2>Billing Panel</h2>
            <p>Generate table bills, accept payment and free tables.</p>
        </a>
    <?php endif; ?>

    <?php if (can_access(['master_admin', 'manager'])): ?>
        <a class="card" href="<?php echo e(app_path('admin/salary.php')); ?>">
            <h2>Salary Management</h2>
            <p>Calculate monthly salary with attendance, bonus and advance.</p>
        </a>
    <?php endif; ?>

    <?php if (can_access(['master_admin'])): ?>
        <a class="card" href="<?php echo e(app_path('admin/users.php')); ?>">
            <h2>Master Admin</h2>
            <p>Create users and control role-wise access for the system.</p>
        </a>
    <?php endif; ?>
</section>

<?php include __DIR__ . '/includes/footer.php'; ?>

<!-- Feature 9: Live Sales Auto-Refresh every 60 seconds -->
<script>
function refreshLiveSales() {
    fetch(location.href, { headers: { 'X-Live-Stats': '1' } })
        .catch(function() {});
    /* Simple approach: reload stats from server every 60s */
    setTimeout(function() { location.reload(); }, 60000);
}
refreshLiveSales();
</script>
