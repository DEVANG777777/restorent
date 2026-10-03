<?php

require_once __DIR__ . '/../includes/helpers.php';
require_login();
require_role(['master_admin', 'manager', 'chef']);

$page_title = 'Kitchen Panel';

if (is_post()) {
    $order_id = (int) ($_POST['order_id'] ?? 0);
    $status = $_POST['status'] ?? 'preparing';
    $allowed = ['preparing', 'served', 'cancelled'];

    if (!in_array($status, $allowed, true)) {
        $status = 'preparing';
    }

    try {
        $order_statement = db()->prepare('SELECT table_id FROM orders WHERE id = ? LIMIT 1');
        $order_statement->execute([$order_id]);
        $order = $order_statement->fetch();

        if ($order) {
            $statement = db()->prepare('UPDATE orders SET status = ? WHERE id = ?');
            $statement->execute([$status, $order_id]);

            $item_status = $status === 'cancelled' ? 'pending' : $status;
            if ($status !== 'cancelled') {
                $items = db()->prepare('UPDATE order_items SET status = ? WHERE order_id = ?');
                $items->execute([$item_status, $order_id]);
            }

            if ($status === 'cancelled') {
                db()->prepare('UPDATE restaurant_tables SET status = "free" WHERE id = ?')->execute([$order['table_id']]);
            }

            // Feature 12: Log kitchen status change
            log_activity('KITCHEN_STATUS', 'Order #' . $order_id . ' marked as ' . strtoupper($status));
            set_flash('success', 'Order status updated.');
        }
    } catch (PDOException $exception) {
        set_flash('error', 'Unable to update order status.');
    }

    redirect('kitchen/index.php');
}

