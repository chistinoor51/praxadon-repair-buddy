USE praxadon_repair_buddy;
START TRANSACTION;
INSERT INTO customers (customer_id, first_name, last_name, phone, email, street_address, city, state, zip_code) VALUES
    (1, 'Maya', 'Lewis', '989-555-0101', 'maya.lewis@example.com', '101 Sample Lane', 'Saginaw', 'MI', '48602'),
    (2, 'Owen', 'Brooks', '989-555-0102', 'owen.brooks@example.com', '102 Sample Lane', 'Saginaw', 'MI', '48602'),
    (3, 'Tessa', 'Reed', '989-555-0103', 'tessa.reed@example.com', '103 Sample Lane', 'Bay City', 'MI', '48706'),
    (4, 'Leo', 'Foster', '989-555-0104', 'leo.foster@example.com', '104 Sample Lane', 'Midland', 'MI', '48640'),
    (5, 'Nina', 'Patel', '989-555-0105', 'nina.patel@example.com', '105 Sample Lane', 'Freeland', 'MI', '48623'),
    (6, 'Evan', 'Carter', '989-555-0106', 'evan.carter@example.com', NULL, 'Saginaw', 'MI', '48601'),
    (7, 'Ruby', 'Hayes', '989-555-0107', 'ruby.hayes@example.com', '107 Sample Lane', 'Bridgeport', 'MI', '48722'),
    (8, 'Miles', 'Bennett', '989-555-0108', 'miles.bennett@example.com', '108 Sample Lane', 'Hemlock', 'MI', '48626'),
    (9, 'Isla', 'Morgan', '989-555-0109', NULL, '109 Sample Lane', 'Frankenmuth', 'MI', '48734'),
    (10, 'Theo', 'Parker', '989-555-0110', 'theo.parker@example.com', '110 Sample Lane', 'Saginaw', 'MI', '48603');
INSERT INTO devices (device_id, customer_id, device_type, brand, model, serial_number) VALUES
    (1, 1, 'Laptop', 'Lenovo', 'ThinkPad T480', 'DEMO-LT-001'),
    (2, 2, 'Phone', 'Apple', 'iPhone 12', 'DEMO-PH-002'),
    (3, 3, 'Desktop', 'Dell', 'OptiPlex 7060', 'DEMO-PC-003'),
    (4, 4, 'Phone', 'Apple', 'iPhone 13', 'DEMO-PH-004'),
    (5, 5, 'Phone', 'Samsung', 'Galaxy S21', 'DEMO-PH-005'),
    (6, 6, 'Laptop', 'HP', 'ProBook 450 G8', 'DEMO-LT-006'),
    (7, 7, 'Console', 'Sony', 'PlayStation 4', 'DEMO-CO-007'),
    (8, 8, 'Desktop', 'Custom', 'Gaming PC', NULL),
    (9, 9, 'Laptop', 'Dell', 'Latitude 5420', 'DEMO-LT-009'),
    (10, 10, 'Tablet', 'Samsung', 'Galaxy Tab S7', 'DEMO-TB-010'),
    (11, 2, 'Laptop', 'Acer', 'Aspire 5', 'DEMO-LT-011'),
    (12, 5, 'Desktop', 'Lenovo', 'ThinkCentre M720', 'DEMO-PC-012');
INSERT INTO employees (
    employee_id, first_name, last_name, phone, work_email, job_title, responsibilities, hire_date, is_active
) VALUES
    (1, 'Jordan', 'Ellis', '989-555-0121', 'jordan.ellis@example.com', 'Technician', 'Computer hardware and upgrades', '2022-03-14', 1),
    (2, 'Avery', 'Kim', '989-555-0122', 'avery.kim@example.com', 'Technician', 'Phone batteries and charging repairs', '2022-08-22', 1),
    (3, 'Sam', 'Rivera', '989-555-0123', 'sam.rivera@example.com', 'Technician', 'Phone screens and diagnostics', '2023-01-09', 1),
    (4, 'Robin', 'Clarke', '989-555-0124', 'robin.clarke@example.com', 'Technician', 'Operating systems and storage', '2023-09-18', 1),
    (5, 'Casey', 'Ross', '989-555-0125', 'casey.ross@example.com', 'Technician', 'Consoles and tablets', '2024-02-12', 1),
    (6, 'Taylor', 'Wells', '989-555-0126', 'taylor.wells@example.com', 'Technician', 'Laptop diagnostics and upgrades', '2026-11-23', 1),
    (7, 'Jamie', 'Shaw', '989-555-0127', 'jamie.shaw@example.com', 'Service Advisor', 'Repair intake and customer updates', '2024-05-06', 1),
    (8, 'Dana', 'Blake', '989-555-0128', 'dana.blake@example.com', 'Inventory Clerk', 'Stock counts and supplier orders', '2025-01-13', 1),
    (9, 'Reese', 'Young', '989-555-0129', 'reese.young@example.com', 'Shop Manager', 'Repair scheduling and billing', '2022-01-10', 1),
    (10, 'Drew', 'Stone', '989-555-0130', 'drew.stone@example.com', 'Technician', 'Desktop diagnostics', '2023-06-05', 0);
