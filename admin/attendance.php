<?php

require_once __DIR__ . '/../includes/helpers.php';
require_login();
require_role(['master_admin', 'manager']);

$page_title = 'Attendance';
$date = $_GET['date'] ?? date('Y-m-d');

if (is_post()) {
    $date = $_POST['attendance_date'] ?? date('Y-m-d');
    $statuses = $_POST['status'] ?? [];
    $overtime = $_POST['overtime_hours'] ?? [];

    try {
        $statement = db()->prepare('
            INSERT INTO attendance (staff_id, attendance_date, status, overtime_hours)
            VALUES (?, ?, ?, ?)
            ON DUPLICATE KEY UPDATE
                status = VALUES(status),
                overtime_hours = VALUES(overtime_hours)
        ');

        foreach ($statuses as $staff_id => $status) {
            if (!in_array($status, ['present', 'absent', 'half_day', 'leave'], true)) {
                $status = 'present';
            }

            $statement->execute([
                (int) $staff_id,
                $date,
                $status,
                max(0, (float) ($overtime[$staff_id] ?? 0)),
            ]);
        }

        set_flash('success', 'Attendance saved.');
    } catch (PDOException $exception) {
        set_flash('error', 'Unable to save attendance.');
    }

    redirect('admin/attendance.php?date=' . urlencode($date));
}

$statement = db()->prepare('
    SELECT staff.*, attendance.status AS attendance_status, attendance.overtime_hours
    FROM staff
    LEFT JOIN attendance
        ON attendance.staff_id = staff.id
        AND attendance.attendance_date = ?
    WHERE staff.status = "active"
    ORDER BY staff.full_name
');
$statement->execute([$date]);
$staff = $statement->fetchAll();

include __DIR__ . '/../includes/header.php';
?>

<h1 class="page-title">Staff Attendance</h1>

<section class="card">
    <form class="form-grid" method="get">
        <div>
            <label for="date">Attendance Date</label>
            <input id="date" type="date" name="date" value="<?php echo e($date); ?>">
        </div>
        <div style="align-self: end;">
            <button class="btn btn-light" type="submit">Open Date</button>
        </div>
    </form>
</section>

<section class="card" style="margin-top: 18px;">
    <h2>Mark Attendance</h2>
    <?php if (!$staff): ?>
        <p class="empty-state">No active staff found.</p>
    <?php else: ?>
        <form method="post">
            <input type="hidden" name="attendance_date" value="<?php echo e($date); ?>">
            <div class="table-wrap">
                <table>
                    <thead>
                        <tr>
                            <th>Staff</th>
                            <th>Role</th>
                            <th>Status</th>
                            <th>Overtime Hours</th>
                        </tr>
                    </thead>
                    <tbody>
                        <?php foreach ($staff as $row): ?>
                            <?php $selected = $row['attendance_status'] ?: 'present'; ?>
                            <tr id="att_row_<?php echo e($row['id']); ?>">
                                <td><?php echo e($row['full_name']); ?></td>
                                <td><?php echo e($row['role']); ?></td>
                                <td>
                                    <!-- Feature 13: Quick attendance buttons for today -->
                                    <?php if ($date === date('Y-m-d')): ?>
                                    <div class="quick-att-btns" style="display:flex;gap:4px;flex-wrap:wrap;margin-bottom:6px;">
                                        <?php foreach(['present'=>'✅ Present','absent'=>'❌ Absent','half_day'=>'½ Half','leave'=>'🏖 Leave'] as $s=>$lbl): ?>
                                        <button type="button"
                                            class="quick-att-btn<?php echo $selected===$s?' att-active':''; ?>"
                                            data-status="<?php echo $s; ?>"
                                            data-staff="<?php echo e($row['id']); ?>"
                                            onclick="quickMark(this)">
                                            <?php echo $lbl; ?>
                                        </button>
                                        <?php endforeach; ?>
                                    </div>
                                    <?php endif; ?>
                                    <select name="status[<?php echo e($row['id']); ?>]" id="sel_<?php echo e($row['id']); ?>">
                                        <option value="present"  <?php echo $selected==='present'  ?'selected':''; ?>>Present</option>
                                        <option value="absent"   <?php echo $selected==='absent'   ?'selected':''; ?>>Absent</option>
                                        <option value="half_day" <?php echo $selected==='half_day' ?'selected':''; ?>>Half Day</option>
                                        <option value="leave"    <?php echo $selected==='leave'    ?'selected':''; ?>>Leave</option>
                                    </select>
                                </td>
                                <td>
                                    <input type="number" step="0.5" min="0" name="overtime_hours[<?php echo e($row['id']); ?>]" value="<?php echo e($row['overtime_hours'] ?? 0); ?>">
                                </td>
                            </tr>
                        <?php endforeach; ?>
                    </tbody>
                </table>
            </div>
            <button class="btn" type="submit" style="margin-top: 16px;">Save All Attendance</button>
        </form>
    <?php endif; ?>
</section>

<?php include __DIR__ . '/../includes/footer.php'; ?>

<script>
/* Feature 13: Quick one-click attendance */
function quickMark(btn) {
    var staffId = btn.dataset.staff;
    var status  = btn.dataset.status;
    var dateEl  = document.querySelector('input[name="attendance_date"]');
    var date    = dateEl ? dateEl.value : '<?php echo date('Y-m-d'); ?>';
    var otEl    = document.querySelector('input[name="overtime_hours[' + staffId + ']"]');
    var fd = new FormData();
    fd.append('attendance_date', date);
    fd.append('status[' + staffId + ']', status);
    fd.append('overtime_hours[' + staffId + ']', otEl ? otEl.value : 0);
    fetch('', { method: 'POST', body: fd }).then(function() {
        var sel = document.getElementById('sel_' + staffId);
        if (sel) sel.value = status;
        btn.closest('.quick-att-btns').querySelectorAll('.quick-att-btn').forEach(function(b){
            b.classList.toggle('att-active', b.dataset.status === status);
        });
    });
}
</script>
