\set ON_ERROR_STOP on
BEGIN;
SET LOCAL search_path = furniture, pg_catalog;
\ir orders.sql
REVOKE EXECUTE ON FUNCTION delivery_fee() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION delivery_fee() TO furniture_operator;
GRANT INSERT (name, tax_id), UPDATE (name, tax_id), DELETE ON suppliers TO furniture_operator;
GRANT INSERT (name), UPDATE (name), DELETE ON categories TO furniture_operator;
GRANT DELETE ON products TO furniture_operator;

CREATE OR REPLACE VIEW v_supplier_totals AS
SELECT s.supplier_id,s.name,sum(i.quantity) AS units_received,
       sum(i.quantity * i.unit_cost) AS purchase_cost
FROM suppliers s JOIN supplies i USING(supplier_id)
GROUP BY s.supplier_id HAVING sum(i.quantity) >= 100;
GRANT SELECT ON v_supplier_totals TO furniture_operator;

CREATE SCHEMA IF NOT EXISTS shop_api;
CREATE TABLE IF NOT EXISTS shop_api.order_requests (
    request_id uuid PRIMARY KEY,
    fingerprint text NOT NULL,
    order_id bigint UNIQUE REFERENCES furniture.customer_orders
);
GRANT USAGE ON SCHEMA shop_api TO furniture_operator;
GRANT SELECT, INSERT (request_id, fingerprint), UPDATE (order_id)
    ON shop_api.order_requests TO furniture_operator;

CREATE OR REPLACE FUNCTION update_sales() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, furniture, pg_temp AS $$
BEGIN
    REFRESH MATERIALIZED VIEW furniture.mv_monthly_sales;
    RETURN NULL;
END;
$$;
REVOKE EXECUTE ON FUNCTION update_sales() FROM PUBLIC;
DROP TRIGGER IF EXISTS sales_on_completion ON customer_orders;
CREATE TRIGGER sales_on_completion AFTER UPDATE OF status ON customer_orders
FOR EACH ROW WHEN (OLD.status IS DISTINCT FROM NEW.status AND
    (NEW.status = 'completed' OR OLD.status = 'completed'))
EXECUTE FUNCTION update_sales();
REFRESH MATERIALIZED VIEW mv_monthly_sales;
CREATE OR REPLACE VIEW v_monthly_trend AS
WITH monthly AS (
    SELECT sales_month, sum(sales_amount) AS revenue, sum(units_sold) AS units_sold
    FROM mv_monthly_sales GROUP BY sales_month
), trend AS (
    SELECT *, lag(revenue) OVER (ORDER BY sales_month) AS previous_revenue FROM monthly
)
SELECT *, round(100*(revenue-previous_revenue)/nullif(previous_revenue,0),2) AS growth_pct
FROM trend;

CREATE OR REPLACE VIEW v_top_products AS
WITH ranked AS (
    SELECT m.*, row_number() OVER (
        PARTITION BY sales_month ORDER BY units_sold DESC, sales_amount DESC, product_id
    ) AS place FROM mv_monthly_sales m
)
SELECT r.sales_month,r.place,p.sku,p.name,r.units_sold,r.sales_amount
FROM ranked r JOIN products p USING(product_id) WHERE r.place<=3;
GRANT SELECT ON v_monthly_trend, v_top_products TO furniture_operator;
COMMIT;
