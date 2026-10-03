<?php

require_once __DIR__ . '/../includes/helpers.php';
require_login();
require_role(['master_admin', 'manager', 'cashier']);

$page_title = 'Billing';

if (is_post()) {
    $action = $_POST['action'] ?? '';
    $order_id = (int) ($_POST['order_id'] ?? 0);

    try {
        $order_statement = db()->prepare('SELECT * FROM orders WHERE id = ? LIMIT 1');
        $order_statement->execute([$order_id]);
        $order = $order_statement->fetch();

        if (!$order) {
            set_flash('error', 'Order not found.');
            redirect('cashier/index.php');
        }

        if ($action === 'bill') {
            $discount = max(0, (float) ($_POST['discount'] ?? 0));
            $tax = max(0, (float) ($_POST['tax'] ?? 0));
            $total = max(0, (float) $order['subtotal'] - $discount + $tax);

            $statement = db()->prepare('
                UPDATE orders
                SET discount = ?, tax = ?, total = ?, status = "bill_pending"
                WHERE id = ?
            ');
            $statement->execute([$discount, $tax, $total, $order_id]);

            db()->prepare('UPDATE restaurant_tables SET status = "bill_pending" WHERE id = ?')->execute([$order['table_id']]);
            set_flash('success', 'Bill generated.');
        }

        if ($action === 'pay') {
            $mode = $_POST['payment_mode'] ?? 'cash';
            if (!in_array($mode, ['cash', 'upi', 'card'], true)) {
                $mode = 'cash';
            }

            $amount = (float) ($order['total'] > 0 ? $order['total'] : $order['subtotal']);
            db()->beginTransaction();
            $payment = db()->prepare('INSERT INTO payments (order_id, amount, payment_mode) VALUES (?, ?, ?)');
            $payment->execute([$order_id, $amount, $mode]);

            db()->prepare('UPDATE orders SET status = "paid", total = ? WHERE id = ?')->execute([$amount, $order_id]);
            db()->prepare('UPDATE order_items SET status = "served" WHERE order_id = ? AND status != "served"')->execute([$order_id]);
            db()->prepare('UPDATE restaurant_tables SET status = "free" WHERE id = ?')->execute([$order['table_id']]);
            db()->commit();
            // Feature 12: Log payment
            log_activity('PAYMENT', 'Payment of ' . money($amount) . ' received for Order #' . $order_id . ' via ' . strtoupper($mode));
            set_flash('success', 'Payment completed and table is free.');
        }
    } catch (PDOException $exception) {
        if (db()->inTransaction()) {
            db()->rollBack();
        }
        set_flash('error', 'Unable to process bill.');
    }

    redirect('cashier/index.php');
}

$orders = db()->query('
    SELECT orders.*, restaurant_tables.table_number, users.name AS waiter_name
    FROM orders
    INNER JOIN restaurant_tables ON restaurant_tables.id = orders.table_id
    INNER JOIN users ON users.id = orders.waiter_id
    WHERE orders.status IN ("pending", "preparing", "served", "bill_pending")
    ORDER BY orders.created_at ASC
')->fetchAll();

$items_statement = db()->prepare('SELECT * FROM order_items WHERE order_id = ? ORDER BY id');

include __DIR__ . '/../includes/header.php';
?>

<h1 class="page-title">Billing Panel</h1>

<?php if (!$orders): ?>
    <section class="card">
        <p class="empty-state">No active bills.</p>
    </section>
<?php else: ?>
    <section class="grid grid-2">
        <?php foreach ($orders as $order): ?>
            <?php
            $items_statement->execute([$order['id']]);
            $items = $items_statement->fetchAll();
            ?>
            <div class="card">
                <h2><?php echo e($order['table_number']); ?></h2>
                <p>
                    <strong><?php echo e($order['order_number']); ?></strong>
                    <span class="badge <?php echo e(badge_class($order['status'])); ?>">
                        <?php echo e(order_status_label($order['status'])); ?>
                    </span>
                </p>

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
                    <p>Subtotal: <strong><?php echo e(money($order['subtotal'])); ?></strong></p>
                    <p>Discount: <?php echo e(money($order['discount'])); ?> | Tax: <?php echo e(money($order['tax'])); ?></p>
                    <h3>Total: <?php echo e(money($order['total'] ?: $order['subtotal'])); ?></h3>
                </div>

                <form class="form-grid" method="post" style="margin-top: 14px;">
                    <input type="hidden" name="action" value="bill">
                    <input type="hidden" name="order_id" value="<?php echo e($order['id']); ?>">

                    <div>
                        <label>Discount</label>
                        <input type="number" step="0.01" min="0" name="discount" value="<?php echo e($order['discount']); ?>">
                    </div>

                    <div>
                        <label>Tax</label>
                        <input type="number" step="0.01" min="0" name="tax" value="<?php echo e($order['tax']); ?>">
                    </div>

                    <div style="align-self: end;">
                        <button class="btn btn-accent" type="submit">Generate Bill</button>
                    </div>
                </form>

                <?php if ($order['status'] === 'bill_pending'): ?>
                    <form class="actions" method="post" style="margin-top: 10px;">
                        <input type="hidden" name="action" value="pay">
                        <input type="hidden" name="order_id" value="<?php echo e($order['id']); ?>">
                        <select name="payment_mode" style="max-width: 150px;" id="paymode_<?php echo e($order['id']); ?>" onchange="toggleChangeCalc(<?php echo e($order['id']); ?>)">
                            <option value="cash">Cash</option>
                            <option value="upi">UPI</option>
                            <option value="card">Card</option>
                        </select>
                        <!-- Feature 8: Change Calculator -->
                        <div class="change-calc" id="change_calc_<?php echo e($order['id']); ?>">
                            <input type="number" step="0.01" min="0" placeholder="Cash received ₹"
                                   id="cash_received_<?php echo e($order['id']); ?>"
                                   oninput="calcChange(<?php echo e($order['id']); ?>, <?php echo (float)($order['total'] ?: $order['subtotal']); ?>)"
                                   style="max-width:140px;">
                            <span class="change-result" id="change_result_<?php echo e($order['id']); ?>"></span>
                        </div>
                        <button class="btn" type="submit">Complete Payment</button>
                        <a class="btn btn-light" href="<?php echo e(app_path('cashier/split_bill.php?order_id=' . $order['id'])); ?>">Split Bill</a>
                        <!-- Feature 7: Thermal Print -->
                        <a class="btn btn-light" href="<?php echo e(app_path('cashier/print_bill.php?order_id=' . $order['id'])); ?>" target="_blank">🖨️ Print Bill</a>
                    </form>
                <?php else: ?>
                    <div class="actions" style="margin-top:10px;">
                        <a class="btn btn-light" href="<?php echo e(app_path('cashier/split_bill.php?order_id=' . $order['id'])); ?>">Split Bill</a>
                        <a class="btn btn-light" href="<?php echo e(app_path('cashier/print_bill.php?order_id=' . $order['id'])); ?>" target="_blank">🖨️ Print Bill</a>
                    </div>
                <?php endif; ?>
            </div>
        <?php endforeach; ?>
    </section>
<?php endif; ?>

<?php include __DIR__ . '/../includes/footer.php'; ?>

<script>
/* Feature 8: Change Calculator */
function toggleChangeCalc(orderId) {
    var mode = document.getElementById('paymode_' + orderId).value;
    var calc = document.getElementById('change_calc_' + orderId);
    calc.style.display = mode === 'cash' ? 'flex' : 'none';
    document.getElementById('change_result_' + orderId).textContent = '';
}

function calcChange(orderId, total) {
    var received = parseFloat(document.getElementById('cash_received_' + orderId).value) || 0;
    var change   = received - total;
    var el       = document.getElementById('change_result_' + orderId);
    if (received <= 0) { el.textContent = ''; return; }
    if (change < 0) {
        el.textContent  = '⚠️ Short by ₹' + Math.abs(change).toFixed(2);
        el.style.color  = '#dc2626';
    } else {
        el.textContent  = '✅ Change: ₹' + change.toFixed(2);
        el.style.color  = '#15803d';
    }
}

/* Init: show calculator only for cash by default */
document.querySelectorAll('.change-calc').forEach(function(el) { el.style.display = 'flex'; });
</script>