INSERT INTO repair_tickets (
    ticket_id, device_id, assigned_employee_id, reported_problem, repair_notes, status,
    opened_at, estimated_completion_at, completed_at, labor_charge, is_paid
) VALUES
    (1, 1, 1, 'Fan rattles when the laptop warms up', 'Replaced the fan and applied fresh thermal paste', 'Completed', '2026-09-03 10:00:00', '2026-09-05 17:00:00', '2026-09-04 13:30:00', 45.00, 1),
    (2, 2, 2, 'Battery drains in a few hours', 'Replaced the battery and tested charging', 'Completed', '2026-09-09 11:00:00', '2026-09-11 17:00:00', '2026-09-12 12:00:00', 45.00, 1),
    (3, 3, 1, 'Desktop starts slowly and freezes with several programs open', 'Installed an SSD and a 16 GB memory module', 'Completed', '2026-09-21 09:30:00', '2026-09-24 17:00:00', '2026-09-22 15:00:00', 75.00, 0),
    (4, 4, 3, 'Screen cracked after a drop', 'Installed a replacement screen and tested touch input', 'Completed', '2026-10-01 12:00:00', '2026-10-03 17:00:00', '2026-10-02 12:45:00', 60.00, 1),
    (5, 5, 2, 'Phone only charges when the cable is held at an angle', 'Replaced the charging port and tested several cables', 'Completed', '2026-10-08 10:15:00', '2026-10-10 17:00:00', '2026-10-09 16:10:00', 55.00, 0),
    (6, 6, 4, 'Windows stops at the recovery screen', 'Backed up user files and reinstalled Windows', 'Completed', '2026-10-15 13:00:00', '2026-10-18 17:00:00', '2026-10-17 15:00:00', 60.00, 1),
    (7, 7, 5, 'Console overheats during games', 'Cleaned the cooling system and replaced the thermal paste', 'Completed', '2026-10-29 14:00:00', '2026-11-02 17:00:00', '2026-11-02 11:30:00', 70.00, 1),
    (8, 8, 1, 'Gaming PC shuts down and fails memory tests', 'Replaced the power supply and installed two memory modules', 'Completed', '2026-11-05 09:00:00', '2026-11-08 17:00:00', '2026-11-07 14:20:00', 85.00, 1),
    (9, 9, 4, 'Laptop reports no boot drive', 'Installed a new 1 TB SSD and restored the operating system', 'Completed', '2026-11-12 11:15:00', '2026-11-15 17:00:00', '2026-11-14 10:40:00', 70.00, 0),
    (10, 10, 5, 'Tablet is stuck on the startup logo after an update', 'Reinstalled the firmware and tested startup', 'Completed', '2026-11-20 15:00:00', '2026-11-23 17:00:00', '2026-11-21 13:00:00', 45.00, 0),
    (11, 11, 6, 'Laptop takes several minutes to start', 'Installed a 1 TB SSD and began transferring files', 'In Progress', '2026-12-02 10:30:00', '2026-12-08 17:00:00', NULL, 50.00, 0),
    (12, 12, 1, 'Desktop storage drive reports errors', 'Confirmed drive failure and ordered a drive and mounting bracket', 'Waiting for Parts', '2026-12-04 09:45:00', '2026-12-09 17:00:00', NULL, 55.00, 0),
    (13, 2, NULL, 'Camera app freezes when opened', NULL, 'Open', '2026-12-08 12:10:00', '2026-12-15 17:00:00', NULL, 0.00, 0),
    (14, 1, NULL, 'Laptop disconnects from Wi-Fi', NULL, 'Open', '2026-12-10 14:20:00', NULL, NULL, 0.00, 0);
