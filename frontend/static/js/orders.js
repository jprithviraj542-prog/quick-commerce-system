// Cart, checkout and order pages.
import { ApiError, get, send } from "./api.js";
import { cart, clearCart, loadCart } from "./cart.js";
import { shopConfig } from "./shop.js";
import { $, dateTime, field, html, icon, loading, message, money, photo, plural, showFormError, stepperBox, submitForm, toast } from "./ui.js";

const STATUS = { placed: "Order placed", packed: "Packed", out_for_delivery: "Out for delivery", delivered: "Delivered", cancelled: "Cancelled" };
const PAYMENT = {
  pending: "to be paid on delivery", collected: "paid in cash", test_paid: "test payment, no money was taken",
  test_refunded: "test payment cancelled, no money was taken", cancelled: "nothing to pay",
};

const bill = ({ subtotal, delivery_fee, total }, estimated) => html`<dl class="bill">
  <div><dt>Items total</dt><dd>${money(subtotal)}</dd></div>
  <div><dt>Delivery</dt><dd>${delivery_fee ? money(delivery_fee) : estimated ? "Not recorded" : "Free"}</dd></div>
  <div><dt>Taxes</dt><dd>Included in prices</dd></div>
  <div class="sum"><dt>Total</dt><dd>${money(total)}</dd></div></dl>`;

const tooMany = () => cart.items.filter(item => item.quantity > item.stock);

export function drawCart() {
  const box = $("cartBox");
  if (!box) return;
  if (!cart.items.length) {
    box.innerHTML = message("Your cart is empty", "Add a few groceries and they will wait for you here.", "#/", "Start shopping");
    return;
  }
  // Redrawing removes the pressed button, so remember it and focus it again
  const pressed = box.contains(document.activeElement) ? document.activeElement : null;
  const { action, id } = pressed?.dataset ?? {};
  const missing = cart.free_delivery_over - cart.subtotal;
  box.innerHTML = html`<div class="page split"><div>
      <div class="head"><h1 tabindex="-1">Your cart</h1><button type="button" class="link" data-action="clear-cart">Empty cart</button></div>
      <ul class="lines">${cart.items.map(item => html`<li>
        <a class="tile" href="#/product/${item.product_id}">${photo(item)}</a>
        <div class="line-name"><a href="#/product/${item.product_id}">${item.product_name}</a>
          <span class="card-unit">${item.unit && `${item.unit} · `}${money(item.price)} each</span>
          ${item.quantity > item.stock && html`<span class="out">${item.stock ? `Only ${item.stock} left. Reduce the quantity.` : "Sold out. Remove it to continue."}</span>`}
          <button type="button" class="link" data-action="remove" data-id="${item.product_id}">Remove<span class="sr"> ${item.product_name}</span></button></div>
        ${stepperBox(item)}<strong class="line-total">${money(item.line_total)}</strong></li>`)}</ul></div>
    <aside class="panel" aria-label="Bill"><h2>Bill</h2>${bill(cart)}
      ${missing > 0 && html`<p class="hint">Add ${money(missing)} more for free delivery.</p>`}
      ${tooMany().length ? html`<button type="button" class="btn wide" disabled>Fix the items above first</button>` : html`<a class="btn wide" href="#/checkout">Go to checkout</a>`}
    </aside></div>`;
  if (pressed) (action && box.querySelector(`[data-action="${action}"]${id ? `[data-id="${id}"]` : ""}:not(:disabled)`) || box.querySelector("h1")).focus();
}

export async function cartPage(view) {
  view.innerHTML = loading;
  await loadCart();
  return () => { view.innerHTML = html`<div id="cartBox"></div>`; drawCart(); return "Cart"; };
}

// ---------- Checkout ----------
export const addressLines = a => html`<strong>${a.full_name}</strong> <span>${a.phone}</span><br>${a.line1}${a.line2 && `, ${a.line2}`}, ${a.city} ${a.pincode}`;

export function savedPlace() {
  try { return JSON.parse(localStorage.getItem("quickkart_place")) ?? {}; } catch { return {}; }
}

