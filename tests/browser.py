
import os
from pathlib import Path
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright, expect
from uuid import uuid4

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
if os.getenv("SHOP_TEST") != "1":
    raise SystemExit("Используйте тестовую БД и задайте SHOP_TEST=1")
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.set_default_timeout(5000)
    site = "http://127.0.0.1:5500/"
    page.route("**/api/products?*", lambda route: route.abort())
    page.goto(site)
    expect(page.locator("main")).to_contain_text("Каталог недоступен")
    expect(page.locator(".card")).to_have_count(0)
    page.unroute("**/api/products?*")
    page.click("[data-retry]")
    page.wait_for_selector(".card")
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
    browser.close()
