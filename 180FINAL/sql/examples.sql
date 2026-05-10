-- These are example queries you can run from PowerShell to show “regular SQL”.
-- They work against the default SQLite database: instance/app.db

-- List products
SELECT id, title, warranty_months, created_at
FROM products
ORDER BY id
LIMIT 10;

-- Show listings with vendor username + product title
SELECT
  l.id AS listing_id,
  p.title AS product_title,
  u.username AS vendor,
  l.price,
  l.is_active
FROM listings l
JOIN products p ON p.id = l.product_id
JOIN users u ON u.id = l.vendor_id
ORDER BY l.id
LIMIT 10;

-- Listing variants (color/size/inventory) for a listing
SELECT id, listing_id, color, size, inventory
FROM listing_variants
WHERE listing_id = 1
ORDER BY id;

-- Orders with customer + vendor
SELECT
  o.id,
  o.status,
  c.username AS customer,
  v.username AS vendor,
  o.total,
  o.created_at
FROM orders o
JOIN users c ON c.id = o.customer_id
JOIN users v ON v.id = o.vendor_id
ORDER BY o.created_at DESC
LIMIT 10;

-- Complaints (returns)
SELECT id, status, reason, created_at
FROM complaints
ORDER BY created_at DESC
LIMIT 10;

-- If you reset your DB (delete instance/app.db and re-run the app),
-- complaints will also have title + demand:
-- SELECT id, status, title, demand, reason, created_at FROM complaints;

-- Chat threads and last updated time
SELECT id, kind, customer_id, vendor_id, updated_at
FROM chat_threads
ORDER BY updated_at DESC
LIMIT 10;
