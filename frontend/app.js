"use strict";

const app = document.querySelector("#app");
const badge = document.querySelector("#cart-count");
const notice = document.querySelector("#notice");
const byId = new Map(products.map(product => [product.id, product]));
const cartKey = "tumba-yumba-cart";
const money = new Intl.NumberFormat("ru-RU");
const rub = value => `${money.format(value)} ₽`;
let cart = loadCart();
let receipt;
let noticeTimer;

renderBrandArt();

function loadCart() {
  try {
    const saved = JSON.parse(localStorage.getItem(cartKey) || "{}");
    return Object.fromEntries(products.flatMap(({ id, stock }) =>
      Number.isInteger(saved?.[id]) && saved[id] > 0 && stock > 0
        ? [[id, Math.min(saved[id], stock)]] : []
    ));
  } catch {
    return {};
  }
}

function saveCart() {
  try { localStorage.setItem(cartKey, JSON.stringify(cart)); }
  catch { /* Состояние остаётся в памяти. */ }
  badge.textContent = Object.values(cart).reduce((sum, n) => sum + n, 0);
}

function tell(message) {
  notice.textContent = message;
  notice.hidden = false;
  clearTimeout(noticeTimer);
  noticeTimer = setTimeout(() => { notice.hidden = true; }, 2300);
}

const items = () => Object.entries(cart).map(([id, qty]) => ({
  product: byId.get(Number(id)), qty
}));
const subtotal = () => items().reduce((sum, { product, qty }) => sum + product.price * qty, 0);
const catalogLink = '<a class="button" href="#/catalog">В каталог</a>';
const crumbs = title => `<div class="crumbs"><a href="#/catalog">Каталог</a> › ${title}</div>`;
const picture = (src, alt) => `<img src="${src}" alt="${alt}">`;
const empty = (title, message) => `
  <section class="panel empty"><h1>${title}</h1><p>${message}</p>${catalogLink}</section>`;

function catalog(query) {
  const category = Object.hasOwn(categories, query.get("category")) ? query.get("category") : "all";
  const sort = ["asc", "desc"].includes(query.get("sort")) ? query.get("sort") : "default";
  const found = products.filter(p => category === "all" || p.category === category);
  if (sort !== "default") found.sort((a, b) => sort === "asc" ? a.price - b.price : b.price - a.price);
  const pageSize = 6;
  const pages = Math.max(1, Math.ceil(found.length / pageSize));
  const page = Math.min(pages, Math.max(1, Number.parseInt(query.get("page"), 10) || 1));

  const filters = Object.entries({ all: "Все товары", ...categories }).map(([id, label]) =>
    `<button type="button" class="chip" data-category="${id}" aria-pressed="${id === category}">${label}</button>`
  ).join("");

  const cards = found.slice((page - 1) * pageSize, page * pageSize).map(product => `
    <article class="card" data-category="${product.category}">
      <a href="#/product/${product.id}">${picture(product.image, product.name)}</a>
      <div class="card-info">
        <div>
          <h3><a href="#/product/${product.id}">${product.name}</a></h3>
          <strong>${rub(product.price)}</strong>${product.stock ? "" : " · Нет в наличии"}
        </div>
        <button class="step" data-add="${product.id}" aria-label="В корзину: ${product.name}"
          ${product.stock ? "" : "disabled"}>+</button>
      </div>
    </article>`).join("");

  const pagination = pages > 1 ? Array.from({ length: pages }, (_, i) =>
    `<button class="step" data-page="${i + 1}" aria-label="Страница ${i + 1}"
      ${i + 1 === page ? 'aria-current="page"' : ""}>${i + 1}</button>`
  ).join("") : "";

  return `<h1>Каталог мебели</h1>
  <div class="toolbar">
  <div class="toolbar">
    <div class="filters" aria-label="Категории">${filters}</div>
    <select id="sort" aria-label="Сортировка по цене">
      <option value="default" ${sort === "default" ? "selected" : ""}>По умолчанию</option>
      <option value="asc" ${sort === "asc" ? "selected" : ""}>Сначала дешевле</option>
      <option value="desc" ${sort === "desc" ? "selected" : ""}>Сначала дороже</option>
    </select>
  </div>
  <div class="products">${cards}</div>
  <div class="pagination">${pagination}</div>`;
}

