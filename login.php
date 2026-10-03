<?php

require_once __DIR__ . '/includes/helpers.php';

if (current_user()) {
    redirect('dashboard.php');
}

$error = '';
$email = '';

if (is_post()) {
    $email = trim($_POST['email'] ?? '');
    $password = $_POST['password'] ?? '';

    if ($email === '' || $password === '') {
        $error = 'Please enter email and password.';
    } else {
        try {
            $statement = db()->prepare('SELECT * FROM users WHERE email = ? AND status = "active" LIMIT 1');
            $statement->execute([$email]);
            $user = $statement->fetch();

            if ($user && password_verify($password, $user['password'])) {
                session_regenerate_id(true);
                $_SESSION['user'] = [
                    'id'    => $user['id'],
                    'name'  => $user['name'],
                    'email' => $user['email'],
                    'role'  => $user['role'],
                ];
                // Feature 12: Log login
                log_activity('LOGIN', 'User logged in: ' . $user['name'] . ' (' . $user['role'] . ')');
                redirect('dashboard.php');
            }

            // Feature 12: Log failed login attempt
            log_activity('LOGIN_FAILED', 'Failed login attempt for email: ' . $email);
            $error = 'Invalid login details.';
        } catch (PDOException $exception) {
            $error = 'Database not ready. Import database.sql in phpMyAdmin first.';
        }
    }
}
?>
<!doctype html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Login | Smart Restaurant</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=Outfit:wght@500;600;700;800&display=swap" rel="stylesheet">
    <link rel="stylesheet" href="<?php echo e(app_path('assets/css/style.css')); ?>">
</head>
<body class="login-page">
    <form class="login-card" method="post">
        <div style="display:flex;align-items:center;gap:12px;margin-bottom:12px;">
            <span class="brand-emblem" style="width:48px;height:48px;font-size:24px;">🍽️</span>
            <div>
                <h1 style="margin:0;font-size:26px;">Smart<span class="brand-accent">Restaurant</span></h1>
                <span style="font-size:12px;font-weight:700;color:var(--muted);letter-spacing:0.04em;text-transform:uppercase;">Digital POS &amp; Management</span>
            </div>
        </div>
        
        <p style="margin:12px 0 24px;">Welcome back! Please login to access your panel.</p>

        <?php if ($error): ?>
            <div class="alert alert-error"><?php echo e($error); ?></div>
        <?php endif; ?>

        <div style="margin-bottom:16px;">
            <label for="email">Email Address</label>
            <input id="email" type="email" name="email" value="<?php echo e($email); ?>" placeholder="admin@restaurant.test" required autocomplete="email">
        </div>

        <div style="margin-bottom:20px;">
            <label for="password">Password</label>
            <input id="password" type="password" name="password" placeholder="••••••••" required autocomplete="current-password">
        </div>

        <button class="btn" type="submit" style="width: 100%;font-size:15px;min-height:48px;">
            Sign In to Dashboard &rarr;
        </button>

        <div style="margin-top:24px;padding:14px;background:var(--primary-subtle);border:1px solid var(--line-primary);border-radius:var(--radius-sm);text-align:center;">
            <span style="display:block;font-size:11px;font-weight:800;color:var(--primary-dark);text-transform:uppercase;letter-spacing:0.06em;margin-bottom:4px;">Demo Credentials</span>
            <code style="font-size:12.5px;color:var(--ink);font-weight:700;">admin@restaurant.test / password</code>
        </div>
    </form>
</body>
</html>
