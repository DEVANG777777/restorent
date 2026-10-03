<?php

require_once __DIR__ . '/../includes/helpers.php';
require_login();
require_role(['master_admin', 'manager']);

$page_title = 'Menu Management';

if (is_post()) {
    $action = $_POST['action'] ?? '';

    try {
        if ($action === 'category') {
            $name = trim($_POST['name'] ?? '');

            if ($name === '') {
                set_flash('error', 'Category name is required.');
            } else {
                $statement = db()->prepare('INSERT INTO categories (name) VALUES (?)');
                $statement->execute([$name]);
                set_flash('success', 'Category added.');
            }
        }

        if ($action === 'category_update') {
            $category_id = (int) ($_POST['category_id'] ?? 0);
            $name = trim($_POST['name'] ?? '');

            if ($category_id <= 0 || $name === '') {
                set_flash('error', 'Category name is required.');
            } else {
                $statement = db()->prepare('UPDATE categories SET name = ? WHERE id = ?');
                $statement->execute([$name, $category_id]);
                set_flash('success', 'Category updated.');
            }
        }

        if ($action === 'category_status') {
            $category_id = (int) ($_POST['category_id'] ?? 0);
            $status = $_POST['status'] === 'active' ? 'active' : 'inactive';
            $statement = db()->prepare('UPDATE categories SET status = ? WHERE id = ?');
            $statement->execute([$status, $category_id]);
            set_flash('success', 'Category status updated.');
        }

        if ($action === 'category_delete') {
            $category_id = (int) ($_POST['category_id'] ?? 0);
            $linked_items = count_rows('SELECT COUNT(*) FROM menu_items WHERE category_id = ?', [$category_id]);

            if ($linked_items > 0) {
                set_flash('error', 'Category cannot be deleted because menu items are linked.');
            } else {
                $statement = db()->prepare('DELETE FROM categories WHERE id = ?');
                $statement->execute([$category_id]);
                set_flash('success', 'Category deleted.');
            }
        }

        if ($action === 'item') {
            $category_id = (int) ($_POST['category_id'] ?? 0);
            $item_name = trim($_POST['item_name'] ?? '');
            $price = (float) ($_POST['price'] ?? 0);

            if ($category_id <= 0 || $item_name === '' || $price <= 0) {
                set_flash('error', 'Please enter valid item details.');
            } else {
                $statement = db()->prepare('INSERT INTO menu_items (category_id, item_name, price) VALUES (?, ?, ?)');
                $statement->execute([$category_id, $item_name, $price]);
                set_flash('success', 'Menu item added.');
            }
        }

        if ($action === 'item_status') {
            $item_id = (int) ($_POST['item_id'] ?? 0);
            $is_available = (int) ($_POST['is_available'] ?? 0);
            $statement = db()->prepare('UPDATE menu_items SET is_available = ? WHERE id = ?');
            $statement->execute([$is_available, $item_id]);
            set_flash('success', 'Item availability updated.');
        }
    } catch (PDOException $exception) {
        set_flash('error', 'Unable to save menu details.');
    }

    redirect('admin/menu.php');
}

$edit_category = null;
$edit_category_id = (int) ($_GET['edit_category_id'] ?? 0);

if ($edit_category_id > 0) {
    $statement = db()->prepare('SELECT * FROM categories WHERE id = ? LIMIT 1');
    $statement->execute([$edit_category_id]);
    $edit_category = $statement->fetch();
}