export const addressForm = (id, user) => {
  const place = savedPlace();
  return html`<form id="${id}" class="form" novalidate>
    ${field("full_name", "Full name", { value: user.customer_name, autocomplete: "name", maxlength: 100 })}
    ${field("phone", "Mobile number", { type: "tel", autocomplete: "tel-national", inputmode: "tel" })}
    ${field("line1", "House and street", { autocomplete: "address-line1", maxlength: 150 })}
    ${field("line2", "Area or landmark", { autocomplete: "address-line2", maxlength: 150, required: false })}
    ${field("city", "City", { value: place.city ?? user.city ?? "", autocomplete: "address-level2", maxlength: 50 })}
    ${field("pincode", "PIN code", { value: place.pincode ?? "", autocomplete: "postal-code", inputmode: "numeric", maxlength: 6 })}
    <p class="form-error" role="alert"></p><button class="btn" type="submit">Save address</button></form>`;
};

// One key per checkout visit: pressing the button twice, or again after a lost answer, still makes one order
const newKey = () => [...crypto.getRandomValues(new Uint8Array(16))].map(b => b.toString(16).padStart(2, "0")).join("");

export async function checkoutPage(view) {
  view.innerHTML = loading;
  const [config, user] = await Promise.all([shopConfig(), get("/me"), loadCart()]);
  let addresses = await get("/addresses");
  if (!cart.items.length) return () => { location.replace("#/cart"); };
  if (tooMany().length) return () => { toast("Some items need your attention first."); location.replace("#/cart"); };
  const key = newKey();
  const shown = cart;

  return () => {
    view.innerHTML = html`<div class="page split"><div>
        <h1 tabindex="-1">Checkout</h1>
        <section class="panel"><h2>Delivery address</h2><div id="addressBox"></div></section>
        <section class="panel"><h2 id="payTitle">Payment</h2><div role="radiogroup" aria-labelledby="payTitle">
          ${config.payment_methods.map((m, i) => html`<label class="choice"><input type="radio" name="pay" value="${m.id}" ${i === 0 ? "checked" : ""}>
            <span><strong>${m.label}</strong><br>${m.id === "cod" ? "Pay in cash when the order arrives." : "Tries the online flow. No payment gateway is connected and no money is taken."}</span></label>`)}</div></section>
      </div>
      <aside class="panel" aria-label="Order summary"><h2>Order summary</h2>
        <ul class="mini">${shown.items.map(i => html`<li><span>${i.quantity} × ${i.product_name}</span><span>${money(i.line_total)}</span></li>`)}</ul>
        ${bill(shown)}<p class="form-error" id="orderError" role="alert"></p>
        <button type="button" class="btn wide" id="placeOrder">Place order · ${money(shown.total)}</button>
      </aside></div>`;

    const drawAddresses = (adding = !addresses.length) => {
      $("addressBox").innerHTML = html`${addresses.length > 0 && html`<div role="radiogroup" aria-label="Saved addresses">${addresses.map((a, i) => html`<label class="choice">
          <input type="radio" name="address" value="${a.address_id}" ${i === 0 ? "checked" : ""}><span>${addressLines(a)}</span></label>`)}</div>`}
        ${adding ? addressForm("checkoutAddress", user) : html`<button type="button" class="link" id="newAddress">Add another address</button>`}`;
      if (!adding) { $("newAddress").onclick = () => { drawAddresses(true); $("f-full_name").focus(); }; return; }
      $("checkoutAddress").onsubmit = event => {
        event.preventDefault();
        submitForm(event.target, async values => {
          addresses = [await send("POST", "/addresses", values), ...addresses];
          drawAddresses();
          $("orderError").textContent = "";
          $("placeOrder").focus();
        });
      };
    };
    drawAddresses();

    $("placeOrder").onclick = async event => {
      const button = event.currentTarget;
      const address = view.querySelector("[name=address]:checked");
      if (!address) {
        $("orderError").textContent = "Save a delivery address first.";
        $("f-full_name")?.focus();
        return;
      }
      button.disabled = true;
      button.textContent = "Placing order…";
      $("orderError").textContent = "";
      try {
        const order = await send("POST", "/orders", {
          address_id: Number(address.value),
          payment_method: view.querySelector("[name=pay]:checked").value,
          expected_total: shown.total,
        }, { "Idempotency-Key": key });
        await loadCart().catch(() => {});
        sessionStorage.setItem("quickkart_new_order", order.order_id);
        location.replace(`#/orders/${order.order_id}`);
      } catch (error) {
        button.disabled = false;
        button.textContent = `Place order · ${money(shown.total)}`;
        if (!$("orderError")) return;
        $("orderError").innerHTML = html`${error.message} ${error.status === 409 && html`<a href="#/cart">Review your cart</a>`}`;
      }
    };
    return "Checkout";
  };
}

