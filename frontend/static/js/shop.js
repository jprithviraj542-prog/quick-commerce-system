// Pages for browsing: home, categories, one category, one product, search results, photo credits.
import { get, isLoggedIn, request } from "./api.js";
import { $, card, grid, html, icon, loadingGrid, message, money, photo, plural, price, stepperBox } from "./ui.js";

const PAGE_SIZE = 24;
let settings;
export const shopConfig = async () => settings ??= await get("/config");

const list = (id, title, products, link) => products.length > 0 && html`<section aria-labelledby="${id}">
  <div class="head"><h2 id="${id}">${title}</h2>${link && html`<a href="${link}">See all<span class="sr"> in ${title}</span>${icon("right")}</a>`}</div>
  <ul class="rail">${products.map(card)}</ul></section>`;

const categoryTiles = categories => html`<ul class="cats">${categories.map(c => html`<li><a href="#/category/${c.slug}">
  <span class="tile">${photo({ image_path: c.image_path, product_name: "" })}</span>${c.name}</a></li>`)}</ul>`;

const banner = (kind, title, text, link, label, pictures) => html`<a class="banner ${kind}" href="${link}">
  <span class="banner-text"><strong>${title}</strong><span>${text}</span><span class="banner-go">${label}${icon("right")}</span></span>
  <span class="banner-pics">${pictures.map(p => photo({ ...p, product_name: "" }, false))}</span></a>`;

export async function homePage(view) {
  view.innerHTML = html`<div class="page">${loadingGrid(6)}</div>`;
  const of = (...slugs) => get(`/products?in_stock=true&limit=12&${slugs.map(s => `category=${s}`).join("&")}`);
  const [config, categories, best, daily, fresh, dairy, snacks, forYou, all] = await Promise.all([
    shopConfig(), get("/categories"), get("/products?sort=popular&in_stock=true&limit=12"),
    get("/products?essential=true&in_stock=true&limit=12"), of("fruits", "vegetables"), of("dairy", "bakery"),
    of("snacks", "beverages"), isLoggedIn() ? get("/products/recommended") : [], get("/products?in_stock=true&limit=100"),
  ]);
  const shown = new Set([best, daily, fresh, dairy, snacks].flat().map(p => p.product_id));
  const pictured = products => products.filter(p => p.image_path);
  return () => {
    view.innerHTML = html`<div class="page">
      <h1 class="sr" tabindex="-1">QuickKart groceries</h1>
      <div class="banners">
        ${banner("green", `Free delivery over ${money(config.free_delivery_over)}`, `Smaller orders pay ${money(config.delivery_fee)}.`, "#/categories", "Start shopping", pictured(daily).slice(0, 3))}
        ${banner("amber", "Fruits and vegetables", "Fill the kitchen for the week.", "#/category/fruits", "Shop fruits", pictured(fresh).slice(1, 3))}
        ${banner("blue", "Snacks and drinks", "For chai time or movie night.", "#/category/snacks", "Shop snacks", pictured(snacks).slice(1, 3))}
      </div>
      <section aria-labelledby="h-cats"><div class="head"><h2 id="h-cats">Shop by category</h2></div>${categoryTiles(categories)}</section>
      ${list("h-best", "Bestsellers", best)}
      ${list("h-daily", "Daily essentials", daily)}
      ${list("h-fresh", "Fruits and vegetables", fresh, "#/category/vegetables")}
      ${list("h-dairy", "Dairy and bakery", dairy, "#/category/dairy")}
      ${list("h-snacks", "Snacks and beverages", snacks, "#/category/beverages")}
      ${forYou.length
        ? list("h-you", "Recommended for you", forYou)
        : list("h-you", "Recommended products", all.filter(p => !shown.has(p.product_id)).slice(0, 12))}
    </div>`;
  };
}

export async function categoriesPage(view) {
  view.innerHTML = html`<div class="page">${loadingGrid(6)}</div>`;
  const categories = await get("/categories");
  return () => {
    view.innerHTML = html`<div class="page"><h1 tabindex="-1">All categories</h1>${categoryTiles(categories)}</div>`;
    return "Categories";
  };
}

// A product list that loads more on request. `url(page)` gives the address of each page.
function pagedList(box, url) {
  let page = 1, count = 0, latest = 0;
  const load = async () => {
    const run = ++latest;
    const { data, total } = await request(url(page));
    if (run !== latest || !box.isConnected) return;
    if (page === 1) box.innerHTML = data.length ? html`<p class="note" role="status"></p>${grid(data)}<button type="button" class="btn quiet more">Show more</button>`
      : html`<p class="note" role="status">No products match this filter.</p>`;
    else box.querySelector(".grid").insertAdjacentHTML("beforeend", data.map(card).join(""));
    count += data.length;
    if (!data.length) return;
    box.querySelector(".note").textContent = count < total ? `Showing ${count} of ${total} products` : plural(total, "product");
    const more = box.querySelector(".more");
    if (count >= total) more.remove();
    else more.onclick = async () => { more.disabled = true; page++; try { await load(); } catch (e) { page--; box.querySelector(".note").textContent = e.message; } more.disabled = false; };
  };
  return { restart() { page = 1; count = 0; return load(); } };
}

