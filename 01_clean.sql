-- Raw tables: orders_raw, customers, stores, assignment, rider_cost (loaded by run.py)
-- app timestamps are naive IST; legacy_pos timestamps end in 'Z' (UTC) -> shift +5:30
DROP VIEW IF EXISTS orders_std;
CREATE VIEW orders_std AS
SELECT order_id, customer_id, store_id,
  CASE LOWER(TRIM(city))
    WHEN 'bengaluru' THEN 'Bengaluru' WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru'
    WHEN 'mumbai' THEN 'Mumbai' WHEN 'bombay' THEN 'Mumbai'
    WHEN 'gurugram' THEN 'Gurugram' WHEN 'gurgaon' THEN 'Gurugram'
    WHEN 'hyderabad' THEN 'Hyderabad' WHEN 'hyd' THEN 'Hyderabad' END AS city,
  CASE WHEN created_at LIKE '%Z' THEN datetime(created_at,'+330 minutes') ELSE datetime(created_at) END AS ts_ist,
  status, gmv, discount, delivery_fee, promo_code, promised_minutes, delivered_minutes, is_test
FROM orders_raw;

-- one row per order_id (duplicates are re-sent copies of the same order)
DROP TABLE IF EXISTS dedup;
CREATE TABLE dedup AS
SELECT * FROM (SELECT *, ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY ts_ist) rn FROM orders_std) WHERE rn=1;

DROP TABLE IF EXISTS orders;
CREATE TABLE orders AS
SELECT *, CASE WHEN CAST(strftime('%H',ts_ist) AS INT) < 4 THEN 'night' ELSE 'day' END AS period,
       CAST(strftime('%H',ts_ist) AS INT) AS hr,
       ts_ist >= '2026-09-28 00:00:00' AS post
FROM dedup WHERE status='DELIVERED' AND is_test=0;
CREATE INDEX ix_o ON orders(order_id);

-- refunds take the period / city of the ORIGINAL order
DROP TABLE IF EXISTS refunds;
CREATE TABLE refunds AS
SELECT o.order_id, -r.gmv AS refund FROM dedup r JOIN orders o ON o.order_id = REPLACE(r.order_id,'-R','')
WHERE r.status='REFUNDED' AND r.is_test=0;

DROP TABLE IF EXISTS fact;
CREATE TABLE fact AS
SELECT o.*, COALESCE(f.refund,0) AS refund,
  0.22*(o.gmv-o.discount)+o.delivery_fee AS net_rev, rc.rider_cost_per_order AS rider, 7.0 AS packaging
FROM orders o
LEFT JOIN (SELECT order_id, SUM(refund) refund FROM refunds GROUP BY 1) f USING(order_id)
JOIN rider_cost rc ON rc.hour=o.hr;

DROP TABLE IF EXISTS night_store_cost;
CREATE TABLE night_store_cost AS
WITH n AS (SELECT CAST(julianday((SELECT date(MAX(ts_ist)) FROM orders)) - julianday('2026-09-28') AS INT)+1 AS nights)
SELECT city, COUNT(*) AS stores, nights, COUNT(*)*nights*2300.0 AS cost
FROM stores, n WHERE night_enabled=1 GROUP BY city, nights;
