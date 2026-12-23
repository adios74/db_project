
from fastapi import APIRouter, HTTPException, Query
from psycopg.errors import ForeignKeyViolation

from .models import CategoryBody, SupplierPatch
from .storage import conn

router = APIRouter(prefix="/api/admin", tags=["Справочники"])


def required(sql, params, label):
    with conn() as c:
        row = c.execute(sql, params).fetchone()
        if row is None:
            raise HTTPException(404, f"Нет записи в справочнике «{label}»")
        return row


def remove(sql, key, label):
    try:
        required(sql, (key,), label)
    except ForeignKeyViolation as exc:
        raise HTTPException(
            409, "Запись уже используется. Удаление невозможно."
        ) from exc


@router.get("/categories")
def list_categories(
    q: str = Query("", max_length=120),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    with conn() as c:
        return c.execute(
            """SELECT category_id AS id, name FROM furniture.categories
            WHERE name ILIKE %s ORDER BY name, category_id LIMIT %s OFFSET %s""",
            (f"%{q}%", limit, offset),
        ).fetchall()


@router.post("/categories", status_code=201)
def create_category(body: CategoryBody):
    return required(
        """INSERT INTO furniture.categories(name) VALUES(%s)
        RETURNING category_id AS id,name""",
        (body.name,),
        "Категории",
    )


@router.get("/categories/{category_id}")
def get_category(category_id: int):
    return required(
        "SELECT category_id AS id,name FROM furniture.categories WHERE category_id=%s",
        (category_id,),
        "Категории",
    )


@router.patch("/categories/{category_id}")
def edit_category(category_id: int, body: CategoryBody):
    return required(
        """UPDATE furniture.categories SET name=%s WHERE category_id=%s
        RETURNING category_id AS id,name""",
        (body.name, category_id),
        "Категории",
    )


@router.delete("/categories/{category_id}", status_code=204)
def delete_category(category_id: int):
    remove(
        "DELETE FROM furniture.categories WHERE category_id=%s RETURNING category_id",
        category_id,
        "Категории",
    )


@router.get("/suppliers/{supplier_id}")
def get_supplier(supplier_id: int):
    return required(
        """SELECT supplier_id AS id,name,tax_id FROM furniture.suppliers
        WHERE supplier_id=%s""",
        (supplier_id,),
        "Поставщики",
    )


@router.patch("/suppliers/{supplier_id}")
def edit_supplier(supplier_id: int, body: SupplierPatch):
    return required(
        """UPDATE furniture.suppliers SET name=coalesce(%s,name),
        tax_id=coalesce(%s,tax_id) WHERE supplier_id=%s
        RETURNING supplier_id AS id,name,tax_id""",
        (body.name, body.tax_id, supplier_id),
        "Поставщики",
    )


@router.delete("/suppliers/{supplier_id}", status_code=204)
def delete_supplier(supplier_id: int):
    remove(
        "DELETE FROM furniture.suppliers WHERE supplier_id=%s RETURNING supplier_id",
        supplier_id,
        "Поставщики",
    )


@router.get("/products/{product_id}")
def get_product(product_id: int):
    return required(
        """SELECT product_id AS id,category_id,sku,name,price::text AS price,
        available_qty AS stock,active,reorder_point FROM furniture.products WHERE product_id=%s""",
        (product_id,),
        "Товары",
    )


@router.post("/products/{product_id}/deactivate")
def deactivate_product(product_id: int):
    return required(
        """UPDATE furniture.products SET active=false WHERE product_id=%s
        RETURNING product_id AS id,sku,name,active""",
        (product_id,),
        "Товары",
    )


@router.delete("/products/{product_id}", status_code=204)
def delete_product(product_id: int):
    """Физическое удаление только для карточки без поставок и заказов."""
    remove(
        "DELETE FROM furniture.products WHERE product_id=%s RETURNING product_id",
        product_id,
        "Товары",
    )
