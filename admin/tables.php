<?php

require_once __DIR__ . '/../includes/helpers.php';
require_login();
require_role(['master_admin', 'manager']);

$page_title = 'Table Management';

if (is_post()) {
    $action = $_POST['action'] ?? '';

    try {
        if ($action === 'create') {
            $table_number = (int) ($_POST['table_number'] ?? 0);
            $capacity = max(1, (int) ($_POST['capacity'] ?? 4));

            if ($table_number <= 0) {
                set_flash('error', 'Enter a valid table number.');
            } else {
                $statement = db()->prepare('INSERT INTO restaurant_tables (table_number, capacity) VALUES (?, ?)');
                $statement->execute([$table_number, $capacity]);
                set_flash('success', 'Table added successfully.');
            }
        }

        if ($action === 'update') {
            $table_id = (int) ($_POST['table_id'] ?? 0);
            $capacity = max(1, (int) ($_POST['capacity'] ?? 4));
            $status = $_POST['status'] ?? 'free';
            $statuses = ['free', 'occupied', 'bill_pending'];

            if (!in_array($status, $statuses, true)) {
                $status = 'free';
            }

            $statement = db()->prepare('UPDATE restaurant_tables SET capacity = ?, status = ? WHERE id = ?');
            $statement->execute([$capacity, $status, $table_id]);
            set_flash('success', 'Table updated.');
        }
    } catch (PDOException $exception) {
        set_flash('error', 'Unable to save table. Table number may already exist.');
    }

    redirect('admin/tables.php');
}

$tables = db()->query('SELECT * FROM restaurant_tables ORDER BY table_number')->fetchAll();

include __DIR__ . '/../includes/header.php';
?>

<h1 class="page-title">Table Management</h1>

<section class="card">
    <h2>Add Table</h2>
    <form class="form-grid" method="post">
        <input type="hidden" name="action" value="create">

        <div>
            <label for="table_number">Table Number</label>
            <input id="table_number" type="number" name="table_number" min="1" required>
        </div>

        <div>
            <label for="capacity">Capacity</label>
            <input id="capacity" type="number" name="capacity" min="1" value="4" required>
        </div>

        <div style="align-self: end;">
            <button class="btn" type="submit">Add Table</button>
        </div>
    </form>
</section>

<section class="card" style="margin-top: 18px;">
    <h2>Tables</h2>
    <div class="table-wrap">
        <table>
            <thead>
                <tr>
                    <th>Table</th>
                    <th>Capacity</th>
                    <th>Status</th>
                    <th>Update</th>
                </tr>
            </thead>
            <tbody>
                <?php foreach ($tables as $row): ?>
                    <tr>
                        <td><?php echo e($row['table_number']); ?></td>
                        <td>
                            <input form="table-form-<?php echo e($row['id']); ?>" style="max-width: 90px;" type="number" name="capacity" min="1" value="<?php echo e($row['capacity']); ?>">
                        </td>
                        <td>
                            <select form="table-form-<?php echo e($row['id']); ?>" name="status" style="max-width: 160px;">
                                <option value="free" <?php echo $row['status'] === 'free' ? 'selected' : ''; ?>>Free</option>
                                <option value="occupied" <?php echo $row['status'] === 'occupied' ? 'selected' : ''; ?>>Occupied</option>
                                <option value="bill_pending" <?php echo $row['status'] === 'bill_pending' ? 'selected' : ''; ?>>Bill Pending</option>
                            </select>
                        </td>
                        <td>
                            <form id="table-form-<?php echo e($row['id']); ?>" class="actions" method="post">
                                <input type="hidden" name="action" value="update">
                                <input type="hidden" name="table_id" value="<?php echo e($row['id']); ?>">
                                <button class="btn btn-sm" type="submit">Save</button>
                            </form>
                        </td>
                    </tr>
                <?php endforeach; ?>
            </tbody>
        </table>
    </div>
</section>

<?php include __DIR__ . '/../includes/footer.php'; ?>
