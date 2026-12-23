BEGIN;
CREATE SCHEMA furniture;
SET LOCAL search_path = furniture, public;

CREATE TABLE categories (
    category_id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name text NOT NULL UNIQUE CHECK (btrim(name) <> '')
);

CREATE TABLE products (
    product_id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    category_id integer NOT NULL REFERENCES categories (category_id),
    sku text NOT NULL UNIQUE CHECK (btrim(sku) <> ''),
    name text NOT NULL CHECK (btrim(name) <> ''),
    price numeric(12,2) NOT NULL CHECK (price BETWEEN 0.01 AND 1000000000),
    available_qty integer NOT NULL DEFAULT 0 CHECK (available_qty >= 0),
    active boolean NOT NULL DEFAULT true
);

CREATE TABLE customers (
    customer_id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name text NOT NULL CHECK (btrim(full_name) <> ''),
    phone text NOT NULL UNIQUE CHECK (phone ~ '^\+[1-9][0-9]{7,14}$')
);

CREATE TABLE suppliers (
    supplier_id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name text NOT NULL CHECK (btrim(name) <> ''),
    tax_id text NOT NULL UNIQUE CHECK (tax_id ~ '^[0-9]{10}([0-9]{2})?$')
);

CREATE TABLE customer_orders (
    order_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id integer NOT NULL REFERENCES customers (customer_id),
    created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    status text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'completed', 'cancelled')),
    closed_at timestamptz,
    CHECK (
        (status = 'open' AND closed_at IS NULL)
        OR (status <> 'open' AND closed_at IS NOT NULL AND closed_at >= created_at)
    )
);

CREATE TABLE order_items (
    order_id bigint NOT NULL REFERENCES customer_orders (order_id),
    product_id integer NOT NULL REFERENCES products (product_id),
    quantity integer NOT NULL CHECK (quantity > 0),
    unit_price numeric(12,2) NOT NULL CHECK (unit_price BETWEEN 0.01 AND 1000000000),
    PRIMARY KEY (order_id, product_id)
);

CREATE TABLE order_deliveries (
    order_id bigint PRIMARY KEY REFERENCES customer_orders (order_id),
    address text NOT NULL CHECK (btrim(address) <> ''),
    fee numeric(10,2) NOT NULL CHECK (fee BETWEEN 0 AND 100000)
);

CREATE TABLE supplies (
    supply_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    supplier_id integer NOT NULL REFERENCES suppliers (supplier_id),
    product_id integer NOT NULL REFERENCES products (product_id),
    document_no text NOT NULL CHECK (btrim(document_no) <> ''),
    quantity integer NOT NULL CHECK (quantity > 0),
    unit_cost numeric(12,2) NOT NULL CHECK (unit_cost BETWEEN 0.01 AND 1000000000),
    received_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    UNIQUE (supplier_id, document_no, product_id)
);

CREATE FUNCTION reserve_item() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, furniture, pg_temp AS $$
BEGIN
    UPDATE products SET available_qty = available_qty - NEW.quantity
    WHERE product_id = NEW.product_id AND active
        AND NEW.quantity > 0 AND available_qty >= NEW.quantity
    RETURNING price INTO NEW.unit_price;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Не удалось зарезервировать товар % в количестве %', NEW.product_id, NEW.quantity
            USING ERRCODE = 'P2001';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER reserve_order_item BEFORE INSERT ON order_items
FOR EACH ROW EXECUTE FUNCTION reserve_item();

\ir orders.sql

CREATE FUNCTION increase_stock() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, furniture, pg_temp AS $$
BEGIN
    UPDATE products SET available_qty = available_qty + NEW.quantity WHERE product_id = NEW.product_id;
    RETURN NEW;
END;
$$;

CREATE TRIGGER supply_increases_stock AFTER INSERT ON supplies
FOR EACH ROW EXECUTE FUNCTION increase_stock();

CREATE FUNCTION receive_supply(
    p_supplier integer, p_product integer, p_document text,
    p_quantity integer, p_cost numeric, p_at timestamptz DEFAULT statement_timestamp()
) RETURNS bigint LANGUAGE sql SECURITY DEFINER
SET search_path = pg_catalog, furniture, pg_temp AS $$
    INSERT INTO supplies (supplier_id, product_id, document_no, quantity, unit_cost, received_at)
    VALUES (p_supplier, p_product, p_document, p_quantity, p_cost, p_at)
    RETURNING supply_id;
$$;

CREATE FUNCTION audit_change() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, furniture, pg_temp AS $$
BEGIN
    RAISE LOG 'furniture_audit %', jsonb_build_object(
        'entity', TG_TABLE_NAME, 'operation', TG_OP,
        'time', clock_timestamp(), 'actor', session_user, 'txid', pg_current_xact_id()::text,
        'old', CASE WHEN TG_OP <> 'INSERT' THEN to_jsonb(OLD) END,
        'new', CASE WHEN TG_OP <> 'DELETE' THEN to_jsonb(NEW) END
    );
    RETURN NULL;
END;
$$;

CREATE CONSTRAINT TRIGGER audit_products AFTER INSERT OR UPDATE OR DELETE ON products
DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION audit_change();

CREATE CONSTRAINT TRIGGER audit_orders AFTER INSERT OR UPDATE OR DELETE ON customer_orders
DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION audit_change();

CREATE FUNCTION import_products(p_rows jsonb)
RETURNS TABLE (row_no bigint, sku text, accepted boolean, error_code text, error_message text)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, furniture, pg_temp AS $$
DECLARE
    entry record;
BEGIN
    IF jsonb_typeof(p_rows) IS DISTINCT FROM 'array' THEN
        RAISE EXCEPTION 'Передайте массив карточек товара';
    END IF;

    FOR entry IN SELECT * FROM jsonb_array_elements(p_rows) WITH ORDINALITY AS x(payload, line_no)
    LOOP
        row_no := entry.line_no;
        sku := entry.payload ->> 'sku';
        accepted := false;
        error_code := NULL;
        error_message := NULL;
        BEGIN
            INSERT INTO products (category_id, sku, name, price)
            SELECT x.category_id, x.sku, x.name, x.price
            FROM jsonb_to_record(entry.payload) AS x(category_id integer, sku text, name text, price numeric);
            accepted := true;
        EXCEPTION WHEN data_exception OR integrity_constraint_violation THEN
            GET STACKED DIAGNOSTICS error_code = RETURNED_SQLSTATE, error_message = MESSAGE_TEXT;
        END;
        RETURN NEXT;
    END LOOP;
END;
$$;

COMMIT;
