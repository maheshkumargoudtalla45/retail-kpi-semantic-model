-- KPI queries for the retail star schema (SQLite dialect).
-- Portfolio project — synthetic data only. Not employer data.
-- Each query is preceded by a "-- name: <kpi_name>" marker that
-- build_model.py uses to split and run them individually.

-- name: total_sales_and_orders
SELECT
    ROUND(SUM(gross_sales), 2)                       AS total_sales,
    COUNT(DISTINCT order_id)                         AS total_orders,
    SUM(quantity)                                    AS units_sold,
    ROUND(SUM(gross_sales) / COUNT(DISTINCT order_id), 2) AS avg_order_value,
    ROUND(SUM(gross_sales - cost_amount), 2)         AS gross_profit,
    ROUND(100.0 * SUM(gross_sales - cost_amount) / SUM(gross_sales), 2) AS gross_margin_pct,
    ROUND(SUM(discount_amount), 2)                   AS total_discounts
FROM fact_sales;

-- name: monthly_sales_trend
SELECT
    d.year_month,
    ROUND(SUM(f.gross_sales), 2)                     AS sales,
    COUNT(DISTINCT f.order_id)                       AS orders,
    ROUND(SUM(f.gross_sales) / COUNT(DISTINCT f.order_id), 2) AS avg_order_value
FROM fact_sales f
JOIN dim_date d ON d.date_key = f.date_key
GROUP BY d.year_month
ORDER BY d.year_month;

-- name: sales_by_category
SELECT
    p.category,
    ROUND(SUM(f.gross_sales), 2)                     AS sales,
    SUM(f.quantity)                                  AS units,
    ROUND(100.0 * SUM(f.gross_sales) / (SELECT SUM(gross_sales) FROM fact_sales), 2) AS sales_share_pct,
    ROUND(100.0 * SUM(f.gross_sales - f.cost_amount) / SUM(f.gross_sales), 2) AS gross_margin_pct
FROM fact_sales f
JOIN dim_product p ON p.product_id = f.product_id
GROUP BY p.category
ORDER BY sales DESC;

-- name: sales_by_region_and_format
SELECT
    s.region,
    s.store_format,
    ROUND(SUM(f.gross_sales), 2)                     AS sales,
    COUNT(DISTINCT f.order_id)                       AS orders,
    ROUND(SUM(f.gross_sales) / COUNT(DISTINCT f.order_id), 2) AS avg_order_value
FROM fact_sales f
JOIN dim_store s ON s.store_id = f.store_id
GROUP BY s.region, s.store_format
ORDER BY sales DESC;

-- name: sales_by_channel
SELECT
    channel,
    ROUND(SUM(gross_sales), 2)                       AS sales,
    COUNT(DISTINCT order_id)                         AS orders,
    ROUND(SUM(gross_sales) / COUNT(DISTINCT order_id), 2) AS avg_order_value,
    ROUND(100.0 * SUM(gross_sales) / (SELECT SUM(gross_sales) FROM fact_sales), 2) AS sales_share_pct
FROM fact_sales
GROUP BY channel
ORDER BY sales DESC;

-- name: yoy_by_year
SELECT
    d.year,
    ROUND(SUM(f.gross_sales), 2)                     AS sales,
    COUNT(DISTINCT f.order_id)                       AS orders,
    ROUND(SUM(f.gross_sales) / COUNT(DISTINCT f.order_id), 2) AS avg_order_value
FROM fact_sales f
JOIN dim_date d ON d.date_key = f.date_key
GROUP BY d.year
ORDER BY d.year;

-- name: repeat_customer_rate
WITH customer_orders AS (
    SELECT customer_id, COUNT(DISTINCT order_id) AS order_count
    FROM fact_sales
    GROUP BY customer_id
)
SELECT
    COUNT(*)                                         AS customers_with_orders,
    SUM(CASE WHEN order_count >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
    ROUND(100.0 * SUM(CASE WHEN order_count >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS repeat_customer_rate_pct,
    ROUND(AVG(order_count), 2)                       AS avg_orders_per_customer
FROM customer_orders;

-- name: promo_vs_non_promo
SELECT
    CASE WHEN discount_pct > 0 THEN 'Promo' ELSE 'Non-promo' END AS promo_flag,
    COUNT(*)                                         AS line_items,
    ROUND(SUM(gross_sales), 2)                       AS sales,
    ROUND(AVG(quantity), 2)                          AS avg_quantity_per_line,
    ROUND(100.0 * SUM(gross_sales - cost_amount) / SUM(gross_sales), 2) AS gross_margin_pct
FROM fact_sales
GROUP BY promo_flag
ORDER BY sales DESC;

-- name: top_products
SELECT
    p.product_name,
    p.category,
    ROUND(SUM(f.gross_sales), 2)                     AS sales,
    SUM(f.quantity)                                  AS units
FROM fact_sales f
JOIN dim_product p ON p.product_id = f.product_id
GROUP BY p.product_name, p.category
ORDER BY sales DESC
LIMIT 10;
