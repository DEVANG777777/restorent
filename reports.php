<?php

require_once __DIR__ . '/includes/helpers.php';
require_login();
require_role(['master_admin', 'manager', 'cashier']);

$page_title = 'Reports';
$date = $_GET['date'] ?? date('Y-m-d');

$sales_statement = db()->prepare('SELECT COALESCE(SUM(amount), 0) FROM payments WHERE DATE(paid_at) = ?');
$sales_statement->execute([$date]);
$total_sales = (float) $sales_statement->fetchColumn();

$paid_statement = db()->prepare('SELECT COUNT(DISTINCT order_id) FROM payments WHERE DATE(paid_at) = ?');
$paid_statement->execute([$date]);
$paid_orders = (int) $paid_statement->fetchColumn();

$active_orders = count_rows('SELECT COUNT(*) FROM orders WHERE status IN ("pending", "preparing", "served", "bill_pending")');

$top_items_statement = db()->prepare('
    SELECT order_items.item_name, SUM(order_items.quantity) AS total_qty, SUM(order_items.line_total) AS total_amount
    FROM order_items
    WHERE order_items.order_id IN (SELECT DISTINCT order_id FROM payments WHERE DATE(paid_at) = ?)
    GROUP BY order_items.item_name
    ORDER BY total_qty DESC
    LIMIT 5
');
$top_items_statement->execute([$date]);
$top_items = $top_items_statement->fetchAll();

$waiter_statement = db()->prepare('
    SELECT users.name, COUNT(orders.id) AS order_count, COALESCE(SUM(orders.total), 0) AS sales
    FROM users
    LEFT JOIN orders
        ON orders.waiter_id = users.id
        AND DATE(orders.created_at) = ?
        AND orders.status != "cancelled"
    WHERE users.role = "waiter"
    GROUP BY users.id, users.name
    ORDER BY order_count DESC
');
$waiter_statement->execute([$date]);
$waiter_reports = $waiter_statement->fetchAll();

include __DIR__ . '/includes/header.php';
?>

<h1 class="page-title">Reports</h1>

<section class="card">
    <form class="form-grid" method="get">
        <div>
            <label for="date">Report Date</label>
            <input id="date" type="date" name="date" value="<?php echo e($date); ?>">
        </div>
        <div style="align-self: end;">
            <button class="btn btn-light" type="submit">Open Report</button>
        </div>
    </form>
</section>

<section class="grid grid-3" style="margin-top: 18px;">
    <div class="card stat">
        <span>Total Sales</span>
        <strong><?php echo e(money($total_sales)); ?></strong>
    </div>
    <div class="card stat">
        <span>Paid Orders</span>
        <strong><?php echo e($paid_orders); ?></strong>
    </div>
    <div class="card stat">
        <span>Active Orders</span>
        <strong><?php echo e($active_orders); ?></strong>
    </div>
</section>

<section class="grid grid-2" style="margin-top: 18px;">
    <div class="card">
        <h2>Top Items</h2>
        <?php if (!$top_items): ?>
            <p class="empty-state">No paid items for this date.</p>
        <?php else: ?>
            <div class="table-wrap">
                <table>
                    <thead>
                        <tr>
                            <th>Item</th>
                            <th>Qty</th>
                            <th>Amount</th>
                        </tr>
                    </thead>
                    <tbody>
                        <?php foreach ($top_items as $item): ?>
                            <tr>
                                <td><?php echo e($item['item_name']); ?></td>
                                <td><?php echo e($item['total_qty']); ?></td>
                                <td><?php echo e(money($item['total_amount'])); ?></td>
                            </tr>
                        <?php endforeach; ?>
                    </tbody>
                </table>
            </div>
        <?php endif; ?>
    </div>

    <div class="card">
        <h2>Waiter Performance</h2>
        <div class="table-wrap">
            <table>
                <thead>
                    <tr>
                        <th>Waiter</th>
                        <th>Orders</th>
                        <th>Sales</th>
                    </tr>
                </thead>
                <tbody>
                    <?php foreach ($waiter_reports as $row): ?>
                        <tr>
                            <td><?php echo e($row['name']); ?></td>
                            <td><?php echo e($row['order_count']); ?></td>
                            <td><?php echo e(money($row['sales'])); ?></td>
                        </tr>
                    <?php endforeach; ?>
                </tbody>
            </table>
        </div>
    </div>
</section>

<?php include __DIR__ . '/includes/footer.php'; ?>
