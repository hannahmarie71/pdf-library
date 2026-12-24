/* Collections: groups of PDFs to search in. One is filled by a rule, by dragging PDFs onto it,
   or both. The line under the search box says which one is being searched. */
const FIELDS = [
  ["title", "Title", [["has", "contains"], ["not", "doesn’t contain"]], "history, handbook  (comma: or)"],
  ["author", "Author", [["has", "contains"], ["not", "doesn’t contain"]], "Smith, Jones  (comma: or)"],
  ["source", "Journal, publisher", [["has", "contains"], ["not", "doesn’t contain"]], "Brill, Oxford  (comma: or)"],
  ["year", "Year", [["min", "from"], ["max", "up to"]], "1990"],
  ["pages", "Length", [["min", "at least"], ["max", "at most"]], "100"],
  ["kind", "Type", [["is", "is"], ["not", "isn’t"]]],
  ["about", "Subject", [["is", "is"], ["not", "isn’t"]]],
  ["says", "Words inside", [["has", "include"], ["not", "don’t include"]], "ritual, “social memory”  (comma: or)"],
];
const FIELD = Object.fromEntries(FIELDS.map((f) => [f[0], f]));
const EXAMPLE = { name: "Ugaritic textbooks", rule: { any: false, if: [
  { f: "title", op: "has", v: "ugaritic" },
  { f: "title", op: "has", v: "grammar, dictionary, manual, primer, handbook, introduction to, vocabulary" },
  { f: "pages", op: "min", v: 100 }] } };

import { adds, keys } from "/static/keys.js";

