
import os
from getpass import getpass
from pathlib import Path
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright, expect
from uuid import uuid4

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
if os.getenv("SHOP_TEST") != "1":
    raise SystemExit("Используйте тестовую БД и задайте SHOP_TEST=1")
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
    page = browser.new_page(viewport={"width": 390, "height": 844})
    page.set_default_timeout(5000)
    site = "http://127.0.0.1:5500/"
    page.route("**/api/products?*", lambda route: route.abort())
    page.goto(site)
    expect(page.locator("main")).to_contain_text("Каталог недоступен")
    expect(page.locator(".card")).to_have_count(0)
    page.unroute("**/api/products?*")
    page.click("[data-retry]")
    page.wait_for_selector(".card")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.click("button[data-category=chairs]")
    page.select_option("#sort", "asc")
    page.wait_for_url("**/*sort=asc")
    page.click('[data-add="1"]')
    page.click(".cart-link")
    page.click("[data-op=plus]")
    page.reload()
    page.click('a[href="#/checkout"]')
    phone = "+7900" + str(uuid4().int % 10000000).zfill(7)
    page.fill("[name=name]", "Тест витрины")
    page.fill("[name=phone]", "123")
    page.click("button[type=submit]")
    assert page.locator("[name=phone]").evaluate("el=>!el.validity.valid")
    page.fill("[name=phone]", phone)
    page.check("[value=delivery]")
    for name, value in [("city", "Москва"), ("street", "Учебная"), ("house", "5")]:
        page.fill("[name=" + name + "]", value)
    total = page.inner_text("#order-total")
    posted = []
    page.on(
        "request",
        lambda r: (
            posted.append(r.url)
            if r.method == "POST" and r.url.endswith("/orders")
            else None
        ),
    )
    page.dblclick("button[type=submit]")
    page.wait_for_url("**/#/success")
    expect(page.locator("main")).to_contain_text(total)
    assert len(posted) == 1
    print(page.inner_text("main"))
    page.goto(site + "customers.html")
    page.fill("[name=username]", os.getenv("ADMIN_USERNAME", "admin"))
    page.fill(
        "[name=password]",
        (
            os.getenv("SHOP_TEST_PASSWORD")
            or getpass("Пароль администратора для теста: ")
        ),
    )
    page.click("#login button")
    name = "Проверка " + str(uuid4())[:8]
    page.fill("[name=full_name]", name)
    page.fill("[name=phone]", "+7910" + phone[-7:])
    page.click("#editor [type=submit]")
    expect(page.locator("#heading")).to_have_text("Новый покупатель")
    expect(page.locator("#status")).to_have_text("Данные сохранены")
    page.fill("#search", name)
    page.get_by_text(name, exact=False).click()
    page.fill("[name=full_name]", name + " новый")
    page.click("#editor [type=submit]")
    expect(page.locator("#heading")).to_have_text("Новый покупатель")
    expect(page.locator("#status")).to_have_text("Данные сохранены")
    page.fill("#search", name)
    page.get_by_text(name + " новый", exact=False).click()
    page.once("dialog", lambda d: d.accept())
    page.click("#remove")
    expect(page.locator("#status")).to_have_text("Покупатель удалён")
    page.click("#logout")
    expect(page.locator("#directory")).to_be_hidden()
    print("Сбой API, мобильный каталог, оформление и CRUD в браузере проверены")
    browser.close()
