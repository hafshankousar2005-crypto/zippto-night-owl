-- Q1: delivered orders after cleaning
SELECT COUNT(*) AS delivered_orders FROM fact;
-- Q2: net GMV by city since launch
SELECT city, ROUND(SUM(gmv)-SUM(refund),2) AS net_gmv FROM fact WHERE post GROUP BY city ORDER BY net_gmv DESC;
-- Q3: night share of orders since launch
SELECT ROUND(100.0*AVG(period='night'),2) AS night_share_pct FROM fact WHERE post;
-- Q4: AOV night vs day since launch
SELECT period, ROUND(AVG(gmv),2) AS aov FROM fact WHERE post GROUP BY period;
-- Q5: on-time % night vs day since launch
SELECT period, ROUND(100.0*AVG(delivered_minutes<=promised_minutes),2) AS on_time_pct FROM fact WHERE post AND delivered_minutes IS NOT NULL GROUP BY period;
-- Q6: contribution margin per order since launch
SELECT period, ROUND((SUM(net_rev-rider-packaging) - CASE period WHEN 'night' THEN (SELECT SUM(cost) FROM night_store_cost) ELSE 0 END)/COUNT(*),2) AS cm_per_order
FROM fact WHERE post GROUP BY period;
-- Q7: night CM per order by city (most negative first)
SELECT f.city, ROUND((SUM(net_rev-rider-packaging)-c.cost)/COUNT(*),2) AS cm_per_night_order, COUNT(*) AS night_orders
FROM fact f JOIN night_store_cost c USING(city) WHERE post AND period='night' GROUP BY f.city ORDER BY 2;
-- Q8: night repeat rate
SELECT ROUND(100.0*AVG(n>=2),2) AS repeat_pct, COUNT(*) AS night_customers FROM
 (SELECT customer_id, COUNT(*) n FROM fact WHERE post AND period='night' GROUP BY 1);
-- Q9: refund rate (% of GMV) since launch
SELECT period, ROUND(100.0*SUM(refund)/SUM(gmv),2) AS refund_rate_pct FROM fact WHERE post GROUP BY period;
-- Q10: duplicate rows removed
SELECT COUNT(*)-COUNT(DISTINCT order_id) AS duplicate_rows FROM orders_raw;
-- Q11: raw rows stamped in UTC
SELECT COUNT(*) AS utc_rows FROM orders_raw WHERE created_at LIKE '%Z';
-- Q12: night orders per assigned user since launch, by group
WITH x AS (SELECT a.experiment_group g, COUNT(DISTINCT a.customer_id) users, COUNT(f.order_id) night_orders
  FROM assignment a LEFT JOIN fact f ON f.customer_id=a.customer_id AND f.post AND f.period='night' GROUP BY 1)
SELECT g, users, night_orders, ROUND(1.0*night_orders/users,4) AS per_user,
 ROUND(100.0*((1.0*night_orders/users)/(SELECT 1.0*night_orders/users FROM x WHERE g='control')-1),2) AS lift_pct FROM x;
