// Small building blocks shared by all pages.
import { cartQuantity } from "./cart.js";

class Safe extends String {}
const escape = value => String(value ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const piece = value => value instanceof Safe ? value : Array.isArray(value) ? value.map(piece).join("") : value === false ? "" : escape(value);

// html`...` escapes every value inside it, so a product name can never become code
export const html = (parts, ...values) =>
  new Safe(parts.reduce((text, part, i) => text + part + (i < values.length ? piece(values[i]) : ""), ""));

export const $ = id => document.getElementById(id);
export const icon = name => html`<svg aria-hidden="true"><use href="#i-${name}"/></svg>`;
export const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
export const money = n => "₹" + Number(n).toLocaleString("en-IN", {
  minimumFractionDigits: Number.isInteger(Number(n)) ? 0 : 2, maximumFractionDigits: 2,
});
export const dateTime = value => value ? new Date(value).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" }) : "";

let toastTimer;
export function toast(message) {
  $("toast").textContent = message;
  $("toast").classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => $("toast").classList.remove("show"), 4000);
}

export const photo = (product, lazy = true) => product.image_path
  ? html`<img src="${product.image_path}" alt="${product.product_name}" width="600" height="600" ${lazy ? "loading=lazy" : ""} decoding="async">`
  : html`<span class="no-photo">Photo not available</span>`;

// "Add" until the product is in the cart, then minus / number / plus
export function stepper(product) {
  const { product_id: id, product_name: name, stock } = product;
  const quantity = cartQuantity(id);
  if (!quantity) {
    return stock > 0
      ? html`<button type="button" class="add" data-action="add" data-id="${id}" aria-label="Add ${name} to cart">Add</button>`
      : html`<button type="button" class="add" disabled>Sold out</button>`;
  }
  return html`<div class="step" role="group" aria-label="Quantity of ${name}">
    <button type="button" data-action="less" data-id="${id}" aria-label="One less">${icon("minus")}</button>
    <span aria-live="polite">${quantity}</span>
    <button type="button" data-action="add" data-id="${id}" aria-label="One more" ${quantity >= stock ? "disabled" : ""}>${icon("plus")}</button>
  </div>`;
}

export const stepperBox = product =>
  html`<div class="stepper" data-stepper="${product.product_id}" data-name="${product.product_name}" data-stock="${product.stock}">${stepper(product)}</div>`;

// Redraws every Add button on the page after the cart changed, keeping keyboard focus
export function refreshSteppers() {
  for (const box of document.querySelectorAll("[data-stepper]")) {
    const focused = box.contains(document.activeElement) && document.activeElement.dataset.action;
    box.innerHTML = stepper({ product_id: Number(box.dataset.stepper), product_name: box.dataset.name, stock: Number(box.dataset.stock) });
    if (focused) (box.querySelector(`[data-action="${focused}"]:not(:disabled)`) ?? box.querySelector("button:not(:disabled)"))?.focus();
  }
}

export const price = product => html`<span class="price">${money(product.price)}</span>
  ${product.mrp > product.price && html`<s>${money(product.mrp)}</s> <span class="off">${Math.floor((1 - product.price / product.mrp) * 100)}% off</span>`}`;

const stockNote = stock => stock > 0 && stock <= 10 && html`<span class="low">Only ${stock} left</span>`;

export const card = product => html`<li class="card ${product.stock > 0 ? "" : "sold"}">
  <a class="card-link" href="#/product/${product.product_id}">
    <span class="tile">${photo(product)}</span>
    <span class="card-name">${product.product_name}</span>
  </a>
  <span class="card-unit">${product.unit ?? product.category ?? ""} ${stockNote(product.stock)}</span>
  <div class="card-foot"><div>${price(product)}</div>${stepperBox(product)}</div>
</li>`;

export const grid = products => html`<ul class="grid">${products.map(card)}</ul>`;
const blankCard = html`<li class="card blank" aria-hidden="true"><span class="tile"></span><span></span><span></span></li>`;
export const loadingGrid = (n = 12) => html`<div role="status" aria-busy="true"><span class="sr">Loading products</span><ul class="grid">${Array(n).fill(blankCard)}</ul></div>`;
export const loading = html`<div class="page note" role="status" aria-busy="true">Loading…</div>`;

export const message = (title, text, link, label) => html`<div class="page empty">
  <h1 tabindex="-1">${title}</h1><p>${text}</p><a class="btn" href="${link}">${label}</a></div>`;

// ---------- Forms ----------
export const field = (name, label, { type = "text", value = "", hint, required = true, ...rest } = {}) => html`<div class="field">
  <label for="f-${name}">${label}${!required && html` <span>(optional)</span>`}</label>
  <input id="f-${name}" name="${name}" type="${type}" value="${value}" ${required ? "required" : ""} aria-describedby="e-${name}"
    ${Object.entries(rest).map(([key, v]) => html`${key}="${v}" `)}>
  ${hint && html`<small>${hint}</small>`}<p class="field-error" id="e-${name}"></p></div>`;

export const formValues = form => Object.fromEntries(new FormData(form));

export function showFormError(form, error) {
  for (const box of form.querySelectorAll(".field-error")) box.textContent = "";
  for (const input of form.querySelectorAll("[aria-invalid]")) input.removeAttribute("aria-invalid");
  const general = form.querySelector(".form-error");
  general.textContent = "";
  if (!error) return;
  let first;
  for (const [name, text] of Object.entries(error.fields ?? {})) {
    const input = form.elements[name];
    if (!input) continue;
    form.querySelector(`#e-${name}`).textContent = text;
    input.setAttribute("aria-invalid", "true");
    first ??= input;
  }
  if (first) first.focus();
  else general.textContent = error.message;
}

// Runs a form's work once: the button is off until it finishes, and errors stay next to the fields
export async function submitForm(form, work) {
  const button = form.querySelector("[type=submit]");
  if (button.disabled) return;
  showFormError(form, null);
  button.disabled = true;
  try {
    await work(formValues(form));
  } catch (error) {
    showFormError(form, error);
  } finally {
    button.disabled = false;
  }
}
