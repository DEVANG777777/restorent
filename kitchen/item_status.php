<?php
require_once __DIR__ . '/../includes/helpers.php';
require_login();
require_role(['master_admin', 'manager', 'chef']);

header('Content-Type: application/json');

if (!is_post()) {
    echo json_encode(['ok' => false, 'msg' => 'POST required']);
    exit;
}

$item_id = (int) ($_POST['item_id'] ?? 0);
$status  = $_POST['status'] ?? '';
$allowed = ['pending', 'preparing', 'served'];

if (!$item_id || !in_array($status, $allowed, true)) {
    echo json_encode(['ok' => false, 'msg' => 'Invalid input']);
    exit;
}

try {
    $stmt = db()->prepare('UPDATE order_items SET status = ? WHERE id = ?');
    $stmt->execute([$status, $item_id]);
    echo json_encode(['ok' => true, 'status' => $status]);
} catch (PDOException $e) {
    echo json_encode(['ok' => false, 'msg' => 'DB error']);
}
