CREATE INDEX orders_customer_recent_idx ON customer_orders (customer_id, created_at DESC, order_id DESC);
CREATE INDEX orders_open_queue_idx ON customer_orders (created_at, order_id) WHERE status = 'open';
CREATE INDEX supplies_supplier_recent_idx ON supplies (supplier_id, received_at DESC, supply_id DESC);
