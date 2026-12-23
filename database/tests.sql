\set ON_ERROR_STOP on
BEGIN;
SET LOCAL search_path = furniture, public;
SET LOCAL plpgsql.check_asserts = on;

DO $$
DECLARE
    demo_id integer;
    oid bigint;
    count_before bigint;
    qty_before integer;
BEGIN
    SELECT product_id INTO STRICT demo_id FROM products WHERE sku = 'DEMO-LAST';
    ASSERT (SELECT count(*) FROM information_schema.tables
            WHERE table_schema = 'furniture' AND table_type = 'BASE TABLE') = 8;
    ASSERT (SELECT count(*) FROM customer_orders) + (SELECT count(*) FROM order_items)
        + (SELECT count(*) FROM supplies) >= 1000;

    ASSERT (SELECT count(*) FROM import_products('[
        {"category_id":1,"sku":"TEST-OK","name":"Стул","price":1500},
        {"category_id":1,"sku":"TEST-BAD","name":"Стол","price":-1}
    ]') WHERE accepted) = 1;
    ASSERT NOT EXISTS (SELECT 1 FROM products WHERE sku = 'TEST-BAD');

    SELECT available_qty INTO STRICT qty_before FROM products WHERE product_id = 1;
    SELECT count(*) INTO count_before FROM customer_orders;
    BEGIN
        PERFORM place_order(1, jsonb_build_array(
            jsonb_build_object('product_id', 1, 'quantity', 1),
            jsonb_build_object('product_id', demo_id, 'quantity', 2)
        ));
        ASSERT false, 'Резерв сверх наличия';
    EXCEPTION WHEN SQLSTATE 'P2001' THEN NULL;
    END;
    ASSERT (SELECT count(*) FROM customer_orders) = count_before;
    ASSERT (SELECT available_qty FROM products WHERE product_id = 1) = qty_before;

    oid := place_order(1,
        jsonb_build_array(jsonb_build_object('product_id', demo_id, 'quantity', 1)),
        'Тестовая улица, 7');
    ASSERT (SELECT payable_total FROM v_order_totals WHERE order_id = oid) = 6490;
    ASSERT (SELECT available_qty FROM v_available_stock WHERE product_id = demo_id) = 0;
    UPDATE products SET price = 5900 WHERE product_id = demo_id;
    ASSERT (SELECT payable_total FROM v_order_totals WHERE order_id = oid) = 6490;
    PERFORM finish_order(oid);
    BEGIN
        PERFORM finish_order(oid, true);
        ASSERT false, 'Закрытый заказ отменили';
    EXCEPTION WHEN raise_exception THEN NULL;
    END;
    ASSERT (SELECT available_qty FROM products WHERE product_id = demo_id) = 0;

    ASSERT (SELECT sum(units_sold) FROM mv_monthly_sales WHERE product_id = demo_id) = 1;
    ASSERT (SELECT sum(sales_amount) FROM mv_monthly_sales WHERE product_id = demo_id) = 5000;

    PERFORM receive_supply(1, 1, 'ТЕСТ-ПРИЁМКА', 2, 3400);
    ASSERT (SELECT available_qty FROM products WHERE product_id = 1) = qty_before + 2;
    BEGIN
        PERFORM receive_supply(1, 1, 'ТЕСТ-ПРИЁМКА', 2, 3400);
        ASSERT false, 'Одну позицию накладной приняли дважды';
    EXCEPTION WHEN unique_violation THEN NULL;
    END;
    ASSERT (SELECT available_qty FROM products WHERE product_id = 1) = qty_before + 2;

    UPDATE products SET available_qty = 2147483647 WHERE product_id = 2;
    BEGIN
        PERFORM receive_supply(1, 2, 'ТЕСТ-ОТКАТ', 1, 3400);
        ASSERT false, 'Количество вышло за границу INTEGER';
    EXCEPTION WHEN numeric_value_out_of_range THEN NULL;
    END;
    ASSERT NOT EXISTS (SELECT 1 FROM supplies WHERE document_no = 'ТЕСТ-ОТКАТ');
END;
$$;

SET LOCAL ROLE furniture_operator;
DO $$
DECLARE
    cid integer;
    oid bigint;
BEGIN
    ASSERT NOT has_column_privilege('furniture.products', 'available_qty', 'UPDATE');
    ASSERT NOT has_table_privilege('furniture.customer_orders', 'INSERT');
    INSERT INTO suppliers (name, tax_id) VALUES ('Проверка прав', '9999999987') ON CONFLICT DO NOTHING;
    INSERT INTO customers (full_name, phone) VALUES ('Тест Покупатель', '+79009999998')
    RETURNING customer_id INTO cid;
    ASSERT (SELECT full_name FROM customers WHERE customer_id = cid) = 'Тест Покупатель';
    UPDATE customers SET full_name = 'Тест Обновлён' WHERE customer_id = cid;
    ASSERT (SELECT full_name FROM customers WHERE customer_id = cid) = 'Тест Обновлён';
    DELETE FROM customers WHERE customer_id = cid;
    ASSERT NOT EXISTS (SELECT 1 FROM customers WHERE customer_id = cid);
    oid := place_order(2, '[{"product_id":1,"quantity":1}]');
    PERFORM finish_order(oid, true);
    ASSERT (SELECT status FROM customer_orders WHERE order_id = oid) = 'cancelled';
END;
$$;

ROLLBACK;
SELECT 'Проверки БД завершились успешно' AS result;
\ir analytics_tests.sql