$categories = db()->query('SELECT * FROM categories ORDER BY name')->fetchAll();
$items = db()->query('
    SELECT menu_items.*, categories.name AS category_name
    FROM menu_items
    INNER JOIN categories ON categories.id = menu_items.category_id
    ORDER BY categories.name, menu_items.item_name
')->fetchAll();

include __DIR__ . '/../includes/header.php';
?>

<h1 class="page-title">Menu Management</h1>

<section class="grid grid-2">
    <div class="card">
        <h2><?php echo $edit_category ? 'Edit Category' : 'Add Category'; ?></h2>
        <form method="post">
            <input type="hidden" name="action" value="<?php echo $edit_category ? 'category_update' : 'category'; ?>">
            <?php if ($edit_category): ?>
                <input type="hidden" name="category_id" value="<?php echo e($edit_category['id']); ?>">
            <?php endif; ?>
            <label for="name">Category Name</label>
            <input id="name" name="name" value="<?php echo e($edit_category['name'] ?? ''); ?>" required>
            <button class="btn" type="submit" style="margin-top: 14px;">
                <?php echo $edit_category ? 'Update Category' : 'Add Category'; ?>
            </button>
            <?php if ($edit_category): ?>
                <a class="btn btn-light" href="<?php echo e(app_path('admin/menu.php')); ?>" style="margin-top: 14px;">Cancel</a>
            <?php endif; ?>
        </form>
    </div>

    <div class="card">
        <h2>Add Menu Item</h2>
        <form class="form-grid" method="post">
            <input type="hidden" name="action" value="item">

            <div>
                <label for="category_id">Category</label>
                <select id="category_id" name="category_id" required>
                    <?php foreach ($categories as $category): ?>
                        <?php if ($category['status'] === 'active'): ?>
                            <option value="<?php echo e($category['id']); ?>"><?php echo e($category['name']); ?></option>
                        <?php endif; ?>
                    <?php endforeach; ?>
                </select>
            </div>

            <div>
                <label for="item_name">Item Name</label>
                <input id="item_name" name="item_name" required>
            </div>

            <div>
                <label for="price">Price</label>
                <input id="price" type="number" step="0.01" min="1" name="price" required>
            </div>

            <div style="align-self: end;">
                <button class="btn" type="submit">Add Item</button>
            </div>
        </form>
    </div>
</section>

<section class="grid grid-2" style="margin-top: 18px;">
    <div class="card">
        <h2>Categories</h2>
        <div class="table-wrap">
            <table>
                <thead>
                    <tr>
                        <th>Name</th>
                        <th>Status</th>
                        <th>Action</th>
                    </tr>
                </thead>
                <tbody>
                    <?php foreach ($categories as $category): ?>
                        <tr>
                            <td><?php echo e($category['name']); ?></td>
                            <td><span class="badge <?php echo e(badge_class($category['status'])); ?>"><?php echo e(ucfirst($category['status'])); ?></span></td>
                            <td>
                                <form method="post" class="actions">
                                    <a class="btn btn-sm" href="<?php echo e(app_path('admin/menu.php?edit_category_id=' . $category['id'])); ?>">Edit</a>
                                    <input type="hidden" name="action" value="category_status">
                                    <input type="hidden" name="category_id" value="<?php echo e($category['id']); ?>">
                                    <input type="hidden" name="status" value="<?php echo $category['status'] === 'active' ? 'inactive' : 'active'; ?>">
                                    <button class="btn btn-sm btn-light" type="submit">
                                        <?php echo $category['status'] === 'active' ? 'Deactivate' : 'Activate'; ?>
                                    </button>
                                </form>
                                <form method="post" class="actions" style="margin-top: 8px;">
                                    <input type="hidden" name="action" value="category_delete">
                                    <input type="hidden" name="category_id" value="<?php echo e($category['id']); ?>">
                                    <button class="btn btn-sm btn-danger" type="submit" data-confirm="Delete this category? It will only delete if no menu items are linked.">
                                        Delete
                                    </button>
                                </form>
                            </td>
                        </tr>
                    <?php endforeach; ?>
                </tbody>
            </table>
        </div>
    </div>

    <div class="card">
        <h2>Menu Items</h2>
        <div class="table-wrap">
            <table>
                <thead>
                    <tr>
                        <th>Item</th>
                        <th>Category</th>
                        <th>Price</th>
                        <th>Available</th>
                        <th>Action</th>
                    </tr>
                </thead>
                <tbody>
                    <?php foreach ($items as $item): ?>
                        <tr>
                            <td><?php echo e($item['item_name']); ?></td>
                            <td><?php echo e($item['category_name']); ?></td>
                            <td><?php echo e(money($item['price'])); ?></td>
                            <td>
                                <span class="badge <?php echo $item['is_available'] ? 'badge-success' : 'badge-muted'; ?>">
                                    <?php echo $item['is_available'] ? 'Yes' : 'No'; ?>
                                </span>
                            </td>
                            <td>
                                <form method="post">
                                    <input type="hidden" name="action" value="item_status">
                                    <input type="hidden" name="item_id" value="<?php echo e($item['id']); ?>">
                                    <input type="hidden" name="is_available" value="<?php echo $item['is_available'] ? 0 : 1; ?>">
                                    <button class="btn btn-sm btn-light" type="submit">
                                        <?php echo $item['is_available'] ? 'Disable' : 'Enable'; ?>
                                    </button>
                                </form>
                            </td>
                        </tr>
                    <?php endforeach; ?>
                </tbody>
            </table>
        </div>
    </div>
</section>

<?php include __DIR__ . '/../includes/footer.php'; ?>
