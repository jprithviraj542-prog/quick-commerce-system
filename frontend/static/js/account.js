// Login, registration, account page and the location dialog.
import { get, isLoggedIn, send, setToken } from "./api.js";
import { loadCart } from "./cart.js";
import { addressForm, addressLines, savedPlace } from "./orders.js";
import { $, field, html, icon, loading, showFormError, submitForm, toast } from "./ui.js";

const signedIn = async (email, password) => {
  setToken((await send("POST", "/auth/login", { email, password })).access_token);
  await loadCart();
};

export function loginPage(view, done) {
  return () => {
    view.innerHTML = html`<div class="page auth"><h1 tabindex="-1">Log in</h1>
      <form class="form" novalidate>${field("email", "Email", { type: "email", autocomplete: "username", maxlength: 100 })}
        ${field("password", "Password", { type: "password", autocomplete: "current-password" })}
        <p class="form-error" role="alert"></p><button class="btn wide" type="submit">Log in</button></form>
      <p>New to QuickKart? <a href="#/register">Create an account</a></p></div>`;
    view.querySelector("form").onsubmit = event => {
      event.preventDefault();
      submitForm(event.target, async v => { await signedIn(v.email, v.password); await done(); });
    };
    return "Log in";
  };
}

export function registerPage(view, done) {
  return () => {
    view.innerHTML = html`<div class="page auth"><h1 tabindex="-1">Create an account</h1>
      <form class="form" novalidate>${field("customer_name", "Full name", { autocomplete: "name", maxlength: 100 })}
        ${field("email", "Email", { type: "email", autocomplete: "username", maxlength: 100 })}
        ${field("city", "City", { required: false, value: savedPlace().city ?? "", autocomplete: "address-level2", maxlength: 50 })}
        ${field("password", "Password", { type: "password", autocomplete: "new-password", hint: "At least 8 characters" })}
        <p class="form-error" role="alert"></p><button class="btn wide" type="submit">Create account</button></form>
      <p>Already have an account? <a href="#/login">Log in</a></p></div>`;
    view.querySelector("form").onsubmit = event => {
      event.preventDefault();
      submitForm(event.target, async v => {
        await send("POST", "/auth/register", v);
        await signedIn(v.email, v.password);
        await done();
      });
    };
    return "Create an account";
  };
}

export async function accountPage(view) {
  view.innerHTML = loading;
  let [user, addresses] = await Promise.all([get("/me"), get("/addresses")]);
  return () => {
    const draw = adding => {
      view.innerHTML = html`<div class="page narrow"><h1 tabindex="-1">Your account</h1>
        <section class="panel"><h2>${user.customer_name}</h2><p>${user.email}</p>
          <div class="actions"><a class="btn" href="#/orders">Your orders</a><button type="button" class="btn quiet" id="logout">Log out</button></div>
          <p class="note">Logging out ends your session on every device.</p></section>
        <section class="panel"><h2>Saved addresses</h2>
          ${addresses.length ? html`<ul class="addresses">${addresses.map(a => html`<li><span>${addressLines(a)}</span>
            <button type="button" class="link" data-delete="${a.address_id}">Delete<span class="sr"> address at ${a.line1}</span></button></li>`)}</ul>` : !adding && html`<p>No addresses saved yet.</p>`}
          ${adding ? addressForm("accountAddress", user) : html`<button type="button" class="btn quiet" id="addAddress">Add address</button>`}
          <p class="form-error" id="accountError" role="alert"></p></section></div>`;
      $("logout").onclick = async event => {
        event.target.disabled = true;
        try {
          await send("POST", "/auth/logout");
        } catch (error) {
          if (isLoggedIn()) { event.target.disabled = false; $("accountError").textContent = error.message; return; }
        }
        setToken("");
        await loadCart();
        toast("You are logged out");
        location.hash = "#/";
      };
      for (const button of view.querySelectorAll("[data-delete]")) button.onclick = async () => {
        button.disabled = true;
        try {
          await send("DELETE", `/addresses/${button.dataset.delete}`);
          addresses = addresses.filter(a => String(a.address_id) !== button.dataset.delete);
          draw();
          view.querySelector("h1").focus();
        } catch (error) { button.disabled = false; $("accountError").textContent = error.message; }
      };
      if (!adding) { $("addAddress").onclick = () => { draw(true); $("f-full_name").focus(); }; return; }
      $("accountAddress").onsubmit = event => {
        event.preventDefault();
        submitForm(event.target, async values => {
          addresses = [await send("POST", "/addresses", values), ...addresses];
          draw();
          toast("Address saved");
        });
      };
    };
    draw();
    return "Your account";
  };
}

// ---------- Delivery location ----------
export function drawPlace() {
  const { city, pincode } = savedPlace();
  $("placeName").textContent = city ? `${city} ${pincode}` : "Select location";
}

export async function openLocation() {
  const dialog = $("dialog");
  const addresses = isLoggedIn() ? await get("/addresses").catch(() => []) : [];
  const place = savedPlace();
  dialog.innerHTML = html`<div class="head"><h2 id="dialogTitle">Delivery location</h2><button type="button" class="icon-btn" id="closeDialog" aria-label="Close">${icon("close")}</button></div>
    ${addresses.length > 0 && html`<ul class="places">${addresses.map((a, i) => html`<li><button type="button" data-place="${i}">${addressLines(a)}</button></li>`)}</ul><p class="note">Or enter another place</p>`}
    <form class="form" novalidate>${field("city", "City", { value: place.city ?? "", maxlength: 50, autocomplete: "address-level2" })}
      ${field("pincode", "PIN code", { value: place.pincode ?? "", inputmode: "numeric", maxlength: 6, autocomplete: "postal-code" })}
      <p class="form-error" role="alert"></p><button class="btn wide" type="submit">Use this location</button></form>
    <p class="note">This fills in your address at checkout. The demo does not check delivery areas.</p>`;
  const use = ({ city, pincode }) => {
    localStorage.setItem("quickkart_place", JSON.stringify({ city, pincode }));
    drawPlace();
    dialog.close();
  };
  $("closeDialog").onclick = () => dialog.close();
  for (const button of dialog.querySelectorAll("[data-place]")) button.onclick = () => use(addresses[button.dataset.place]);
  dialog.querySelector("form").onsubmit = event => {
    event.preventDefault();
    const form = event.target, city = form.elements.city.value.trim(), pincode = form.elements.pincode.value.trim();
    const fields = {};
    if (!city) fields.city = "Enter your city";
    if (!/^[1-9][0-9]{5}$/.test(pincode)) fields.pincode = "Enter a 6-digit PIN code";
    if (Object.keys(fields).length) showFormError(form, { fields });
    else use({ city, pincode });
  };
  dialog.showModal();
}