INSERT INTO device_images (device_image_id, device_id, image_url, caption, uploaded_at) VALUES
    (1, 1, 'https://example.com/repair-buddy/devices/thinkpad-top.jpg', 'Laptop at intake', '2026-09-03 10:05:00'),
    (2, 1, 'https://example.com/repair-buddy/devices/thinkpad-fan.jpg', 'Cooling fan before replacement', '2026-09-04 11:00:00'),
    (3, 2, 'https://example.com/repair-buddy/devices/iphone12.jpg', 'Phone at intake', '2026-09-09 11:10:00'),
    (4, 3, 'https://example.com/repair-buddy/devices/optiplex.jpg', 'Desktop case and service tag', '2026-09-21 09:40:00'),
    (5, 4, 'https://example.com/repair-buddy/devices/iphone13-screen.jpg', 'Cracked front glass', '2026-10-01 12:05:00'),
    (6, 5, 'https://example.com/repair-buddy/devices/galaxy-s21-port.jpg', 'Charging port at intake', '2026-10-08 10:25:00'),
    (7, 6, 'https://example.com/repair-buddy/devices/probook.jpg', 'Recovery screen', '2026-10-15 13:10:00'),
    (8, 7, 'https://example.com/repair-buddy/devices/ps4.jpg', 'Console exterior', '2026-10-29 14:15:00'),
    (9, 8, 'https://example.com/repair-buddy/devices/gaming-pc.jpg', 'Desktop interior', '2026-11-05 09:20:00'),
    (10, 9, 'https://example.com/repair-buddy/devices/latitude.jpg', 'Boot drive error', '2026-11-12 11:25:00');
INSERT INTO inventory_items (inventory_item_id, sku, item_name, stock_quantity, retail_price, supplier_name) VALUES
    (1, 'SSD-500', '500 GB SATA SSD', 10, 59.99, 'Midstate Computer Supply'),
    (2, 'RAM-16-DDR4', '16 GB DDR4 Desktop Memory', 13, 44.99, 'Midstate Computer Supply'),
    (3, 'BAT-IP12', 'iPhone 12 Battery', 7, 39.99, 'Lakeside Mobile Parts'),
    (4, 'SCR-IP13', 'iPhone 13 Screen Assembly', 2, 94.99, 'Lakeside Mobile Parts'),
    (5, 'USB-S21', 'Galaxy S21 Charging Port', 0, 24.99, 'Lakeside Mobile Parts'),
    (6, 'FAN-T480', 'ThinkPad T480 Cooling Fan', 3, 26.99, 'Midstate Computer Supply'),
    (7, 'PASTE-4G', 'Thermal Paste 4 g', 16, 5.99, 'Great Lakes Electronics'),
    (8, 'HDMI-6FT', 'Six-Foot HDMI Cable', 22, 9.99, 'Great Lakes Electronics'),
    (9, 'PSU-550', '550 W Power Supply', 4, 69.99, 'Great Lakes Electronics'),
    (10, 'SSD-1TB', '1 TB NVMe SSD', 5, 84.99, 'Midstate Computer Supply');
INSERT INTO repair_ticket_items (ticket_id, inventory_item_id, quantity, unit_price) VALUES
    (1, 6, 1, 24.95),
    (1, 7, 1, 5.00),
    (2, 3, 1, 38.50),
    (3, 1, 1, 59.99),
    (3, 2, 1, 41.00),
    (4, 4, 1, 89.00),
    (5, 5, 1, 24.50),
    (7, 7, 1, 4.00),
    (8, 2, 2, 39.50),
    (8, 9, 1, 69.00),
    (9, 10, 1, 79.00),
    (11, 10, 1, 82.00);
INSERT INTO inventory_images (inventory_image_id, inventory_item_id, image_url, caption, uploaded_at) VALUES
    (1, 1, 'https://example.com/repair-buddy/parts/ssd-500-front.jpg', 'Front of the SATA SSD', '2026-08-24 09:00:00'),
    (2, 1, 'https://example.com/repair-buddy/parts/ssd-500-ports.jpg', 'SATA connectors', '2026-08-24 09:05:00'),
    (3, 2, 'https://example.com/repair-buddy/parts/ram-16.jpg', 'DDR4 memory module', '2026-08-24 09:10:00'),
    (4, 3, 'https://example.com/repair-buddy/parts/iphone12-battery.jpg', 'Replacement battery', '2026-08-25 10:00:00'),
    (5, 4, 'https://example.com/repair-buddy/parts/iphone13-screen.jpg', 'Screen assembly', '2026-08-25 10:10:00'),
    (6, 5, 'https://example.com/repair-buddy/parts/s21-port.jpg', 'USB-C charging port board', '2026-08-25 10:20:00'),
    (7, 6, 'https://example.com/repair-buddy/parts/t480-fan.jpg', 'Cooling fan connector', '2026-08-26 11:00:00'),
    (8, 7, 'https://example.com/repair-buddy/parts/thermal-paste.jpg', 'Thermal paste tube', '2026-08-26 11:10:00'),
    (9, 8, 'https://example.com/repair-buddy/parts/hdmi-cable.jpg', 'HDMI cable and connectors', '2026-08-26 11:20:00'),
    (10, 9, 'https://example.com/repair-buddy/parts/power-supply.jpg', 'Power supply label and cables', '2026-08-26 11:30:00');
COMMIT;
