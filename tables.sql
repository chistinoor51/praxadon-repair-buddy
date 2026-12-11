CREATE DATABASE IF NOT EXISTS praxadon_repair_buddy CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE praxadon_repair_buddy;
CREATE TABLE customers (
    customer_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    first_name VARCHAR(100) NOT NULL,
    last_name VARCHAR(100) NOT NULL,
    phone VARCHAR(32),
    email VARCHAR(254),
    street_address VARCHAR(255),
    city VARCHAR(100),
    state VARCHAR(50),
    zip_code VARCHAR(12)
);
CREATE TABLE devices (
    device_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    customer_id INT UNSIGNED NOT NULL,
    device_type VARCHAR(60) NOT NULL,
    brand VARCHAR(100),
    model VARCHAR(100),
    serial_number VARCHAR(128),
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
);
CREATE TABLE employees (
    employee_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    first_name VARCHAR(100) NOT NULL,
    last_name VARCHAR(100) NOT NULL,
    phone VARCHAR(32),
    work_email VARCHAR(254) NOT NULL,
    job_title VARCHAR(100) NOT NULL,
    responsibilities TEXT,
    hire_date DATE NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
);
CREATE TABLE repair_tickets (
    ticket_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    device_id INT UNSIGNED NOT NULL,
    assigned_employee_id INT UNSIGNED,
    reported_problem TEXT NOT NULL,
    repair_notes TEXT,
    status VARCHAR(40) NOT NULL,
    opened_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    estimated_completion_at DATETIME,
    completed_at DATETIME,
    labor_charge DECIMAL(10, 2) NOT NULL DEFAULT 0.00 CHECK (labor_charge >= 0),
    is_paid BOOLEAN NOT NULL DEFAULT 0 CHECK (is_paid IN (0, 1)),
    FOREIGN KEY (device_id) REFERENCES devices(device_id),
    FOREIGN KEY (assigned_employee_id) REFERENCES employees(employee_id)
);
CREATE TABLE device_images (
    device_image_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    device_id INT UNSIGNED NOT NULL,
    image_url VARCHAR(2048) NOT NULL,
    caption VARCHAR(255),
    uploaded_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (device_id) REFERENCES devices(device_id)
);
CREATE TABLE inventory_items (
    inventory_item_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    sku VARCHAR(64) NOT NULL UNIQUE,
    item_name VARCHAR(150) NOT NULL,
    stock_quantity INT NOT NULL DEFAULT 0 CHECK (stock_quantity >= 0),
    retail_price DECIMAL(10, 2) NOT NULL CHECK (retail_price >= 0),
    supplier_name VARCHAR(150)
);
CREATE TABLE repair_ticket_items (
    ticket_id INT UNSIGNED NOT NULL,
    inventory_item_id INT UNSIGNED NOT NULL,
    quantity INT NOT NULL CHECK (quantity > 0),
    unit_price DECIMAL(10, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (ticket_id, inventory_item_id),
    FOREIGN KEY (ticket_id) REFERENCES repair_tickets(ticket_id),
    FOREIGN KEY (inventory_item_id) REFERENCES inventory_items(inventory_item_id)
);
CREATE TABLE inventory_images (
    inventory_image_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    inventory_item_id INT UNSIGNED NOT NULL,
    image_url VARCHAR(2048) NOT NULL,
    caption VARCHAR(255),
    uploaded_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (inventory_item_id) REFERENCES inventory_items(inventory_item_id)
);