export async function categoryPage(view, slug) {
  view.innerHTML = html`<div class="page">${loadingGrid()}</div>`;
  const categories = await get("/categories");
  const category = categories.find(c => c.slug === slug);
  if (!category) return () => { view.innerHTML = message("Category not found", "It may have been renamed.", "#/categories", "See all categories"); };
  return async () => {
    view.innerHTML = html`<div class="page with-side">
      <nav class="side" aria-label="Categories"><ul>${categories.map(c => html`<li><a href="#/category/${c.slug}" ${c.slug === slug ? "aria-current=page" : ""}>
        <span class="tile">${photo({ image_path: c.image_path, product_name: "" })}</span>${c.name}</a></li>`)}</ul></nav>
      <div><div class="head"><h1 tabindex="-1">${category.name}</h1></div>
        <div class="filters">
          <label>Sort <select id="sort"><option value="default">Featured</option><option value="popular">Bestselling</option>
            <option value="price_asc">Price: low to high</option><option value="price_desc">Price: high to low</option><option value="name">Name: A to Z</option></select></label>
          <label class="check"><input type="checkbox" id="inStock"> In stock only</label>
        </div>
        <div id="results">${loadingGrid(8)}</div></div></div>`;
    const results = pagedList($("results"), page =>
      `/products?category=${encodeURIComponent(slug)}&sort=${$("sort").value}&in_stock=${$("inStock").checked}&page=${page}&limit=${PAGE_SIZE}`);
    const again = () => results.restart().catch(error => { $("results").textContent = error.message; });
    $("sort").onchange = $("inStock").onchange = again;
    await again();
    return category.name;
  };
}

export async function searchPage(view, query) {
  view.innerHTML = html`<div class="page">${loadingGrid(8)}</div>`;
  const url = page => `/search?q=${encodeURIComponent(query)}&page=${page}&limit=${PAGE_SIZE}`;
  const { data } = await request(url(1));
  const popular = data.length ? [] : await get("/products?sort=popular&in_stock=true&limit=6");
  return async () => {
    view.innerHTML = html`<div class="page"><h1 tabindex="-1">${data.length ? "Results for" : "No results for"} “${query}”</h1>
      ${data.length ? html`<div id="results"></div>`
        : html`<p>Check the spelling, or try a shorter word such as “milk”.</p><h2>Popular right now</h2>${grid(popular)}`}</div>`;
    if (data.length) await pagedList($("results"), url).restart();
    return `Search: ${query}`;
  };
}

export async function productPage(view, id) {
  view.innerHTML = html`<div class="page">${loadingGrid(2)}</div>`;
  const [product, categories] = await Promise.all([get(`/products/${encodeURIComponent(id)}`), get("/categories")]);
  const category = categories.find(c => c.name === product.category);
  return () => {
    view.innerHTML = html`<div class="page">
      <nav class="crumbs" aria-label="You are here"><a href="#/">Home</a>${category && html`${icon("right")}<a href="#/category/${category.slug}">${category.name}</a>`}</nav>
      <article class="product">
        <div class="tile">${photo(product, false)}</div>
        <div>
          <h1 tabindex="-1">${product.product_name}</h1>
          ${product.unit && html`<p class="card-unit">${product.unit}</p>`}
          <p class="big">${price(product)}</p><p class="note">Price includes all taxes</p>
          <p class="${product.stock > 0 ? "in" : "out"}">${product.stock > 10 ? "In stock" : product.stock > 0 ? `Only ${product.stock} left` : "Sold out"}</p>
          ${stepperBox(product)}
          ${product.description && html`<h2>About this product</h2><p>${product.description}</p>`}
          ${product.image_status === "representative" && html`<p class="note">The photo shows a similar product. The pack you get may look different.</p>`}
        </div>
      </article>
      ${list("h-related", "Related products", product.related, category && `#/category/${category.slug}`)}
    </div>`;
    return product.product_name;
  };
}

export async function creditsPage(view) {
  const credits = await get("/static/data/credits.json");
  return () => {
    view.innerHTML = html`<div class="page text"><h1 tabindex="-1">Photo credits</h1>
      <p>Product photos were cropped and resized for this demo. Brand names and packaging belong to their owners, who are not connected with QuickKart.</p>
      <ul class="credits">${credits.map(c => html`<li><strong>${c.product_name}</strong>: <a href="${c.page}" rel="noopener">${c.title}</a>, ${c.author}, ${c.license}</li>`)}</ul>
      <p>Icons: Lucide (ISC). Fonts: Rubik and Nunito Sans (SIL Open Font License).</p></div>`;
    return "Photo credits";
  };
}
