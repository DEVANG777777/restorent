<?php

require_once __DIR__ . '/../includes/helpers.php';
require_login();
require_role(['master_admin', 'manager']);

$page_title = 'Activity Log';

// Filters
$filter_action = trim($_GET['action'] ?? '');
$filter_user   = trim($_GET['user'] ?? '');
$filter_date   = trim($_GET['date'] ?? '');
$page          = max(1, (int) ($_GET['page'] ?? 1));
$per_page      = 30;
$offset        = ($page - 1) * $per_page;

// Build query
$where  = [];
$params = [];

if ($filter_action !== '') {
    $where[]  = 'action = ?';
    $params[] = $filter_action;
}
if ($filter_user !== '') {
    $where[]  = 'user_name LIKE ?';
    $params[] = '%' . $filter_user . '%';
}
if ($filter_date !== '') {
    $where[]  = 'DATE(created_at) = ?';
    $params[] = $filter_date;
}

$where_sql = $where ? 'WHERE ' . implode(' AND ', $where) : '';

$total_rows = count_rows("SELECT COUNT(*) FROM activity_logs $where_sql", $params);
$total_pages = (int) ceil($total_rows / $per_page);

$limit_int = (int) $per_page;
$offset_int = (int) $offset;

$stmt = db()->prepare("
    SELECT * FROM activity_logs
    $where_sql
    ORDER BY created_at DESC
    LIMIT $limit_int OFFSET $offset_int
");
$stmt->execute($params);
$logs = $stmt->fetchAll();

// Distinct actions for filter dropdown
$actions = db()->query('SELECT DISTINCT action FROM activity_logs ORDER BY action')->fetchAll(PDO::FETCH_COLUMN);

// Icon map for actions
$action_icons = [
    'LOGIN'          => ['icon' => '🔑', 'class' => 'badge-success'],
    'LOGIN_FAILED'   => ['icon' => '🚫', 'class' => 'badge-danger'],
    'LOGOUT'         => ['icon' => '🚪', 'class' => 'badge-muted'],
    'ORDER_PLACED'   => ['icon' => '🛒', 'class' => 'badge-info'],
    'PAYMENT'        => ['icon' => '💰', 'class' => 'badge-success'],
    'KITCHEN_STATUS' => ['icon' => '🍳', 'class' => 'badge-warning'],
];

include __DIR__ . '/../includes/header.php';
?>

<h1 class="page-title">📋 Activity Log</h1>

<!-- Filter Bar -->
<section class="card" style="margin-bottom:18px;">
    <form method="get" class="form-grid" style="grid-template-columns: repeat(4, minmax(0,1fr));">
        <div>
            <label>Action Type</label>
            <select name="action">
                <option value="">All Actions</option>
                <?php foreach ($actions as $act): ?>
                    <option value="<?php echo e($act); ?>" <?php echo $filter_action === $act ? 'selected' : ''; ?>>
                        <?php echo e($act); ?>
                    </option>
                <?php endforeach; ?>
            </select>
        </div>
        <div>
            <label>User Name</label>
            <input type="text" name="user" value="<?php echo e($filter_user); ?>" placeholder="Search user...">
        </div>
        <div>
            <label>Date</label>
            <input type="date" name="date" value="<?php echo e($filter_date); ?>">
        </div>
        <div style="align-self:end;display:flex;gap:8px;">
            <button class="btn" type="submit">🔍 Filter</button>
            <a class="btn btn-light" href="<?php echo e(app_path('admin/activity_log.php')); ?>">Clear</a>
        </div>
    </form>
</section>

<!-- Stats Bar -->
<div class="activity-stats-bar">
    <span>Total <strong><?php echo $total_rows; ?></strong> entries</span>
    <?php if ($filter_action || $filter_user || $filter_date): ?>
        <span class="badge badge-warning">Filtered</span>
    <?php endif; ?>
    <span style="margin-left:auto;color:var(--muted);font-size:13px;">
        Page <?php echo $page; ?> of <?php echo max(1,$total_pages); ?>
    </span>
</div>

<!-- Log Table -->
<section class="card" style="margin-top:12px;">
    <?php if (!$logs): ?>
        <p class="empty-state">No activity logs found.</p>
    <?php else: ?>
    <div class="table-wrap">
        <table style="min-width:800px;">
            <thead>
                <tr>
                    <th style="width:140px;">Date & Time</th>
                    <th style="width:110px;">Action</th>
                    <th style="width:130px;">User</th>
                    <th style="width:90px;">Role</th>
                    <th>Description</th>
                    <th style="width:110px;">IP Address</th>
                </tr>
            </thead>
            <tbody>
                <?php foreach ($logs as $log):
                    $ai = $action_icons[$log['action']] ?? ['icon' => '📝', 'class' => 'badge-muted'];
                ?>
                <tr>
                    <td style="font-size:12px;color:var(--muted);white-space:nowrap;">
                        <?php echo date('d/m/Y H:i:s', strtotime($log['created_at'])); ?>
                    </td>
                    <td>
                        <span class="badge <?php echo $ai['class']; ?>" style="font-size:11px;white-space:nowrap;">
                            <?php echo $ai['icon']; ?> <?php echo e($log['action']); ?>
                        </span>
                    </td>
                    <td>
                        <strong><?php echo e($log['user_name'] ?? 'Guest'); ?></strong>
                    </td>
                    <td>
                        <?php if ($log['role']): ?>
                            <span class="badge badge-info" style="font-size:11px;"><?php echo e(role_label($log['role'])); ?></span>
                        <?php else: ?>
                            <span style="color:var(--muted);">—</span>
                        <?php endif; ?>
                    </td>
                    <td style="font-size:13px;"><?php echo e($log['description']); ?></td>
                    <td style="font-size:12px;color:var(--muted);font-family:monospace;"><?php echo e($log['ip_address']); ?></td>
                </tr>
                <?php endforeach; ?>
            </tbody>
        </table>
    </div>

    <!-- Pagination -->
    <?php if ($total_pages > 1): ?>
    <div class="activity-pagination">
        <?php for ($p = 1; $p <= $total_pages; $p++): ?>
            <?php
            $q = http_build_query([
                'action' => $filter_action,
                'user'   => $filter_user,
                'date'   => $filter_date,
                'page'   => $p,
            ]);
            ?>
            <a href="<?php echo e(app_path('admin/activity_log.php?' . $q)); ?>"
               class="page-btn <?php echo $p === $page ? 'active' : ''; ?>">
                <?php echo $p; ?>
            </a>
        <?php endfor; ?>
    </div>
    <?php endif; ?>
    <?php endif; ?>
</section>

<?php include __DIR__ . '/../includes/footer.php'; ?>
