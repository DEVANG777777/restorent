<?php

require_once __DIR__ . '/../includes/helpers.php';
require_login();
require_role('master_admin');

$page_title = 'User Management';
$roles = ['master_admin', 'manager', 'waiter', 'chef', 'cashier'];

if (is_post()) {
    $action = $_POST['action'] ?? '';

    try {
        if ($action === 'create') {
            $name = trim($_POST['name'] ?? '');
            $email = trim($_POST['email'] ?? '');
            $role = $_POST['role'] ?? '';
            $password = $_POST['password'] ?? '';

            if ($name === '' || $email === '' || $password === '' || !in_array($role, $roles, true)) {
                set_flash('error', 'Please fill all user details correctly.');
            } else {
                $statement = db()->prepare('INSERT INTO users (name, email, password, role) VALUES (?, ?, ?, ?)');
                $statement->execute([$name, $email, password_hash($password, PASSWORD_DEFAULT), $role]);
                set_flash('success', 'User created successfully.');
            }
        }

        if ($action === 'update') {
            $user_id = (int) ($_POST['user_id'] ?? 0);
            $name = trim($_POST['name'] ?? '');
            $email = trim($_POST['email'] ?? '');
            $role = $_POST['role'] ?? '';

            if ($user_id <= 0 || $name === '' || $email === '' || !in_array($role, $roles, true)) {
                set_flash('error', 'Please fill all user details correctly.');
            } else {
                $statement = db()->prepare('UPDATE users SET name = ?, email = ?, role = ? WHERE id = ?');
                $statement->execute([$name, $email, $role, $user_id]);

                if (current_user()['id'] === $user_id) {
                    $_SESSION['user']['name'] = $name;
                    $_SESSION['user']['email'] = $email;
                    $_SESSION['user']['role'] = $role;
                }

                set_flash('success', 'User updated successfully.');
            }
        }

        if ($action === 'status') {
            $user_id = (int) ($_POST['user_id'] ?? 0);
            if (current_user()['id'] === $user_id) {
                set_flash('error', 'You cannot deactivate your own account.');
            } else {
                $status = $_POST['status'] === 'active' ? 'active' : 'inactive';
                $statement = db()->prepare('UPDATE users SET status = ? WHERE id = ?');
                $statement->execute([$status, $user_id]);
                set_flash('success', 'User status updated.');
            }
        }
    } catch (PDOException $exception) {
        set_flash('error', 'Unable to save user. Email may already exist.');
    }

    redirect('admin/users.php');
}

$edit_user = null;
$edit_id = (int) ($_GET['edit_id'] ?? 0);

if ($edit_id > 0) {
    $statement = db()->prepare('SELECT * FROM users WHERE id = ? LIMIT 1');
    $statement->execute([$edit_id]);
    $edit_user = $statement->fetch();
}

$users = db()->query('SELECT * FROM users ORDER BY role, name')->fetchAll();

include __DIR__ . '/../includes/header.php';
?>

<h1 class="page-title">Master Admin - User Management</h1>

<section class="card">
    <h2><?php echo $edit_user ? 'Edit User' : 'Create User'; ?></h2>
    <form class="form-grid" method="post">
        <input type="hidden" name="action" value="<?php echo $edit_user ? 'update' : 'create'; ?>">
        <?php if ($edit_user): ?>
            <input type="hidden" name="user_id" value="<?php echo e($edit_user['id']); ?>">
        <?php endif; ?>

        <div>
            <label for="name">Name</label>
            <input id="name" name="name" value="<?php echo e($edit_user['name'] ?? ''); ?>" required>
        </div>

        <div>
            <label for="email">Email</label>
            <input id="email" type="email" name="email" value="<?php echo e($edit_user['email'] ?? ''); ?>" required>
        </div>

        <div>
            <label for="role">Role</label>
            <select id="role" name="role" required>
                <?php foreach ($roles as $role): ?>
                    <option value="<?php echo e($role); ?>" <?php echo ($edit_user['role'] ?? 'manager') === $role ? 'selected' : ''; ?>>
                        <?php echo e(role_label($role)); ?>
                    </option>
                <?php endforeach; ?>
            </select>
        </div>

        <?php if (!$edit_user): ?>
            <div>
                <label for="password">Password</label>
                <input id="password" type="password" name="password" required>
            </div>
        <?php endif; ?>

        <div style="align-self: end;">
            <button class="btn" type="submit"><?php echo $edit_user ? 'Update User' : 'Create User'; ?></button>
            <?php if ($edit_user): ?>
                <a class="btn btn-light" href="<?php echo e(app_path('admin/users.php')); ?>">Cancel</a>
            <?php endif; ?>
        </div>
    </form>
</section>

<section class="card" style="margin-top: 18px;">
    <h2>All Users</h2>
    <div class="table-wrap">
        <table>
            <thead>
                <tr>
                    <th>Name</th>
                    <th>Email</th>
                    <th>Role</th>
                    <th>Status</th>
                    <th>Action</th>
                </tr>
            </thead>
            <tbody>
                <?php foreach ($users as $row): ?>
                    <tr>
                        <td><?php echo e($row['name']); ?></td>
                        <td><?php echo e($row['email']); ?></td>
                        <td><?php echo e(role_label($row['role'])); ?></td>
                        <td><span class="badge <?php echo e(badge_class($row['status'])); ?>"><?php echo e(ucfirst($row['status'])); ?></span></td>
                        <td>
                            <form method="post" class="actions">
                                <a class="btn btn-sm" href="<?php echo e(app_path('admin/users.php?edit_id=' . $row['id'])); ?>">Edit</a>
                                <input type="hidden" name="action" value="status">
                                <input type="hidden" name="user_id" value="<?php echo e($row['id']); ?>">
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
