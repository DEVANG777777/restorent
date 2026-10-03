<?php

require_once __DIR__ . '/../includes/helpers.php';
require_login();
require_role(['master_admin', 'manager']);

$page_title = 'Salary Management';
$month = $_GET['month'] ?? date('Y-m');

function salary_summary($staff_id, $month)
{
    $start = first_day_of_month($month);
    $end = date('Y-m-t', strtotime($start));

    $statement = db()->prepare('
        SELECT
            COALESCE(SUM(CASE
                WHEN status = "present" THEN 1
                WHEN status = "half_day" THEN 0.5
                ELSE 0
            END), 0) AS present_days,
            COALESCE(SUM(CASE
                WHEN status IN ("absent", "leave") THEN 1
                WHEN status = "half_day" THEN 0.5
                ELSE 0
            END), 0) AS leave_days,
            COALESCE(SUM(overtime_hours), 0) AS overtime_hours
        FROM attendance
        WHERE staff_id = ?
        AND attendance_date BETWEEN ? AND ?
    ');
    $statement->execute([$staff_id, $start, $end]);

    return $statement->fetch();
}

if (is_post()) {
    $action = $_POST['action'] ?? '';
    $month = $_POST['month'] ?? date('Y-m');
    $month_start = first_day_of_month($month);

    try {
        if ($action === 'generate') {
            $staff_id = (int) ($_POST['staff_id'] ?? 0);
            $bonus = max(0, (float) ($_POST['bonus'] ?? 0));
            $advance = max(0, (float) ($_POST['advance'] ?? 0));
            $extra_deductions = max(0, (float) ($_POST['deductions'] ?? 0));

            $staff_statement = db()->prepare('SELECT * FROM staff WHERE id = ? LIMIT 1');
            $staff_statement->execute([$staff_id]);
            $staff = $staff_statement->fetch();

            if (!$staff) {
                set_flash('error', 'Staff member not found.');
                redirect('admin/salary.php?month=' . urlencode($month));
            }

            $summary = salary_summary($staff_id, $month);
            $basic_salary = (float) $staff['basic_salary'];
            $present_days = (float) $summary['present_days'];
            $leave_days = (float) $summary['leave_days'];
            $overtime_amount = round((float) $summary['overtime_hours'] * 50, 2);
            $leave_deduction = round(($basic_salary / 26) * $leave_days, 2);
            $deductions = round($leave_deduction + $extra_deductions, 2);
            $net_salary = round(max(0, $basic_salary + $overtime_amount + $bonus - $advance - $deductions), 2);

            $statement = db()->prepare('
                INSERT INTO salary_records
                    (staff_id, salary_month, basic_salary, present_days, leave_days, overtime_amount, bonus, advance, deductions, net_salary, status, paid_at)
                VALUES
                    (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, "pending", NULL)
                ON DUPLICATE KEY UPDATE
                    basic_salary = VALUES(basic_salary),
                    present_days = VALUES(present_days),
                    leave_days = VALUES(leave_days),
                    overtime_amount = VALUES(overtime_amount),
                    bonus = VALUES(bonus),
                    advance = VALUES(advance),
                    deductions = VALUES(deductions),
                    net_salary = VALUES(net_salary),
                    status = "pending",
                    paid_at = NULL
            ');
            $statement->execute([
                $staff_id,
                $month_start,
                $basic_salary,
                $present_days,
                $leave_days,
                $overtime_amount,
                $bonus,
                $advance,
                $deductions,
                $net_salary,
            ]);

            set_flash('success', 'Salary calculated.');
        }

        if ($action === 'paid') {
            $staff_id = (int) ($_POST['staff_id'] ?? 0);
            $statement = db()->prepare('
                UPDATE salary_records
                SET status = "paid", paid_at = NOW()
                WHERE staff_id = ? AND salary_month = ?
            ');
            $statement->execute([$staff_id, $month_start]);
            set_flash('success', 'Salary marked as paid.');
        }
    } catch (PDOException $exception) {
        set_flash('error', 'Unable to process salary.');
    }

    redirect('admin/salary.php?month=' . urlencode($month));
}

$staff = db()->query('SELECT * FROM staff WHERE status = "active" ORDER BY full_name')->fetchAll();
$record_statement = db()->prepare('SELECT * FROM salary_records WHERE staff_id = ? AND salary_month = ? LIMIT 1');

include __DIR__ . '/../includes/header.php';
?>

<h1 class="page-title">Salary Management</h1>

<section class="card">
    <form class="form-grid" method="get">
        <div>
            <label for="month">Month</label>
            <input id="month" type="month" name="month" value="<?php echo e($month); ?>">
        </div>
        <div style="align-self: end;">
            <button class="btn btn-light" type="submit">Open Month</button>
        </div>
    </form>
</section>

<section class="grid grid-2" style="margin-top: 18px;">
    <?php foreach ($staff as $row): ?>
        <?php
        $summary = salary_summary($row['id'], $month);
        $record_statement->execute([$row['id'], first_day_of_month($month)]);
        $record = $record_statement->fetch();
        ?>
        <div class="card">
            <h2><?php echo e($row['full_name']); ?></h2>
            <p>
                <strong><?php echo e($row['role']); ?></strong>
                &nbsp; | &nbsp; Basic: <?php echo e(money($row['basic_salary'])); ?>
            </p>
            <p>
                Present: <?php echo e($summary['present_days']); ?> days,
                Leave/Absent: <?php echo e($summary['leave_days']); ?> days,
                Overtime: <?php echo e($summary['overtime_hours']); ?> hours
            </p>

            <?php if ($record): ?>
                <div class="receipt" style="margin-bottom: 14px;">
                    <strong>Net Salary: <?php echo e(money($record['net_salary'])); ?></strong><br>
                    Bonus: <?php echo e(money($record['bonus'])); ?>,
                    Advance: <?php echo e(money($record['advance'])); ?>,
                    Deductions: <?php echo e(money($record['deductions'])); ?><br>
                    Status:
                    <span class="badge <?php echo e(badge_class($record['status'])); ?>">
                        <?php echo e(ucfirst($record['status'])); ?>
                    </span>
                </div>
            <?php endif; ?>

            <form class="form-grid" method="post">
                <input type="hidden" name="action" value="generate">
                <input type="hidden" name="staff_id" value="<?php echo e($row['id']); ?>">
                <input type="hidden" name="month" value="<?php echo e($month); ?>">

                <div>
                    <label>Bonus</label>
                    <input type="number" step="0.01" min="0" name="bonus" value="<?php echo e($record['bonus'] ?? 0); ?>">
                </div>

                <div>
                    <label>Advance</label>
                    <input type="number" step="0.01" min="0" name="advance" value="<?php echo e($record['advance'] ?? 0); ?>">
                </div>

                <div>
                    <label>Extra Deductions</label>
                    <input type="number" step="0.01" min="0" name="deductions" value="0">
                </div>

                <div style="align-self: end;">
                    <button class="btn" type="submit">Calculate</button>
                </div>
            </form>

            <?php if ($record && $record['status'] !== 'paid'): ?>
                <form method="post" style="margin-top: 10px;" class="actions">
                    <input type="hidden" name="action" value="paid">
                    <input type="hidden" name="staff_id" value="<?php echo e($row['id']); ?>">
                    <input type="hidden" name="month" value="<?php echo e($month); ?>">
                    <button class="btn btn-accent" type="submit">Mark Paid</button>
                    <!-- Feature 15: Print Salary Slip -->
                    <button class="btn btn-light no-print" type="button"
                            onclick="printSlip('<?php echo e($row['full_name']); ?>', '<?php echo e($row['role']); ?>',
                                               '<?php echo e($month); ?>', <?php echo e($salary['basic_salary']); ?>,
                                               <?php echo e($salary['present_days']); ?>, <?php echo e($salary['leave_days']); ?>,
                                               <?php echo e($salary['overtime_amount']); ?>, <?php echo e($salary['bonus']); ?>,
                                               <?php echo e($salary['advance']); ?>, <?php echo e($salary['deductions']); ?>,
                                               <?php echo e($salary['net_salary']); ?>, '<?php echo e($salary['status']); ?>')">
                        🖨️ Salary Slip
                    </button>
                </form>
            <?php endif; ?>
        </div>
    <?php endforeach; ?>
</section>

<?php include __DIR__ . '/../includes/footer.php'; ?>

<script>
/* Feature 15: Salary Slip Print */
function printSlip(name, role, month, basic, present, leave, ot, bonus, advance, deductions, net, status) {
    var w = window.open('', '_blank', 'width=680,height=700');
    var html = `<!doctype html><html><head><meta charset="utf-8"><title>Salary Slip</title>
    <style>
        body { font-family: Arial, sans-serif; padding: 24px; color: #111; max-width: 600px; margin: auto; }
        h2   { color: #991b1b; margin-bottom: 4px; }
        .divider { border-top: 2px dashed #fca5a5; margin: 12px 0; }
        table { width: 100%; border-collapse: collapse; }
        td, th { padding: 8px 12px; border: 1px solid #e2e8f0; font-size: 14px; }
        th { background: #fff1f2; color: #991b1b; text-align: left; }
        .total-row td { font-weight: bold; background: #fef2f2; font-size: 15px; }
        .status { display:inline-block; padding:4px 12px; border-radius:999px; font-size:12px; font-weight:700; }
        .paid   { background:#dcfce7; color:#15803d; }
        .pending{ background:#fef3c7; color:#b45309; }
        .footer { margin-top: 24px; text-align: center; font-size: 12px; color: #667085; }
        @media print { .no-print { display:none; } }
    </style></head><body>
    <h2>Smart Restaurant</h2>
    <p style="color:#667085;margin:0;">Salary Slip &mdash; ` + month + `</p>
    <div class="divider"></div>
    <table><tr><th>Employee</th><td>` + name + `</td></tr>
    <tr><th>Role</th><td>` + role + `</td></tr>
    <tr><th>Month</th><td>` + month + `</td></tr>
    <tr><th>Status</th><td><span class="status ` + status + `">` + status.toUpperCase() + `</span></td></tr>
    </table>
    <div class="divider"></div>
    <table>
    <tr><th>Basic Salary</th><td>&#8377;` + parseFloat(basic).toFixed(2) + `</td></tr>
    <tr><th>Present Days</th><td>` + present + `</td></tr>
    <tr><th>Leave Days</th><td>` + leave + `</td></tr>
    <tr><th>Overtime Amount</th><td>&#8377;` + parseFloat(ot).toFixed(2) + `</td></tr>
    <tr><th>Bonus</th><td>&#8377;` + parseFloat(bonus).toFixed(2) + `</td></tr>
    <tr><th>Advance</th><td>&#8377;` + parseFloat(advance).toFixed(2) + `</td></tr>
    <tr><th>Deductions</th><td>&#8377;` + parseFloat(deductions).toFixed(2) + `</td></tr>
    <tr class="total-row"><th>Net Salary</th><td>&#8377;` + parseFloat(net).toFixed(2) + `</td></tr>
    </table>
    <div class="footer">
        <p>Generated on ` + new Date().toLocaleDateString('en-IN') + `</p>
        <p>Smart Restaurant &mdash; Rajkot, Gujarat</p>
    </div>
    <br><button onclick="window.print()" class="no-print" style="padding:8px 20px;background:#dc2626;color:#fff;border:0;border-radius:6px;cursor:pointer;font-size:14px;">🖨️ Print</button>
    </body></html>`;
    w.document.write(html);
    w.document.close();
    w.focus();
    setTimeout(function() { w.print(); }, 500);
}
</script>
