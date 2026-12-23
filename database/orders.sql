CREATE OR REPLACE FUNCTION delivery_fee() RETURNS numeric
LANGUAGE sql IMMUTABLE AS $$ SELECT 1490.00::numeric $$;

CREATE OR REPLACE FUNCTION place_order(
    p_customer integer, p_items jsonb, p_address text DEFAULT NULL,
    p_at timestamptz DEFAULT statement_timestamp()
) RETURNS bigint LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, furniture, pg_temp AS $$
DECLARE
    new_id bigint;
BEGIN
    IF jsonb_typeof(p_items) IS DISTINCT FROM 'array' OR jsonb_array_length(p_items) = 0 THEN
        RAISE EXCEPTION 'Заказ должен содержать хотя бы один товар';
    END IF;

    INSERT INTO customer_orders (customer_id, created_at)
    VALUES (p_customer, p_at) RETURNING order_id INTO new_id;

    INSERT INTO order_items (order_id, product_id, quantity)
    SELECT new_id, product_id, quantity
    FROM jsonb_to_recordset(p_items) AS item(product_id integer, quantity integer)
    ORDER BY product_id;

    IF p_address IS NOT NULL THEN
        INSERT INTO order_deliveries (order_id, address, fee) VALUES (new_id, p_address, delivery_fee());
    END IF;
    RETURN new_id;
END;
$$;

CREATE OR REPLACE FUNCTION finish_order(
    p_order bigint, p_cancel boolean DEFAULT false, p_at timestamptz DEFAULT clock_timestamp()
) RETURNS void LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, furniture, pg_temp AS $$
DECLARE
    item record;
BEGIN
    IF p_cancel IS NULL THEN
        RAISE EXCEPTION 'Укажите завершение или отмену заказа';
    END IF;

    UPDATE customer_orders
    SET status = CASE WHEN p_cancel THEN 'cancelled' ELSE 'completed' END, closed_at = p_at
    WHERE order_id = p_order AND status = 'open';
    IF NOT FOUND THEN
        IF NOT EXISTS (SELECT FROM customer_orders WHERE order_id = p_order) THEN
            RAISE EXCEPTION 'Заказ не найден' USING ERRCODE = 'P0002';
        END IF;
        RAISE EXCEPTION 'Заказ уже закрыт';
    END IF;

    IF p_cancel THEN
        FOR item IN SELECT product_id, quantity FROM order_items WHERE order_id = p_order ORDER BY product_id
        LOOP
            UPDATE products SET available_qty = available_qty + item.quantity
            WHERE product_id = item.product_id;
        END LOOP;
    END IF;
END;
$$;

