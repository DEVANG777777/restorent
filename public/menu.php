<?php
require_once __DIR__ . '/../includes/helpers.php';

// Get table
$table_id   = (int) ($_GET['table_id'] ?? 0);
$table_param = trim((string) ($_GET['table'] ?? $_GET['table_number'] ?? ''));
$table = null;

if ($table_id > 0) {
    $s = db()->prepare('SELECT * FROM restaurant_tables WHERE id = ? LIMIT 1');
    $s->execute([$table_id]);
    $table = $s->fetch();
}
if (!$table && $table_param !== '') {
    $s = db()->prepare('SELECT * FROM restaurant_tables WHERE table_number = ? LIMIT 1');
    $s->execute([$table_param]);
    $table = $s->fetch();
}
if ($table) $table_id = (int) $table['id'];

// Feature 10: Handle self-order POST
$order_success = false;
$order_error   = '';
if ($table && is_post() && ($_POST['action'] ?? '') === 'self_order') {
    $items_input = $_POST['items'] ?? [];
    $notes       = trim($_POST['notes'] ?? '');
    $selected    = [];
    foreach ($items_input as $item_id => $qty) {
        $qty = (int) $qty;
        if ($qty > 0) $selected[(int) $item_id] = $qty;
    }

    if (!$selected) {
        $order_error = 'Please select at least one item.';
    } else {
        try {
            $pdo = db();
            $pdo->beginTransaction();

            // Find or create a pending self-order for this table
            $existing = $pdo->prepare('SELECT id FROM orders WHERE table_id = ? AND status = "pending" ORDER BY id DESC LIMIT 1');
            $existing->execute([$table_id]);
            $order_row = $existing->fetch();

            if ($order_row) {
                $order_id = (int) $order_row['id'];
            } else {
                // Get a waiter user (default: first waiter/manager)
                $waiter = $pdo->query('SELECT id FROM users WHERE role IN ("waiter","manager","master_admin") AND status="active" LIMIT 1')->fetch();
                $waiter_id = $waiter ? (int) $waiter['id'] : 1;
                $order_number = 'QR-' . strtoupper(substr(uniqid(), -6));
                $new_order = $pdo->prepare('INSERT INTO orders (order_number, table_id, waiter_id, status, notes) VALUES (?, ?, ?, "pending", ?)');
                $new_order->execute([$order_number, $table_id, $waiter_id, $notes]);
                $order_id = (int) $pdo->lastInsertId();
                $pdo->prepare('UPDATE restaurant_tables SET status = "occupied" WHERE id = ?')->execute([$table_id]);
            }

            // Validate and insert items
            $menu_check = $pdo->prepare('SELECT * FROM menu_items WHERE id = ? AND is_available = 1 LIMIT 1');
            $insert_item = $pdo->prepare('INSERT INTO order_items (order_id, menu_item_id, item_name, quantity, price, line_total) VALUES (?, ?, ?, ?, ?, ?)');
            $subtotal = 0;
            foreach ($selected as $item_id => $qty) {
                $menu_check->execute([$item_id]);
                $menu_item = $menu_check->fetch();
                if (!$menu_item) continue;
                $line = round($menu_item['price'] * $qty, 2);
                $insert_item->execute([$order_id, $item_id, $menu_item['item_name'], $qty, $menu_item['price'], $line]);
                $subtotal += $line;
            }
            $pdo->prepare('UPDATE orders SET subtotal = ?, total = ? WHERE id = ?')->execute([$subtotal, $subtotal, $order_id]);
            $pdo->commit();
            $order_success = true;
        } catch (Exception $e) {
            if ($pdo->inTransaction()) $pdo->rollBack();
            $order_error = 'Unable to place order. Please call the waiter.';
        }
    }
}

// Feature 11: top 3 best sellers
$top_items = [];
try {
    $top_stmt = db()->query('SELECT menu_item_id, SUM(quantity) AS total_qty FROM order_items GROUP BY menu_item_id ORDER BY total_qty DESC LIMIT 3');
    foreach ($top_stmt->fetchAll() as $r) $top_items[] = (int) $r['menu_item_id'];
} catch (Exception $e) {}