$orders = db()->query('
    SELECT orders.*, restaurant_tables.table_number, users.name AS waiter_name
    FROM orders
    INNER JOIN restaurant_tables ON restaurant_tables.id = orders.table_id
    INNER JOIN users ON users.id = orders.waiter_id
    WHERE orders.status IN ("pending", "preparing", "served")
    ORDER BY orders.created_at ASC
')->fetchAll();

$items_statement = db()->prepare('SELECT * FROM order_items WHERE order_id = ? ORDER BY id');

include __DIR__ . '/../includes/header.php';
?>

<h1 class="page-title">Kitchen Panel</h1>

<!-- Feature 4: Auto-refresh countdown bar -->
<div class="kitchen-refresh-bar">
    🔄 Auto-refreshing in <strong id="kitchenCountdown">30</strong>s
</div>

<?php if (!$orders): ?>
    <section class="card">
        <p class="empty-state">No active kitchen orders.</p>
    </section>
<?php else: ?>
    <section class="grid grid-2">
        <?php foreach ($orders as $order): ?>
            <?php
            $items_statement->execute([$order['id']]);
            $items = $items_statement->fetchAll();
            $ordered_at = strtotime($order['created_at']);
            ?>
            <!-- Feature 5: order-card with data-ordered-at for age color coding -->
            <div class="card order-card" data-ordered-at="<?php echo $ordered_at; ?>">
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <h2 style="margin:0;">Table <?php echo e($order['table_number']); ?></h2>
                    <span class="order-age-badge badge">-- min</span>
                </div>
                <p>
                    <strong><?php echo e($order['order_number']); ?></strong>
                    <span class="badge <?php echo e(badge_class($order['status'])); ?>">
                        <?php echo e(order_status_label($order['status'])); ?>
                    </span>
                </p>
                <p>Waiter: <?php echo e($order['waiter_name']); ?></p>

                <div class="table-wrap">
                    <table>
                        <thead>
                            <tr>
                                <th>Item</th>
                                <th>Qty</th>
                                <th>Status</th>
                                <th>✔</th>
                            </tr>
                        </thead>
                        <tbody>
                            <?php foreach ($items as $item): ?>
                                <tr id="item_row_<?php echo e($item['id']); ?>">
                                    <td><?php echo e($item['item_name']); ?></td>
                                    <td><?php echo e($item['quantity']); ?></td>
                                    <td>
                                        <span class="badge <?php echo e(badge_class($item['status'])); ?>" id="item_badge_<?php echo e($item['id']); ?>">
                                            <?php echo e(order_status_label($item['status'])); ?>
                                        </span>
                                    </td>
                                    <!-- Feature 6: Per-item tick -->
                                    <td>
                                        <?php if ($item['status'] !== 'served'): ?>
                                            <button class="item-tick-btn <?php echo $item['status'] === 'preparing' ? 'preparing' : ''; ?>"
                                                    onclick="tickItem(<?php echo e($item['id']); ?>, this)"
                                                    title="Mark Ready">
                                                <?php echo $item['status'] === 'preparing' ? '✅' : '🔲'; ?>
                                            </button>
                                        <?php else: ?>
                                            <span>✅</span>
                                        <?php endif; ?>
                                    </td>
                                </tr>
                            <?php endforeach; ?>
                        </tbody>
                    </table>
                </div>

                <?php if ($order['notes']): ?>
                    <p><strong>Note:</strong> <?php echo e($order['notes']); ?></p>
                <?php endif; ?>

                <form class="actions" method="post" style="margin-top: 14px;">
                    <input type="hidden" name="order_id" value="<?php echo e($order['id']); ?>">
                    <button class="btn btn-accent" name="status" value="preparing" type="submit">Preparing</button>
                    <button class="btn" name="status" value="served" type="submit">Served</button>
                    <button class="btn btn-danger" name="status" value="cancelled" type="submit" data-confirm="Cancel this order?">Cancel</button>
                    <a class="btn btn-light" href="<?php echo e(app_path('kitchen/kot.php?order_id=' . $order['id'])); ?>" target="_blank">Print KOT</a>
                </form>
            </div>
        <?php endforeach; ?>
    </section>
<?php endif; ?>

<?php include __DIR__ . '/../includes/footer.php'; ?>

<!-- Feature 4: Auto-refresh every 30 seconds -->
<!-- Feature 5: Order Age Color Coding -->
<script>
/* Feature 6: Per-item tick via AJAX */
function tickItem(itemId, btn) {
    var nextStatus = btn.classList.contains('preparing') ? 'served' : 'preparing';
    var formData   = new FormData();
    formData.append('item_id', itemId);
    formData.append('status', nextStatus);
    fetch('<?php echo e(app_path('kitchen/item_status.php')); ?>', { method: 'POST', body: formData })
        .then(function(r) { return r.json(); })
        .then(function(data) {
            if (!data.ok) return;
            if (nextStatus === 'served') {
                btn.outerHTML = '<span>✅</span>';
            } else {
                btn.textContent = '✅';
                btn.classList.add('preparing');
            }
            var badge = document.getElementById('item_badge_' + itemId);
            if (badge) {
                badge.textContent = nextStatus === 'served' ? 'Served' : 'Preparing';
                badge.className   = 'badge ' + (nextStatus === 'served' ? 'badge-success' : 'badge-warning');
            }
        });
}

/* Auto-refresh */
var refreshTimer = setTimeout(function() { location.reload(); }, 30000);
var countdown = 30;
var countEl = document.getElementById('kitchenCountdown');
setInterval(function() {
    countdown--;
    if (countEl) countEl.textContent = countdown;
    if (countdown <= 0) clearInterval();
}, 1000);

/* Order Age Color: update every second */
function updateOrderAges() {
    var now = Math.floor(Date.now() / 1000);
    document.querySelectorAll('.order-card[data-ordered-at]').forEach(function(card) {
        var since   = parseInt(card.dataset.orderedAt, 10);
        var mins    = Math.floor((now - since) / 60);
        var ageEl   = card.querySelector('.order-age-badge');
        if (!ageEl) return;
        ageEl.textContent = mins + ' min';
        card.classList.remove('age-green', 'age-yellow', 'age-red');
        if (mins >= 20) {
            card.classList.add('age-red');
            ageEl.textContent = '🔴 ' + mins + ' min';
        } else if (mins >= 10) {
            card.classList.add('age-yellow');
            ageEl.textContent = '⚠️ ' + mins + ' min';
        } else {
            card.classList.add('age-green');
            ageEl.textContent = '🟢 ' + mins + ' min';
        }
    });
}
updateOrderAges();
setInterval(updateOrderAges, 1000);
</script>
