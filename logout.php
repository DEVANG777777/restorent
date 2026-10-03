<?php

require_once __DIR__ . '/includes/helpers.php';

// Feature 12: Log logout before session is destroyed
log_activity('LOGOUT', 'User logged out.');
$_SESSION = [];
session_destroy();
redirect('login.php');
