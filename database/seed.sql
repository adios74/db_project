BEGIN;
SET LOCAL search_path = furniture, public;

INSERT INTO categories (name) VALUES ('Стулья'), ('Столы'), ('Диваны'), ('Кресла');
INSERT INTO suppliers (name, tax_id) VALUES
('Фабрика Север', '7701000001'), ('Мебелькомплект', '5001000002'),
('Дом и дерево', '7101000003');

INSERT INTO customers (full_name, phone)
SELECT (ARRAY['Александр','Мария','Иван','Софья','Денис','Анна','Павел','Елена'])[(n-1)%8+1]
    || ' ' || (ARRAY['Волков','Смирнов','Кузнецов','Попов','Лебедев'])[(n-1)/8%5+1],
    '+7900000' || lpad(n::text, 4, '0')
FROM generate_series(1, 100) AS g(n);

INSERT INTO products (category_id, sku, name, price)
SELECT 1 + (n - 1) % 5,
       'MEB-' || lpad(n::text, 3, '0'),
       (ARRAY['Стул', 'Стол', 'Диван'])[(n - 1) % 5 + 1]
          || ' «' || (ARRAY['Лён', 'Норд', 'Вега', 'Лофт', 'Сити', 'Кедр', 'Дубрава', 'Ритм'])[(n - 1) / 5 + 1] || '»',
       (ARRAY[4700, 12900, 37900])[(n - 1) % 5 + 1] + 175 * (n % 12)
FROM generate_series(1, 40) AS g(n)
WHERE (n - 1) % 5 < 3
ORDER BY n;

INSERT INTO products (category_id, sku, name, price)
SELECT category_id, 'CHAIR-CLOUD', 'Кресло «Облако»', 22900
FROM categories
WHERE name = 'Кресла';

INSERT INTO supplies (supplier_id, product_id, document_no, quantity, unit_cost, received_at)
SELECT 1+product_id%3, product_id, 'НАК-СТАРТ', 50+product_id%7, round(price*0.65, 2), '2026-02-01 09:00+03'
FROM products;

DO $$
DECLARE
    n integer;
    order_ref bigint;
    t timestamptz;
    product_ids integer[];
    product_count integer;
BEGIN
    SELECT array_agg(product_id ORDER BY product_id)
    INTO product_ids
    FROM products;

    product_count := cardinality(product_ids);
    FOR n IN 1..360 LOOP
        t := TIMESTAMPTZ '2026-02-05 09:00+03' + n * interval '18 hours';
        IF n%9 = 0 THEN
            PERFORM receive_supply(1+n%3, product_id, 'НАК-' || n, 10, round(price*0.65, 2), t)
            FROM products WHERE product_id = product_ids[1 + n % product_count];
        END IF;
        IF n = 181 THEN
            UPDATE products SET price = price + 700 WHERE product_id % 4 = 0;
        END IF;

        order_ref := place_order(1+n%100, jsonb_build_array(
            jsonb_build_object('product_id', product_ids[1 + (n * 13) % product_count], 'quantity', 1+n%2),
            jsonb_build_object('product_id', product_ids[1 + (n * 13 + 17) % product_count], 'quantity', 1)
        ), CASE WHEN n%3 = 0 THEN 'улица Центральная, ' || (1+n%120) END, t);

        IF n%10 = 0 THEN
            PERFORM finish_order(order_ref, true, t + interval '1 hour');
        ELSIF n < 340 OR n%2 = 0 THEN
            PERFORM finish_order(order_ref, false, t + interval '1 day');
        END IF;
    END LOOP;
END;
$$;

INSERT INTO products (category_id, sku, name, price) VALUES (1, 'DEMO-LAST', 'Стул «Пробный»', 5000);
SELECT receive_supply(1, product_id, 'НАК-ДЕМО', 1, 3400, '2026-02-01 09:00+03')
FROM products WHERE sku = 'DEMO-LAST';

COMMIT;
