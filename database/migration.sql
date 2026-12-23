BEGIN;
ALTER TABLE furniture.products
    ADD COLUMN reorder_point integer NOT NULL DEFAULT 5 CHECK (reorder_point >= 0);

SET LOCAL search_path = furniture, public;

CREATE VIEW v_available_stock AS
SELECT p.product_id, p.sku, p.name, c.name AS category, p.available_qty, p.reorder_point
FROM products AS p JOIN categories AS c USING (category_id)
WHERE p.active;

CREATE VIEW v_order_totals AS
SELECT o.order_id, o.customer_id, o.status, o.created_at,
       sum(i.quantity * i.unit_price) AS merchandise_total, coalesce(d.fee, 0) AS delivery_fee,
       sum(i.quantity * i.unit_price) + coalesce(d.fee, 0) AS payable_total
FROM customer_orders AS o JOIN order_items AS i USING (order_id)
LEFT JOIN order_deliveries AS d USING (order_id)
GROUP BY o.order_id, d.fee;

CREATE MATERIALIZED VIEW mv_monthly_sales AS
SELECT date_trunc('month', o.closed_at AT TIME ZONE 'Europe/Moscow')::date AS sales_month,
       i.product_id, sum(i.quantity) AS units_sold, sum(i.quantity * i.unit_price) AS sales_amount
FROM customer_orders AS o JOIN order_items AS i USING (order_id)
WHERE o.status = 'completed'
GROUP BY 1, i.product_id;

CREATE UNIQUE INDEX monthly_sales_key ON mv_monthly_sales (sales_month, product_id);

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'furniture_operator') THEN
        CREATE ROLE furniture_operator NOLOGIN;
    END IF;
END;
$$;

REVOKE ALL ON SCHEMA furniture FROM PUBLIC;
REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA furniture FROM PUBLIC;
GRANT USAGE ON SCHEMA furniture TO furniture_operator;
GRANT SELECT ON ALL TABLES IN SCHEMA furniture TO furniture_operator;
GRANT INSERT (full_name, phone), UPDATE (full_name, phone), DELETE ON furniture.customers TO furniture_operator;
GRANT UPDATE (category_id, name, price, active, reorder_point) ON furniture.products TO furniture_operator;
GRANT EXECUTE ON FUNCTION
    furniture.place_order(integer, jsonb, text, timestamptz),
    furniture.finish_order(bigint, boolean, timestamptz),
    furniture.receive_supply(integer, integer, text, integer, numeric, timestamptz),
    furniture.import_products(jsonb)
TO furniture_operator;
COMMIT;
