from __future__ import annotations
import os
import secrets
from uuid import UUID
from fastapi import Header
from .catalog import router as catalog_router
from .passwords import FORMAT, verify_password
from .storage import conn, lifespan, claim_request
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Optional
import jwt
import psycopg

from psycopg.types.json import Jsonb
from fastapi.responses import JSONResponse
from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from .models import (
    LoginBody,
    CustomerBody,
    CustomerPatch,
    OrderBody,
    ProductBody,
    ProductPatch,
    SupplyBody,
    SupplierBody,
)

APP_NAME = "Furniture Shop API"

JWT_SECRET = os.getenv("JWT_SECRET", "")
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD_HASH = os.getenv("ADMIN_PASSWORD_HASH", "")
TOKEN_MINUTES = int(os.getenv("TOKEN_MINUTES", "480"))


app = FastAPI(
    lifespan=lifespan,
    title=APP_NAME,
    version="1.0.0",
    description="REST API интернет-магазина мебели",
)
origins = [
    x.strip()
    for x in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5500,http://127.0.0.1:5500,http://localhost:8000",
    ).split(",")
    if x.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
bearer = HTTPBearer(auto_error=False)


def jsonable(row):
    if row is None:
        return None
    return {
        k: (
            format(v, "f")
            if isinstance(v, Decimal)
            else v.isoformat() if isinstance(v, (datetime,)) else v
        )
        for k, v in dict(row).items()
    }


def rows(sql, params=()):
    with conn() as c:
        return [jsonable(r) for r in c.execute(sql, params).fetchall()]


def one(sql, params=()):
    with conn() as c:
        r = c.execute(sql, params).fetchone()
        return jsonable(r)


def db_error(exc):

    state = getattr(exc, "sqlstate", None)
    if state == "P0001":
        return HTTPException(409, "Заказ уже закрыт")
    if state == "P0002":
        return HTTPException(404, "Заказ не найден")
    if state == "42501":
        return HTTPException(503, "Для операции не хватает прав роли базы данных")
    if isinstance(exc, psycopg.OperationalError):
        return HTTPException(503, "База данных недоступна")
    if state == "P2001":
        return HTTPException(409, "Недостаточно товара на складе или товар недоступен")
    if state == "23505":
        return HTTPException(409, "Запись с такими данными уже существует")
    if state == "23503":
        return HTTPException(404, "Связанная запись не найдена")
    if state in ("23514", "23502", "22001"):
        return HTTPException(422, "Данные не прошли проверку ограничений базы данных")
    if state in ("22023", "22003", "22P02"):
        return HTTPException(422, "Некорректные данные")
    return HTTPException(500, "Ошибка базы данных")


@app.exception_handler(psycopg.Error)
async def database_exception(request, exc):
    error = db_error(exc)
    return JSONResponse(status_code=error.status_code, content={"detail": error.detail})


def admin(credentials: HTTPAuthorizationCredentials = Depends(bearer)):
    if (
        not JWT_SECRET
        or len(JWT_SECRET) < 32
        or not FORMAT.fullmatch(ADMIN_PASSWORD_HASH)
    ):
        raise HTTPException(
            503,
            "Админ-аутентификация не настроена: задайте JWT_SECRET (32+ символа) и ADMIN_PASSWORD_HASH",
        )
    if not credentials:
        raise HTTPException(
            401,
            "Требуется токен администратора",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = jwt.decode(
            credentials.credentials,
            JWT_SECRET,
            algorithms=["HS256"],
            options={"require": ["exp", "sub"]},
        )
        if payload.get("role") != "admin" or payload["sub"] != ADMIN_USERNAME:
            raise ValueError()
    except (jwt.InvalidTokenError, ValueError):
        raise HTTPException(401, "Недействительный или просроченный токен")
    return payload


app.include_router(catalog_router, dependencies=[Depends(admin)])


@app.get("/api/health")
def health():
    try:
        r = one(
            "SELECT current_database() AS database,current_user AS db_user,1 AS ok, furniture.delivery_fee() AS delivery_fee"
        )
        return {"status": "ok", **r}
    except psycopg.Error:
        raise HTTPException(503, "Нет подключения к базе данных")


@app.post("/api/auth/login")
def login(body: LoginBody):
    if (
        not JWT_SECRET
        or len(JWT_SECRET) < 32
        or not FORMAT.fullmatch(ADMIN_PASSWORD_HASH)
    ):
        raise HTTPException(
            503,
            "Задайте JWT_SECRET (не менее 32 символов) и ADMIN_PASSWORD_HASH в .env",
        )
    password_ok = verify_password(body.password, ADMIN_PASSWORD_HASH)
    if (
        not secrets.compare_digest(body.username.encode(), ADMIN_USERNAME.encode())
        or not password_ok
    ):
        raise HTTPException(401, "Неверный логин или пароль")
    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {
            "sub": ADMIN_USERNAME,
            "role": "admin",
            "iat": now,
            "exp": now + timedelta(minutes=TOKEN_MINUTES),
        },
        JWT_SECRET,
        algorithm="HS256",
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": TOKEN_MINUTES * 60,
    }