export function initCollections(ctx) {
  const { $, esc, fmt, byId, toast, post } = ctx;
  const btn = $("#collBtn"), off = $("#collOff"), took = $("#collPicked"), shelf = $("#shelf"), card = $("#collEdit"), listEl = $("#list");
  let all = [], gone = [], kinds = [], subjects = [], chosen = null, draft = null, seq = 0, open = "";
  const find = (id) => all.find((c) => c.id === id);
  const count = (n) => `${fmt(n)} PDF${n === 1 ? "" : "s"}`;

  /* ── data ── */
  async function load() {
    const mine = ++seq;
    try {
      const d = await (await fetch("/api/collections")).json();
      if (mine !== seq || !d.collections) return;
      all = d.collections.map((c) => ({ ...c, docs: new Set(c.docs), mine: new Set(c.mine) }));
      gone = d.gone || []; kinds = d.kinds; subjects = d.subjects;
      ctx.ancient(subjects.reduce((n, [g, , k]) => n + (g === "Bible books" ? k : 0), 0) >= 5);
      if (chosen != null && !find(chosen)) chosen = null;
      draw();
      if (open) drawShelf();
    } catch (err) { console.warn("collections", err); }
  }
  /* before the app quits, what is on its way must arrive */
  const busy = new Set();
  const send = (body) => { const p = post("/api/collections", body); busy.add(p); p.finally(() => busy.delete(p)).catch(() => {}); return p; };
  async function settle() { while (busy.size) await Promise.allSettled([...busy]); }
  async function again() { await load(); ctx.collectionsChanged(); }

  /* ── which one is being searched ── */
  function draw() {
    const c = find(chosen);
    btn.innerHTML = `<span>Collection</span><b>${esc(draft ? draft.name.trim() || "New collection" : c ? c.name : "All PDFs")}</b><svg viewBox="0 0 10 6" width="9" height="6" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M1 1l4 4 4-4"/></svg>`;
    btn.classList.toggle("on", !!c && !draft);
    btn.disabled = !!draft;
    took.hidden = !picked.size;
    off.hidden = !c || !!draft || !!picked.size;
    if (picked.size) took.innerHTML = `${fmt(picked.size)} selected <button class="quiet">Clear</button>`;
  }
  function choose(id) {
    closeShelf();
    if (chosen === id) return;
    chosen = id;
    draw();
    ctx.update();
  }
  off.onclick = () => choose(null);
  took.onclick = (e) => { if (e.target.closest("button")) clearPicked(); };

  /* ── the list of collections: a menu, and where PDFs are dropped ── */
  function drawShelf() {
    const drop = open === "drop";
    const row = (c) => `<div class="sh${c.id === chosen && !drop ? " on" : ""}" data-coll="${c.id}"><button class="sh-n"><span>${esc(c.name)}</span><i>${fmt(c.docs.size)}</i></button>${drop ? "" : `<button class="sh-e" data-edit="${c.id}" title="Change its name or rule, or delete it">Edit</button>`}</div>`;
    shelf.innerHTML = (drop ? "" : `<div class="sh${chosen == null ? " on" : ""}" data-coll=""><button class="sh-n"><span>All PDFs</span></button></div>`) + all.map(row).join("") +
      `<div class="sh new" data-new><button class="sh-n"><span>New collection…</span></button></div>` +
      (drop ? "" : (all.length || !ctx.hasTitle("ugaritic") ? "" : `<div class="sh" data-example><button class="sh-n"><span>Example: ${esc(EXAMPLE.name)}…</span></button></div>`) +
        (gone.length ? `<details><summary>Recently deleted (${fmt(gone.length)})</summary>${gone.map((c) => `<div class="sh" data-gone="${c.id}"><span class="sh-n"><span>${esc(c.name)}</span></span><button class="sh-e">Restore</button></div>`).join("")}</details>` : "") +
        `<p class="small">Searches stay inside the collection you choose. Drag PDFs from the list to add them; ${keys("⌘-click")} takes several.</p>`);
  }
  function openShelf(how, low = false) {
    open = how;
    drawShelf();
    shelf.classList.toggle("drop", how === "drop");
    shelf.hidden = false;
    const top = $("#scope").getBoundingClientRect().bottom + 7, box = $("#side").getBoundingClientRect();
    shelf.style.maxHeight = (box.bottom - top) * (how === "drop" ? 0.46 : 0.8) + "px";
    shelf.style.top = low ? "auto" : top - box.top + "px";
    shelf.style.bottom = low ? "14px" : "auto";
    shelf.scrollTop = 0;
    btn.setAttribute("aria-expanded", how === "menu");
  }
  function closeShelf() { if (!open) return; open = ""; shelf.hidden = true; shelf.innerHTML = ""; btn.setAttribute("aria-expanded", "false"); }
  btn.onclick = () => (open ? closeShelf() : openShelf("menu"));
  shelf.addEventListener("click", (e) => {
    const b = e.target.closest("button"), row = e.target.closest(".sh");
    if (!b || !row || open !== "menu") return;
    const name = gone.find((c) => c.id === +row.dataset.gone)?.name;
    if (row.dataset.gone) step({ do: "undelete", id: +row.dataset.gone }).then((ok) => ok && toast(`Collection “${name}” is back`));
    else if (b.dataset.edit) edit({ id: +b.dataset.edit });
    else if ("new" in row.dataset) edit({});
    else if ("example" in row.dataset) edit({ name: EXAMPLE.name, rule: EXAMPLE.rule });
    else choose(row.dataset.coll ? +row.dataset.coll : null);
  });
  document.addEventListener("pointerdown", (e) => { if (open === "menu" && !shelf.contains(e.target) && !btn.contains(e.target)) closeShelf(); });

  /* ── putting PDFs in and taking them out ── */
  async function put(id, on, ids, missing = 0) {
    const c = find(id);
    if (!c) return;
    let did;
    try { did = await send({ do: "put", id, on, docs: ids }); }
    catch (err) { return toast(`That didn’t work: ${err.message || err}`); }
    await again();
    const n = did.docs.length, others = missing ? ` ${missing === 1 ? "One file isn’t" : `${fmt(missing)} files aren’t`} in your library.` : "";
    if (!n) return toast((on ? ids.length === 1 ? `Already in “${c.name}”.` : `All of them are already in “${c.name}”.` : `Not in “${c.name}”.`) + others);
    const said = (yes) => `${n === 1 ? "" : count(n) + " "}${yes ? n === 1 ? "Added to" : "added to" : n === 1 ? "Taken out of" : "taken out of"} “${c.name}”`;
    const undo = ctx.record(
      async () => { if (await step({ do: "restore", id, was: did.was })) toast(said(!on)); },
      async () => { if (await step({ do: "put", id, on, docs: did.docs })) toast(said(on)); });
    toast(said(on) + (others && "." + others), "Undo", undo);
  }
  /* one step back or forward */
  async function step(body) {
    try { await send(body); } catch (err) { toast(`That didn’t work: ${err.message || err}`); return false; }
    await again();
    return true;
  }

  /* ── taking several: ⌘-click and ⇧-click ── */
  const picked = new Set();
  let anchor = null;
  function paint() { for (const el of listEl.querySelectorAll(".item")) el.classList.toggle("sel", picked.has(+el.dataset.id)); draw(); }
  function clearPicked() { if (picked.size) { picked.clear(); anchor = null; paint(); } }
  listEl.addEventListener("click", (e) => {
    const out = e.target.closest("[data-out]"), it = e.target.closest(".item");
    if (out) { e.stopImmediatePropagation(); put(chosen, false, [+out.dataset.out]); return; }
    if (!it) return;
    const id = +it.dataset.id;
    if (!adds(e) && !e.shiftKey) return clearPicked();
    e.preventDefault(); e.stopImmediatePropagation();
    const rows = [...listEl.querySelectorAll(".item")].map((x) => +x.dataset.id), from = rows.indexOf(anchor), to = rows.indexOf(id);
    if (e.shiftKey && from >= 0) for (const x of rows.slice(Math.min(from, to), Math.max(from, to) + 1)) picked.add(x);
    else { picked.has(id) && !e.shiftKey ? picked.delete(id) : picked.add(id); anchor = id; }
    paint();
  }, true);

  /* ── dragging PDFs from the list ── */
  let drag = null, ghost = null;
  listEl.addEventListener("dragstart", (e) => e.preventDefault());                // covers are pictures; the browser would drag those
  listEl.addEventListener("pointerdown", (e) => {
    const it = e.target.closest(".item");
    if (!it || e.button || e.metaKey || e.shiftKey || e.ctrlKey || draft || e.target.closest("button, a")) return;
    drag = { id: +it.dataset.id, x: e.clientX, y: e.clientY, ids: null, over: null };
  });
  document.addEventListener("pointermove", (e) => {
    if (!drag || drag.dead) return;
    if (!drag.ids) {
      if (Math.hypot(e.clientX - drag.x, e.clientY - drag.y) < 7) return;
      drag.ids = picked.has(drag.id) ? [...picked] : [drag.id];
      const d = byId(drag.id), r = listEl.getBoundingClientRect();
      ghost = Object.assign(document.createElement("div"), { id: "ghost", innerHTML: drag.ids.length > 1 ? `<b>${count(drag.ids.length)}</b>` : `<b>${esc(d?.title || "PDF")}</b>` });
      document.body.append(ghost);
      document.body.classList.add("dragging");
      openShelf("drop", e.clientY < r.top + r.height / 2);              // on the half where the pointer isn't
    }
    e.preventDefault();
    ghost.style.transform = `translate(${Math.min(e.clientX + 12, innerWidth - 60)}px, ${e.clientY + 10}px)`;
    aim(e.clientX, e.clientY);
  });
  const rowAt = (x, y) => { const el = document.elementFromPoint(x, y)?.closest?.("#shelf .sh"); return el || null; };
  const light = (row) => { shelf.querySelectorAll(".over").forEach((el) => el !== row && el.classList.remove("over")); row?.classList.add("over"); };
  let creep = 0;
  function aim(x, y) {
    const row = rowAt(x, y);
    light(row);
    const r = shelf.getBoundingClientRect(), way = x < r.left || x > r.right || y < r.top || y > r.bottom ? 0 : y < r.top + 26 ? -4 : y > r.bottom - 26 ? 4 : 0;
    clearInterval(creep);
    if (way) creep = setInterval(() => { shelf.scrollTop += way; light(rowAt(x, y)); }, 16);    // a long list moves on at its edges
    return row;
  }
  function endDrag() {
    const was = drag;
    drag = null;
    clearInterval(creep);
    ghost?.remove(); ghost = null;
    document.body.classList.remove("dragging");
    if (open === "drop") closeShelf();
    return was;
  }
  document.addEventListener("pointerdown", () => drag && endDrag(), true);      // the last one never ended
  document.addEventListener("pointerup", (e) => {
    if (!drag) return;
    const row = drag.ids && !drag.dead ? rowAt(e.clientX, e.clientY) : null, target = row && { ...row.dataset }, was = endDrag();
    if (!was.ids) return;
    const swallow = (c) => { c.stopPropagation(); c.preventDefault(); };                    // letting go is not a click
    window.addEventListener("click", swallow, { capture: true, once: true });
    setTimeout(() => window.removeEventListener("click", swallow, true), 0);
    if (target) dropped(target, was.ids);
  });
  document.addEventListener("pointercancel", () => drag && endDrag());
  window.addEventListener("blur", () => drag && endDrag());
  function dropped(target, ids, missing = 0) {
    clearPicked();
    if ("new" in target) edit({ docs: ids });
    else if (target.coll) put(+target.coll, true, ids, missing);
  }

  /* ── files dragged in from Finder ── */
  const files = (e) => [...(e.dataTransfer?.types || [])].includes("Files");
  document.addEventListener("dragover", (e) => {
    if (!files(e)) return;
    e.preventDefault();                                                  // or the page would be replaced by the file
    if (draft) { e.dataTransfer.dropEffect = "none"; return; }
    e.dataTransfer.dropEffect = "copy";
    if (open !== "drop") { ctx.openSide(); openShelf("drop"); }
    aim(e.clientX, e.clientY);
  });
  document.addEventListener("dragleave", (e) => { if (files(e) && !e.relatedTarget) endDrag(); });
  document.addEventListener("drop", async (e) => {
    if (!files(e)) return;
    e.preventDefault();
    const row = rowAt(e.clientX, e.clientY), target = row && { ...row.dataset }, list = [...e.dataTransfer.files];
    endDrag();
    if (draft || !list.length) return;
    const got = (await Promise.all(list.map(inLibrary))).filter((x) => x != null), missing = list.length - got.length;
    if (!got.length) return toast(`${list.length === 1 ? "That file isn’t" : "Those files aren’t"} in your library. Put new PDFs in the folder the app copies from, and they are added by themselves.`, "", null, 7000);
    if (target) dropped(target, [...new Set(got)], missing);
    else if (got.length === 1) ctx.openDoc(got[0]);
    else toast("Drop them on a collection to add them to it.");
  });
  async function inLibrary(f) {
    try {
      const part = (b) => new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(String(r.result).split(",")[1] || ""); r.onerror = no; r.readAsDataURL(b); });
      return (await post("/api/collections", { do: "which", size: f.size, head: await part(f.slice(0, 65536)), tail: await part(f.slice(Math.max(0, f.size - 65536))) })).doc;
    } catch { return null; }
  }

  /* ── making and changing one ── */
  const blank = (f = "title") => ({ f, op: FIELD[f][2][0][0], v: f === "kind" || f === "about" ? [] : "" });
  function edit({ id = null, name = "", rule = null, docs = [] }) {
    const c = find(id);
    closeShelf(); clearPicked(); ctx.closePanels();
    $("#toast").hidden = true;                                           // it would lie over the buttons
    draft ={ id, name: c ? c.name : name, add: docs, back: false, docs: new Set(docs), was: ctx.remember(), seen: 0, info: null,
      rule: JSON.parse(JSON.stringify(c ? c.rule : rule || { any: false, if: docs.length ? [] : [blank()] })) };
    draw();
    ctx.setMode("library", false); $("#q").value = "";
    drawCard();
    preview();
    const n = card.querySelector("[data-name]");
    n.focus(); n.select();
  }
  function valueHTML(c, i) {
    const f = FIELD[c.f];
    if (c.f === "kind") return `<div class="tagset">${kinds.map(([k, n]) => `<button class="tag" data-kind="${esc(k)}" aria-pressed="${c.v.includes(k)}">${esc(k)}<i>${fmt(n)}</i></button>`).join("") || `<span class="small">Your PDFs are still being read.</span>`}</div>`;
    if (c.f === "about") {
      const groups = new Map();
      for (const [g, n, k] of subjects) { if (!groups.has(g)) groups.set(g, []); if (!c.v.includes(n)) groups.get(g).push([n, k]); }
      return `<div class="tagset">${c.v.map((v) => `<button class="tag" data-unabout="${esc(v)}" aria-pressed="true" title="Remove">${esc(v)}<i>×</i></button>`).join("")}<select data-about aria-label="Subject"><option value="">${c.v.length ? "or…" : "Choose…"}</option>${[...groups].map(([g, list]) => `<optgroup label="${esc(g)}">${list.map(([n, k]) => `<option value="${esc(n)}">${esc(n)} (${k})</option>`).join("")}</optgroup>`).join("")}</select></div>`;
    }
    const num = c.f === "year" || c.f === "pages";
    return `<input type="text" data-v ${num ? 'inputmode="numeric" maxlength="6" class="num"' : 'maxlength="400"'} value="${esc(c.v)}" placeholder="${esc(f[3])}" spellcheck="false" autocomplete="off" aria-label="${esc(f[1])}">${c.f === "pages" ? "<span>pages</span>" : ""}`;
  }
  function drawCard() {
    const r = draft.rule, opt = (list, v) => list.map(([k, l]) => `<option value="${k}"${k === v ? " selected" : ""}>${esc(l)}</option>`).join("");
    card.innerHTML = `<div class="card-h"><span>${draft.id ? "Collection" : "New collection"}</span></div>
      <input type="text" data-name maxlength="80" value="${esc(draft.name)}" placeholder="Name" spellcheck="false" autocomplete="off" aria-label="Name of the collection">
      <div class="card-h sub"><span>Rule</span></div>
      <p class="small">${r.if.length > 1 ? `Every PDF for which <select data-any aria-label="All or any">${opt([["", "all"], ["1", "any"]], r.any ? "1" : "")}</select> of this is true, also ones you add later.` : r.if.length ? "Every PDF for which this is true, also ones you add later." : "Without a rule, it holds only the PDFs you drag onto it."}</p>
      ${r.if.map((c, i) => `<div class="cond" data-i="${i}"><select data-f aria-label="What to look at">${opt(FIELDS, c.f)}</select><select data-op aria-label="How">${opt(FIELD[c.f][2], c.op)}</select><button class="x" data-rm title="Remove this line" aria-label="Remove this line">×</button><div class="val">${valueHTML(c, i)}</div></div>`).join("")}
      <button class="quiet" data-more>+ ${r.if.length ? "Add a line" : "Add a rule"}</button>
      <p class="said" aria-live="polite"></p>
      <div class="card-f"><button class="strong" data-save>${draft.id ? "Save" : "Create"}</button><button data-cancel>Cancel</button>${draft.id ? `<span class="grow"></span><button data-delete>Delete</button>` : ""}</div>`;
    card.hidden = false;
    placeCard();
    say();
  }
  function placeCard() {
    if (card.hidden) return;
    const s = $("#side").getBoundingClientRect(), top = $("#scope").getBoundingClientRect().top - 8, w = card.offsetWidth;
    card.style.left = Math.max(10, Math.min(innerWidth - w - 14, s.right + 14)) + "px";
    card.style.top = Math.max(12, Math.min(top, innerHeight - 440)) + "px";
    card.style.maxHeight = innerHeight - card.getBoundingClientRect().top - 14 + "px";
  }
  window.addEventListener("resize", placeCard);
  function say(problem = "") {
    const el = card.querySelector(".said"), i = draft.info;
    if (!el) return;
    el.classList.toggle("bad", !!problem);
    if (problem) { el.textContent = problem; return; }
    if (!i) { el.textContent = "Looking…"; return; }
    const hand = i.mine + draft.add.length;
    el.innerHTML = `<b>${count(draft.docs.size)}</b>${draft.docs.size ? ", shown in the list" : ""}${hand ? `, ${fmt(hand)} put in by hand` : ""}.${i.waiting ? " Your PDFs are still being read, so more may follow." : ""}` +
      (i.out ? ` ${draft.back ? `The ${fmt(i.out)} you took out ${i.out === 1 ? "comes" : "come"} back when you save.` : `${fmt(i.out)} you took out ${i.out === 1 ? "stays" : "stay"} out. <button class="quiet" data-back>Put ${i.out === 1 ? "it" : "them"} back</button>`}` : "");
  }
  let timer = 0;
  function preview(wait = 0) {
    clearTimeout(timer);
    const d = draft, n = ++d.seen;
    timer = setTimeout(async () => {
      try {
        const r = await post("/api/collections", { do: "try", id: d.id || 0, rule: d.rule, back: d.back });
        if (draft !== d || n !== d.seen) return;
        d.info = r;
        d.docs = new Set([...r.docs, ...d.add]);
        say();
        ctx.update();
      } catch (err) { if (draft === d && n === d.seen) say(`That didn’t work: ${err.message || err}`); }
    }, wait);
  }
  function closeCard() {
    clearTimeout(timer);
    if (card.contains(document.activeElement)) document.activeElement.blur();
    card.hidden = true; card.innerHTML = "";
    const was = draft.was;
    draft = null;
    draw();
    return was;
  }
  /* back to what the list showed before, unless something else was looked up meanwhile */
  const leave = (was) => (ctx.mode() === "library" && !$("#q").value ? ctx.recall(was) : ctx.update());
  const cancel = () => leave(closeCard());
  async function save() {
    const d = draft;
    if (!d || d.saving) return;
    if (!d.name.trim()) { say("Give it a name first."); card.querySelector("[data-name]").focus(); return; }
    d.saving = true;
    const old = find(d.id), before = old && { do: "save", id: old.id, name: old.name, rule: old.rule }, now = { name: d.name, rule: d.rule };
    let did;
    try { did = await send({ do: "save", id: d.id || 0, ...now, back: d.back, docs: d.add }); }
    catch (err) { d.saving = false; if (draft === d) say(`Not saved: ${err.message || err}.`); return; }
    const was = draft === d ? closeCard() : null;
    if (!d.id && !d.add.length) chosen = did.id;
    await load();
    if (was) leave(was); else ctx.update();
    if (before) ctx.record(async () => { if (did.was && Object.keys(did.was).length) await step({ do: "restore", id: did.id, was: did.was }); if (await step(before)) toast(`“${before.name}” is as it was`); },
      async () => { if (await step({ do: "save", id: did.id, ...now, back: d.back })) toast(`“${did.name}” changed again`); });
    else ctx.record(async () => { if (await step({ do: "delete", id: did.id })) toast(`Collection “${did.name}” removed again`); }, async () => { if (await step({ do: "undelete", id: did.id })) toast(`Collection “${did.name}” is back`); });
    if (d.add.length) toast(`Collection “${did.name}” made, with ${count(find(did.id)?.docs.size || 0)}`, "Show it", () => { ctx.setMode("library", false); $("#q").value = ""; chosen = null; choose(did.id); });
    else toast(before ? `“${did.name}” saved` : `Collection “${did.name}” made. Searches now stay inside it.`);
  }
  async function remove() {
    const id = draft.id, name = find(id)?.name || "", was = closeCard();
    try { await send({ do: "delete", id }); }
    catch (err) { leave(was); return toast(`That didn’t work: ${err.message || err}`); }
    if (chosen === id) chosen = null;
    await load();
    leave(was);
    const undo = ctx.record(async () => { if (await step({ do: "undelete", id })) toast(`Collection “${name}” is back`); }, async () => { if (await step({ do: "delete", id })) toast(`Collection “${name}” deleted`); });
    toast(`Collection “${name}” deleted. The PDFs themselves stay.`, "Undo", undo, 12000);
  }
  const lineOf = (el) => draft.rule.if[+el.closest(".cond")?.dataset.i];
  card.addEventListener("input", (e) => {
    if (!draft) return;
    if ("name" in e.target.dataset) { draft.name = e.target.value; draw(); if (card.querySelector(".said.bad")) say(); }
    else if ("v" in e.target.dataset) {
      if (e.target.classList.contains("num")) e.target.value = e.target.value.replace(/\D/g, "");
      lineOf(e.target).v = e.target.value;
      preview(260);
    }
  });
  card.addEventListener("change", (e) => {
    const s = e.target.dataset, c = draft && lineOf(e.target);
    if (!draft || e.target.tagName !== "SELECT") return;
    if ("any" in s) draft.rule.any = !!e.target.value;
    else if ("op" in s) c.op = e.target.value;
    else if ("about" in s) { if (e.target.value) c.v.push(e.target.value); drawCard(); }
    else if ("f" in s) {
      const i = draft.rule.if.indexOf(c), text = (f) => ["title", "author", "source", "says"].includes(f);
      draft.rule.if[i] = { ...blank(e.target.value), ...(text(c.f) && text(e.target.value) ? { v: c.v } : {}) };
      drawCard();
      card.querySelector(`.cond[data-i="${i}"] :is([data-v], [data-about])`)?.focus();
    }
    preview();
  });
  card.addEventListener("click", (e) => {
    const b = e.target.closest("button"), s = b?.dataset;
    if (!b || !draft) return;
    if ("save" in s) save();
    else if ("cancel" in s) cancel();
    else if ("delete" in s) remove();
    else if ("back" in s) { draft.back = true; preview(); }
    else if ("more" in s) { draft.rule.if.push(blank()); drawCard(); [...card.querySelectorAll("[data-v]")].pop()?.focus(); preview(); }
    else if ("rm" in s) { draft.rule.if.splice(+b.closest(".cond").dataset.i, 1); drawCard(); preview(); }
    else if (s.kind) { const c = lineOf(b), on = !c.v.includes(s.kind); c.v = on ? [...c.v, s.kind] : c.v.filter((k) => k !== s.kind); b.setAttribute("aria-pressed", on); preview(); }
    else if (s.unabout) { const c = lineOf(b); c.v = c.v.filter((k) => k !== s.unabout); drawCard(); preview(); }
  });
  card.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && e.target.tagName === "INPUT") { e.preventDefault(); "name" in e.target.dataset || !draft.name.trim() ? save() : preview(); }
  });

  /* Esc: the innermost thing first */
  function key(e, typing) {
    if (e.key !== "Escape") return false;
    if (drag?.ids && !drag.dead) { const d = drag; endDrag(); drag = { ...d, dead: true }; return true; }
    if (open) { closeShelf(); return true; }
    if (picked.size && !typing) { clearPicked(); return true; }
    return false;
  }

  /* Esc closes the card only when nothing else wanted it */
  function lastKey(e, typing) {
    if (e.key !== "Escape" || !draft) return false;
    if (typing && card.contains(document.activeElement)) { document.activeElement.blur(); return true; }
    if (/INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return false;      // it emptied the search box
    cancel();
    return true;
  }

  return {
    load, settle, put, choose, key, lastKey, draw,
    /* the PDFs to show now, or null for all */
    scope: () => (draft ? draft.docs : find(chosen)?.docs || null),
    asks: () => (draft ? `&only=${[...draft.docs].join(",")}` : chosen != null ? `&in=${chosen}` : ""),
    name: () => (draft ? draft.name.trim() || "the new collection" : find(chosen)?.name || ""),
    waiting: () => !draft && !!find(chosen)?.waiting,
    drafting: () => !!draft,
    all: () => all.map((c) => ({ id: c.id, name: c.name, has: (d) => c.docs.has(d) })),
    isPicked: (id) => picked.has(id),
    outButton: (id) => (!draft && find(chosen)?.docs.has(id) ? `<button class="out" data-out="${id}" title="Take out of “${esc(find(chosen).name)}”" aria-label="Take out of this collection">×</button>` : ""),
  };
}
