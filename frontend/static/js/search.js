// The search box with suggestions while typing.
import { get } from "./api.js";
import { $, html, money, photo } from "./ui.js";

export function setupSearch() {
  const input = $("searchInput"), box = $("suggestions"), clear = $("searchClear");
  let timer, running, active = -1;

  const close = () => {
    clearTimeout(timer);
    running?.abort();
    box.hidden = true;
    active = -1;
    input.setAttribute("aria-expanded", "false");
    input.removeAttribute("aria-activedescendant");
  };
  const show = content => { box.innerHTML = content; box.hidden = false; active = -1; input.setAttribute("aria-expanded", "true"); };

  async function suggest(text) {
    running?.abort();
    running = new AbortController();
    try {
      const found = await get(`/search?limit=6&q=${encodeURIComponent(text)}`, { signal: running.signal });
      show(found.length ? html`${found.map((p, i) => html`<li role="option" id="s${i}" aria-selected="false" data-go="#/product/${p.product_id}">
          <span class="tile">${photo(p)}</span><span>${p.product_name}<small>${p.category}</small></span><strong>${money(p.price)}</strong></li>`)}
          <li role="option" id="s${found.length}" aria-selected="false" data-go="#/search/${encodeURIComponent(text)}">See all results for “${text}”</li>`
        : html`<li class="none" role="option" aria-disabled="true">No products match “${text}”</li>`);
    } catch (error) {
      if (error.name !== "AbortError") show(html`<li class="none" role="option" aria-disabled="true">${error.message}</li>`);
    }
  }

  const go = hash => { close(); input.blur(); location.hash = hash; };
  input.oninput = () => {
    const text = input.value.trim();
    clear.hidden = !input.value;
    if (!text) return close();
    clearTimeout(timer);
    timer = setTimeout(() => suggest(text), 200);
  };
  input.onkeydown = event => {
    const options = [...box.querySelectorAll("[data-go]")];
    if (event.key === "Escape") return close();
    if (box.hidden || !options.length || !["ArrowDown", "ArrowUp"].includes(event.key)) return;
    event.preventDefault();
    options[active]?.setAttribute("aria-selected", "false");
    active = (active + (event.key === "ArrowDown" ? 1 : active < 0 ? 0 : -1) + options.length) % options.length;
    options[active].setAttribute("aria-selected", "true");
    input.setAttribute("aria-activedescendant", options[active].id);
  };
  // mousedown would take focus away and close the list before the click arrives
  box.onmousedown = event => event.preventDefault();
  box.onclick = event => { const option = event.target.closest("[data-go]"); if (option) go(option.dataset.go); };
  input.onblur = close;
  $("searchForm").onsubmit = event => {
    event.preventDefault();
    const text = input.value.trim();
    const chosen = active >= 0 && box.querySelectorAll("[data-go]")[active];
    if (chosen) go(chosen.dataset.go);
    else if (text) go(`#/search/${encodeURIComponent(text)}`);
  };

  return {
    clear() { input.value = ""; clear.hidden = true; close(); input.focus(); },
    set(text) { if (document.activeElement !== input) { input.value = text; clear.hidden = !text; } },
  };
}
