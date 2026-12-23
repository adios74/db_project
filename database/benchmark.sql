\set ON_ERROR_STOP on
BEGIN;
SET LOCAL search_path = pg_temp, furniture, public;

CREATE TEMP VIEW sample_size AS
SELECT greatest(100000, coalesce(
    nullif(current_setting('furniture.benchmark_rows', true), '')::integer, 120000
)) AS rows;

CREATE TEMP TABLE customer_orders AS
SELECT n::bigint AS order_id, 1+n%4000 AS customer_id,
       TIMESTAMPTZ '2025-01-01 00:00+03' + n * interval '5 minutes' AS created_at,
       CASE WHEN n%101 = 0 THEN 'open' ELSE 'completed' END AS status
FROM sample_size, generate_series(1, rows) AS g(n);

CREATE TEMP TABLE supplies AS
SELECT n::bigint AS supply_id, 1+n%380 AS supplier_id, 'НАК-' || n AS document_no,
       TIMESTAMPTZ '2025-01-01 00:00+03' + n * interval '4 minutes' AS received_at
FROM sample_size, generate_series(1, rows) AS g(n);

ALTER TABLE customer_orders ADD PRIMARY KEY (order_id);
ALTER TABLE supplies ADD PRIMARY KEY (supply_id);
ANALYZE customer_orders;
ANALYZE supplies;

PREPARE orders_by_customer AS
SELECT order_id, status, created_at FROM customer_orders WHERE customer_id = 741
ORDER BY created_at DESC, order_id DESC LIMIT 20;

PREPARE picking_queue AS
SELECT order_id, created_at FROM customer_orders WHERE status = 'open'
ORDER BY created_at, order_id LIMIT 20;

PREPARE supplies_by_supplier AS
SELECT supply_id, received_at, document_no FROM supplies WHERE supplier_id = 76
ORDER BY received_at DESC, supply_id DESC LIMIT 20;

\echo До добавления индексов
EXPLAIN (ANALYZE, BUFFERS) EXECUTE orders_by_customer;
EXPLAIN (ANALYZE, BUFFERS) EXECUTE picking_queue;
EXPLAIN (ANALYZE, BUFFERS) EXECUTE supplies_by_supplier;

\ir indexes.sql

\echo После добавления индексов
EXPLAIN (ANALYZE, BUFFERS) EXECUTE orders_by_customer;
EXPLAIN (ANALYZE, BUFFERS) EXECUTE picking_queue;
EXPLAIN (ANALYZE, BUFFERS) EXECUTE supplies_by_supplier;

DEALLOCATE orders_by_customer;
DEALLOCATE picking_queue;
DEALLOCATE supplies_by_supplier;
ROLLBACK;
