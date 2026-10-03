<?php

require_once __DIR__ . '/../includes/helpers.php';
require_login();
require_role(['master_admin', 'manager', 'cashier']);

$order_id = (int) ($_GET['order_id'] ?? $_POST['order_id'] ?? 0);

$statement = db()->prepare('
    SELECT orders.*, restaurant_tables.table_number
    FROM orders
    INNER JOIN restaurant_tables ON restaurant_tables.id = orders.table_id
    WHERE orders.id = ?
    AND orders.status IN ("pending", "preparing", "served", "bill_pending")
    LIMIT 1
');
$statement->execute([$order_id]);
$order = $statement->fetch();

if (!$order) {
    set_flash('error', 'Order not found.');
    redirect('cashier/index.php');
}

$page_title = 'Split Bill - Table ' . $order['table_number'];
$total = (float) ($order['total'] ?: $order['subtotal']);
$parts = (int) ($_POST['parts'] ?? $_GET['parts'] ?? 2);

if (!in_array($parts, [2, 3], true)) {
    $parts = 2;
}

if (is_post() && ($_POST['action'] ?? '') === 'pay_split') {
    $modes = $_POST['payment_mode'] ?? [];

    try {
        $pdo = db();
        $pdo->beginTransaction();

        if ($order['status'] !== 'bill_pending') {
            $bill_statement = $pdo->prepare('
                UPDATE orders
                SET total = ?, status = "bill_pending"
                WHERE id = ?
            ');
            $bill_statement->execute([$total, $order_id]);
        }

        $base_amount = floor(($total / $parts) * 100) / 100;
        $remaining = $total;
        $payment_statement = $pdo->prepare('INSERT INTO payments (order_id, amount, payment_mode) VALUES (?, ?, ?)');

        for ($part = 1; $part <= $parts; $part++) {
            $amount = $part === $parts ? $remaining : $base_amount;
            $remaining = round($remaining - $amount, 2);
            $mode = $modes[$part] ?? 'cash';

            if (!in_array($mode, ['cash', 'upi', 'card'], true)) {
                $mode = 'cash';
            }

            $payment_statement->execute([$order_id, $amount, $mode]);
        }

        $pdo->prepare('UPDATE orders SET status = "paid", total = ? WHERE id = ?')->execute([$total, $order_id]);
        $pdo->prepare('UPDATE order_items SET status = "served" WHERE order_id = ? AND status != "served"')->execute([$order_id]);
        $pdo->prepare('UPDATE restaurant_tables SET status = "free" WHERE id = ?')->execute([$order['table_id']]);
        $pdo->commit();

        set_flash('success', 'Split payment completed.');
        redirect('cashier/index.php');
    } catch (PDOException $exception) {
        if (db()->inTransaction()) {
            db()->rollBack();
        }

        set_flash('error', 'Unable to complete split payment.');
        redirect('cashier/split_bill.php?order_id=' . $order_id . '&parts=' . $parts);
    }
}

$items_statement = db()->prepare('SELECT * FROM order_items WHERE order_id = ? ORDER BY id');
$items_statement->execute([$order_id]);
$items = $items_statement->fetchAll();
$base_amount = floor(($total / $parts) * 100) / 100;
$split_amounts = [];
$remaining = $total;

for ($part = 1; $part <= $parts; $part++) {
    $amount = $part === $parts ? $remaining : $base_amount;
    $split_amounts[$part] = $amount;
    $remaining = round($remaining - $amount, 2);
}

include __DIR__ . '/../includes/header.php';
?>

<h1 class="page-title">Split Bill - Table <?php echo e($order['table_number']); ?></h1>

<section class="grid grid-2">
    <div class="card">
        <h2>Bill Details</h2>
        <div class="receipt">
            <div class="table-wrap">
                <table>
                    <thead>
                        <tr>
                            <th>Item</th>
                            <th>Qty</th>
                            <th>Total</th>
                        </tr>
                    </thead>
                    <tbody>
                        <?php foreach ($items as $item): ?>
                            <tr>
                                <td><?php echo e($item['item_name']); ?></td>
                                <td><?php echo e($item['quantity']); ?></td>
                                <td><?php echo e(money($item['line_total'])); ?></td>
                            </tr>
                        <?php endforeach; ?>
                    </tbody>
                </table>
            </div>
            <h3>Total: <?php echo e(money($total)); ?></h3>
        </div>
    </div>

    <div class="card">
        <h2>Split Payment</h2>

        <form class="form-grid" method="get">
            <input type="hidden" name="order_id" value="<?php echo e($order_id); ?>">
            <div>
                <label for="parts">Split Parts</label>
                <select id="parts" name="parts">
                    <option value="2" <?php echo $parts === 2 ? 'selected' : ''; ?>>2 Parts</option>
                    <option value="3" <?php echo $parts === 3 ? 'selected' : ''; ?>>3 Parts</option>
                </select>
            </div>
            <div style="align-self: end;">
                <button class="btn btn-light" type="submit">Calculate</button>
            </div>
        </form>

        <form method="post" style="margin-top: 18px;">
            <input type="hidden" name="action" value="pay_split">
            <input type="hidden" name="order_id" value="<?php echo e($order_id); ?>">
            <input type="hidden" name="parts" value="<?php echo e($parts); ?>">

            <div class="menu-list">
                <?php foreach ($split_amounts as $part => $amount): ?>
                    <div class="menu-row">
                        <div>
                            <strong>Part <?php echo e($part); ?></strong><br>
                            <span><?php echo e(money($amount)); ?></span>
                        </div>
                        <label for="payment_mode_<?php echo e($part); ?>">Mode</label>
                        <select id="payment_mode_<?php echo e($part); ?>" name="payment_mode[<?php echo e($part); ?>]">
                            <option value="cash">Cash</option>
                            <option value="upi">UPI</option>
                            <option value="card">Card</option>
                        </select>
                    </div>
                <?php endforeach; ?>
            </div>

            <button class="btn" type="submit" style="margin-top: 14px;">Complete Split Payment</button>
            <a class="btn btn-light" href="<?php echo e(app_path('cashier/index.php')); ?>" style="margin-top: 14px;">Back</a>
        </form>
    </div>
</section>

<?php include __DIR__ . '/../includes/footer.php'; ?>