// Menu
$menu = db()->query('
    SELECT menu_items.*, categories.name AS category_name
    FROM menu_items
    INNER JOIN categories ON categories.id = menu_items.category_id
    WHERE menu_items.is_available = 1 AND categories.status = "active"
    ORDER BY categories.name, menu_items.item_name
')->fetchAll();

$page_title = $table ? 'Menu - Table ' . $table['table_number'] : 'Menu';
?>
<!doctype html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title><?php echo e($page_title); ?> | Smart Restaurant</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=Outfit:wght@500;600;700;800&display=swap" rel="stylesheet">
    <link rel="stylesheet" href="<?php echo e(app_path('assets/css/style.css')); ?>">
    <style>
        .bestseller-badge { background:#fef3c7; color:#b45309; border-radius:999px; font-size:11px; font-weight:800; padding:2px 8px; margin-left:6px; }
        .qr-order-form .tap-menu-list { max-height: 60vh; overflow-y: auto; }
        .veg-dot { display:inline-block; width:10px; height:10px; border-radius:2px; border:2px solid; margin-right:4px; vertical-align:middle; }
        .veg-dot.veg { background:#16a34a; border-color:#16a34a; }
        .veg-dot.nonveg { background:#dc2626; border-color:#dc2626; }
        .success-box { background:#dcfce7; border:1px solid #86efac; border-radius:8px; color:#15803d; font-weight:700; padding:18px; text-align:center; margin:18px 0; font-size:16px; }
        .error-box   { background:#fee2e2; border:1px solid #fca5a5; border-radius:8px; color:#dc2626; font-weight:700; padding:14px; margin:10px 0; }
    </style>
</head>
<body>
    <main class="customer-menu">
        <header class="menu-hero">
            <h1>Smart Restaurant Menu</h1>
            <?php if ($table): ?>
                <p>Table <?php echo e($table['table_number']); ?> &nbsp;|&nbsp; Scan & Order</p>
            <?php else: ?>
                <p>Digital Menu</p>
            <?php endif; ?>
        </header>

        <?php if ($order_success): ?>
            <div class="success-box">
                ✅ Your order has been sent to the kitchen!<br>
                <small>Our waiter will confirm shortly.</small>
            </div>
        <?php endif; ?>

        <?php if ($order_error): ?>
            <div class="error-box">⚠️ <?php echo e($order_error); ?></div>
        <?php endif; ?>

        <section class="card qr-order-form">
            <?php if (!$menu): ?>
                <p class="empty-state">Menu is not available right now.</p>
            <?php else: ?>

                <?php if ($table): ?>
                <!-- Feature 10: Self-order form -->
                <form method="post">
                    <input type="hidden" name="action" value="self_order">

                    <!-- Filter bar -->
                    <div style="display:flex;gap:8px;margin-bottom:12px;flex-wrap:wrap;">
                        <input type="text" id="qrSearch" placeholder="🔍 Search..." oninput="qrFilter()" style="flex:1;min-width:120px;">
                        <button type="button" onclick="qrVeg('all')"    class="veg-filter-btn active" data-f="all">All</button>
                        <button type="button" onclick="qrVeg('veg')"    class="veg-filter-btn"        data-f="veg">🟢 Veg</button>
                        <button type="button" onclick="qrVeg('nonveg')" class="veg-filter-btn"        data-f="nonveg">🔴 Non-Veg</button>
                    </div>

                    <div class="tap-menu-list" id="qrMenuList">
                    <?php
                    $current_category = '';
                    foreach ($menu as $item):
                        if ($current_category !== $item['category_name']):
                            $current_category = $item['category_name'];
                    ?>
                        <h3 class="tap-category" data-cat="<?php echo e($item['category_name']); ?>"><?php echo e($current_category); ?></h3>
                    <?php endif; ?>
                        <div class="tap-item"
                             data-id="<?php echo e($item['id']); ?>"
                             data-name="<?php echo strtolower(e($item['item_name'])); ?>"
                             data-veg="<?php echo $item['is_veg'] ? 'veg' : 'nonveg'; ?>"
                             data-cat="<?php echo e($item['category_name']); ?>"
                             onclick="qrTap(this)">
                            <div class="tap-item-info">
                                <strong>
                                    <span class="veg-dot <?php echo $item['is_veg'] ? 'veg' : 'nonveg'; ?>"></span>
                                    <?php echo e($item['item_name']); ?>
                                    <!-- Feature 11: Best Seller Badge -->
                                    <?php if (in_array((int)$item['id'], $top_items)): ?>
                                        <span class="bestseller-badge">🔥 Best Seller</span>
                                    <?php endif; ?>
                                </strong>
                                <span><?php echo e(money($item['price'])); ?></span>
                            </div>
                            <div class="tap-item-right">
                                <div class="tap-counter" id="qr_counter_<?php echo e($item['id']); ?>" style="display:none;" onclick="event.stopPropagation()">
                                    <button type="button" class="tap-btn" onclick="qrChange(<?php echo e($item['id']); ?>, -1)">−</button>
                                    <span class="tap-qty" id="qr_qty_display_<?php echo e($item['id']); ?>">0</span>
                                    <button type="button" class="tap-btn" onclick="qrChange(<?php echo e($item['id']); ?>, 1)">+</button>
                                </div>
                                <div class="tap-add-hint" id="qr_hint_<?php echo e($item['id']); ?>">
                                    <span class="tap-plus-icon">＋</span>
                                </div>
                            </div>
                            <input type="hidden" name="items[<?php echo e($item['id']); ?>]" id="qr_qty_<?php echo e($item['id']); ?>" value="0">
                        </div>
                    <?php endforeach; ?>
                    </div>

                    <div id="qrSummaryBar" class="order-summary-bar" style="display:none;margin-top:10px;">
                        <span id="qrSummaryText">0 items</span>
                    </div>

                    <label for="qr_notes" style="margin-top:14px;">Special Note</label>
                    <textarea id="qr_notes" name="notes" placeholder="Less spicy, no onion..."></textarea>

                    <button class="btn" type="submit" style="margin-top:14px;width:100%;font-size:16px;">
                        🛒 Place Order
                    </button>
                </form>

                <?php else: ?>
                <!-- View-only menu (no table) -->
                <div class="menu-list">
                    <?php
                    $current_category = '';
                    foreach ($menu as $item):
                        if ($current_category !== $item['category_name']):
                            $current_category = $item['category_name'];
                    ?>
                        <h2><?php echo e($current_category); ?></h2>
                    <?php endif; ?>
                        <div class="menu-row menu-row-view">
                            <div>
                                <span class="veg-dot <?php echo $item['is_veg'] ? 'veg' : 'nonveg'; ?>"></span>
                                <strong><?php echo e($item['item_name']); ?></strong>
                                <?php if (in_array((int)$item['id'], $top_items)): ?>
                                    <span class="bestseller-badge">🔥 Best Seller</span>
                                <?php endif; ?>
                            </div>
                            <span><?php echo e(money($item['price'])); ?></span>
                        </div>
                    <?php endforeach; ?>
                </div>
                <?php endif; ?>
            <?php endif; ?>
        </section>
    </main>

<script>
var qrQty = {};
var qrVegFilter = 'all';

function qrTap(el) {
    qrChange(el.dataset.id, 1);
}
function qrChange(id, d) {
    qrQty[id] = Math.max(0, (qrQty[id] || 0) + d);
    document.getElementById('qr_qty_' + id).value     = qrQty[id];
    document.getElementById('qr_qty_display_' + id).textContent = qrQty[id];
    var counter = document.getElementById('qr_counter_' + id);
    var hint    = document.getElementById('qr_hint_' + id);
    var card    = document.querySelector('[data-id="' + id + '"].tap-item');
    if (qrQty[id] > 0) { counter.style.display='flex'; hint.style.display='none'; card.classList.add('tap-selected'); }
    else                { counter.style.display='none'; hint.style.display='flex'; card.classList.remove('tap-selected'); }
    var total = Object.values(qrQty).reduce(function(a,b){return a+b;},0);
    var bar   = document.getElementById('qrSummaryBar');
    if (total > 0) { bar.style.display='flex'; document.getElementById('qrSummaryText').textContent = total + ' item' + (total!==1?'s':'') + ' selected'; }
    else           { bar.style.display='none'; }
}
function qrFilter() {
    var q = document.getElementById('qrSearch').value.toLowerCase();
    applyQrFilters(q, qrVegFilter);
}
function qrVeg(f) {
    qrVegFilter = f;
    document.querySelectorAll('.veg-filter-btn').forEach(function(b){ b.classList.toggle('active', b.dataset.f===f); });
    applyQrFilters(document.getElementById('qrSearch').value.toLowerCase(), f);
}
function applyQrFilters(q, vf) {
    document.querySelectorAll('#qrMenuList .tap-item').forEach(function(el){
        el.style.display = ((!q||el.dataset.name.includes(q)) && (vf==='all'||el.dataset.veg===vf)) ? '' : 'none';
    });
    document.querySelectorAll('#qrMenuList .tap-category').forEach(function(h){
        var vis = document.querySelectorAll('#qrMenuList .tap-item[data-cat="'+h.dataset.cat+'"]:not([style*="display: none"])');
        h.style.display = vis.length ? '' : 'none';
    });
}
</script>
</body>
</html>