function productPage(product) {
  if (!product) return empty("Товар не найден", "Посмотрите другие товары в каталоге.");
  return `${crumbs(product.name)}
    <section class="detail">${picture(product.image, product.name)}
      <div class="panel">
        <h1>${product.name}</h1><p>${product.description}</p>
        <h2>${rub(product.price)}</h2><p>${product.stock ? "В наличии" : "Нет в наличии"}</p>
        <div class="actions">
          <button class="button" data-add="${product.id}" ${product.stock ? "" : "disabled"}>В корзину</button>
          <a class="button outline" href="#/cart">Перейти в корзину</a>
        </div>
      </div>
    </section>`;
}

function summary(checkout = false) {
  return `<aside class="panel">
    <h2>Ваш заказ</h2>
    <p class="total"><span>Товары</span><strong>${rub(subtotal())}</strong></p>
    ${checkout ? '<p class="total"><span id="delivery-label">Самовывоз</span><span id="delivery-fee">Бесплатно</span></p>' : ""}
    <p class="total"><strong>Итого</strong><strong id="order-total">${rub(subtotal())}</strong></p>
    ${checkout ? '<button class="button" type="submit" form="checkout">Оформить заказ</button>'
      : '<a class="button" href="#/checkout">К оформлению</a>'}
  </aside>`;
}

function cartPage() {
  if (!items().length) return empty("Корзина пуста", "Добавьте понравившуюся мебель из каталога.");
  const lines = items().map(({ product: p, qty }) => `<article class="line">
    <a href="#/product/${p.id}">${picture(p.image, p.name)}</a>
    <div><h3>${p.name}</h3><strong>${rub(p.price * qty)}</strong></div>
    <div class="actions">
      <button class="step" data-id="${p.id}" data-op="minus" aria-label="Уменьшить количество"
        ${qty === 1 ? "disabled" : ""}>−</button>
      <span>${qty}</span>
      <button class="step" data-id="${p.id}" data-op="plus" aria-label="Увеличить количество"
        ${qty === p.stock ? "disabled" : ""}>+</button>
      <button class="step" data-id="${p.id}" data-op="remove">Удалить</button>
    </div>
  </article>`).join("");
  return `${crumbs("Корзина")}<h1>Корзина</h1>
    <div class="checkout"><section class="panel">${lines}</section>${summary()}</div>`;
}

function checkoutPage() {
  if (!items().length) return empty("Корзина пуста", "Добавьте товар перед оформлением.");
  return `${crumbs("Оформление")}<h1>Оформление заказа</h1><div class="checkout">
    <form id="checkout">
      <section class="panel"><h2>Контактные данные</h2><div class="fields">
        <label>Имя и фамилия<input name="name" autocomplete="name" required maxlength="120"></label>
        <label>Телефон<input name="phone" type="tel" autocomplete="tel" required maxlength="28"></label>
      </div></section>
      <section class="panel"><h2 id="method-title">Способ получения</h2>
        <fieldset class="choice" aria-labelledby="method-title">
          <label><input type="radio" name="method" value="pickup" checked> Самовывоз</label>
          <label><input type="radio" name="method" value="delivery"> Доставка на дом</label>
        </fieldset>
        <p id="pickup">${shop.address}<br>${shop.hours}</p>
        <fieldset id="address" class="fields" hidden disabled aria-label="Адрес доставки">
          <label>Город<input name="city" required maxlength="100"></label>
          <label>Улица<input name="street" required maxlength="120"></label>
          <label>Дом, корпус<input name="house" required maxlength="40"></label>
          <label>Квартира<input name="apartment" maxlength="20"></label>
        </fieldset>
      </section>
    </form>${summary(true)}
  </div>`;
}

function contacts() {
  return `${crumbs("Контакты")}<h1>Контакты</h1><section class="contacts contact-card">
    <div class="panel">
      <p><strong>Адрес магазина</strong><br>${shop.address}</p>
      <p><strong>Часы работы</strong><br>${shop.hours}</p>
      <p><strong>Телефон</strong><br>${shop.phone}</p>
      <p><strong>Электронная почта</strong><br>${shop.email}</p>
    </div>
  </section>`;
}

