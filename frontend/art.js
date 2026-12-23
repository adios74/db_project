const artData = `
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
`.replace(/\s/g, "");

const artStyle = document.createElement("style");
artStyle.textContent = `
  :root { --shop-art: url("data:image/png;base64,${artData}"); }
  .shop-art {
    display: inline-block;
    flex: none;
    vertical-align: middle;
    background-image: var(--shop-art);
    background-repeat: no-repeat;
  }
  .art-icon { width: 20px; height: 20px; }
  .art-label { margin-right: 6px; }
  .art-only { display: inline-flex; align-items: center; justify-content: center; }
  .chip[aria-pressed="true"] .art-icon,
  .button:not(.light):not(.outline) .art-icon { filter: brightness(0) invert(1); }
  .art-sort { display: inline-flex; align-items: center; position: relative; }
  .art-sort > .art-icon { position: absolute; pointer-events: none; }
  .art-sort > .art-icon:first-child { left: 8px; }
  .art-sort > .art-icon:last-child { right: 8px; }
  .art-sort select { appearance: none; padding-inline: 33px; }
  .art-arrow { margin-left: 5px; }
`;
document.head.append(artStyle);

const artNames = [
  "bag", "arrow", "grid", "sofa", "armchair", "table", "chair", "sort", "down",
  "plus", "minus", "trash", "check", "pin", "clock", "phone", "mail", "chevron"
];

function artTile(x, y, width, height) {
  const tile = document.createElement("span");
  tile.className = "shop-art";
  tile.setAttribute("aria-hidden", "true");
  tile.style.width = width + "px";
  tile.style.height = height + "px";
  tile.style.backgroundPosition = `${-x}px ${-y}px`;
  return tile;
}

function artIcon(name, extraClass = "") {
  const index = artNames.indexOf(name);
  const tile = artTile((index % 9) * 20, 28 + Math.floor(index / 9) * 20, 20, 20);
  tile.classList.add("art-icon");
  if (extraClass) tile.classList.add(extraClass);
  return tile;
}

function renderBrandArt() {
  for (const brand of document.querySelectorAll("[data-brand]")) {
    brand.replaceChildren(artTile(182, 0, 24, 26), artTile(0, 0, 180, 24));
  }
  document.querySelector(".cart-link")?.prepend(artIcon("bag", "art-label"));
}

function decorateShopArt(path) {
  const categoryArt = {
    all: "grid", sofas: "sofa", armchairs: "armchair", tables: "table", chairs: "chair"
  };
  for (const chip of app.querySelectorAll(".chip[data-category]")) {
    if (categoryArt[chip.dataset.category]) chip.prepend(artIcon(categoryArt[chip.dataset.category], "art-label"));
  }

  for (const button of app.querySelectorAll(".step[data-add], [data-op]")) {
    const name = { minus: "minus", plus: "plus", remove: "trash" }[button.dataset.op] || "plus";
    if (name === "trash") button.setAttribute("aria-label", "Удалить товар");
    button.classList.add("art-only");
    button.replaceChildren(artIcon(name));
  }
  app.querySelector(".detail .button[data-add]")?.prepend(artIcon("bag", "art-label"));

  const sort = app.querySelector("#sort");
  if (sort) {
    const wrapper = document.createElement("span");
    wrapper.className = "art-sort";
    sort.before(wrapper);
    wrapper.append(artIcon("sort"), sort, artIcon("down"));
  }

  const heroLink = app.querySelector(".hero .button");
  if (heroLink) {
    heroLink.textContent = "Смотреть каталог";
    heroLink.append(artIcon("arrow", "art-arrow"));
  }

  const crumbs = app.querySelector(".crumbs");
  const separator = [...(crumbs?.childNodes || [])].find(node =>
    node.nodeType === Node.TEXT_NODE && node.data.includes("›")
  );
  if (separator) separator.replaceWith(" ", artIcon("chevron"), separator.data.replace("›", ""));

  if (path === "/contacts") {
    const names = ["pin", "clock", "phone", "mail"];
    app.querySelectorAll(".contacts .panel p > strong").forEach((label, i) => {
      if (names[i]) label.prepend(artIcon(names[i], "art-label"));
    });
  }

  if (path === "/success" && receipt) {
    app.querySelector(".empty h1")?.prepend(artIcon("check", "art-label"));
  }
}