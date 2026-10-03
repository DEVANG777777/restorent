<?php

require_once __DIR__ . '/../includes/helpers.php';
require_login();
require_role(['master_admin', 'manager', 'waiter']);

$page_title = 'Waiter Panel';
$tables = db()->query('SELECT * FROM restaurant_tables ORDER BY table_number')->fetchAll();
$active_statement = db()->prepare('
    SELECT id, order_number, status, subtotal, total, created_at
    FROM orders
    WHERE table_id = ?
    AND status IN ("pending", "preparing", "served", "bill_pending")
    ORDER BY id DESC
    LIMIT 1
');

include __DIR__ . '/../includes/header.php';
?>

<h1 class="page-title">Waiter Mobile Panel</h1>

<?php if (!$tables): ?>
    <section class="card">
        <p class="empty-state">No tables found. Add tables from Master Admin first.</p>
    </section>
<?php else: ?>
    <section class="table-grid">
        <?php foreach ($tables as $table): ?>
            <?php
            $active_statement->execute([$table['id']]);
            $active_order = $active_statement->fetch();
            $table_total = $active_order ? ((float) $active_order['total'] ?: (float) $active_order['subtotal']) : 0;
            $order_ts = $active_order ? strtotime($active_order['created_at']) : 0;
            ?>
            <a class="table-tile <?php echo e($table['status']); ?>"
               href="<?php echo e(app_path('waiter/order.php?table_id=' . $table['id'])); ?>"
               <?php if ($order_ts): ?>data-since="<?php echo $order_ts; ?>"<?php endif; ?>>
                <strong><?php echo e($table['table_number']); ?></strong>
                <span class="badge <?php echo e(badge_class($table['status'])); ?>">
                    <?php echo e(money($table_total)); ?>
                </span>
                <?php if ($order_ts): ?>
                    <small class="table-timer" id="timer_<?php echo e($table['id']); ?>">⏱ --:--</small>
                <?php endif; ?>
            </a>
        <?php endforeach; ?>
    </section>

    <!-- Feature 3: Live Table Occupancy Timer -->
    <script>
    function updateTimers() {
        var now = Math.floor(Date.now() / 1000);
        document.querySelectorAll('.table-tile[data-since]').forEach(function(tile) {
            var since   = parseInt(tile.dataset.since, 10);
            var elapsed = now - since;
            var mins    = Math.floor(elapsed / 60);
            var secs    = elapsed % 60;
            var id      = tile.querySelector('.table-timer');
            if (id) {
                id.textContent = '⏱ ' + String(mins).padStart(2,'0') + ':' + String(secs).padStart(2,'0');
                /* Warn if > 45 min */
                if (mins >= 45) {
                    tile.classList.add('timer-warn');
                }
            }
        });
    }
    updateTimers();
    setInterval(updateTimers, 1000);
    </script>
<?php endif; ?>

<?php include __DIR__ . '/../includes/footer.php'; ?>
