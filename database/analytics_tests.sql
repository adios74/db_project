\set ON_ERROR_STOP on
BEGIN;
SET LOCAL search_path = furniture, pg_catalog;
SET LOCAL plpgsql.check_asserts = on;

DO $$
DECLARE
    sid integer;
    small_id integer;
    cid integer;
    cat integer;
    ids integer[] := '{}';
    pid integer;
    oid bigint;
    lines jsonb := '[]';
    amounts integer[] := ARRAY[4,2,2,1];
    t1 timestamptz := '2000-01-01 10:00+03';
    t2 timestamptz := '2000-02-01 10:00+03';
    sales record;
BEGIN
    ASSERT NOT EXISTS (SELECT FROM mv_monthly_sales
        WHERE sales_month IN ('2000-01-01','2000-02-01')), 'Для теста нужна свободная пара месяцев';
    INSERT INTO customers(full_name,phone) VALUES ('Контроль отчётов','+79009999991') RETURNING customer_id INTO cid;
    INSERT INTO categories(name) VALUES ('Контроль отчётов') RETURNING category_id INTO cat;
    INSERT INTO suppliers(name,tax_id) VALUES ('Контроль 100','9999999931') RETURNING supplier_id INTO sid;
    INSERT INTO suppliers(name,tax_id) VALUES ('Контроль 99','9999999932') RETURNING supplier_id INTO small_id;
    FOR n IN 1..4 LOOP
        INSERT INTO products(category_id,sku,name,price)
        VALUES (cat,'CHECK-R-'||n,'Образец '||n,n*100) RETURNING product_id INTO pid;
        ids := array_append(ids,pid);
        lines := lines || jsonb_build_array(jsonb_build_object('product_id',pid,'quantity',amounts[n]));
        PERFORM receive_supply(sid,pid,'R100',25,n*10,t1);
    END LOOP;
    PERFORM receive_supply(small_id,ids[1],'R99',99,10,t1);

    ASSERT EXISTS(SELECT FROM v_supplier_totals WHERE supplier_id=sid
                  AND units_received=100 AND purchase_cost=2500), 'Неверная сумма по поставщику';
    ASSERT NOT EXISTS(SELECT FROM v_supplier_totals WHERE supplier_id=small_id),
           'Поставщик с 99 единицами прошёл порог HAVING';

    oid := place_order(cid,jsonb_build_array(jsonb_build_object('product_id',ids[1],'quantity',10)),
                       'Тестовая улица',t1);
    PERFORM finish_order(oid,false,t1);
    oid := place_order(cid,lines,NULL,t2);
    PERFORM finish_order(oid,false,t2);
    oid := place_order(cid,lines,NULL,t2);
    PERFORM finish_order(oid,true,t2);
    PERFORM place_order(cid,lines,NULL,t2);
    REFRESH MATERIALIZED VIEW mv_monthly_sales;

    SELECT * INTO STRICT sales FROM v_monthly_trend WHERE sales_month='2000-02-01';
    ASSERT sales.previous_revenue=1000 AND sales.revenue=1800 AND
           sales.units_sold=9 AND sales.growth_pct=80.00, 'Ошибка месячной динамики';

    ASSERT (SELECT array_agg(sku ORDER BY place) FROM v_top_products
            WHERE sales_month='2000-02-01')=ARRAY['CHECK-R-1','CHECK-R-3','CHECK-R-2'],
           'Неверный порядок или число мест';
    ASSERT (SELECT array_agg(sales_amount ORDER BY place) FROM v_top_products
            WHERE sales_month='2000-02-01')=ARRAY[400,600,400]::numeric[], 'Неверная выручка лидеров';
END;
$$;
ROLLBACK;
SELECT 'Запросы 6, 7 и 8 прошли контрольные проверки' AS result;