@app.get("/api/categories")
def categories():
    return rows(
        "SELECT category_id AS id, name FROM furniture.categories ORDER BY name"
    )


@app.get("/api/products")
def products(
    category_id: Optional[int] = None,
    q: Optional[str] = Query(None, max_length=120),
    sort: str = Query("default", pattern="^(default|asc|desc|name)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(12, ge=1, le=100),
):
    where = ["p.active = true"]
    params: list = []
    if category_id is not None:
        where.append("p.category_id = %s")
        params.append(category_id)
    if q:
        where.append("(p.name ILIKE %s OR p.sku ILIKE %s)")
        params += [f"%{q}%", f"%{q}%"]
    clause = " AND ".join(where)
    order = {
        "default": "p.product_id",
        "asc": "p.price ASC, p.product_id",
        "desc": "p.price DESC, p.product_id",
        "name": "p.name,p.product_id",
    }[sort]
    count = one(
        f"SELECT count(*) AS total FROM furniture.products p WHERE {clause}", params
    )["total"]
    data = rows(
        f"SELECT p.product_id AS id,p.category_id,c.name AS category,p.sku,p.name,p.price,p.available_qty AS stock,p.active,p.reorder_point FROM furniture.products p JOIN furniture.categories c USING(category_id) WHERE {clause} ORDER BY {order} LIMIT %s OFFSET %s",
        params + [page_size, (page - 1) * page_size],
    )
    return {
        "items": data,
        "total": count,
        "page": page,
        "page_size": page_size,
        "pages": (count + page_size - 1) // page_size,
    }


@app.get("/api/products/{product_id}")
def product(product_id: int):
    p = one(
        "SELECT p.product_id AS id,p.category_id,c.name AS category,p.sku,p.name,p.price,p.available_qty AS stock,p.active,p.reorder_point FROM furniture.products p JOIN furniture.categories c USING(category_id) WHERE p.product_id=%s AND p.active",
        (product_id,),
    )
    if not p:
        raise HTTPException(404, "Товар не найден")
    return p


@app.get("/api/delivery")
def delivery():
    return one("SELECT furniture.delivery_fee() AS fee")


@app.get("/api/admin/customers/{customer_id}")
def customer_details(customer_id: int, _: dict = Depends(admin)):
    row = one(
        "SELECT customer_id AS id,full_name,phone FROM furniture.customers WHERE customer_id=%s",
        (customer_id,),
    )
    if not row:
        raise HTTPException(404, "Покупатель не найден")
    return row


@app.patch("/api/admin/customers/{customer_id}")
def edit_customer(customer_id: int, body: CustomerPatch, _: dict = Depends(admin)):
    row = one(
        """
        UPDATE furniture.customers SET full_name=coalesce(%s,full_name),phone=coalesce(%s,phone)
        WHERE customer_id=%s RETURNING customer_id AS id,full_name,phone
    """,
        (body.full_name, body.phone, customer_id),
    )
    if not row:
        raise HTTPException(404, "Покупатель не найден")
    return row


@app.delete("/api/admin/customers/{customer_id}", status_code=204)
def delete_customer(customer_id: int, _: dict = Depends(admin)):
    try:
        row = one(
            "DELETE FROM furniture.customers WHERE customer_id=%s RETURNING customer_id",
            (customer_id,),
        )
    except psycopg.errors.ForeignKeyViolation as exc:
        raise HTTPException(
            409, "У покупателя есть заказы. История сохранена."
        ) from exc
    if not row:
        raise HTTPException(404, "Покупатель не найден")


@app.post("/api/customers", status_code=201, include_in_schema=False)
@app.post("/api/admin/customers", status_code=201)
def create_customer(body: CustomerBody, _: dict = Depends(admin)):
    try:
        with conn() as c:
            r = c.execute(
                "INSERT INTO furniture.customers(full_name,phone) VALUES (%s,%s) RETURNING customer_id AS id,full_name,phone",
                (body.full_name.strip(), body.phone),
            ).fetchone()
        return jsonable(r)
    except psycopg.Error as e:
        raise db_error(e)


@app.post("/api/orders", status_code=201)
def create_order(
    body: OrderBody,
    credentials: HTTPAuthorizationCredentials = Depends(bearer),
    idempotency_key: UUID | None = Header(None),
):
    if body.customer_id is not None:
        admin(credentials)
    try:
        with conn() as c:
            previous = (
                claim_request(c, idempotency_key, body) if idempotency_key else None
            )
            if previous is not None:
                return order_receipt(c, previous, body.address)
            if body.customer_id:
                customer_id = body.customer_id
            elif body.customer:
                customer = c.execute(
                    "INSERT INTO furniture.customers(full_name,phone) VALUES (%s,%s) ON CONFLICT(phone) DO NOTHING RETURNING customer_id",
                    (body.customer.full_name.strip(), body.customer.phone),
                ).fetchone()
                if customer is None:
                    customer = c.execute(
                        "SELECT customer_id FROM furniture.customers WHERE phone=%s AND full_name=%s FOR SHARE",
                        (body.customer.phone, body.customer.full_name),
                    ).fetchone()
                    if customer is None:
                        raise HTTPException(
                            409,
                            "Для этого телефона указано другое имя. Проверьте данные.",
                        )
                customer_id = customer["customer_id"]
            else:
                raise HTTPException(422, "Передайте customer_id или данные customer")
            items = []
            seen = set()
            for i in body.items:
                if i.product_id in seen:
                    raise HTTPException(
                        422, "Каждый товар должен встречаться в заказе один раз"
                    )
                seen.add(i.product_id)
                items.append({"product_id": i.product_id, "quantity": i.quantity})
            order_id = c.execute(
                "SELECT furniture.place_order(%s,%s,%s) AS order_id",
                (
                    customer_id,
                    Jsonb(items),
                    (
                        body.address.strip()
                        if body.address and body.address.strip()
                        else None
                    ),
                ),
            ).fetchone()["order_id"]
            if idempotency_key:
                c.execute(
                    "UPDATE shop_api.order_requests SET order_id=%s WHERE request_id=%s",
                    (order_id, idempotency_key),
                )
            return order_receipt(c, order_id, body.address)
    except psycopg.Error as e:
        raise db_error(e)


def order_receipt(c, order_id, address):
    total = c.execute(
        "SELECT * FROM furniture.v_order_totals WHERE order_id=%s", (order_id,)
    ).fetchone()
    lines = c.execute(
        """
        SELECT i.product_id,p.name,i.quantity,i.unit_price,i.quantity*i.unit_price AS line_total
        FROM furniture.order_items i JOIN furniture.products p USING(product_id)
        WHERE i.order_id=%s ORDER BY p.name
    """,
        (order_id,),
    ).fetchall()
    return {
        **jsonable(total),
        "items": [jsonable(x) for x in lines],
        "delivery_address": address,
    }


@app.get("/api/orders/{order_id}")
def get_order(order_id: int, _: dict = Depends(admin)):
    return read_order(order_id)


def read_order(order_id: int):
    o = one("SELECT * FROM furniture.v_order_totals WHERE order_id=%s", (order_id,))
    if not o:
        raise HTTPException(404, "Заказ не найден")
    o["items"] = rows(
        "SELECT i.product_id,p.name,i.quantity,i.unit_price,(i.quantity*i.unit_price) AS line_total FROM furniture.order_items i JOIN furniture.products p USING(product_id) WHERE i.order_id=%s ORDER BY p.name",
        (order_id,),
    )
    o["delivery"] = one(
        "SELECT address,fee FROM furniture.order_deliveries WHERE order_id=%s",
        (order_id,),
    )
    return o


def finish_order(order_id: int, cancel: bool):
    try:
        with conn() as c:
            c.execute("SELECT furniture.finish_order(%s,%s)", (order_id, cancel))
    except psycopg.Error as exc:
        raise db_error(exc) from exc
    return read_order(order_id)


@app.post("/api/orders/{order_id}/cancel")
def cancel_order(order_id: int, _: dict = Depends(admin)):
    return finish_order(order_id, cancel=True)


@app.post("/api/orders/{order_id}/complete")
def complete_order(order_id: int, _: dict = Depends(admin)):
    return finish_order(order_id, cancel=False)


@app.get("/api/admin/orders")
def list_orders(
    status: Optional[str] = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    _: dict = Depends(admin),
):
    if status is not None and status not in ("open", "completed", "cancelled"):
        raise HTTPException(422, "Неизвестный статус")
    sql = "SELECT v.*,c.full_name,c.phone,coalesce(d.address,'Самовывоз') AS destination FROM furniture.v_order_totals v JOIN furniture.customers c USING(customer_id) LEFT JOIN furniture.order_deliveries d USING(order_id)"
    params = []
    if status is not None:
        sql += " WHERE v.status = %s"
        params.append(status)
    sql += " ORDER BY created_at DESC,order_id DESC LIMIT %s OFFSET %s"
    params.extend([limit, offset])
    return rows(sql, params)


@app.get("/api/admin/customers")
def list_customers(
    q: Optional[str] = None,
    limit: int = Query(500, ge=1, le=500),
    offset: int = Query(0, ge=0),
    _: dict = Depends(admin),
):
    sql = "SELECT customer_id AS id,full_name,phone FROM furniture.customers"
    params = []
    if q:
        sql += " WHERE full_name ILIKE %s OR phone ILIKE %s"
        params.extend([f"%{q}%", f"%{q}%"])
    sql += " ORDER BY full_name,customer_id LIMIT %s OFFSET %s"
    params.extend([limit, offset])
    return rows(sql, params)


@app.get("/api/admin/suppliers")
def list_suppliers(
    q: str = Query("", max_length=250),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    _: dict = Depends(admin),
):
    return rows(
        """SELECT supplier_id AS id,name,tax_id FROM furniture.suppliers WHERE name ILIKE %s OR tax_id ILIKE %s ORDER BY name,supplier_id LIMIT %s OFFSET %s""",
        (f"%{q}%", f"%{q}%", limit, offset),
    )


@app.post("/api/admin/suppliers", status_code=201)
def create_supplier(body: SupplierBody, _: dict = Depends(admin)):
    try:
        with conn() as c:
            r = c.execute(
                "INSERT INTO furniture.suppliers(name,tax_id) VALUES(%s,%s) RETURNING supplier_id AS id,name,tax_id",
                (body.name.strip(), body.tax_id),
            ).fetchone()
        return jsonable(r)
    except psycopg.Error as e:
        raise db_error(e)


@app.post("/api/admin/supplies", status_code=201)
def receive_supply(body: SupplyBody, _: dict = Depends(admin)):
    try:
        with conn() as c:
            r = c.execute(
                "SELECT furniture.receive_supply(%s,%s,%s,%s,%s) AS supply_id",
                (
                    body.supplier_id,
                    body.product_id,
                    body.document_no.strip(),
                    body.quantity,
                    body.unit_cost,
                ),
            ).fetchone()
        return jsonable(r)
    except psycopg.Error as e:
        raise db_error(e)


@app.get("/api/admin/supplies")
def supplies(
    supplier_id: Optional[int] = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    _: dict = Depends(admin),
):
    sql = "SELECT s.supply_id,s.supplier_id,sp.name AS supplier,s.product_id,p.name AS product,s.document_no,s.quantity,s.unit_cost,s.quantity*s.unit_cost AS purchase_total,s.received_at FROM furniture.supplies s JOIN furniture.suppliers sp USING(supplier_id) JOIN furniture.products p USING(product_id)"
    params = []
    if supplier_id is not None:
        sql += " WHERE s.supplier_id = %s"
        params.append(supplier_id)
    sql += " ORDER BY s.received_at DESC,s.supply_id DESC LIMIT %s OFFSET %s"
    params.extend([limit, offset])
    return rows(sql, params)


@app.post("/api/admin/products", status_code=201)
def create_product(body: ProductBody, _: dict = Depends(admin)):
    try:
        with conn() as c:
            result = c.execute(
                "SELECT * FROM furniture.import_products(%s)",
                (
                    Jsonb(
                        [
                            {
                                "category_id": body.category_id,
                                "sku": body.sku.strip(),
                                "name": body.name.strip(),
                                "price": str(body.price),
                            }
                        ]
                    ),
                ),
            ).fetchone()
            if not result["accepted"]:
                if result.get("error_code") == "23505":
                    raise HTTPException(409, "Этот артикул уже существует")
                raise HTTPException(
                    422, "Проверьте категорию, артикул, название и цену"
                )
            c.execute(
                "UPDATE furniture.products SET active=%s,reorder_point=%s WHERE sku=%s",
                (body.active, body.reorder_point, body.sku),
            )
            r = c.execute(
                "SELECT product_id AS id,category_id,sku,name,price,available_qty AS stock,active,reorder_point FROM furniture.products WHERE sku=%s",
                (body.sku.strip(),),
            ).fetchone()
        return jsonable(r)
    except psycopg.Error as e:
        raise db_error(e)


@app.patch("/api/admin/products/{product_id}")
def update_product(product_id: int, body: ProductPatch, _: dict = Depends(admin)):
    try:
        with conn() as c:
            r = c.execute(
                """
                UPDATE furniture.products SET
                    category_id=coalesce(%s,category_id), name=coalesce(%s,name),
                    price=coalesce(%s,price), active=coalesce(%s,active),
                    reorder_point=coalesce(%s,reorder_point)
                WHERE product_id=%s
                RETURNING product_id AS id,category_id,sku,name,price,
                          available_qty AS stock,active,reorder_point
            """,
                (
                    body.category_id,
                    body.name,
                    body.price,
                    body.active,
                    body.reorder_point,
                    product_id,
                ),
            ).fetchone()
        if not r:
            raise HTTPException(404, "Товар не найден")
        return jsonable(r)
    except psycopg.Error as e:
        raise db_error(e)


@app.get("/api/admin/reports/low-stock")
def low_stock(_: dict = Depends(admin)):
    return rows(
        "SELECT sku,name,category,available_qty,reorder_point FROM furniture.v_available_stock WHERE available_qty<=reorder_point ORDER BY available_qty,sku"
    )


@app.get("/api/admin/reports/monthly-sales")
def monthly_sales(_: dict = Depends(admin)):
    return rows("SELECT * FROM furniture.v_monthly_trend ORDER BY sales_month")


@app.get("/api/admin/reports/top-products")
def top_products(_: dict = Depends(admin)):
    return rows("SELECT * FROM furniture.v_top_products ORDER BY sales_month,place")


@app.get("/api/admin/reports/suppliers")
def supplier_report(_: dict = Depends(admin)):
    return rows(
        "SELECT * FROM furniture.v_supplier_totals ORDER BY units_received DESC,supplier_id"
    )


@app.post("/api/admin/products/import")
def import_products(payload: list[dict], _: dict = Depends(admin)):
    if len(payload) > 1000:
        raise HTTPException(413, "За один импорт допускается не более 1000 строк")
    try:
        with conn() as c:
            r = c.execute(
                "SELECT * FROM furniture.import_products(%s)", (Jsonb(payload),)
            ).fetchall()
        return [jsonable(x) for x in r]
    except psycopg.Error as e:
        raise db_error(e)
