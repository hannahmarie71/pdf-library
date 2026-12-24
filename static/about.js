/* The "About this PDF" card: who cites it, the passages it comes back to, which collections
   it is in, and what responds to the pointer in the text. */
export function initAbout(ctx) {
  const { V, $, esc, fmt, byId } = ctx;
  const box = $("#about"), btn = $("#aboutBtn");
  let info = null;

  function redraw() {
    btn.hidden = V.id == null;
    btn.textContent = info?.id === V.id && info.by ? `Cited in ${fmt(info.by)}` : "About";
  }
  async function opened(id, again = false) {
    if (!again) { info = null; hide(); }                   // again: the library was read further; leave the card open
    redraw();
    const token = V.token;
    try {
      const d = await (await fetch(`/api/about?doc=${id}`)).json();
      if (token !== V.token) return;
      info = { ...d, id };
      redraw();
    } catch {}
  }
  function show() {
    const d = byId(V.id);
    if (!d) return;
    ctx.hideCards(); ctx.closePanels();
    const i = info?.id === V.id ? info : { by: 0, to: 0, passages: [] }, on = ctx.kinds(), groups = d.external ? [] : ctx.collections.all();
    box.innerHTML = `<div class="card-h"><span>About this PDF</span></div>
      <p class="entry"><b>${esc(d.author || "")}</b>${d.author ? ". " : ""}${esc(d.title)}${d.year ? `. ${esc(d.year)}` : ""}</p>
      ${i.by || i.to ? `<div class="card-h sub"><span>Citations in your library</span></div><div class="card-f first">${i.by ? `<button data-way="by" class="strong">Cited in ${fmt(i.by)} of your PDFs</button>` : ""}${i.to ? `<button data-way="to">Cites ${fmt(i.to)} of your PDFs</button>` : ""}</div>` : ""}
      ${i.passages.length ? `<div class="card-h sub"><span>Passages it returns to</span></div><div class="tagset">${i.passages.map((p) => `<button class="tag" data-passage="${esc(p.q)}" title="Find ${esc(p.l)} in this PDF">${esc(p.l)}<i>${p.n} pp</i></button>`).join("")}</div>` : ""}
      ${groups.length ? `<div class="card-h sub"><span>Collections</span></div><div class="checks">${groups.map((c) => `<label><input type="checkbox" data-coll="${c.id}"${c.has(V.id) ? " checked" : ""}>${esc(c.name)}</label>`).join("")}</div>` : ""}
      <div class="card-h sub"><span>Clickable in the text</span></div>
      <div class="tagset switches">${[["verse", "Verses"], [0, "Gods & people"], [1, "Places"], [2, "Texts & subjects"]].map(([k, l]) => `<button class="tag" data-intext="${k}" aria-pressed="${on.has(k)}">${esc(l)}</button>`).join("")}</div>`;
    box.hidden = false;
    box.scrollTop = 0;
    const r = btn.getBoundingClientRect(), w = box.offsetWidth;
    box.style.maxHeight = innerHeight - r.bottom - 24 + "px";
    box.style.left = Math.max(10, Math.min(innerWidth - w - 14, r.left - 14)) + "px";
    box.style.top = r.bottom + 8 + "px";
  }
  function hide() {
    if (box.hidden) return;
    const had = box.contains(document.activeElement) || document.activeElement === document.body;
    box.hidden = true; box.innerHTML = "";
    if (had && V.pdf) ctx.scroller.focus({ preventScroll: true });      // Space and the arrows scroll again
  }
  btn.onclick = () => (box.hidden ? show() : hide());
  box.addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    if (b.dataset.way) { hide(); ctx.showCites(V.id, b.dataset.way); }
    else if (b.dataset.passage) { hide(); ctx.findHere(b.dataset.passage); }
    else if (b.dataset.intext) { const k = b.dataset.intext === "verse" ? "verse" : +b.dataset.intext; ctx.toggleKind(k); b.setAttribute("aria-pressed", ctx.kinds().has(k)); }
  });
  box.addEventListener("change", async (e) => {
    const id = +e.target.dataset.coll, doc = V.id;
    if (!id) return;
    e.target.disabled = true;
    await ctx.collections.put(id, e.target.checked, [doc]);
    sync();
  });
  /* the ticks as they are now, also after ⌘Z */
  function sync() {
    if (box.hidden) return;
    const now = ctx.collections.all();
    for (const el of box.querySelectorAll("[data-coll]")) { el.disabled = false; el.checked = !!now.find((c) => c.id === +el.dataset.coll)?.has(V.id); }
  }
  document.addEventListener("pointerdown", (e) => { if (!box.hidden && !box.contains(e.target) && !e.target.closest("#aboutBtn, #toast")) hide(); });
  function key(e) {
    if (e.key === "Escape" && !box.hidden) { hide(); return true; }
    return false;
  }
  return { opened, hide, key, redraw, sync };
}
