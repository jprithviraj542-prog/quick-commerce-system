// The cart lives on the server. This file keeps the latest copy and tells the page when it changes.
import { get, isLoggedIn, send } from "./api.js";

const EMPTY = { items: [], total_items: 0, subtotal: 0, delivery_fee: 0, total: 0, free_delivery_over: 0 };
export let cart = EMPTY;
const listeners = [];
export const onCartChange = callback => listeners.push(callback);

function save(next) {
  cart = next;
  listeners.forEach(callback => callback());
}

const line = productId => cart.items.find(item => item.product_id === productId);
export const cartQuantity = productId => line(productId)?.quantity ?? 0;

// Changes run one after another, so fast clicks always start from the latest number
let queue = Promise.resolve();
function next(work) {
  const result = queue.then(work);
  queue = result.catch(() => {});
  return result;
}

export const loadCart = () => next(async () => save(isLoggedIn() ? await get("/cart") : EMPTY));

export const changeBy = (productId, step) => next(async () => {
  const item = line(productId);
  if (!item) {
    if (step > 0) save(await send("POST", "/cart/items", { product_id: productId, quantity: step }));
    return;
  }
  const quantity = item.quantity + step;
  const path = `/cart/items/${item.cart_item_id}`;
  save(quantity > 0 ? await send("PATCH", path, { quantity }) : await send("DELETE", path));
});

export const removeLine = productId => next(async () => {
  const item = line(productId);
  if (item) save(await send("DELETE", `/cart/items/${item.cart_item_id}`));
});

export const clearCart = () => next(async () => save(await send("DELETE", "/cart")));
