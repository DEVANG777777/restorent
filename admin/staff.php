<?php

require_once __DIR__ . '/../includes/helpers.php';
require_login();
require_role(['master_admin', 'manager']);

$page_title = 'Staff Management';

if (is_post()) {
    $action = $_POST['action'] ?? '';

    try {
        if ($action === 'create') {
            $full_name = trim($_POST['full_name'] ?? '');
            $role = trim($_POST['role'] ?? '');
            $phone = trim($_POST['phone'] ?? '');
            $joining_date = $_POST['joining_date'] ?? date('Y-m-d');
            $basic_salary = (float) ($_POST['basic_salary'] ?? 0);

            if ($full_name === '' || $role === '' || $basic_salary < 0) {
                set_flash('error', 'Please enter valid staff details.');
            } else {
                $statement = db()->prepare('
                    INSERT INTO staff (full_name, role, phone, joining_date, basic_salary)
                    VALUES (?, ?, ?, ?, ?)
                ');
                $statement->execute([$full_name, $role, $phone, $joining_date, $basic_salary]);
                set_flash('success', 'Staff member added.');
            }
        }

        if ($action === 'status') {
            $staff_id = (int) ($_POST['staff_id'] ?? 0);
            $status = $_POST['status'] === 'active' ? 'active' : 'inactive';
            $statement = db()->prepare('UPDATE staff SET status = ? WHERE id = ?');
            $statement->execute([$status, $staff_id]);
            set_flash('success', 'Staff status updated.');
        }
    } catch (PDOException $exception) {
        set_flash('error', 'Unable to save staff details.');
    }

    redirect('admin/staff.php');
}

$staff = db()->query('SELECT * FROM staff ORDER BY status, full_name')->fetchAll();

include __DIR__ . '/../includes/header.php';
?>

<h1 class="page-title">Staff Management</h1>

<section class="card">
    <h2>Add Staff</h2>
    <form class="form-grid" method="post">
        <input type="hidden" name="action" value="create">

        <div>
            <label for="full_name">Full Name</label>
            <input id="full_name" name="full_name" required>
        </div>

        <div>
            <label for="role">Role</label>
            <input id="role" name="role" placeholder="Waiter, Chef, Cashier" required>
        </div>

        <div>
            <label for="phone">Phone</label>
            <input id="phone" name="phone">
        </div>

        <div>
            <label for="joining_date">Joining Date</label>
            <input id="joining_date" type="date" name="joining_date" value="<?php echo e(date('Y-m-d')); ?>" required>
        </div>

        <div>
            <label for="basic_salary">Basic Salary</label>
            <input id="basic_salary" type="number" step="0.01" min="0" name="basic_salary" required>
        </div>

        <div style="align-self: end;">
            <button class="btn" type="submit">Add Staff</button>
        </div>
    </form>
</section>

<section class="card" style="margin-top: 18px;">
    <h2>Staff List</h2>
    <div class="table-wrap">
        <table>
            <thead>
                <tr>
                    <th>Name</th>
                    <th>Role</th>
                    <th>Phone</th>
                    <th>Joining Date</th>
                    <th>Basic Salary</th>
                    <th>Status</th>
                    <th>Action</th>
                </tr>
            </thead>
            <tbody>
                <?php foreach ($staff as $row): ?>
                    <tr>
                        <td><?php echo e($row['full_name']); ?></td>
                        <td><?php echo e($row['role']); ?></td>
                        <td><?php echo e($row['phone']); ?></td>
                        <td><?php echo e($row['joining_date']); ?></td>
                        <td><?php echo e(money($row['basic_salary'])); ?></td>
                        <td><span class="badge <?php echo e(badge_class($row['status'])); ?>"><?php echo e(ucfirst($row['status'])); ?></span></td>
                        <td>
                            <form method="post">
                                <input type="hidden" name="action" value="status">
                                <input type="hidden" name="staff_id" value="<?php echo e($row['id']); ?>">
                                <input type="hidden" name="status" value="<?php echo $row['status'] === 'active' ? 'inactive' : 'active'; ?>">
                                <button class="btn btn-sm btn-light" type="submit">
                                    <?php echo $row['status'] === 'active' ? 'Deactivate' : 'Activate'; ?>
                                </button>
                            </form>
                        </td>
                    </tr>
                <?php endforeach; ?>
            </tbody>
        </table>
    </div>
</section>

<?php include __DIR__ . '/../includes/footer.php'; ?>
