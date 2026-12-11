USE praxadon_repair_buddy;

-- 1. Which customers live in Saginaw or Bay City?
SELECT customer_id, first_name, last_name, city
FROM customers
WHERE city IN ('Saginaw', 'Bay City')
ORDER BY city, customer_id;

-- 2. Which unfinished repair tickets were due before December 11, 2026?
SELECT ticket_id, status, estimated_completion_at
FROM repair_tickets
WHERE completed_at IS NULL
  AND estimated_completion_at < '2026-12-11 00:00:00'
ORDER BY estimated_completion_at, ticket_id;

-- 3. Which employees are active technicians?
SELECT employee_id, first_name, last_name
FROM employees
WHERE job_title = 'Technician' AND is_active = 1
ORDER BY employee_id;

-- 4. Which devices belong to customer 2?
SELECT device_id, device_type, brand, model
FROM devices
WHERE customer_id = 2
ORDER BY device_id;

-- 5. Which five inventory items have the highest retail prices?
SELECT inventory_item_id, item_name, retail_price
FROM inventory_items
ORDER BY retail_price DESC, inventory_item_id
LIMIT 5;

-- 6. Which inventory items have fewer than five units in stock, and who supplies them?
SELECT inventory_item_id, item_name, stock_quantity, supplier_name
FROM inventory_items
WHERE stock_quantity < 5
ORDER BY stock_quantity, inventory_item_id;

-- 7. Which completed repairs are unpaid, and what is the labor charge for each?
SELECT ticket_id, labor_charge
FROM repair_tickets
WHERE status = 'Completed' AND is_paid = 0
ORDER BY ticket_id;

-- 8. What is the average labor charge for each repair status?
SELECT status, AVG(labor_charge) AS average_labor_charge
FROM repair_tickets
GROUP BY status
ORDER BY status;

-- 9. Which devices have no photos on file?
SELECT d.device_id, d.brand, d.model
FROM devices AS d
LEFT JOIN device_images AS i ON i.device_id = d.device_id
WHERE i.device_image_id IS NULL
ORDER BY d.device_id;

-- 10. How many repair tickets were opened in December 2026?
SELECT COUNT(*) AS tickets_opened
FROM repair_tickets
WHERE opened_at >= '2026-12-01 00:00:00'
  AND opened_at < '2027-01-01 00:00:00';
