-- E-commerce database (MySQL 8 / MariaDB, works with XAMPP)
CREATE DATABASE IF NOT EXISTS paintpro_db
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE paintpro_db;

-- Admin and customers (customer accounts are optional)
CREATE TABLE users (
  id            INT AUTO_INCREMENT PRIMARY KEY,
  full_name     VARCHAR(100) NOT NULL,
  email         VARCHAR(150) NOT NULL UNIQUE,
  phone         VARCHAR(30),
  password_hash VARCHAR(255) NOT NULL,
  role          ENUM('admin','customer') NOT NULL DEFAULT 'customer',
  created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Articles. discount_price NULL means no discount;
-- otherwise the site shows price crossed out, then discount_price.
CREATE TABLE products (
  id             INT AUTO_INCREMENT PRIMARY KEY,
  name           VARCHAR(150) NOT NULL,
  description    TEXT NOT NULL,
  price          DECIMAL(12,2) NOT NULL,
  discount_price DECIMAL(12,2) NULL,
  stock          INT NOT NULL DEFAULT 0,
  is_active      BOOLEAN NOT NULL DEFAULT TRUE,
  created_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CHECK (price > 0),
  CHECK (discount_price IS NULL OR (discount_price > 0 AND discount_price < price)),
  CHECK (stock >= 0)
);

-- Several images per article (different angles)
CREATE TABLE product_images (
  id         INT AUTO_INCREMENT PRIMARY KEY,
  product_id INT NOT NULL,
  image_path VARCHAR(255) NOT NULL,
  angle      VARCHAR(50),
  sort_order INT NOT NULL DEFAULT 0,
  FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
);

-- Comments. user_id is NULL for visitors without an account.
CREATE TABLE comments (
  id          INT AUTO_INCREMENT PRIMARY KEY,
  product_id  INT NOT NULL,
  user_id     INT NULL,
  author_name VARCHAR(100) NOT NULL,
  content     TEXT NOT NULL,
  is_visible  BOOLEAN NOT NULL DEFAULT TRUE,
  created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
);

-- Black Friday / vente flash
CREATE TABLE flash_sales (
  id        INT AUTO_INCREMENT PRIMARY KEY,
  title     VARCHAR(100) NOT NULL,
  starts_at DATETIME NOT NULL,
  ends_at   DATETIME NOT NULL,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  CHECK (ends_at > starts_at)
);

CREATE TABLE flash_sale_items (
  flash_sale_id INT NOT NULL,
  product_id    INT NOT NULL,
  flash_price   DECIMAL(12,2) NOT NULL,
  PRIMARY KEY (flash_sale_id, product_id),
  FOREIGN KEY (flash_sale_id) REFERENCES flash_sales(id) ON DELETE CASCADE,
  FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
  CHECK (flash_price > 0)
);

-- Orders (sent to WhatsApp). user_id is NULL for guests.
CREATE TABLE orders (
  id             INT AUTO_INCREMENT PRIMARY KEY,
  user_id        INT NULL,
  customer_name  VARCHAR(100),
  customer_phone VARCHAR(30),
  status         ENUM('pending','confirmed','delivered','cancelled') NOT NULL DEFAULT 'pending',
  created_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
);

-- Name and price are copied so old orders do not change
CREATE TABLE order_items (
  id           INT AUTO_INCREMENT PRIMARY KEY,
  order_id     INT NOT NULL,
  product_id   INT NULL,
  product_name VARCHAR(150) NOT NULL,
  unit_price   DECIMAL(12,2) NOT NULL,
  quantity     INT NOT NULL,
  UNIQUE (order_id, product_id),
  FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
  FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE SET NULL,
  CHECK (quantity > 0)
);

-- Record of 48-hour reminders, so each is sent only once
CREATE TABLE notifications (
  id       INT AUTO_INCREMENT PRIMARY KEY,
  order_id INT NOT NULL,
  channel  ENUM('whatsapp','email') NOT NULL,
  sent_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE (order_id, channel),
  FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE
);

-- Values the admin can change
CREATE TABLE settings (
  setting_key   VARCHAR(50) PRIMARY KEY,
  setting_value VARCHAR(255) NOT NULL
);

INSERT INTO settings VALUES
  ('shop_name', 'My Shop'),
  ('accent_color', '#FF6600'),
  ('whatsapp_number', '237600000000'),
  ('admin_email', 'admin@example.com');

-- Orders pending for 48 hours or more
CREATE VIEW overdue_orders AS
SELECT * FROM orders
WHERE status = 'pending' AND created_at <= NOW() - INTERVAL 48 HOUR;

DELIMITER $$

-- Stock goes down when an order is confirmed, and comes back if cancelled
CREATE TRIGGER orders_stock BEFORE UPDATE ON orders
FOR EACH ROW
BEGIN
  DECLARE was_taken BOOLEAN DEFAULT OLD.status IN ('confirmed','delivered');
  DECLARE is_taken  BOOLEAN DEFAULT NEW.status IN ('confirmed','delivered');

  IF NOT was_taken AND is_taken THEN
    IF EXISTS (SELECT 1 FROM order_items i JOIN products p ON p.id = i.product_id
               WHERE i.order_id = NEW.id AND i.quantity > p.stock) THEN
      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Not enough stock';
    END IF;
    UPDATE products p JOIN order_items i ON i.product_id = p.id
      SET p.stock = p.stock - i.quantity WHERE i.order_id = NEW.id;
  ELSEIF was_taken AND NOT is_taken THEN
    UPDATE products p JOIN order_items i ON i.product_id = p.id
      SET p.stock = p.stock + i.quantity WHERE i.order_id = NEW.id;
  END IF;
END$$

-- A confirmed order must be cancelled before it can be deleted
CREATE TRIGGER orders_delete BEFORE DELETE ON orders
FOR EACH ROW
BEGIN
  IF OLD.status IN ('confirmed','delivered') THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Cancel the order before deleting it';
  END IF;
END$$

-- Items can only be changed while the order is pending
CREATE TRIGGER items_insert BEFORE INSERT ON order_items
FOR EACH ROW
BEGIN
  IF (SELECT status FROM orders WHERE id = NEW.order_id) <> 'pending' THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Order is not pending';
  END IF;
END$$

CREATE TRIGGER items_update BEFORE UPDATE ON order_items
FOR EACH ROW
BEGIN
  IF (SELECT status FROM orders WHERE id = OLD.order_id) <> 'pending' THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Order is not pending';
  END IF;
END$$

CREATE TRIGGER items_delete BEFORE DELETE ON order_items
FOR EACH ROW
BEGIN
  IF (SELECT status FROM orders WHERE id = OLD.order_id) <> 'pending' THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Order is not pending';
  END IF;
END$$

DELIMITER ;
