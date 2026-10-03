<?php

require_once __DIR__ . '/../includes/helpers.php';
require_login();
require_role(['master_admin', 'manager', 'waiter']);

$table_id = (int) ($_GET['table_id'] ?? $_POST['table_id'] ?? 0);
$table_param = trim((string) ($_GET['table'] ?? $_GET['table_number'] ?? ''));

$table = null;
if ($table_id > 0) {
    $table_statement = db()->prepare('SELECT * FROM restaurant_tables WHERE id = ? LIMIT 1');
    $table_statement->execute([$table_id]);
    $table = $table_statement->fetch();
}

if (!$table && $table_param !== '') {
    $table_statement = db()->prepare('SELECT * FROM restaurant_tables WHERE table_number = ? LIMIT 1');
    $table_statement->execute([$table_param]);
    $table = $table_statement->fetch();
}

if (!$table) {
    set_flash('error', 'Table not found.');
    redirect('waiter/index.php');
}

$table_id = (int) $table['id'];
$page_title = 'Table ' . $table['table_number'] . ' Order';

if (is_post()) {
    $items = $_POST['items'] ?? [];
    $notes = trim($_POST['notes'] ?? '');
    $selected = [];

    foreach ($items as $item_id => $quantity) {
        $quantity = (int) $quantity;
        if ($quantity > 0) {
            $selected[(int) $item_id] = $quantity;
        }
    }

    if (!$selected) {
        set_flash('error', 'Select at least one menu item.');
        redirect('waiter/order.php?table_id=' . $table_id);
    }

    try {
        $pdo = db();
        $pdo->beginTransaction();

        $placeholders = implode(',', array_fill(0, count($selected), '?'));
        $menu_statement = $pdo->prepare('
            SELECT menu_items.*, categories.status AS category_status
            FROM menu_items
            INNER JOIN categories ON categories.id = menu_items.category_id
            WHERE menu_items.id IN (' . $placeholders . ')
            AND menu_items.is_available = 1
            AND categories.status = "active"
        ');
        $menu_statement->execute(array_keys($selected));
        $menu_items = $menu_statement->fetchAll();

        if (!$menu_items) {
            throw new RuntimeException('Selected menu items are not available.');
        }

        $order_statement = $pdo->prepare('
            SELECT *
            FROM orders
            WHERE table_id = ?
            AND status IN ("pending", "preparing", "served", "bill_pending")
            ORDER BY id DESC
            LIMIT 1
        ');
        $order_statement->execute([$table_id]);
        $order = $order_statement->fetch();

        if ($order) {
            $order_id = $order['id'];
        } else {
            $order_number = 'ORD' . date('ymdHis') . random_int(100, 999);
            $create_order = $pdo->prepare('
                INSERT INTO orders (order_number, table_id, waiter_id, notes)
                VALUES (?, ?, ?, ?)
            ');
            $create_order->execute([$order_number, $table_id, current_user()['id'], $notes]);
            $order_id = (int) $pdo->lastInsertId();
        }

        $insert_item = $pdo->prepare('
            INSERT INTO order_items (order_id, menu_item_id, item_name, quantity, price, line_total)
            VALUES (?, ?, ?, ?, ?, ?)
        ');

        foreach ($menu_items as $menu_item) {
            $quantity = $selected[(int) $menu_item['id']];
            $line_total = $quantity * (float) $menu_item['price'];
            $insert_item->execute([
                $order_id,
                $menu_item['id'],
                $menu_item['item_name'],
                $quantity,
                $menu_item['price'],
                $line_total,
            ]);
        }

        $subtotal_statement = $pdo->prepare('SELECT COALESCE(SUM(line_total), 0) FROM order_items WHERE order_id = ?');
        $subtotal_statement->execute([$order_id]);
        $subtotal = (float) $subtotal_statement->fetchColumn();

        $update_order = $pdo->prepare('
            UPDATE orders
            SET subtotal = ?, discount = 0, tax = 0, total = ?, status = "pending", notes = COALESCE(NULLIF(?, ""), notes)
            WHERE id = ?
        ');
        $update_order->execute([$subtotal, $subtotal, $notes, $order_id]);

        $update_table = $pdo->prepare('UPDATE restaurant_tables SET status = "occupied" WHERE id = ?');
        $update_table->execute([$table_id]);

        $pdo->commit();
        // Feature 12: Log order placement
        log_activity('ORDER_PLACED', 'Order placed for Table ' . $table['table_number'] . ' | Order #' . $order_id . ' | Items: ' . count($selected));
        set_flash('success', 'Order sent to kitchen.');
    } catch (Throwable $exception) {
        if (db()->inTransaction()) {
            db()->rollBack();
        }
        set_flash('error', 'Unable to place order.');
    }

    redirect('waiter/order.php?table_id=' . $table_id);
}

$active_order_statement = db()->prepare('
    SELECT *
    FROM orders
    WHERE table_id = ?
    AND status IN ("pending", "preparing", "served", "bill_pending")
    ORDER BY id DESC
    LIMIT 1
');
$active_order_statement->execute([$table_id]);
$active_order = $active_order_statement->fetch();

$order_items = [];
if ($active_order) {
    $items_statement = db()->prepare('SELECT * FROM order_items WHERE order_id = ? ORDER BY id DESC');
    $items_statement->execute([$active_order['id']]);
    $order_items = $items_statement->fetchAll();
}

$menu = db()->query('
    SELECT menu_items.*, categories.name AS category_name
    FROM menu_items
    INNER JOIN categories ON categories.id = menu_items.category_id
    WHERE menu_items.is_available = 1
    AND categories.status = "active"
    ORDER BY categories.name, menu_items.item_name
')->fetchAll();

include __DIR__ . '/../includes/header.php';
?>

<h1 class="page-title">Table <?php echo e($table['table_number']); ?> Order</h1>

<section class="grid grid-2">
    <div class="card">
        <h2>Add Items</h2>
        <form method="post">
            <input type="hidden" name="table_id" value="<?php echo e($table_id); ?>">

            <!-- Feature 1 & 2: Search + Veg Filter -->
            <div class="menu-filter-bar">
                <input type="text" id="menuSearch" placeholder="🔍 Search items..." autocomplete="off" oninput="filterMenu()" style="max-width:100%;">
                <div class="veg-filter-btns">
                    <button type="button" class="veg-filter-btn active" data-filter="all"    onclick="setVegFilter('all')">All</button>
                    <button type="button" class="veg-filter-btn"        data-filter="veg"    onclick="setVegFilter('veg')">🟢 Veg</button>
                    <button type="button" class="veg-filter-btn"        data-filter="nonveg" onclick="setVegFilter('nonveg')">🔴 Non-Veg</button>
                </div>
            </div>

            <div class="tap-menu-list" id="tapMenuList">
                <?php
                $current_category = '';
                foreach ($menu as $item):
                    if ($current_category !== $item['category_name']):
                        $current_category = $item['category_name'];
                ?>
                    <h3 class="tap-category" data-category="<?php echo e($item['category_name']); ?>"><?php echo e($current_category); ?></h3>
                <?php endif; ?>
                    <div class="tap-item"
                         data-id="<?php echo e($item['id']); ?>"
                         data-name="<?php echo strtolower(e($item['item_name'])); ?>"
                         data-veg="<?php echo $item['is_veg'] ? 'veg' : 'nonveg'; ?>"
                         data-category="<?php echo e($item['category_name']); ?>"
                         onclick="tapItem(this)">
                        <div class="tap-item-info">
                            <strong>
                                <span class="veg-dot <?php echo $item['is_veg'] ? 'veg' : 'nonveg'; ?>"></span>
                                <?php echo e($item['item_name']); ?>
                            </strong>
                            <span><?php echo e(money($item['price'])); ?></span>
                        </div>
                        <div class="tap-item-right">
                            <div class="tap-counter" id="counter_<?php echo e($item['id']); ?>" style="display:none;" onclick="event.stopPropagation()">
                                <button type="button" class="tap-btn tap-minus" onclick="changeQty(<?php echo e($item['id']); ?>, -1)">−</button>
                                <span class="tap-qty" id="qty_display_<?php echo e($item['id']); ?>">0</span>
                                <button type="button" class="tap-btn tap-plus" onclick="changeQty(<?php echo e($item['id']); ?>, 1)">+</button>
                            </div>
                            <div class="tap-add-hint" id="hint_<?php echo e($item['id']); ?>">
                                <span class="tap-plus-icon">＋</span>
                            </div>
                        </div>
                        <input type="hidden" name="items[<?php echo e($item['id']); ?>]" id="qty_<?php echo e($item['id']); ?>" value="0">
                    </div>
                <?php endforeach; ?>
            </div>

            <div id="orderSummaryBar" class="order-summary-bar" style="display:none;">
                <span id="summaryText">0 items selected</span>
            </div>

            <label for="notes" style="margin-top: 14px;">Special Note</label>
            <textarea id="notes" name="notes" placeholder="Less spicy, no onion, etc."></textarea>

            <button class="btn" type="submit" style="margin-top: 14px;">Send Order</button>
            <a class="btn btn-light" href="<?php echo e(app_path('waiter/index.php')); ?>" style="margin-top: 14px;">Back</a>
            <a class="btn btn-light" href="<?php echo e(app_path('public/menu.php?table_id=' . $table_id)); ?>" target="_blank" style="margin-top: 14px;">QR Menu Preview</a>
        </form>

        <script>
        var quantities = {};
        var activeVegFilter = 'all';

        function tapItem(el) {
            var id = el.dataset.id;
            if (!quantities[id]) quantities[id] = 0;
            changeQty(id, 1);
        }

        function changeQty(id, delta) {
            if (!quantities[id]) quantities[id] = 0;
            quantities[id] = Math.max(0, quantities[id] + delta);

            var input   = document.getElementById('qty_' + id);
            var display = document.getElementById('qty_display_' + id);
            var counter = document.getElementById('counter_' + id);
            var hint    = document.getElementById('hint_' + id);
            var card    = document.querySelector('[data-id="' + id + '"].tap-item');

            input.value          = quantities[id];
            display.textContent  = quantities[id];

            if (quantities[id] > 0) {
                counter.style.display = 'flex';
                hint.style.display    = 'none';
                card.classList.add('tap-selected');
            } else {
                counter.style.display = 'none';
                hint.style.display    = 'flex';
                card.classList.remove('tap-selected');
            }
            updateSummary();
        }

        function updateSummary() {
            var total = 0;
            for (var id in quantities) total += quantities[id];
            var bar = document.getElementById('orderSummaryBar');
            var txt = document.getElementById('summaryText');
            if (total > 0) {
                bar.style.display = 'flex';
                txt.textContent   = total + ' item' + (total !== 1 ? 's' : '') + ' selected';
            } else {
                bar.style.display = 'none';
            }
        }

        /* Feature 1: Live Search */
        function filterMenu() {
            var q = document.getElementById('menuSearch').value.toLowerCase().trim();
            applyFilters(q, activeVegFilter);
        }

        /* Feature 2: Veg/Non-Veg Filter */
        function setVegFilter(filter) {
            activeVegFilter = filter;
            document.querySelectorAll('.veg-filter-btn').forEach(function(btn) {
                btn.classList.toggle('active', btn.dataset.filter === filter);
            });
            var q = document.getElementById('menuSearch').value.toLowerCase().trim();
            applyFilters(q, filter);
        }

        function applyFilters(q, vegFilter) {
            var items      = document.querySelectorAll('.tap-item');
            var categories = document.querySelectorAll('.tap-category');

            items.forEach(function(item) {
                var nameMatch = !q || item.dataset.name.includes(q);
                var vegMatch  = vegFilter === 'all' || item.dataset.veg === vegFilter;
                item.style.display = (nameMatch && vegMatch) ? '' : 'none';
            });

            /* Hide category headers that have no visible items */
            categories.forEach(function(header) {
                var cat     = header.dataset.category;
                var visible = document.querySelectorAll('.tap-item[data-category="' + cat + '"]:not([style*="display: none"])');
                header.style.display = visible.length ? '' : 'none';
            });
        }
        </script>
    </div>

    <div class="card">
        <h2>Current Order</h2>
        <?php if (!$active_order): ?>
            <p class="empty-state">No active order for this table.</p>
        <?php else: ?>
            <p>
                <strong><?php echo e($active_order['order_number']); ?></strong>
                <span class="badge <?php echo e(badge_class($active_order['status'])); ?>">
                    <?php echo e(order_status_label($active_order['status'])); ?>
                </span>
            </p>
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
                        <?php foreach ($order_items as $item): ?>
                            <tr>
                                <td><?php echo e($item['item_name']); ?></td>
                                <td><?php echo e($item['quantity']); ?></td>
                                <td><?php echo e(money($item['line_total'])); ?></td>
                            </tr>
                        <?php endforeach; ?>
                    </tbody>
                </table>
            </div>
            <h3>Total: <?php echo e(money($active_order['total'])); ?></h3>
            <a class="btn btn-light" href="<?php echo e(app_path('kitchen/kot.php?order_id=' . $active_order['id'])); ?>" target="_blank">Print KOT</a>
        <?php endif; ?>
    </div>
</section>

<?php include __DIR__ . '/../includes/footer.php'; ?>
