
CREATE DATABASE IF NOT EXISTS `smart_restaurant`
  DEFAULT CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE `smart_restaurant`;


SET FOREIGN_KEY_CHECKS = 0;

DROP TABLE IF EXISTS `salary_records`;
DROP TABLE IF EXISTS `attendance`;
DROP TABLE IF EXISTS `payments`;
DROP TABLE IF EXISTS `order_items`;
DROP TABLE IF EXISTS `orders`;
DROP TABLE IF EXISTS `staff`;
DROP TABLE IF EXISTS `menu_items`;
DROP TABLE IF EXISTS `categories`;
DROP TABLE IF EXISTS `restaurant_tables`;
DROP TABLE IF EXISTS `users`;

SET FOREIGN_KEY_CHECKS = 1;


CREATE TABLE `users` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `name` VARCHAR(100) NOT NULL,
  `email` VARCHAR(150) NOT NULL,
  `password` VARCHAR(255) NOT NULL,
  `role` ENUM('master_admin', 'manager', 'waiter', 'chef', 'cashier') NOT NULL,
  `status` ENUM('active', 'inactive') NOT NULL DEFAULT 'active',
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_users_email` (`email`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;


CREATE TABLE `restaurant_tables` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `table_number` INT NOT NULL,
  `capacity` INT NOT NULL DEFAULT 4,
  `status` ENUM('free', 'occupied', 'bill_pending') NOT NULL DEFAULT 'free',
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_restaurant_tables_number` (`table_number`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;


CREATE TABLE `categories` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `name` VARCHAR(100) NOT NULL,
  `status` ENUM('active', 'inactive') NOT NULL DEFAULT 'active',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_categories_name` (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;


CREATE TABLE `menu_items` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `category_id` INT NOT NULL,
  `item_name` VARCHAR(150) NOT NULL,
  `price` DECIMAL(10, 2) NOT NULL,
  `is_available` TINYINT(1) NOT NULL DEFAULT 1,
  `is_veg` TINYINT(1) NOT NULL DEFAULT 1,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_menu_items_category` (`category_id`),
  CONSTRAINT `fk_menu_items_category`
    FOREIGN KEY (`category_id`) REFERENCES `categories` (`id`)
    ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;


CREATE TABLE `staff` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `full_name` VARCHAR(120) NOT NULL,
  `role` VARCHAR(50) NOT NULL,
  `phone` VARCHAR(20) DEFAULT NULL,
  `joining_date` DATE NOT NULL,
  `basic_salary` DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
  `status` ENUM('active', 'inactive') NOT NULL DEFAULT 'active',
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;


CREATE TABLE `orders` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `order_number` VARCHAR(30) NOT NULL,
  `table_id` INT NOT NULL,
  `waiter_id` INT NOT NULL,
  `status` ENUM('pending', 'preparing', 'served', 'bill_pending', 'paid', 'cancelled') NOT NULL DEFAULT 'pending',
  `subtotal` DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
  `discount` DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
  `tax` DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
  `total` DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
  `notes` TEXT DEFAULT NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_orders_order_number` (`order_number`),
  KEY `idx_orders_table` (`table_id`),
  KEY `idx_orders_waiter` (`waiter_id`),
  KEY `idx_orders_status` (`status`),
  CONSTRAINT `fk_orders_table`
    FOREIGN KEY (`table_id`) REFERENCES `restaurant_tables` (`id`)
    ON UPDATE CASCADE,
  CONSTRAINT `fk_orders_waiter`
    FOREIGN KEY (`waiter_id`) REFERENCES `users` (`id`)
    ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;


CREATE TABLE `order_items` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `order_id` INT NOT NULL,
  `menu_item_id` INT NOT NULL,
  `item_name` VARCHAR(150) NOT NULL,
  `quantity` INT NOT NULL,
  `price` DECIMAL(10, 2) NOT NULL,
  `line_total` DECIMAL(10, 2) NOT NULL,
  `status` ENUM('pending', 'preparing', 'served') NOT NULL DEFAULT 'pending',
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_order_items_order` (`order_id`),
  KEY `idx_order_items_menu_item` (`menu_item_id`),
  CONSTRAINT `fk_order_items_order`
    FOREIGN KEY (`order_id`) REFERENCES `orders` (`id`)
    ON DELETE CASCADE
    ON UPDATE CASCADE,
  CONSTRAINT `fk_order_items_menu_item`
    FOREIGN KEY (`menu_item_id`) REFERENCES `menu_items` (`id`)
    ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;


CREATE TABLE `payments` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `order_id` INT NOT NULL,
  `amount` DECIMAL(10, 2) NOT NULL,
  `payment_mode` ENUM('cash', 'upi', 'card') NOT NULL,
  `paid_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_payments_order` (`order_id`),
  CONSTRAINT `fk_payments_order`
    FOREIGN KEY (`order_id`) REFERENCES `orders` (`id`)
    ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;


CREATE TABLE `attendance` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `staff_id` INT NOT NULL,
  `attendance_date` DATE NOT NULL,
  `status` ENUM('present', 'absent', 'half_day', 'leave') NOT NULL,
  `overtime_hours` DECIMAL(5, 2) NOT NULL DEFAULT 0.00,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_attendance_staff_date` (`staff_id`, `attendance_date`),
  CONSTRAINT `fk_attendance_staff`
    FOREIGN KEY (`staff_id`) REFERENCES `staff` (`id`)
    ON DELETE CASCADE
    ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;


CREATE TABLE `salary_records` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `staff_id` INT NOT NULL,
  `salary_month` DATE NOT NULL,
  `basic_salary` DECIMAL(10, 2) NOT NULL,
  `present_days` DECIMAL(5, 2) NOT NULL DEFAULT 0.00,
  `leave_days` DECIMAL(5, 2) NOT NULL DEFAULT 0.00,
  `overtime_amount` DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
  `bonus` DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
  `advance` DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
  `deductions` DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
  `net_salary` DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
  `status` ENUM('pending', 'paid') NOT NULL DEFAULT 'pending',
  `paid_at` DATETIME DEFAULT NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_salary_records_staff_month` (`staff_id`, `salary_month`),
  CONSTRAINT `fk_salary_records_staff`
    FOREIGN KEY (`staff_id`) REFERENCES `staff` (`id`)
    ON DELETE CASCADE
    ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;


INSERT INTO `users` (`name`, `email`, `password`, `role`) VALUES
  ('Master Admin', 'admin@restaurant.test', '$2y$10$M63VAA63LBpzORAaxFxaku/hVBBImSd65sQ0iK8lvs7Z2c.8VOcCq', 'master_admin'),
  ('Manager', 'manager@restaurant.test', '$2y$10$M63VAA63LBpzORAaxFxaku/hVBBImSd65sQ0iK8lvs7Z2c.8VOcCq', 'manager'),
  ('Waiter One', 'waiter@restaurant.test', '$2y$10$M63VAA63LBpzORAaxFxaku/hVBBImSd65sQ0iK8lvs7Z2c.8VOcCq', 'waiter'),
  ('Kitchen Chef', 'kitchen@restaurant.test', '$2y$10$M63VAA63LBpzORAaxFxaku/hVBBImSd65sQ0iK8lvs7Z2c.8VOcCq', 'chef'),
  ('Cashier', 'cashier@restaurant.test', '$2y$10$M63VAA63LBpzORAaxFxaku/hVBBImSd65sQ0iK8lvs7Z2c.8VOcCq', 'cashier');


INSERT INTO `restaurant_tables` (`table_number`, `capacity`) VALUES
  (1, 4),
  (2, 4),
  (3, 4),
  (4, 4),
  (5, 4),
  (6, 6),
  (7, 6),
  (8, 2),
  (9, 2),
  (10, 8);


INSERT INTO `categories` (`name`) VALUES
  ('Punjabi'),
  ('Chinese'),
  ('Pizza'),
  ('Drinks'),
  ('Dessert');


INSERT INTO `menu_items` (`category_id`, `item_name`, `price`) VALUES
  (1, 'Paneer Butter Masala', 180.00),
  (1, 'Butter Roti', 25.00),
  (1, 'Dal Fry', 120.00),
  (2, 'Manchurian Dry', 140.00),
  (2, 'Hakka Noodles', 130.00),
  (3, 'Margherita Pizza', 160.00),
  (3, 'Cheese Burst Pizza', 240.00),
  (4, 'Cold Coffee', 90.00),
  (4, 'Fresh Lime Soda', 60.00),
  (5, 'Chocolate Brownie', 110.00);


INSERT INTO `staff` (`full_name`, `role`, `phone`, `joining_date`, `basic_salary`) VALUES
  ('Rahul Waiter', 'Waiter', '9876543210', CURDATE(), 12000.00),
  ('Amit Chef', 'Chef', '9876543211', CURDATE(), 18000.00),
  ('Neha Cashier', 'Cashier', '9876543212', CURDATE(), 15000.00);


CREATE TABLE IF NOT EXISTS `activity_logs` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `user_id` INT DEFAULT NULL,
  `user_name` VARCHAR(120) DEFAULT NULL,
  `role` VARCHAR(50) DEFAULT NULL,
  `action` VARCHAR(100) NOT NULL,
  `description` TEXT DEFAULT NULL,
  `ip_address` VARCHAR(45) DEFAULT NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_activity_user` (`user_id`),
  KEY `idx_activity_created` (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

