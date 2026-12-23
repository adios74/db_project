
from secrets import token_urlsafe

import json
import os
from getpass import getpass
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
root = "http://127.0.0.1:8000/api/"


def call(method, path, status=200, data=None, headers=None):
    req = Request(
        root + path,
        data=json.dumps(data).encode() if data is not None else None,
        method=method,
        headers={"Content-Type": "application/json", **(headers or {})},
    )
    try:
        response = urlopen(req, timeout=15)
    except HTTPError as exc:
        response = exc
    with response:
        assert response.code == status, (method, path, response.code, status)
        return json.loads(response.read()) if status != 204 else None


if __name__ == "__main__":
    if os.getenv("SHOP_TEST") != "1":
        raise SystemExit("Используйте тестовую БД и задайте SHOP_TEST=1")
    assert call("GET", "health")["db_user"] == "furniture_backend"
    call("GET", "admin/customers", 401)
    call("POST", "auth/login", 401, dict(username="ошибка", password="x"))
    call(
        "POST",
        "auth/login",
        401,
        dict(username=os.getenv("ADMIN_USERNAME", "admin"), password=token_urlsafe(32)),
    )
    login = call(
        "POST",
        "auth/login",
        200,
        dict(
            username=os.getenv("ADMIN_USERNAME", "admin"),
            password=(
                os.getenv("SHOP_TEST_PASSWORD")
                or getpass("Пароль администратора для теста: ")
            ),
        ),
    )
    auth = {"Authorization": "Bearer " + login["access_token"]}
    phone = "+7900" + str(uuid4().int % 10000000).zfill(7)
    buyer = {"full_name": "Тестовый покупатель", "phone": phone}
    base = "admin/customers"
    customer = call("POST", base, 201, buyer, auth)
    url = base + "/" + str(customer["id"])
    call("PATCH", url, 401, {"full_name": "Другой"})
    call("PATCH", url, 422, {"full_name": "  "}, auth)
    call("PATCH", url, 200, {"full_name": "Изменён"}, auth)
    assert call("GET", url, headers=auth)["full_name"] == "Изменён"
    call("DELETE", url, 204, headers=auth)
    call("GET", url, 404, headers=auth)
    print("CRUD покупателей и права доступа проверены")
    categories = "admin/categories"
    call("POST", categories, 401, {"name": "Тест"})
    call("POST", categories, 422, {"name": "  "}, auth)
    label = "Категория " + str(uuid4())
    cat = call("POST", categories, 201, {"name": label}, auth)
    call("POST", categories, 409, {"name": label}, auth)
    cat_url = categories + "/" + str(cat["id"])
    call("PATCH", cat_url, 200, {"name": label + " 2"}, auth)
    assert call("GET", cat_url, headers=auth)["name"] == label + " 2"
    assert call("GET", categories + "?limit=1&offset=0", headers=auth)
    product = call(
        "POST",
        "admin/products",
        201,
        dict(
            category_id=cat["id"], sku=str(uuid4()), name="Пустая карточка", price=125
        ),
        auth,
    )
    call("DELETE", cat_url, 409, headers=auth)
    product_url = "admin/products/" + str(product["id"])
    call("DELETE", product_url, 204, headers=auth)
    call("GET", product_url, 404, headers=auth)
    call("DELETE", cat_url, 204, headers=auth)
    call("GET", cat_url, 404, headers=auth)
    sup = call(
        "POST",
        "admin/suppliers",
        201,
        dict(name="Новый", tax_id="11" + phone[-10:]),
        auth,
    )
    sup_url = "admin/suppliers/" + str(sup["id"])
    call("PATCH", sup_url, 422, {}, auth)
    call("PATCH", sup_url, 422, dict(tax_id="12"), auth)
    call("PATCH", sup_url, 200, dict(name="Обновлён"), auth)
    assert call("GET", sup_url, headers=auth)["name"] == "Обновлён"
    call("DELETE", sup_url, 204, headers=auth)
    call("GET", sup_url, 404, headers=auth)
    print("CRUD категорий, поставщиков и удаление свободных карточек проверены")
    supplier = call(
        "POST", "admin/suppliers", 201, dict(name="Тест", tax_id=phone[-10:]), auth
    )
    item = call(
        "POST",
        "admin/products",
        201,
        dict(
            category_id=1,
            sku=str(uuid4()),
            name="Стул для проверки",
            price="250.50",
            reorder_point=18,
            active=False,
        ),
        auth,
    )
    assert not item["active"] and item["reorder_point"] == 18
    pid = item["id"]
    call("PATCH", "admin/products/" + str(pid), 200, {"active": True}, auth)
    supply = dict(
        supplier_id=supplier["id"],
        product_id=pid,
        quantity=3,
        document_no="TEST",
        unit_cost=100,
    )
    call("POST", "admin/supplies", 201, supply, auth)
    call("POST", "admin/supplies", 409, supply, auth)

    def stock():
        return call("GET", "products/" + str(pid))["stock"]

    assert stock() == 3
    data = dict(
        customer=buyer, items=[dict(product_id=pid, quantity=2)], address="Учебная, 1"
    )
    key = {"Idempotency-Key": str(uuid4())}
    with ThreadPoolExecutor(2) as pool:
        a, b = pool.map(lambda _: call("POST", "orders", 201, data, key), range(2))
    assert a["order_id"] == b["order_id"] and stock() == 1
    assert float(a["payable_total"]) == 501 + float(call("GET", "delivery")["fee"])
    call("POST", "orders", 409, {**data, "address": None}, key)
    call("POST", "orders", 409, data)
    order = "orders/" + str(a["order_id"])
    call("DELETE", base + "/" + str(a["customer_id"]), 409, headers=auth)
    call("POST", order + "/cancel", 401)
    call("POST", order + "/cancel", 200, headers=auth)
    assert stock() == 3
    call("POST", order + "/cancel", 409, headers=auth)
    call("POST", "orders/9999999999/cancel", 404, headers=auth)
    call("DELETE", "admin/suppliers/" + str(supplier["id"]), 409, headers=auth)
    url = "admin/products/" + str(pid)
    call("DELETE", url, 409, headers=auth)
    call("POST", url + "/deactivate", 200, headers=auth)
    call("GET", "products/" + str(pid), 404)
    assert not call("GET", url, headers=auth)["active"]
    call("POST", "orders", 409, data)
    call("PATCH", url, 200, {"active": True}, auth)
    assert stock() == 3
    for name in ["low-stock", "monthly-sales", "top-products", "suppliers"]:
        call("GET", "admin/reports/" + name, headers=auth)
    print("Поставщик, приёмка, параллельный повтор, отмена, остатки и отчёты проверены")
