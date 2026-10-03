<?php

require_once __DIR__ . '/../includes/helpers.php';
require_login();
require_role(['master_admin', 'manager', 'chef', 'waiter']);

$order_id = (int) ($_GET['order_id'] ?? 0);

$statement = db()->prepare('
    SELECT orders.*, restaurant_tables.table_number, users.name AS waiter_name
    FROM orders
    INNER JOIN restaurant_tables ON restaurant_tables.id = orders.table_id
    INNER JOIN users ON users.id = orders.waiter_id
    WHERE orders.id = ?
    LIMIT 1
');
$statement->execute([$order_id]);
$order = $statement->fetch();

if (!$order) {
    set_flash('error', 'Order not found.');
    redirect(can_access(['chef']) ? 'kitchen/index.php' : 'waiter/index.php');
}

$items_statement = db()->prepare('SELECT * FROM order_items WHERE order_id = ? ORDER BY id');
$items_statement->execute([$order_id]);
$items = $items_statement->fetchAll();
?>
<!doctype html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>KOT <?php echo e($order['order_number']); ?></title>
    <link rel="stylesheet" href="<?php echo e(app_path('assets/css/style.css')); ?>">
</head>
<body class="print-page">
    <main class="kot-ticket">
        <h1>KOT</h1>
        <p><strong>Order:</strong> <?php echo e($order['order_number']); ?></p>
        <p><strong>Table:</strong> <?php echo e($order['table_number']); ?></p>
        <p><strong>Waiter:</strong> <?php echo e($order['waiter_name']); ?></p>
        <p><strong>Time:</strong> <?php echo e(date('d-m-Y h:i A', strtotime($order['created_at']))); ?></p>

        <table>
            <thead>
                <tr>
                    <th>Item</th>
                    <th>Qty</th>
                </tr>
            </thead>
            <tbody>
                <?php foreach ($items as $item): ?>
                    <tr>
                        <td><?php echo e($item['item_name']); ?></td>
                        <td><?php echo e($item['quantity']); ?></td>
                    </tr>
                <?php endforeach; ?>
            </tbody>
        </table>

        <?php if ($order['notes']): ?>
            <p><strong>Note:</strong> <?php echo e($order['notes']); ?></p>
        <?php endif; ?>

        <div class="print-actions">
            <button class="btn" type="button" onclick="window.print()">Print KOT</button>
            <a class="btn btn-light" href="<?php echo e(can_access(['chef']) ? app_path('kitchen/index.php') : app_path('waiter/order.php?table_id=' . (int) $order['table_id'])); ?>">Back</a>
        </div>
    </main>
</body>
</html>