function deliveryPage() {
  return `${crumbs("Получение заказа")}<h1>Получение заказа</h1><div class="contacts">
    <section class="panel">
      <h2>Самовывоз</h2><p>${shop.address}</p><p>${shop.hours}</p><p>Бесплатно.</p>
    </section>
    <section class="panel">
      <h2>Доставка на дом</h2><p>Стоимость — ${rub(shop.deliveryFee)}.</p><p>Укажите адрес при оформлении.</p>
    </section>
  </div>`;
}

function route() {
  const [path, search] = location.hash.slice(1).split("?");
  return [path || "/", new URLSearchParams(search)];
}

function render() {
  const [path, query] = route();
  if (path === "/" || path === "/catalog") app.innerHTML = catalog(query, path === "/");
  else if (/^\/product\/\d+$/.test(path)) app.innerHTML = productPage(byId.get(Number(path.split("/")[2])));
  else if (path === "/cart") app.innerHTML = cartPage();
  else if (path === "/checkout") app.innerHTML = checkoutPage();
  else if (path === "/contacts") app.innerHTML = contacts();
  else if (path === "/delivery") app.innerHTML = deliveryPage();
  else if (path === "/success" && receipt) {
    const method = receipt.method === "delivery" ? "Доставка на дом" : "Самовывоз";
    app.innerHTML = empty(`Демо-заказ №${receipt.number} оформлен`, `${method} · ${rub(receipt.total)}`);
  } else app.innerHTML = empty("Страница недоступна", "Вернитесь в каталог.");

  decorateShopArt(path);

  document.querySelectorAll(".header nav a").forEach(link => {
    if (link.getAttribute("href") === `#${path}`) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
}

function filter(key, value) {
  const [, query] = route();
  query.set(key, value);
  if (key !== "page") query.delete("page");
  location.hash = `/catalog?${query}`;
}

app.addEventListener("click", event => {
  const button = event.target.closest("button");
  if (!button) return;
  const { add, id, op, category, page } = button.dataset;
  if (category) filter("category", category);
  if (page) filter("page", page);

  if (add) {
    const product = byId.get(Number(add));
    if (!product || (cart[add] || 0) >= product.stock) return tell("Достигнут доступный остаток.");
    cart[add] = (cart[add] || 0) + 1;
    saveCart();
    tell(`В корзине: ${product.name}`);
  }

  if (op && cart[id]) {
    if (op === "remove") delete cart[id];
    else {
      const delta = op === "plus" ? 1 : -1;
      cart[id] = Math.max(1, Math.min(byId.get(Number(id)).stock, cart[id] + delta));
    }
    saveCart();
    render();
  }
});

app.addEventListener("change", event => {
  const field = event.target;
  if (field.id === "sort") filter("sort", field.value);
  if (field.name === "method") {
    const delivery = field.value === "delivery";
    const address = document.querySelector("#address");
    address.hidden = address.disabled = !delivery;
    document.querySelector("#pickup").hidden = delivery;
    document.querySelector("#delivery-label").textContent = delivery ? "Доставка" : "Самовывоз";
    document.querySelector("#delivery-fee").textContent = delivery ? rub(shop.deliveryFee) : "Бесплатно";
    document.querySelector("#order-total").textContent = rub(subtotal() + (delivery ? shop.deliveryFee : 0));
  }
});

app.addEventListener("input", event => {
  if (event.target instanceof HTMLInputElement) event.target.setCustomValidity("");
});

app.addEventListener("submit", event => {
  const form = event.target;
  if (form.id !== "checkout") return;
  event.preventDefault();

  const data = new FormData(form);
  const method = data.get("method");
  const required = method === "delivery" ? ["name", "city", "street", "house"] : ["name"];
  for (const name of required) {
    if (!String(data.get(name)).trim()) form.elements[name].setCustomValidity("Заполните это поле.");
  }

  const phone = String(data.get("phone")).trim();
  if (!/^\+?[\d ().-]+$/.test(phone) || !/^\d{10,15}$/.test(phone.replace(/\D/g, ""))) {
    form.elements.phone.setCustomValidity("Введите телефон из 10–15 цифр.");
  }

  if (!form.reportValidity() || !items().length) return;
  receipt = createMockOrder(method, subtotal() + (method === "delivery" ? shop.deliveryFee : 0));
  cart = {};
  saveCart();
  location.hash = "/success";
});

window.addEventListener("hashchange", () => {
  render();
  app.focus({ preventScroll: true });
  window.scrollTo(0, 0);
});

saveCart();
render();