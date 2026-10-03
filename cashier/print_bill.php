<?php
require_once __DIR__ . '/../includes/helpers.php';
require_login();
require_role(['master_admin', 'manager', 'cashier']);

$order_id = (int) ($_GET['order_id'] ?? 0);

$stmt = db()->prepare('
    SELECT orders.*, restaurant_tables.table_number, users.name AS waiter_name
    FROM orders
    INNER JOIN restaurant_tables ON restaurant_tables.id = orders.table_id
    INNER JOIN users ON users.id = orders.waiter_id
    WHERE orders.id = ?
    LIMIT 1
');
$stmt->execute([$order_id]);
$order = $stmt->fetch();

if (!$order) {
    set_flash('error', 'Order not found.');
    redirect('cashier/index.php');
}

$items_stmt = db()->prepare('SELECT * FROM order_items WHERE order_id = ? ORDER BY id');
$items_stmt->execute([$order_id]);
$items = $items_stmt->fetchAll();

$payment_stmt = db()->prepare('SELECT * FROM payments WHERE order_id = ? ORDER BY id');
$payment_stmt->execute([$order_id]);
$payments = $payment_stmt->fetchAll();
?>
<!doctype html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <title>Bill #<?php echo e($order['order_number']); ?></title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            font-family: 'Courier New', Courier, monospace;
            font-size: 12px;
            width: 80mm;
            margin: 0 auto;
            padding: 4mm;
            color: #111;
        }
        .center { text-align: center; }
        .bold   { font-weight: bold; }
        .divider { border-top: 1px dashed #333; margin: 6px 0; }
        table { width: 100%; border-collapse: collapse; }
        td, th { padding: 2px 0; font-size: 11px; }
        th { border-bottom: 1px solid #333; }
        .right { text-align: right; }
        .total-row td { font-weight: bold; font-size: 13px; border-top: 1px dashed #333; padding-top: 4px; }
        .footer-msg { margin-top: 10px; font-size: 10px; text-align: center; }
        .print-btn { display: block; margin: 12px auto; padding: 8px 20px; background: #dc2626; color: #fff;
                     border: 0; border-radius: 6px; cursor: pointer; font-size: 14px; }
        @media print {
            .print-btn { display: none; }
            body { width: 80mm; }
        }
    </style>
</head>
<body>
    <div class="center bold" style="font-size:15px;">Smart Restaurant</div>
    <div class="center">📍 Rajkot, Gujarat</div>
    <div class="divider"></div>

    <div>Bill No : <strong><?php echo e($order['order_number']); ?></strong></div>
    <div>Table   : <strong><?php echo e($order['table_number']); ?></strong></div>
    <div>Waiter  : <?php echo e($order['waiter_name']); ?></div>
    <div>Date    : <?php echo date('d/m/Y H:i', strtotime($order['created_at'])); ?></div>

    <div class="divider"></div>

    <table>
        <thead>
            <tr>
                <th>Item</th>
                <th class="right">Qty</th>
                <th class="right">Price</th>
                <th class="right">Total</th>
            </tr>
        </thead>
        <tbody>
            <?php foreach ($items as $item): ?>
            <tr>
                <td><?php echo e($item['item_name']); ?></td>
                <td class="right"><?php echo e($item['quantity']); ?></td>
                <td class="right"><?php echo number_format($item['price'], 2); ?></td>
                <td class="right"><?php echo number_format($item['line_total'], 2); ?></td>
            </tr>
            <?php endforeach; ?>
        </tbody>
    </table>

    <div class="divider"></div>

    <table>
        <tr>
            <td>Subtotal</td>
            <td class="right">₹<?php echo number_format($order['subtotal'], 2); ?></td>
        </tr>
        <?php if ($order['discount'] > 0): ?>
        <tr>
            <td>Discount</td>
            <td class="right">-₹<?php echo number_format($order['discount'], 2); ?></td>
        </tr>
        <?php endif; ?>
        <?php if ($order['tax'] > 0): ?>
        <tr>
            <td>Tax</td>
            <td class="right">+₹<?php echo number_format($order['tax'], 2); ?></td>
        </tr>
        <?php endif; ?>
        <tr class="total-row">
            <td>TOTAL</td>
            <td class="right">₹<?php echo number_format($order['total'] ?: $order['subtotal'], 2); ?></td>
        </tr>
    </table>

    <?php if ($payments): ?>
    <div class="divider"></div>
    <div class="bold">Payment</div>
    <?php foreach ($payments as $pay): ?>
    <div><?php echo strtoupper($pay['payment_mode']); ?> : ₹<?php echo number_format($pay['amount'], 2); ?></div>
    <?php endforeach; ?>
    <?php endif; ?>

    <div class="divider"></div>

    <?php if ($order['notes']): ?>
    <div>Note: <?php echo e($order['notes']); ?></div>
    <div class="divider"></div>
    <?php endif; ?>

    <div class="footer-msg">
        Thank you for visiting!<br>
        Please visit again 😊<br>
        <strong>Smart Restaurant</strong>
    </div>

    <button class="print-btn" onclick="window.print()">🖨️ Print Bill</button>
    <script>window.onload = function() { window.print(); };</script>
</body>
</html>