// ---------- Orders ----------
const badge = status => html`<span class="badge ${status}">${STATUS[status]}</span>`;

export async function ordersPage(view) {
  view.innerHTML = loading;
  const orders = await get("/orders?limit=50");
  return () => {
    view.innerHTML = orders.length ? html`<div class="page narrow"><h1 tabindex="-1">Your orders</h1><ul class="orders">${orders.map(o => html`<li><a href="#/orders/${o.order_id}">
        <div class="order-top"><strong>${o.order_number}</strong>${badge(o.status)}</div>
        <div class="order-pics">${o.items.slice(0, 4).map(i => html`<span class="tile">${photo(i)}</span>`)}${o.items.length > 4 && html`<span>+${o.items.length - 4}</span>`}</div>
        <div class="order-top"><span>${dateTime(o.created_at)} · ${plural(o.items.length, "product")}</span><strong>${o.amounts_are_estimated && "About "}${money(o.total)}</strong></div></a></li>`)}</ul></div>`
      : message("No orders yet", "Your orders will appear here.", "#/", "Start shopping");
    return "Your orders";
  };
}

const steps = status => status === "cancelled" ? "" : html`<ol class="track">${Object.keys(STATUS).slice(0, 4).map((step, i, all) => {
  const now = all.indexOf(status);
  return html`<li class="${i <= now ? "done" : ""}" ${i === now ? "aria-current=step" : ""}><span>${i <= now && icon("check")}</span>${STATUS[step]}</li>`;
})}</ol>`;

export async function orderPage(view, id) {
  view.innerHTML = loading;
  const order = await get(`/orders/${encodeURIComponent(id)}`);
  const isNew = sessionStorage.getItem("quickkart_new_order") === String(order.order_id);
  sessionStorage.removeItem("quickkart_new_order");
  const draw = o => {
    view.innerHTML = html`<div class="page narrow">
      <h1 tabindex="-1">${isNew && o.status === "placed" ? "Order placed" : `Order ${o.order_number}`}</h1>
      <div class="order-top"><span>${o.order_number} · ${dateTime(o.created_at)}</span>${badge(o.status)}</div>
      ${steps(o.status)}
      <section class="panel"><h2>Items</h2><ul class="lines">${o.items.map(i => html`<li><span class="tile">${photo(i)}</span>
        <div class="line-name">${i.product_name}<span class="card-unit">${i.quantity} × ${money(i.unit_price)}</span></div><strong class="line-total">${money(i.line_total)}</strong></li>`)}</ul>
        ${bill(o, o.amounts_are_estimated)}
        ${o.amounts_are_estimated && html`<p class="note">This older order did not store its prices, so today's prices are shown.</p>`}</section>
      ${o.payment && html`<section class="panel"><h2>Payment</h2><p>${o.payment.label}: ${PAYMENT[o.payment.status]}</p></section>`}
      ${o.delivery_address && html`<section class="panel"><h2>Delivery address</h2><p>${addressLines(o.delivery_address)}</p></section>`}
      <p class="form-error" role="alert" id="cancelError"></p>
      <div class="actions"><a class="btn" href="#/">Continue shopping</a>${o.can_cancel && html`<button type="button" class="btn quiet" id="cancelOrder">Cancel order</button>`}</div></div>`;
    if (o.can_cancel) $("cancelOrder").onclick = async event => {
      if (!confirm(`Cancel order ${o.order_number}?`)) return;
      event.target.disabled = true;
      try {
        const updated = await send("POST", `/orders/${o.order_id}/cancel`);
        if (!$("cancelError")) return;
        draw(updated);
        view.querySelector("h1").focus();
        toast("Order cancelled");
      } catch (error) {
        event.target.disabled = false;
        if ($("cancelError")) $("cancelError").textContent = error.message;
      }
    };
  };
  return () => { draw(order); return order.order_number; };
}
