SET search_path = furniture, public;

SELECT sku, name, category, available_qty, reorder_point FROM v_available_stock
WHERE available_qty <= reorder_point ORDER BY available_qty, sku;

SELECT order_id, status, merchandise_total, delivery_fee, payable_total FROM v_order_totals
WHERE customer_id = 7 ORDER BY created_at DESC, order_id DESC;

SELECT o.order_id, o.created_at, c.full_name,
       coalesce(d.address, 'Самовывоз') AS destination
FROM customer_orders AS o JOIN customers AS c USING (customer_id)
LEFT JOIN order_deliveries AS d USING (order_id)
WHERE o.status = 'open' ORDER BY o.created_at, o.order_id;

SELECT s.document_no, s.received_at, p.name, s.quantity, s.unit_cost
FROM supplies AS s JOIN products AS p USING (product_id)
WHERE s.supplier_id = 1 ORDER BY s.received_at DESC, s.supply_id DESC LIMIT 20;

SELECT p.sku, p.name FROM products AS p WHERE p.active AND NOT EXISTS (
    SELECT 1 FROM order_items AS i JOIN customer_orders AS o USING (order_id)
    WHERE i.product_id = p.product_id AND o.status = 'completed'
) ORDER BY p.sku;

SELECT name, units_received, purchase_cost FROM v_supplier_totals
ORDER BY units_received DESC, supplier_id;

SELECT * FROM v_monthly_trend ORDER BY sales_month;

SELECT * FROM v_top_products ORDER BY sales_month, place;
