/* Small pictures of first pages. They load a few at a time, only for what is on
   screen, and step aside while a PDF is opening. */
export function initCovers({ store, esc, root, busy }) {
  const have = new Map();                                  // document -> picture that is ready, or false when there is none
  const wanted = new Set();
  let running = 0, on = store.get("covers", true);
  root.dataset.covers = on ? "on" : "off";

  const html = (d) => {
    const src = have.get(d.id);
    return `<span class="cv${src ? " in" : ""}" data-cover="${d.id}" data-v="${d.size || 0}" aria-hidden="true">${src ? `<img src="${src}" alt="">` : `<b>${esc((d.title || "").replace(/^(the|a|an)\s+/i, "").replace(/^[^\p{L}\p{N}]+/u, "")[0] || "")}</b>`}</span>`;
  };
  const io = new IntersectionObserver((entries) => {
    for (const e of entries) {
      const el = e.target.querySelector(".cv");
      if (!el) continue;
      const src = have.get(+el.dataset.cover);
      if (e.isIntersecting && src) put(el, src);
      if (e.isIntersecting && src === undefined) wanted.add(el); else wanted.delete(el);
    }
    go();
  });
  function watch(box) { if (on) for (const el of box.querySelectorAll(".item, .book")) if (!el.querySelector(".cv.in")) io.observe(el); }
  function go() {
    while (on && running < 2 && wanted.size && !busy()) {
      const el = wanted.values().next().value, id = +el.dataset.cover;
      wanted.delete(el);
      if (!el.isConnected) continue;
      if (have.has(id)) { put(el, have.get(id)); continue; }
      running++;
      load(id, el.dataset.v).then((src) => { running--; put(el, src); go(); });
    }
  }
  const load = (id, v) => new Promise((done) => {
    const im = new Image(), src = `/api/cover/${id}?v=${v}`;
    im.onload = () => { have.set(id, src); done(src); };
    im.onerror = () => { have.set(id, false); done(false); };
    im.src = src;
  });
  function put(el, src) {
    if (!src || el.querySelector("img")) return;
    const im = Object.assign(new Image(), { src, alt: "" });
    im.className = "new";
    el.append(im);
    el.classList.add("in");
  }
  function set(v) { on = v; store.set("covers", v); root.dataset.covers = v ? "on" : "off"; if (!v) wanted.clear(); }
  return { html, watch, go, set, isOn: () => on, ready: (id) => (on && have.get(id)) || null };
}
