// Starts the shop: decides which page to show and handles the buttons that appear on many pages.
import { isLoggedIn, whenSessionEnds } from "./api.js";
import { cart, changeBy, clearCart, loadCart, onCartChange, removeLine } from "./cart.js";
import { accountPage, drawPlace, loginPage, openLocation, registerPage } from "./account.js";
import { cartPage, checkoutPage, drawCart, orderPage, ordersPage } from "./orders.js";
import { categoriesPage, categoryPage, creditsPage, homePage, productPage, searchPage, shopConfig } from "./shop.js";
import { setupSearch } from "./search.js";
import { $, html, icon, message, money, plural, refreshSteppers, toast } from "./ui.js";

const view = $("main");
const NEEDS_LOGIN = new Set(["cart", "checkout", "orders", "account"]);
const search = setupSearch();
let afterLogin = null; // {hash, productId}: where to go, and what to add, once logged in

const PAGES = {
  "": homePage, categories: categoriesPage, category: categoryPage, product: productPage, search: searchPage,
  cart: cartPage, checkout: checkoutPage, orders: (box, id) => id ? orderPage(box, id) : ordersPage(box),
  account: accountPage, credits: creditsPage,
  login: box => loginPage(box, finishLogin), register: box => registerPage(box, finishLogin),
};

async function finishLogin() {
  const { hash = "#/", productId } = afterLogin ?? {};
  afterLogin = null;
  if (productId) await changeBy(productId, 1).then(() => toast("Added to cart"), error => toast(error.message));
  location.replace(hash);
}

let turn = 0;
async function show() {
  const mine = ++turn;
  let [name, value = ""] = location.hash.replace(/^#\/?/, "").split("/");
  try { value = decodeURIComponent(value); } catch { value = ""; }
  if (NEEDS_LOGIN.has(name) && !isLoggedIn()) {
    afterLogin = { hash: location.hash };
    return location.replace("#/login");
  }
  if ((name === "login" || name === "register") && isLoggedIn()) return location.replace("#/account");
  if (name !== "login" && name !== "register") afterLogin = null;

  const page = Object.hasOwn(PAGES, name) ? PAGES[name] : null;
  // Each page works in its own box, so a slow page cannot draw over the one opened after it
  const box = document.createElement("div");
  view.replaceChildren(box);
  view.dataset.page = name || "home";
  window.scrollTo(0, 0);
  search.set(name === "search" ? value : "");
  for (const tab of document.querySelectorAll("[data-tab]")) {
    if (tab.dataset.tab === (name === "category" ? "categories" : name)) tab.setAttribute("aria-current", "page");
    else tab.removeAttribute("aria-current");
  }
  let title = "";
  try {
    if (page) {
      const draw = await page(box, value);
      if (mine !== turn) return;
      title = await draw() ?? "";
    } else box.innerHTML = message("Page not found", "This address does not exist.", "#/", "Go to home");
  } catch (error) {
    if (mine !== turn) return;
    box.innerHTML = html`${message(error.status === 404 ? "Not found" : "This page did not load", error.message, "#/", "Go to home")}`;
    if (error.status !== 404) box.querySelector(".btn").insertAdjacentHTML("beforebegin", html`<button type="button" class="btn quiet" data-action="retry">Try again</button> `);
  }
  if (mine !== turn) return;
  document.title = title ? `${title} | QuickKart` : "QuickKart";
  // Move the screen reader to the new page, but not away from someone typing in the search box
  if (started && document.activeElement !== $("searchInput") && !box.contains(document.activeElement)) box.querySelector("h1")?.focus({ preventScroll: true });
  started = true;
}
let started = false;

function drawCartCount() {
  const { total_items: n, total } = cart;
  $("cartLabel").textContent = n ? `${plural(n, "item")} · ${money(total)}` : "Cart";
  $("cartBar").hidden = !n;
  $("cartBar").innerHTML = html`<span>${plural(n, "item")} · ${money(total)}</span><span>View cart${icon("right")}</span>`;
  document.body.classList.toggle("has-cart", n > 0);
  $("accountLink").textContent = isLoggedIn() ? "Account" : "Login";
}
onCartChange(() => { drawCartCount(); if ($("cartBox")) drawCart(); else refreshSteppers(); });

whenSessionEnds(() => {
  loadCart();
  if (NEEDS_LOGIN.has(view.dataset.page)) show();
});

async function changeCart(work) {
  try {
    await work();
  } catch (error) {
    toast(error.message);
    // The cart may have changed in another tab: show what the server has now
    if (isLoggedIn()) await loadCart().catch(() => {});
  }
}

const ACTIONS = {
  add(id) {
    if (isLoggedIn()) return changeCart(() => changeBy(id, 1));
    afterLogin = { hash: location.hash || "#/", productId: id };
    toast("Log in to start your cart");
    location.hash = "#/login";
  },
  less: id => changeCart(() => changeBy(id, -1)),
  remove: id => changeCart(() => removeLine(id)),
  "clear-cart": () => confirm("Remove everything from your cart?") && changeCart(clearCart),
  "clear-search": () => search.clear(),
  location: openLocation,
  retry: show,
};
document.addEventListener("click", event => {
  const button = event.target.closest("[data-action]");
  if (button) ACTIONS[button.dataset.action]?.(Number(button.dataset.id));
});

// A photo that fails to load becomes a labelled box. Image errors do not bubble, so listen on the way down.
document.addEventListener("error", event => {
  if (event.target.tagName !== "IMG") return;
  const note = document.createElement("span");
  note.className = "no-photo";
  note.textContent = event.target.alt ? "Photo not available" : "";
  event.target.replaceWith(note);
}, true);

document.querySelector(".skip").onclick = event => { event.preventDefault(); view.focus(); };
window.addEventListener("hashchange", show);
drawPlace();
shopConfig().then(c => { $("eta").textContent = `About ${c.delivery_minutes} min (estimate)`; }).catch(() => {});
loadCart().catch(drawCartCount);
show();
