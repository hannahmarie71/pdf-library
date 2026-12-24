import "/static/older.js";
import { keys } from "/static/keys.js";
import * as pdfjsLib from "/static/vendor/pdf.min.mjs";
import { initPeek } from "/static/peek.js";
import { initMarks } from "/static/marks.js";
import { initCovers } from "/static/covers.js";
import { initAbout } from "/static/about.js";
import { initCollections } from "/static/collections.js";
pdfjsLib.GlobalWorkerOptions.workerSrc = "/static/worker.js";

const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt = (n) => Number(n).toLocaleString();
const store = {
  get: (k, d) => { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } },
  set: (k, v) => localStorage.setItem(k, JSON.stringify(v)),
};

/* ───────────────────────── state ───────────────────────── */
let docs = [];
let byId = new Map();
let mode = "library";
let sortKey = store.get("sort", "title");
let searchSeq = 0;
let activeId = null;

const V = {            // viewer state
  pdf: null, id: null, scale: 1, fit: true, baseW: 612, baseH: 792,
  divs: [], rendered: new Map(), near: new Set(), observer: null, token: 0,
  terms: [], heb: [], hitPages: [], hit: null, seek: null,      // find: matching pages, the match shown, the match to show next
  ask: 0, asking: false, strict: false,                 // find: which question is being answered; are the terms exact passages?
  cur: 1, aim: null, stay: null,                       // current page, page being travelled to, position we chose for the reader
  shapes: new Map(), held: new Set(), flash: null,
  zooming: false, look: store.get("look", store.get("night", false) ? "night" : "white"),      // how pages look: white, paper or night
};

/* ───────────────────────── theme ───────────────────────── */
const root = document.documentElement;
root.dataset.theme = store.get("theme", matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
$("#themeBtn").onclick = () => {
  root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
  store.set("theme", root.dataset.theme);
};

/* ───────────────────────── sidebar ───────────────────────── */
function setSide(open) {
  const app = $("#app");
  if (open !== app.classList.contains("wide")) return;
  app.classList.toggle("wide", !open);
  store.set("side", open);
  peek.hide(); marks.hideBar(); marks.closePop();
  setTimeout(() => { if (V.pdf && V.fit && Math.abs(fitScale() - V.scale) > 0.02) zoom.fit(); }, 270);      // the page takes up the new room
}
window.toggleSide = () => setSide($("#app").classList.contains("wide"));       // also the Mac app's View menu
if (!store.get("side", true)) $("#app").classList.add("wide");
$("#hideSide").onclick = $("#showSide").onclick = () => window.toggleSide();

/* ───────────────────────── library ───────────────────────── */
let opening = false;                                     // a PDF is on its way: covers wait
const covers = initCovers({ store, esc, root, busy: () => opening });
const coversBtn = $("#coversBtn");
function showCovers(on) {
  covers.set(on);
  coversBtn.setAttribute("aria-pressed", on);
  coversBtn.title = on ? "Hide the covers" : "Show the covers";
}
showCovers(covers.isOn());
coversBtn.onclick = () => { showCovers(!covers.isOn()); renderRecent(); update(); };
async function loadLibrary() {
  const r = await fetch("/api/library");
  const data = await r.json();
  docs = data.docs;
  const outside = [...byId.values()].filter((d) => d.external);
  byId = new Map([...docs, ...outside].map((d) => [d.id, d]));
  const pages = docs.reduce((a, d) => a + (d.pages || 0), 0);
  $("#count").textContent = docs.length ? `${fmt(docs.length)} documents · ${fmt(pages)} pages` : "No documents yet";
  $("#welcomeLede").textContent = docs.length ? `${fmt(docs.length)} documents, ${fmt(docs.filter((d) => d.has_text).length)} of them searchable. Everything stays on this computer.` : "Everything stays on this computer.";
  $("#welcomeLede").title = data.library || "";
  renderRecent();
  if (mode === "library" && !citing) renderLibrary(true);      // where the reader is in the list stays the same
}

function sorted(list) {
  const k = sortKey;
  const text = (s) => (s || "").toLowerCase().replace(/^(the|a|an|\W)+\s*/i, "");
  const cmp = {
    title: (a, b) => text(a.title).localeCompare(text(b.title)),
    author: (a, b) => (a.author || "~").toLowerCase().localeCompare((b.author || "~").toLowerCase()) || text(a.title).localeCompare(text(b.title)),
    "year-desc": (a, b) => (b.year || 0) - (a.year || 0),
    "year-asc": (a, b) => (a.year || 9999) - (b.year || 9999),
    pages: (a, b) => b.pages - a.pages,
    added: (a, b) => b.added - a.added,
    cited: (a, b) => (b.cited || 0) - (a.cited || 0) || text(a.title).localeCompare(text(b.title)),
  }[k];
  return [...list].sort(cmp);
}

function itemHTML(d, extra = "", more = "", inList = true) {
  const meta = [];
  if (!d.has_text) meta.push(`<span class="chip warn" title="No text layer — can’t be searched">scan</span>`);
  else if (d.has_text === 2) meta.push(`<span class="chip" title="A scan. Your Mac has read its words, so it can be searched.">scan</span>`);
  if (extra) meta.push(extra);
  if (d.cited && sortKey === "cited" && mode === "library") meta.push(`<span class="chip hits">cited in ${fmt(d.cited)}</span>`);
  if (d.extra) meta.push(`<span class="x">${esc(d.extra)}</span>`);
  return `<div class="item ${d.id === activeId ? "active" : ""}${inList && collections.isPicked(d.id) ? " sel" : ""}" data-id="${d.id}" role="button" tabindex="0">
    ${covers.html(d)}<div class="tx"><div class="t">${esc(d.title)}</div>
    <div class="a">${esc(d.author || "Unknown author")}<span class="y">${d.year ? ` · ${esc(d.year)}` : ""}${d.pages ? ` · ${fmt(d.pages)} pp` : ""}</span></div>
    ${meta.length ? `<div class="m">${meta.join("")}</div>` : ""}</div>${inList && !citing ? collections.outButton(d.id) : ""}${more}
  </div>`;
}

let shown = 0;
const PAGE = 200;
function renderLibrary(more = false) {
  const q = $("#q").value.trim().toLowerCase();
  const words = q.split(/\s+/).filter(Boolean);
  let list = docs;
  if (words.length) {
    list = docs.filter((d) => {
      const hay = `${d.title} ${d.author} ${d.year} ${d.extra} ${d.name}`.toLowerCase();
      return words.every((w) => hay.includes(w));
    });
  }
  const scope = collections.scope(), name = collections.name();
  if (scope) list = list.filter((d) => scope.has(d.id));
  list = sorted(list);
  $("#sortWrap").hidden = false;
  $("#listInfo").textContent = words.length ? `${fmt(list.length)} of ${fmt(scope ? scope.size : docs.length)}` : scope ? `${fmt(list.length)} PDF${list.length === 1 ? "" : "s"}` : "";
  if (!more || !shown) shown = PAGE;
  const slice = list.slice(0, shown);
  let html = slice.map((d) => itemHTML(d)).join("");
  if (list.length > shown) html += `<div class="more"><button id="moreBtn">Show ${fmt(Math.min(PAGE, list.length - shown))} more</button></div>`;
  if (!list.length) {
    html = docs.length
      ? words.length ? `<div class="empty"><b>Nothing by that name${scope ? ` in “${esc(name)}”` : ""}</b>Try fewer words, or search <a href="#" id="goText" style="color:var(--accent)">inside ${scope ? "these PDFs" : "every PDF"}</a> for “${esc(q)}”.${scope && !collections.drafting() ? `<br><br><button class="quiet" data-everywhere>Look in all PDFs</button>` : ""}</div>`
        : collections.drafting() ? `<div class="empty"><b>No PDFs yet</b>What the rule finds appears here.</div>`
        : collections.waiting() ? `<div class="empty"><b>Your PDFs are still being read</b>This collection fills up once that is done, in a minute or two.</div>`
        : `<div class="empty"><b>“${esc(name)}” is empty</b>Choose “All PDFs” above, then drag PDFs from the list onto it. Or give it a rule.</div>`
      : `<div class="empty"><b>Your library is empty</b>The PDFs are still being read. Give it a moment…</div>`;
  }
  const keep = more ? $("#list").scrollTop : 0;
  $("#list").innerHTML = html;
  $("#list").scrollTop = keep;
  covers.watch($("#list"));
  $("#moreBtn")?.addEventListener("click", () => { shown += PAGE; renderLibrary(true); });
  $("#goText")?.addEventListener("click", (e) => { e.preventDefault(); setMode("text"); });
}

/* ───────────────────────── full-text search ───────────────────────── */
function snippetHTML(s) {
  return esc(s).replace(/\u0002\u0002/g, "<mark>").replace(/\u0003\u0003/g, "</mark>").replace(/[\u0000-\u001f]/g, "");
}

let exact = "";                                          // the search that was asked for letter by letter
let thing = "";                                          // the search that was asked for as a name: Mot the god, in any spelling, and not "mot"
function leadHTML(res, q) {
  const go = (text, label, n = "") => `<button class="tag" data-ask="${esc(text)}">${esc(label)}${n ? `<i>${fmt(n)}</i>` : ""}</button>`;
  const p = res.passage, rest = p?.rest ? " " + p.rest : "";
  if (res.name) return `<div class="lead"><b>${esc(res.name)}</b><span>, however it is written. PDFs that say most about it come first.</span>
      <button class="quiet" data-thing="">Search for the word instead</button></div>`;
  const word = (w) => `<button class="tag" data-ask="${esc(w.q)}" title="${esc(w.g)}">${w.l === "uga" ? "Ugaritic " : ""}<bdi>${esc(w.w)}</bdi>${w.g ? `<i>${esc(w.g.length > 26 ? w.g.slice(0, 25) + "…" : w.g)}</i>` : ""}</button>`;
  const named = res.thing ? `<div class="tagset"><button class="tag" data-thing="${esc(res.thing.name)}" title="${esc(res.thing.name)} in any spelling, and nothing else that is spelled like it">Only ${esc(res.thing.name)}, by name<i>${fmt(res.thing.n)}</i></button></div>` : "";
  if (res.word) {
    const w = res.word, one = w.words.length === 1;
    const head = w.phrase ? `<b><bdi>${esc(q)}</bdi></b><span>, with or without vowel points</span>` : w.root ? `<b>Root <bdi>${esc(w.root)}</bdi></b><span>: every word from it, in Hebrew letters and transliteration.</span>`
      : exact === q ? `<b><bdi>${esc(q)}</bdi></b><span>: only this form.</span>` : `<b><bdi>${esc(one ? w.words[0].w : q)}</bdi></b>${one && w.words[0].g ? ` <span>“${esc(w.words[0].g)}”</span>` : ""}<span>, in every form, in Hebrew letters and transliteration.</span>`;
    const chips = [...(one && !w.root ? [] : w.words.map(word)), ...(w.roots || []).map((r) => `<button class="tag" data-ask="${esc(r.q)}">Every word from the root <bdi>${esc(r.l)}</bdi></button>`), ...(w.more || []).map((r) => `<button class="tag" data-ask="${esc(r.q)}">${esc(r.l)}<i>${esc(r.g)}</i></button>`)].join("");
    return `<div class="lead">${head}${chips ? `<div class="tagset">${chips}</div>` : ""}${named}${w.root || w.phrase ? "" : exact === q ? `<button class="quiet" data-exact="">Every form of the word</button>` : `<button class="quiet" data-exact="1">Only exactly as I typed it</button>`}</div>`;
  }
  const hint = res.words?.length ? `<div class="tagset">${res.words.map(word).join("")}</div>` : "";
  const who = named + hint;
  if (p) {
    const more = [p.chapter ? go(p.chapter.q + rest, `All of ${p.chapter.label}`, p.chapter.more).replace("<i>", "<i>+") : "", ...(p.verses || []).map((v) => go(v.q + rest, v.v, v.n))].join("");
    return `<div class="lead"><b>${esc(p.label)}</b>${p.rest ? ` with “${esc(p.rest)}”` : ""}<span>, however it is written</span>${p.verses?.length ? `<small>Most discussed:</small>` : ""}${more ? `<div class="tagset">${more}</div>` : ""}
      <button class="quiet" data-exact="1">Search for these exact letters instead</button></div>`;
  }
  if (exact === q) return `<div class="lead"><span>Only this exact spelling.</span> <button class="quiet" data-exact="">Include other spellings</button></div>`;
  return res.also?.length || who ? `<div class="lead">${res.also?.length ? `<span>Also finds</span> ${res.also.slice(0, 7).map((s) => `<i>${esc(s)}</i>`).join(", ")}${res.also.length > 7 ? " …" : ""} <button class="quiet" data-exact="1">Exact spelling only</button>` : ""}${who}</div>` : "";
}
let drawnIn = "";                                        // the collection the results on screen were looked for in
async function runTextSearch(keep = false) {
  const q = $("#q").value.trim(), narrow = collections.asks(), name = narrow && collections.name();
  drawnIn = narrow;
  $("#sortWrap").hidden = true;
  if (!q) {
    $("#listInfo").textContent = "";
    $("#list").innerHTML = `<div class="empty"><b>Search inside ${narrow ? `“${esc(name)}”` : "every PDF"}</b>${!ancient ? "Type a word, or a phrase in quotes like “cultural memory”." : `Type a word, a phrase in quotes like “day of atonement”, or a passage: <a href="#" data-ask="Isa 27:1">Isa 27:1</a>, <a href="#" data-ask="Ps 82">Ps 82</a>, <a href="#" data-ask="KTU 1.5 I">KTU 1.5 I</a>.<br><br>Hebrew and Ugaritic: a word like <a href="#" data-ask="מלך">מלך</a> or <a href="#" data-ask="bʿl">bʿl</a>, or a root like <a href="#" data-ask="√qdš">√qdš</a> or <a href="#" data-ask="√y-ṯ-b">y-ṯ-b</a>.`}</div>`;
    return;
  }
  const seq = ++searchSeq;
  if (exact !== q) exact = "";
  if (thing !== q) thing = "";
  $("#listInfo").textContent = "Searching…";
  const res = await (await fetch(`/api/${thing ? "named" : "search"}?q=${encodeURIComponent(q)}${exact ? "&exact=1" : ""}${narrow}`)).json();
  if (seq !== searchSeq) return;
  if (!res.docs.length && res.reading) {
    $("#listInfo").textContent = "";
    $("#list").innerHTML = `<div class="empty"><b>Your PDFs are still being read</b>Verses can be found once that is done, in a minute or two.</div>`;
    return;
  }
  if (!res.docs.length) {
    $("#listInfo").textContent = "0 results";
    $("#list").innerHTML = leadHTML(res, q) + `<div class="empty"><b>No matches</b>${narrow ? `Nothing in “${esc(name)}” ${res.passage ? "mentions this passage" : `contains “${esc(q)}”`}.<br><br><button class="quiet" data-everywhere>Search all PDFs</button>` : res.passage ? "None of your PDFs mention this passage." : `Nothing in your PDFs contains “${esc(q)}”.`}${res.error ? "<br><small>" + esc(res.error) + "</small>" : ""}</div>`;
    return;
  }
  $("#listInfo").textContent = `${fmt(res.total_pages)} page${res.total_pages === 1 ? "" : "s"} in ${fmt(res.total_docs)} document${res.total_docs === 1 ? "" : "s"}${res.total_docs > res.docs.length ? ` · best ${res.docs.length} shown` : ""}`;
  const top = keep ? $("#list").scrollTop : 0;
  $("#list").innerHTML = (res.reading ? `<div class="lead"><span>Your PDFs are still being read, so this list isn’t complete yet.</span></div>` : "") + leadHTML(res, q) + resultsHTML(res.docs);
  $("#list").scrollTop = top;
  covers.watch($("#list"));
}
const resultsHTML = (list) => list.map((d) => {
  const full = byId.get(d.id) || d;
  const hits = d.hits ? `<span class="chip hits">${fmt(d.hits)} page${d.hits === 1 ? "" : "s"}</span>` : "";
  const sn = d.snippets.map((s) => `<div class="sn" data-id="${s.doc || d.id}" data-page="${s.page}"><span class="pn">p. ${s.page}</span><span>${snippetHTML(s.snippet)}</span></div>`).join("");
  return itemHTML(full, hits, `<div class="sns">${sn}</div>`);
}).join("");

/* who cites a PDF, and which PDFs it cites: shown in the list like search results */
let citing = null;
async function showCites(id, way) {
  citing = { id, way };
  setSide(true);
  const seq = ++searchSeq;
  $("#sortWrap").hidden = true;
  $("#listInfo").textContent = "Looking…";
  const res = await (await fetch(`/api/cited?doc=${id}&way=${way}`)).json();
  if (seq !== searchSeq) return;
  const title = byId.get(id)?.title || res.title || "";
  citing.find = res.find || "";
  $("#listInfo").textContent = `${fmt(res.total_docs)} PDF${res.total_docs === 1 ? "" : "s"}${res.total_pages ? `, ${fmt(res.total_pages)} pages` : ""}`;
  $("#list").innerHTML = `<div class="lead"><span>${collections.asks() ? "All your" : "Your"} PDFs ${way === "by" ? "that cite" : "cited in"}</span> <b>${esc(title)}</b> <button class="quiet" data-endcites>Close this list</button></div>` + (resultsHTML(res.docs) || `<div class="empty"><b>None found</b></div>`);
  $("#list").scrollTop = 0;
  covers.watch($("#list"));
}

/* ───────────────────────── search box wiring ───────────────────────── */
let ancient = false;                                     // has the library books on the Bible and its world? Then hints mention verses and roots
function setMode(m, draw = true) {
  mode = m;
  document.querySelectorAll(".modes button").forEach((b) => b.classList.toggle("on", b.dataset.mode === m));
  coversBtn.hidden = m === "marks";
  $("#q").placeholder = { library: "Search titles and authors…", text: ancient ? "Words, Isa 27:1, מלך or √mlk" : "Words, or “an exact phrase”", marks: "Search your highlights…" }[m];
  if (draw) update();
}
function update(keep = false) {
  searchSeq++;                                         // a slow search must not overwrite another tab
  citing = null;
  if (mode === "library") return renderLibrary();
  if (mode === "text") return runTextSearch(keep);
  $("#sortWrap").hidden = true;
  marks.renderList($("#q").value.trim());
}
function searchFor(q) { $("#q").value = q; setSide(true); setMode("text"); }
function searchName(name) { thing = name; exact = ""; searchFor(name); }
let debounce;
$("#q").addEventListener("input", () => {
  clearTimeout(debounce);
  debounce = setTimeout(() => update(), mode === "text" ? 280 : 60);
});
$("#q").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && mode === "library" && $("#q").value.trim()) { e.preventDefault(); setMode("text"); }
  if (e.key === "Escape") { $("#q").value = ""; $("#q").blur(); update(); }
});
document.querySelectorAll(".modes button").forEach((b) => (b.onclick = () => setMode(b.dataset.mode)));
$("#sort").value = sortKey;
$("#sort").onchange = (e) => { sortKey = e.target.value; store.set("sort", sortKey); renderLibrary(); };

$("#list").addEventListener("click", (e) => {
  const ask = e.target.closest("[data-ask]"), ex = e.target.closest("[data-exact]"), who = e.target.closest("[data-thing]");
  if (who) { if (who.dataset.thing) return searchName(who.dataset.thing); thing = ""; return runTextSearch(); }
  if (e.target.closest("[data-everywhere]")) return collections.choose(null);
  if (ask) { e.preventDefault(); return searchFor(ask.dataset.ask); }
  if (ex) { exact = ex.dataset.exact ? $("#q").value.trim() : ""; return runTextSearch(); }
  if (e.target.closest("[data-endcites]")) return update();
  const words = citing ? citing.way === "by" ? citing.find : "" : mode === "text" ? $("#q").value.trim() : "", plain = !citing && (thing ? "name" : !!exact);
  const sn = e.target.closest(".sn");
  if (sn) return openDoc(+sn.dataset.id, +sn.dataset.page, words, { plain });
  const it = e.target.closest(".item");
  if (it) openDoc(+it.dataset.id, null, words, { plain });
});
$("#list").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && e.target.classList.contains("item")) e.target.click();
});

/* ───────────────────────── recent ───────────────────────── */
function pushRecent(id) {
  const r = [id, ...store.get("recent", []).filter((x) => x !== id)].slice(0, 6);
  store.set("recent", r);
}
const pageOf = (p) => (Array.isArray(p) ? p[0] : p || 1);
function renderRecent() {
  const items = store.get("recent", []).map((id) => byId.get(id)).filter(Boolean), pos = store.get("pos", {});
  const book = (d) => `<div class="book" data-id="${d.id}" role="button" tabindex="0" title="${esc(d.title)}">${covers.html(d)}
    <b>${esc(d.title)}</b><small>p. ${fmt(pageOf(pos[d.id]))}${d.pages ? ` of ${fmt(d.pages)}` : ""}</small></div>`;
  $("#recent").innerHTML = !items.length ? "" : `<h3>Pick up where you left off</h3>` + (covers.isOn() ? `<div class="shelf">${items.map(book).join("")}</div>` : items.map((d) => itemHTML(d, "", "", false)).join(""));
  covers.watch($("#recent"));
}
$("#recent").onclick = (e) => { const it = e.target.closest("[data-id]"); if (it) openDoc(+it.dataset.id); };
$("#recent").onkeydown = (e) => { if (e.key === "Enter" && e.target.dataset.id) e.target.click(); };

/* ───────────────────────── viewer ───────────────────────── */
const scroller = $("#scroller");
const pagesEl = $("#pages");

async function openDoc(id, page = null, terms = "", { y = null, x = null, at, keepBack = false, plain = false } = {}) {
  const d = byId.get(id);
  if (!d) return;
  if (!keepBack) peek.clearBack();
  if (id === V.id && V.pdf) {                          // already open: just go there
    if (page) goToPage(page, { y, x, at });
    if (terms || page) {
      $("#findq").value = terms || "";
      if (terms && page) V.seek = { n: page, which: "first" };
      docFind(terms || "", !page, plain);
    }
    focusPages();
    return;
  }
  activeId = id;
  document.querySelectorAll(".item").forEach((el) => el.classList.toggle("active", +el.dataset.id === id));
  $("#welcome").hidden = true;
  $("#viewer").hidden = false;
  $("#vTitle").textContent = d.title;
  $("#vMeta").textContent = [d.author, d.year, d.extra].filter(Boolean).join("  ·  ");
  document.title = `${d.title} — PDF Library`;
  if (!d.external) pushRecent(id);
  window.webkit?.messageHandlers?.doc?.postMessage({ path: d.path || "", title: d.title });

  const mine = ++V.token;
  closePDF();
  $("#findq").value = terms || "";
  $("#findCount").textContent = "";
  opening = true;
  clearTimeout(slowTimer);
  slowTimer = setTimeout(() => { $("#loading").hidden = false; }, 450);      // only said when it really takes a while

  const saved = store.get("pos", {})[id];
  const target = page || pageOf(saved);
  const spotIn = page ? { y, x, at } : Array.isArray(saved) ? { y: saved[1], at: 0.3 } : {};
  const front = stage(target === 1 && spotIn.y == null ? covers.ready(id) : null);
  const measured = fetch(`/api/sizes?doc=${id}`).then((r) => (r.ok ? r.json() : null)).catch(() => null);
  const done = () => { opening = false; clearTimeout(slowTimer); $("#loading").hidden = true; covers.go(); };

  let pdf, p1, shape;
  try {
    const task = pdfjsLib.getDocument({
      url: `/api/pdf/${id}`,
      cMapUrl: "/static/vendor/cmaps/", cMapPacked: true,
      standardFontDataUrl: "/static/vendor/standard_fonts/",
      rangeChunkSize: 524288, disableAutoFetch: true, disableStream: true,      // read only the parts that are looked at
    });
    task.onPassword = (give, reason) => {
      if (mine !== V.token) return task.destroy();       // already on to another PDF
      const pw = prompt(reason === 2 ? "That password didn’t work. Try again:" : "This PDF is protected. Enter its password:");
      if (pw === null) task.destroy(); else give(pw);
    };
    pdf = await task.promise;
    [p1, shape] = await Promise.all([pdf.getPage(1), Promise.race([measured, new Promise((ok) => setTimeout(ok, 700))])]);
  } catch (err) {
    if (mine !== V.token) return;
    done();
    pagesEl.innerHTML = `<div class="empty" style="color:#999"><b>Couldn’t open this file</b>${esc(err.message || err)}</div>`;
    return;
  }
  if (mine !== V.token) return pdf.destroy();
  V.pdf = pdf; V.id = id;
  const vp = p1.getViewport({ scale: 1 });
  V.baseW = vp.width; V.baseH = vp.height;
  V.fit = true;
  $("#pageTotal").textContent = `/ ${pdf.numPages}`;
  buildPages(shape?.runs, front);
  V.cur = Math.max(1, Math.min(pdf.numPages, target | 0));
  applyScale(fitScale());
  done();
  goToPage(target, spotIn);
  peek.showBack();
  if (terms) { if (page) V.seek = { n: target, which: "first" }; docFind(terms, !page, plain); } else V.terms = V.heb = [];
  focusPages();
  marks.load(id);
  about.opened(id);
  setTimeout(() => { if (mine === V.token) peek.load(id); }, 150);      // the page itself comes first
}
let slowTimer;
const focusPages = () => scroller.focus({ preventScroll: true });
function closePDF() {
  if (V.pdf) { try { V.pdf.destroy(); } catch {} V.pdf = null; }
  peek.reset(); marks.reset(); about.hide();
  resetPages(); V.hitPages = []; V.terms = []; V.heb = []; V.ask++; V.asking = false; V.id = null;
  $("#pageTotal").textContent = $("#pageNum").value = "";
  about.redraw();
}
/* While the file is read, show its cover (or a blank sheet) exactly where the first page will be. */
function stage(cover) {
  const w = Math.min(scroller.clientWidth - 56, 980), pg = document.createElement("div");
  pg.className = "pg";
  let img = null, ratio = 1.4;
  if (cover) {
    img = Object.assign(new Image(), { src: cover, alt: "", className: "front" });
    if (img.naturalWidth) ratio = img.naturalHeight / img.naturalWidth;
    pg.append(img);
  }
  pagesEl.style.setProperty("--scale-factor", 1);
  pg.style.setProperty("--w", w); pg.style.setProperty("--h", w * ratio);
  pagesEl.replaceChildren(pg);
  scroller.scrollTop = 0;
  scroller.classList.remove("enter"); void scroller.offsetWidth; scroller.classList.add("enter");
  return img;
}
function goHome() {
  if ($("#viewer").hidden) return;
  peek.clearBack();
  V.token++;
  closePDF();
  opening = false; clearTimeout(slowTimer); $("#loading").hidden = true;
  activeId = null;
  document.querySelectorAll(".item.active").forEach((el) => el.classList.remove("active"));
  $("#viewer").hidden = true;
  $("#welcome").hidden = false;
  document.title = "PDF Library";
  window.webkit?.messageHandlers?.doc?.postMessage({ path: "", title: "PDF Library" });
  renderRecent();
}
$("#homeBtn").onclick = goHome;

function fitScale() {
  const w = Math.min(scroller.clientWidth - 56, 980);
  return Math.max(0.05, Math.min(3, w / (+V.divs[V.cur - 1]?.style.getPropertyValue("--w") || V.baseW)));      // pages can differ in width
}

/* Page sizes are written in PDF points and multiplied by the --scale-factor
   CSS variable, so zooming only changes one number: pages, pictures and the
   selectable text all stretch at once, and are redrawn sharply afterwards. */
function resetPages() {
  V.observer?.disconnect();
  clearTimeout(settleTimer); cancelAnimationFrame(zoomFrame);
  zoomFrame = 0; pendingZoom = null; endPinch(); wheelAnchor = null; V.zooming = false; stopAiming();
  V.stay = V.seek = V.hit = V.flash = job = null; speed = 0;
  getSelection().removeAllRanges();
  for (const n of [...V.rendered.keys()]) dropPage(n);
  V.rendered.clear(); V.near.clear(); V.held.clear(); V.shapes.clear(); V.divs = [];
  pagesEl.innerHTML = "";
}

function buildPages(runs, front) {
  resetPages();
  V.observer = new IntersectionObserver((entries) => {
    for (const en of entries) {
      const n = +en.target.dataset.n;
      if (en.isIntersecting) V.near.add(n);
      else { V.near.delete(n); if (!V.zooming) dropPage(n); }
    }
    pump();
  }, { root: scroller, rootMargin: "2200px 0px" });
  const sizes = [];
  for (const [w, h, count] of runs || []) for (let k = 0; k < count; k++) sizes.push([w, h]);
  if (sizes.length !== V.pdf.numPages) sizes.length = 0;
  const frag = document.createDocumentFragment();
  for (let n = 1; n <= V.pdf.numPages; n++) {
    const div = document.createElement("div"), [w, h] = (n > 1 && sizes[n - 1]) || [V.baseW, V.baseH];
    div.className = "pg";
    div.dataset.n = n;
    div.style.setProperty("--w", w);
    div.style.setProperty("--h", h);
    div.innerHTML = `<div class="ph">${n}</div>`;
    if (n === 1 && front) div.replaceChildren(front);
    frag.appendChild(div);
    V.divs.push(div);
    V.observer.observe(div);
  }
  pagesEl.appendChild(frag);
}

/* Pages can differ in size. If one above the reader changes height once its
   real size is known, move the scroll position too so the text stays put. */
function setPageSize(div, w, h) {
  if (Math.abs(+div.style.getPropertyValue("--w") - w) < 0.6 && Math.abs(+div.style.getPropertyValue("--h") - h) < 0.6) return;
  const above = div.offsetTop + div.offsetHeight <= scroller.scrollTop;
  const before = div.offsetHeight;
  div.style.setProperty("--w", w);
  div.style.setProperty("--h", h);
  if (V.aim) toAim();                                  // still travelling to a page
  else if (above) { scroller.scrollTop += div.offsetHeight - before; if (V.stay) V.stay.top = scroller.scrollTop; }
}

/* One thing is drawn at a time, whatever is nearest to the reader first: pages in view,
   then their selectable text, then the neighbours. During a fast flick drawing waits,
   so it never competes with the movement. */
const MAX_PIXELS = 16777216;   // keeps very large zooms from exhausting memory
const FAST = 9;                // pixels per millisecond
let job = null, speed = 0, lastTop = 0, lastAt = 0, calmTimer;
function nextJob() {
  const top = scroller.scrollTop, h = scroller.clientHeight, mid = top + h * 0.4;
  const best = [null, null, null, null];
  const list = [...V.near].map((n) => {
    const a = V.divs[n - 1].offsetTop, b = a + V.divs[n - 1].offsetHeight;
    return { n, seen: a < top + h && b > top, far: a > mid ? a - mid : b < mid ? (mid - b) * 1.3 : 0 };
  }).sort((p, q) => p.far - q.far);
  for (const p of list) {
    const r = V.rendered.get(p.n), kind = !r || r.scale !== V.scale ? "page" : r.drawn && !r.text ? "text" : null;
    if (kind) best[(p.seen ? 0 : 2) + (kind === "text" ? 1 : 0)] ??= { ...p, kind };
  }
  return best.find(Boolean) || null;
}
function pump() {
  if (V.zooming || !V.pdf || speed > FAST) return;
  if (job && job.token === V.token) {
    if (job.kind !== "page" || !V.near.has(job.n)) return;
    const next = nextJob();                              // drawing a neighbour while the page in view is still blank?
    if (!(next?.kind === "page" && next.seen && next.n !== job.n) || inView(job.n)) return;
    V.rendered.get(job.n)?.task?.cancel();
    V.rendered.delete(job.n);
  }
  const mine = nextJob();
  if (!mine) { job = null; return; }
  job = mine;
  mine.token = V.token;
  (mine.kind === "page" ? drawPage(mine.n) : drawText(mine.n)).finally(() => { if (job === mine) { job = null; setTimeout(pump, 0); } });
}
const inView = (n) => { const d = V.divs[n - 1], top = scroller.scrollTop; return d.offsetTop < top + scroller.clientHeight && d.offsetTop + d.offsetHeight > top; };
const whenSlow = (go) => { if (speed > FAST) setTimeout(() => whenSlow(go), 40); else go(); };

async function drawPage(n) {
  V.rendered.get(n)?.task?.cancel();
  const token = V.token, div = V.divs[n - 1];
  const mine = { scale: V.scale, task: null, drawn: false, text: !!div.querySelector(".textLayer") };
  V.rendered.set(n, mine);
  const current = () => token === V.token && V.rendered.get(n) === mine;
  try {
    const page = await V.pdf.getPage(n);
    if (!current()) return;
    const base = page.getViewport({ scale: 1 });
    setPageSize(div, base.width, base.height);
    V.shapes.set(n, base.width / base.height);
    const wanted = mine.scale * Math.min(window.devicePixelRatio || 1, 2);
    const vp = page.getViewport({ scale: Math.min(wanted, Math.sqrt(MAX_PIXELS / (base.width * base.height))) });
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.floor(vp.width));
    canvas.height = Math.max(1, Math.floor(vp.height));
    mine.task = page.render({ canvasContext: canvas.getContext("2d"), viewport: vp });
    mine.task.onContinue = whenSlow;
    await mine.task.promise;
    if (!current()) { canvas.width = canvas.height = 0; return; }
    const old = div.querySelector("canvas"), front = div.querySelector(".front");
    div.querySelector(".ph")?.remove();
    if (!old && !front) canvas.className = "new";
    div.prepend(canvas);
    front?.remove();
    if (old) { old.remove(); old.width = old.height = 0; }
    V.held.delete(n);
    mine.drawn = true;
    marks.draw(n); peek.draw(n); showFlash(n);
  } catch (err) {
    if (err?.name === "RenderingCancelledException") { if (V.rendered.get(n) === mine) V.rendered.delete(n); return; }
    if (token === V.token) console.warn("page", n, err);     // stays marked as tried, so it isn't attempted for ever
  }
}

async function drawText(n) {
  const token = V.token, div = V.divs[n - 1], mine = V.rendered.get(n);
  mine.text = true;                                      // text scales by itself, so once is enough
  try {
    if (div.querySelector(".textLayer")) return;
    const page = await V.pdf.getPage(n);
    const tl = document.createElement("div");
    tl.className = "textLayer";
    await new pdfjsLib.TextLayer({ textContentSource: page.streamTextContent(), container: tl, viewport: page.getViewport({ scale: 1 }) }).render();
    if (token !== V.token || !V.rendered.has(n) || div.querySelector(".textLayer")) return;
    tl.querySelectorAll("span:not(.markedContent)").forEach((s) => (s.dataset.t = s.textContent));
    const letters = [...tl.querySelectorAll("span[data-t]")].map((s) => s.dataset.t).join(" ").replace(/\s+/g, " ").replace(/Reproduced with permission of the copyright owner\. ?Further reproduction prohibited without permission\.?/, "").replace(/\s/g, "").length;
    if (!letters) div.dataset.scan = "1";                // a picture of a page: no text to select
    if (letters < 40 && byId.get(V.id)?.has_text === 2) {
      await readScan(n, tl);                             // but the Mac may have read it: then matches can be shown
      if (token !== V.token || !V.rendered.has(n) || div.querySelector(".textLayer")) return;
    }
    tl.append(Object.assign(document.createElement("div"), { className: "endOfContent" }));
    tl.addEventListener("mousedown", () => tl.classList.add("selecting"));
    div.append(tl);
    highlight(tl);                                         // only now can it be measured where the words are
    if (V.seek?.n === n) showHit(n, V.seek.which);
    peek.verses(n, tl);
  } catch (err) { if (token === V.token) console.warn("text", n, err); }
}
/* Words recognised on a scan, laid invisibly over the picture where they stand, also if the page was scanned on its side. */
const ruler = document.createElement("canvas").getContext("2d");
async function readScan(n, tl) {
  const d = await (await fetch(`/api/scan?doc=${V.id}&page=${n}`)).json(), div = V.divs[n - 1];
  const w = +div.style.getPropertyValue("--w"), h = +div.style.getPropertyValue("--h");
  const lines = d.lines || [], onSide = ([text, , , wide, high]) => text.length > 3 && high * h > 1.5 * wide * w;
  const xs = lines.filter(onSide).map((l) => l[1]), up = xs.filter((x, i) => i && x > xs[i - 1]).length * 2 >= xs.length - 1;      // each line to the right of the last: the words run up the page
  for (const line of lines) {
    const [text, x, y, wide, high] = line, side = onSide(line), s = document.createElement("span"), size = Math.max(2, (side ? wide * w : high * h) * 0.72);
    ruler.font = `${size}px sans-serif`;
    s.className = "read"; s.dataset.t = s.textContent = text;
    const [left, top, turn] = !side ? [x, y + high * 0.12, ""] : up ? [x + wide * 0.12, y + high, "rotate(-90deg) "] : [x + wide * 0.88, y, "rotate(90deg) "];
    s.style.cssText = `left:${left * 100}%;top:${top * 100}%;font:calc(var(--scale-factor)*${size}px)/1.1 sans-serif;transform:${turn}scaleX(${(side ? high * h : wide * w) / Math.max(1, ruler.measureText(text).width)})`;
    tl.append(s, document.createElement("br"));
  }
}

function dropPage(n) {
  const rec = V.rendered.get(n);
  if (!rec) return;
  rec.task?.cancel();
  V.rendered.delete(n);
  V.pdf?.getPage(n).then((p) => { if (!V.rendered.has(n)) p.cleanup(); }).catch(() => {});      // let go of its pictures
  const div = V.divs[n - 1];
  const canvas = div.querySelector("canvas");
  if (canvas) { canvas.width = canvas.height = 0; canvas.remove(); }
  if (holdsSelection(div)) {                           // keep its words while they are part of a selection
    V.held.add(n);
    div.insertAdjacentHTML("afterbegin", `<div class="ph">${n}</div>`);
  } else div.innerHTML = `<div class="ph">${n}</div>`;
}
function holdsSelection(div) {
  const s = getSelection();
  return !!s.rangeCount && !s.isCollapsed && s.getRangeAt(0).intersectsNode(div);
}

/* Smooth text selection, as in Mozilla's own viewer: while dragging, an invisible
   sheet follows the selection so empty space never makes it leap across the page. */
let pointerDown = false, prevRange = null;
function settleText(tl) { const end = tl.querySelector(".endOfContent"); if (end) { tl.append(end); end.style.width = end.style.height = ""; } tl.classList.remove("selecting"); }
const settleAllText = () => pagesEl.querySelectorAll(".textLayer.selecting").forEach(settleText);
document.addEventListener("pointerdown", () => (pointerDown = true));
document.addEventListener("pointerup", () => { pointerDown = false; settleAllText(); });
window.addEventListener("blur", () => { pointerDown = false; settleAllText(); });
document.addEventListener("keyup", () => { if (!pointerDown) settleAllText(); });
document.addEventListener("selectionchange", () => {
  const sel = getSelection();
  if (!sel.rangeCount || sel.isCollapsed) {
    for (const n of V.held) if (!V.rendered.has(n) && V.divs[n - 1]) V.divs[n - 1].innerHTML = `<div class="ph">${n}</div>`;
    V.held.clear();
  }
  if (!sel.rangeCount || !pointerDown) { prevRange = null; return; }
  const range = sel.getRangeAt(0);
  pagesEl.querySelectorAll(".textLayer").forEach((tl) => (range.intersectsNode(tl) ? tl.classList.add("selecting") : tl.classList.contains("selecting") && settleText(tl)));
  const atStart = prevRange && (range.compareBoundaryPoints(Range.END_TO_END, prevRange) === 0 || range.compareBoundaryPoints(Range.START_TO_END, prevRange) === 0);
  let a = atStart ? range.startContainer : range.endContainer;
  if (a.nodeType === Node.TEXT_NODE) a = a.parentNode;
  if (a.matches?.("mark")) a = a.parentNode;
  const tl = a.parentElement?.closest(".textLayer"), end = tl?.querySelector(".endOfContent");
  if (end && end !== a) a.parentElement.insertBefore(end, atStart ? a : a.nextSibling);
  prevRange = range.cloneRange();
});

/* a short glow that shows where you landed */
function flash(n, box) { V.flash = { n, box }; if (V.rendered.has(n) && V.divs[n - 1].querySelector("canvas")) showFlash(n); }
function showFlash(n) {
  if (V.flash?.n !== n) return;
  const [x, y, w, h] = V.flash.box, i = document.createElement("i");
  V.flash = null;
  i.className = "flash";
  i.style.cssText = `left:${x * 100}%;top:${y * 100}%;width:${w * 100}%;height:${h * 100}%`;
  i.addEventListener("animationend", () => i.remove());
  V.divs[n - 1].append(i);
}

/* highlight search words inside a rendered text layer */
const fold = (s) => s.replace(/[^\x00-\x7f]/g, (c) => c.normalize("NFD")[0]);      // ā matches a, letter for letter
function termRegex() {
  if (!V.terms.length) return null;
  return new RegExp(`(?<![\\p{L}\\p{N}])(?:${V.terms.map((t) => fold(t).split(" ").join("[^\\p{L}\\p{N}]+")).join("|")})${V.strict === "name" ? "(?![\\p{L}\\p{N}])" : V.strict ? "(?!\\p{N})" : ""}`, V.strict === "name" ? "gu" : "giu");
}
function highlight(tl) {
  const re = termRegex(), pieces = re && V.strict === "name" ? inPieces(tl, re) : new Map();
  tl.querySelectorAll("span[data-t]").forEach((s) => {
    const t = s.dataset.t;
    if (pieces.has(s)) return markRanges(s, pieces.get(s));
    let out = "", at = 0;
    if (re) for (const m of fold(t).matchAll(re)) {
      const end = m.index + m[0].length;
      out += esc(t.slice(at, m.index)) + `<mark class="hit">${esc(t.slice(m.index, end))}</mark>`;
      at = end;
    }
    if (at) s.innerHTML = out + esc(t.slice(at));
    else if (s.firstElementChild) s.textContent = t;
  });
  if (V.heb.length) markHebrew(tl);
}
/* Some PDFs draw a transliterated word in pieces, b + ʿ + l: neighbours on a line are read together.
   Returns span -> what to mark in it, for words that run over more than one. */
function inPieces(tl, re) {
  const found = new Map();
  let run = [];
  const finish = () => {
    if (run.length > 1) {
      let at = 0;
      const parts = run.map((s) => { const from = at; at += s.dataset.t.length; return { s, from, to: at }; });
      const hits = [...fold(run.map((s) => s.dataset.t).join("")).matchAll(re)].map((m) => [m.index, m.index + m[0].length]);
      if (hits.some(([a, b]) => parts.some((p) => a < p.to && b > p.to)))
        for (const p of parts) { const mine = hits.filter(([a, b]) => a < p.to && b > p.from).map(([a, b]) => [Math.max(a, p.from) - p.from, Math.min(b, p.to) - p.from]); if (mine.length) found.set(p.s, mine); }
    }
    run = [];
  };
  let last = null;
  for (const s of tl.querySelectorAll("span[data-t]")) {
    if (!s.dataset.t.trim()) { finish(); last = null; continue; }
    const r = s.getBoundingClientRect();
    if (last && !(Math.abs(r.left - last.right) < 0.14 * last.height && Math.abs(r.top + r.height / 2 - last.top - last.height / 2) < 0.5 * last.height)) finish();
    run.push(s); last = r;
  }
  finish();
  return found;
}
function markRanges(s, ranges) {
  const t = s.dataset.t;
  let out = "", at = 0;
  for (const [a, b] of ranges.sort((x, y) => x[0] - y[0])) if (a >= at) { out += esc(t.slice(at, a)) + `<mark class="hit">${esc(t.slice(a, b))}</mark>`; at = b; }
  s.innerHTML = out + esc(t.slice(at));
}
/* Many PDFs keep Hebrew in pieces: single letters, vowel points apart, spaces inside words. So the pieces of a line are
   put together from right to left, and compared by their consonants. */
const consonants = (s) => s.normalize("NFKD").replace(/[^\u05d0-\u05ea]/g, "").replace(/[ךםןףץ]/g, (c) => ({ ך: "כ", ם: "מ", ן: "נ", ף: "פ", ץ: "צ" }[c]));
function markHebrew(tl) {
  const spans = [...tl.querySelectorAll("span[data-t]")].filter((s) => /[\u0591-\u05ea\ufb1d-\ufb4f]/.test(s.dataset.t));
  if (!spans.length) return;
  const at = spans.map((s) => { const r = s.getBoundingClientRect(); return { s, r, mid: r.top + r.height / 2 }; }), lines = [];
  for (const p of at) {
    const line = lines.find((l) => Math.abs(l.mid - p.mid) < 0.45 * Math.max(l.h, p.r.height));
    if (line) line.list.push(p); else lines.push({ mid: p.mid, h: p.r.height, list: [p] });
  }
  const found = new Map();                                 // span -> [from, to]
  for (const { list } of lines) {
    list.sort((a, b) => b.r.right - a.r.right);
    const words = [];
    let last = null;
    for (const { s, r } of list) {
      const t = s.dataset.t, close = last && last.r.left - r.right < 0.16 * r.height;
      let first = true;
      for (const m of t.matchAll(/[\u0591-\u05bd\u05bf-\u05c2\u05c4-\u05ea\ufb1d-\ufb4f\u200d-\u200f\u034f]+/g)) {
        const piece = { s, from: m.index, to: m.index + m[0].length, k: consonants(m[0]), pointed: /[\u05b0-\u05bc]/.test(m[0]) };
        if (first && close && m.index === 0 && last.open) { const w = words[words.length - 1]; w.parts.push(piece); w.k += piece.k; w.pointed ||= piece.pointed; }
        else words.push({ parts: [piece], k: piece.k, pointed: piece.pointed });
        first = false;
      }
      last = { r, open: /[\u0591-\u05bd\u05bf-\u05c2\u05c4-\u05ea\ufb1d-\ufb4f]$/.test(t) };
    }
    for (let i = 0; i < words.length; i++) for (const want of V.heb) {
      let j = i, ok = true;
      for (const k of want) {                              // one word, or the words of a phrase
        let have = words[j]?.k ?? "";
        const from = j++;
        while (have !== k && j < words.length && j - from < 5 && words[from].pointed && k.startsWith(have)) have += words[j++].k;      // "נְ טֵה"
        if (have !== k) { ok = false; break; }
      }
      if (ok) for (const w of words.slice(i, j)) for (const p of w.parts) { if (!found.has(p.s)) found.set(p.s, []); found.get(p.s).push([p.from, p.to]); }
    }
  }
  for (const [s, ranges] of found) {
    if (!s.querySelector("mark")) markRanges(s, ranges);
  }
}
function rehighlightAll() {
  document.querySelectorAll(".textLayer").forEach(highlight);
}

const COMMON = new Set("the of and a an in to for on from with by at as or is".split(" "));
function parseTerms(q) {
  const out = [];
  for (const m of q.replace(/[“”]/g, '"').matchAll(/"([^"]+)"|(\S+)/g)) {
    const words = (m[1] || m[2]).match(/[\p{L}\p{N}\p{M}]+/gu) || [];      // "1.23", "39:11" and "Gog's" stay together
    if (!words.length) continue;
    if (m[1] || words.length > 1) out.push(words.join(" "));
    else if (words[0].length > 1 && !COMMON.has(words[0].toLowerCase())) out.push(words[0]);
  }
  return [...new Set(out)].sort((a, b) => b.length - a.length);
}

/* What to mark after a search: the words typed and their other spellings, or a passage just as this PDF writes it. */
function setTerms(q, res) {
  V.strict = res.named ? "name" : !!res.exact;
  const tidy = (s) => (s.match(/[\p{L}\p{N}\p{M}]+/gu) || []).join(" ");
  const list = res.named ? res.named.map(tidy) : res.exact ? [...res.exact.map(tidy).filter((s) => s.includes(" ")), ...parseTerms(res.rest || "")] : [...parseTerms(q), ...(res.forms || []).map(tidy).filter((s) => s.length > 2)];
  V.terms = [...new Set(list)].sort((a, b) => b.length - a.length);
  V.heb = !res.named ? [] : [...new Map(res.named.filter((s) => /[\u05d0-\u05ea]/.test(s.normalize("NFKD"))).map((s) => {
    const words = (res.phrase ? s.split(/[\s\u05be]+/) : [s]).map(consonants).filter(Boolean);
    return [words.join(" "), words];
  })).values()].filter((w) => w.join("").length > 1);
}

/* navigation */
function goToPage(n, { y = null, x = null, at = 0.3 } = {}) {
  n = Math.max(1, Math.min(V.pdf.numPages, n | 0));
  applyZoom();
  V.seek = null;
  V.aim = { div: V.divs[n - 1], y, x, at };
  clearTimeout(aimTimer);
  aimTimer = setTimeout(stopAiming, 900);
  V.stay = { n, top: 0 };
  toAim();
  setCurrent(n);
}
let aimTimer;
function toAim() {                                       // page sizes can still change on the way, so this may run again
  const { div, y, x, at } = V.aim;
  scroller.scrollTo({ top: y == null ? div.offsetTop - 18 : div.offsetTop + y * div.offsetHeight - at * scroller.clientHeight, behavior: "instant" });
  if (x == null) center(div);
  else {
    const px = div.offsetLeft + x * div.offsetWidth;
    if (px < scroller.scrollLeft + 20 || px > scroller.scrollLeft + scroller.clientWidth * 0.6) scroller.scrollTo({ left: px - scroller.clientWidth * 0.3, behavior: "instant" });
  }
  if (V.stay) { V.stay.top = scroller.scrollTop; V.stay.left = scroller.scrollLeft; }
}
function center(div) { scroller.scrollLeft = div.offsetLeft + div.offsetWidth / 2 - scroller.clientWidth / 2; }
function stopAiming() { V.aim = null; clearTimeout(aimTimer); }
for (const type of ["wheel", "pointerdown", "keydown"]) scroller.addEventListener(type, stopAiming, { passive: true });
function setCurrent(n) {
  V.cur = n;
  const input = $("#pageNum");
  if (document.activeElement !== input) input.value = n;
  if (V.id == null || V.id < 0) return;
  savePlace();
}
function savePlace() {                                   // the exact spot, to pick up from next time
  if (!V.pdf || V.id == null || V.id < 0 || !V.divs.length) return;
  const pos = store.get("pos", {}), div = V.divs[V.cur - 1];
  pos[V.id] = scroller.scrollTop < 40 ? 1 : [V.cur, Math.round(1e4 * (scroller.scrollTop + 0.3 * scroller.clientHeight - div.offsetTop) / div.offsetHeight) / 1e4];
  store.set("pos", pos);
}
let ticking = false;
scroller.addEventListener("scroll", () => {
  const now = performance.now(), top = scroller.scrollTop, gap = now - lastAt;
  if (!V.aim && gap > 0) speed = gap > 150 ? 0 : 0.5 * speed + 0.5 * Math.abs(top - lastTop) / gap;
  lastTop = top; lastAt = now;
  clearTimeout(calmTimer);
  calmTimer = setTimeout(() => { speed = 0; pump(); savePlace(); }, 100);
  if (ticking || !V.divs.length) return;
  ticking = true;
  requestAnimationFrame(() => {
    ticking = false;
    if (!V.divs.length) return;
    if (V.stay && (pendingZoom || Math.abs(scroller.scrollTop - V.stay.top) <= 2 && Math.abs(scroller.scrollLeft - (V.stay.left ?? scroller.scrollLeft)) <= 2)) {     // we put the reader here
      if (V.cur !== V.stay.n) setCurrent(V.stay.n);
      return;
    }
    V.stay = V.seek = null;                              // the reader scrolled
    const n = +pageUnder(scroller.scrollTop + scroller.clientHeight * 0.35).dataset.n;
    if (n !== V.cur) { V.cur = n; const input = $("#pageNum"); if (document.activeElement !== input) input.value = n; }
    pump();
  });
}, { passive: true });
function pageUnder(top) {
  let lo = 0, hi = V.divs.length - 1;
  while (lo < hi) { const mid = (lo + hi + 1) >> 1; if (V.divs[mid].offsetTop <= top) lo = mid; else hi = mid - 1; }
  return V.divs[lo];
}
$("#prevPage").onclick = () => goToPage(V.cur - 1);
$("#nextPage").onclick = () => goToPage(V.cur + 1);
$("#pageNum").addEventListener("keydown", (e) => {
  if (e.key === "Enter") { goToPage(parseInt(e.target.value, 10) || V.cur); e.target.blur(); }
});
$("#pageNum").addEventListener("blur", (e) => (e.target.value = V.cur));

/* ── zoom ── */
const MIN_ZOOM = 0.25, MAX_ZOOM = 5;
const STOPS = [0.25, 0.33, 0.5, 0.67, 0.75, 0.9, 1, 1.1, 1.25, 1.5, 1.75, 2, 2.5, 3, 4, 5];

function applyScale(s) {
  V.scale = Math.max(0.05, Math.min(MAX_ZOOM, s));
  pagesEl.style.setProperty("--scale-factor", V.scale);
  $("#zoomPct").textContent = Math.round(V.scale * 100) + "%";
  $("#zoomOut").disabled = V.scale <= MIN_ZOOM;
  $("#zoomIn").disabled = V.scale >= MAX_ZOOM;
}

/* Remember which spot on which page is under a point of the window… */
function anchorAt(x, y) {
  const div = pageUnder(scroller.scrollTop + y - scroller.getBoundingClientRect().top), r = div.getBoundingClientRect();
  const fx = Math.max(0, Math.min(1, (x - r.left) / r.width));
  const fy = Math.max(0, Math.min(1, (y - r.top) / r.height));
  return { div, fx, fy, x: r.left + fx * r.width, y: r.top + fy * r.height };
}
/* …and put it back there after the size has changed. */
function restoreAnchor(a) {
  const r = a.div.getBoundingClientRect();
  scroller.scrollLeft += r.left + a.fx * r.width - a.x;
  scroller.scrollTop += r.top + a.fy * r.height - a.y;
}
function centerAnchor() {
  const r = scroller.getBoundingClientRect();
  return anchorAt(r.left + scroller.clientWidth / 2, r.top + scroller.clientHeight * 0.35);
}

/* Zooming with buttons or keys keeps coming back to the same spot until the reader
   scrolls, even if the page had to shift on the way (at the ends of a document). */
function keyAnchor() {
  if (V.stay?.anchor) return V.stay.anchor;
  let a = centerAnchor(), n = +a.div.dataset.n;
  if (V.stay && V.stay.n !== n) {
    n = V.stay.n;
    const div = V.divs[n - 1], r = div.getBoundingClientRect();
    a = { div, fx: 0.5, fy: 0, x: r.left + r.width / 2, y: scroller.getBoundingClientRect().top + 18 };
  }
  V.stay = { n, top: scroller.scrollTop, left: scroller.scrollLeft, anchor: a };
  return a;
}

let zoomFrame = 0, pendingZoom = null, settleTimer, pinch = null, wheelAnchor = null;
function setScale(s, { fit = false, anchor = null } = {}) {
  if (!V.pdf || !V.divs.length) return;
  stopAiming();
  V.zooming = true;
  V.fit = fit;
  peek.hide(); marks.hideBar(); marks.closePop();
  if (anchor) V.stay = null; else anchor = keyAnchor();
  pendingZoom = { s: Math.max(fit ? 0.05 : MIN_ZOOM, Math.min(MAX_ZOOM, s)), anchor };
  if (!zoomFrame) zoomFrame = requestAnimationFrame(applyZoom);
  clearTimeout(settleTimer);
  settleTimer = setTimeout(settleZoom, 180);
}
function applyZoom() {
  cancelAnimationFrame(zoomFrame);
  zoomFrame = 0;
  if (!pendingZoom) return;
  applyScale(pendingZoom.s);
  restoreAnchor(pendingZoom.anchor);
  if (V.fit) center(V.divs[V.cur - 1]);
  if (V.stay) { V.stay.top = scroller.scrollTop; V.stay.left = scroller.scrollLeft; }
  pendingZoom = null;
}
function settleZoom() {
  if (pinch || pendingZoom) { settleTimer = setTimeout(settleZoom, 180); return; }
  V.zooming = false;
  wheelAnchor = null;
  for (const n of [...V.rendered.keys()]) if (!V.near.has(n)) dropPage(n);
  pump();
}
const targetScale = () => pendingZoom?.s ?? V.scale;

const zoom = {
  in: () => setScale(STOPS.find((z) => z > targetScale() * 1.01) ?? MAX_ZOOM),
  out: () => setScale([...STOPS].reverse().find((z) => z < targetScale() * 0.99) ?? MIN_ZOOM),
  fit: () => setScale(fitScale(), { fit: true }),
  actual: () => setScale(1),
};
window.zoomCommand = (name) => zoom[name]?.();   // used by the Mac app's View menu
$("#zoomIn").onclick = zoom.in;
$("#zoomOut").onclick = zoom.out;
$("#zoomFit").onclick = zoom.fit;
$("#zoomPct").onclick = zoom.actual;

/* Trackpad pinch in the Mac app and Safari */
for (const type of ["gesturestart", "gesturechange", "gestureend"]) document.addEventListener(type, (e) => e.preventDefault(), { passive: false });
scroller.addEventListener("gesturestart", (e) => {
  if (V.pdf && V.divs.length) { pinch = { from: V.scale, anchor: anchorAt(e.clientX, e.clientY) }; watchPinch(); }
});
scroller.addEventListener("gesturechange", (e) => { if (pinch) { watchPinch(); setScale(pinch.from * e.scale, { anchor: pinch.anchor }); } });
document.addEventListener("gestureend", endPinch);
let pinchTimer;
function watchPinch() { clearTimeout(pinchTimer); pinchTimer = setTimeout(endPinch, 700); }      // in case the end is never reported
function endPinch() { pinch = null; clearTimeout(pinchTimer); }

/* ⌘ + scroll, and trackpad pinch in Chrome (which reports it as Ctrl + scroll) */
function wheelZoom(e) {
  if (!(e.ctrlKey || e.metaKey) || !e.cancelable) return;      // not cancelable: the page is still gliding from a flick
  e.preventDefault();
  if (!V.pdf || !V.divs.length || pinch) return;
  if (!wheelAnchor || Math.hypot(e.clientX - wheelAnchor.px, e.clientY - wheelAnchor.py) > 4) {
    wheelAnchor = { px: e.clientX, py: e.clientY, a: anchorAt(e.clientX, e.clientY) };
  }
  const dy = Math.max(-20, Math.min(20, e.deltaY * (e.deltaMode === 1 ? 16 : 1)));
  setScale(targetScale() * Math.exp(-dy * 0.01), { anchor: wheelAnchor.a });
}
/* A listener that may stop the scroll makes the trackpad wait for it. Safari and the Mac app
   report pinches separately, so there it is only attached while ⌘ or Ctrl is held. */
const wheelOn = () => scroller.addEventListener("wheel", wheelZoom, { passive: false }), wheelOff = () => scroller.removeEventListener("wheel", wheelZoom);
if (!("GestureEvent" in window)) wheelOn();
else {
  window.addEventListener("keydown", (e) => { if (e.key === "Meta" || e.key === "Control") wheelOn(); });
  window.addEventListener("keyup", (e) => { if (e.key === "Meta" || e.key === "Control") wheelOff(); });
  window.addEventListener("blur", wheelOff);
}

let rz;
window.addEventListener("resize", () => {
  peek.hide(); marks.hideBar(); marks.closePop();
  if (V.stay) delete V.stay.anchor;
  clearTimeout(rz);
  rz = setTimeout(() => { if (V.pdf && V.fit && Math.abs(fitScale() - V.scale) > 0.02) zoom.fit(); }, 250);
});
const LOOKS = { white: "White pages", paper: "Paper: soft black and white, like e-ink", night: "Night pages" };
function setLook(look) {
  V.look = look in LOOKS ? look : "white";
  store.set("look", V.look);
  for (const l of ["paper", "night"]) scroller.classList.toggle(l, V.look === l);
  $("#nightBtn").classList.toggle("on", V.look !== "white");
  $("#nightBtn").title = `Page look: ${LOOKS[V.look]}. Click for the next one`;
}
setLook(V.look);
$("#nightBtn").onclick = () => { const all = Object.keys(LOOKS); setLook(all[(all.indexOf(V.look) + 1) % all.length]); toast(LOOKS[V.look]); };
$("#revealBtn").onclick = () => V.id && fetch(`/api/reveal/${V.id}`, { method: "POST" });

/* find in this PDF */
let findTimer;
async function docFind(q, jump = true, plain = false) {
  q = q.trim();
  V.hit = null;
  const id = V.id, mine = ++V.ask;
  if (!q || !id) { V.asking = false; V.terms = []; V.heb = []; rehighlightAll(); V.hitPages = []; V.seek = null; $("#findCount").textContent = ""; return; }
  V.asking = true;
  setTimeout(() => { if (mine === V.ask && V.asking) $("#findCount").textContent = "…"; }, 250);      // a very long PDF takes a moment
  let res = {};
  try { res = await (await fetch(`/api/${plain === "name" ? "named" : "search"}?q=${encodeURIComponent(q)}&doc=${id}${plain === true ? "&exact=1" : ""}`)).json(); } catch {}
  if (mine !== V.ask || id !== V.id) return;
  V.asking = false;
  setTerms(q, res);
  rehighlightAll();
  if (V.seek && V.divs[V.seek.n - 1]?.querySelector(".textLayer")) showHit(V.seek.n, V.seek.which);
  V.hitPages = res.pages || [];
  $("#findCount").textContent = V.hitPages.length ? `${V.hitPages.length} page${V.hitPages.length === 1 ? "" : "s"}` : "no matches";
  if (jump && V.hitPages.length) {
    const next = V.hitPages.find((p) => p >= V.cur) ?? V.hitPages[0];
    if (next !== V.cur) goToPage(next);
    showHit(next, "first");
  }
}
const hitsOn = (n) => [...(V.divs[n - 1]?.querySelectorAll("mark.hit") || [])];
/* Bring one match into view; if its page isn't drawn yet, do it as soon as it is. */
function showHit(n, which) {
  const list = hitsOn(n);
  if (!list.length) { V.seek = V.asking || !V.divs[n - 1]?.querySelector(".textLayer") ? { n, which } : null; V.hit = { n, i: -1 }; return; }
  V.seek = null;
  const i = which === "first" ? 0 : which === "last" ? list.length - 1 : which;
  document.querySelectorAll("mark.hit.on").forEach((m) => m.classList.remove("on"));
  list[i].classList.add("on");
  V.hit = { n, i };
  const m = list[i].getBoundingClientRect(), v = scroller.getBoundingClientRect(), p = V.divs[n - 1].getBoundingClientRect();
  if (m.top < v.top + 20 || m.bottom > v.bottom - 40 || m.left < v.left || m.right > v.right) goToPage(n, { y: (m.top - p.top) / p.height, x: (m.left - p.left) / p.width });
}
$("#findq").addEventListener("input", (e) => { clearTimeout(findTimer); findTimer = setTimeout(() => docFind(e.target.value), 260); });
$("#findq").addEventListener("keydown", (e) => {
  if (e.key === "Enter") { e.preventDefault(); stepHit(e.shiftKey ? -1 : 1); }
  if (e.key === "Escape") { e.target.value = ""; docFind(""); e.target.blur(); if (V.pdf) focusPages(); }
});
function stepHit(dir) {
  if (!V.hitPages.length) return;
  const here = V.hit && Math.abs(V.hit.n - V.cur) <= 1 ? V.hit : null;
  if (here && here.i >= 0) {
    const i = here.i + dir;
    if (i >= 0 && i < hitsOn(here.n).length) return showHit(here.n, i);
  }
  const from = here ? here.n : V.cur;
  const target = dir > 0 ? V.hitPages.find((p) => p > from) ?? V.hitPages[0] : [...V.hitPages].reverse().find((p) => p < from) ?? V.hitPages[V.hitPages.length - 1];
  goToPage(target);
  showHit(target, dir > 0 ? "first" : "last");
}
$("#findNext").onclick = () => stepHit(1);
$("#findPrev").onclick = () => stepHit(-1);

/* ───────────────────────── highlights, hover cards ───────────────────────── */
function toast(text, action = "", run = null, ms = action ? 7000 : 4000) {
  const el = $("#toast");
  el.innerHTML = `<span>${esc(keys(text))}</span>${action ? `<button>${esc(action)}</button>` : ""}`;
  el.hidden = false;
  if (action) el.querySelector("button").onclick = () => { el.hidden = true; run(); };
  clearTimeout(toast.t);
  toast.t = setTimeout(() => (el.hidden = true), ms);
}
async function post(url, body) {
  const data = new Blob([JSON.stringify(body)], { type: "application/json" });
  const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: data, keepalive: data.size < 60000 });
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.error || `error ${r.status}`);
  return d;
}
function copyText(text) {
  const app = window.webkit?.messageHandlers?.doc;
  if (app) return app.postMessage({ copy: text });       // the Mac app puts it on the clipboard itself
  const sel = getSelection(), range = sel.rangeCount && !sel.isCollapsed ? sel.getRangeAt(0).cloneRange() : null;
  const t = Object.assign(document.createElement("textarea"), { value: text });
  t.style.cssText = "position:fixed;left:-999px;top:0;opacity:0";
  document.body.append(t);
  t.select();
  const ok = document.execCommand("copy");
  t.remove();
  if (range) { sel.removeAllRanges(); sel.addRange(range); }
  if (!ok) navigator.clipboard?.writeText(text).catch(() => toast("Copying didn’t work."));
}
/* put a floating panel next to something, wherever there is room */
function beside(el, r) {
  const v = scroller.getBoundingClientRect(), gap = 8;
  el.style.maxHeight = "";
  const below = v.bottom - (r.top + r.height) - gap - 10, above = r.top - v.top - gap - 10;
  const under = el.offsetHeight <= below || below >= above;
  el.style.maxHeight = Math.max(120, under ? below : above) + "px";
  const h = el.offsetHeight, w = el.offsetWidth;
  el.style.top = Math.max(v.top + 6, Math.min(v.bottom - h - 10, under ? r.top + r.height + gap : r.top - gap - h)) + "px";
  el.style.left = Math.max(v.left + 8, Math.min(v.right - w - 18, r.left - 14)) + "px";
}
function spot(e) {
  const pg = e.target.closest?.(".pg") || (e.target === pagesEl ? document.elementFromPoint(e.clientX, e.clientY)?.closest(".pg") : null);      // while a box may be drawn, #pages gets the clicks
  if (!pg) return null;
  const r = pg.getBoundingClientRect();
  return { pg, n: +pg.dataset.n, x: (e.clientX - r.left) / r.width, y: (e.clientY - r.top) / r.height, w: r.width, h: r.height };
}
function place() {                                       // where the reader is, for the Back button
  if (!V.pdf || !V.divs.length) return null;
  const v = scroller.getBoundingClientRect(), n = V.cur, r = V.divs[n - 1].getBoundingClientRect(), at = 0.35;
  return { n, y: (v.top + at * scroller.clientHeight - r.top) / r.height, at };
}
let skip = false;
const ctx = {
  V, $, esc, fmt, store, scroller, pagesEl, openDoc, flash, copyText, toast, post, beside, spot, place, goTo: goToPage,
  byId: (id) => byId.get(id), register: (d) => byId.set(d.id, d),
  hideCards: () => peek.hide(), closePanels: () => { marks.hideBar(); marks.closePop(); }, skipClick: () => { skip = true; setTimeout(() => (skip = false), 50); },
  marksTabOpen: () => mode === "marks" && !citing, marksChanged: () => { if (ctx.marksTabOpen()) marks.renderList($("#q").value.trim()); },
  snippetHTML, mode: () => mode, setMode, update, openSide: () => setSide(true), searchFor: (q) => { collections.choose(null); searchFor(q); }, searchName: (q) => { collections.choose(null); searchName(q); }, showCites, setTerms,      // "See all" on a card means all
  record: (back, again) => marks.record(back, again), step: (what) => marks.step(what),
  findHere: (q, plain) => { $("#findq").value = q; docFind(q, true, plain); },
  hasTitle: (word) => docs.some((d) => (d.title || "").toLowerCase().includes(word)),
  ancient: (yes) => { if (yes === ancient) return; ancient = yes; root.classList.toggle("ancient", yes); if (mode === "text") { setMode("text", false); if (!$("#q").value.trim() && !citing) update(); } },
  collectionsChanged: () => { about.sync(); if (!citing && !(mode === "text" && !collections.asks() && !drawnIn)) refreshList(); },
  /* what the list shows, to come back to it after a collection was made or changed */
  remember: () => ({ citing: citing && { ...citing }, shown, mode, q: $("#q").value, exact, thing, top: $("#list").scrollTop }),
  recall: (was) => { $("#q").value = was.q; exact = was.exact; thing = was.thing; setMode(was.mode, false);
    const back = () => { $("#list").scrollTop = was.top; };
    if (was.citing) return showCites(was.citing.id, was.citing.way).then(back);
    citing = null; searchSeq++;
    if (mode === "text") return runTextSearch().then(back);
    if (mode !== "library") return update();
    shown = was.shown; renderLibrary(true); back();
  },
};
/* draw the list again where it stands, after a collection has changed */
function refreshList() {
  if (mode === "library") { searchSeq++; return renderLibrary(true); }
  const y = $("#list").scrollTop;
  update(true);
  if (mode !== "text") $("#list").scrollTop = y;
}
const collections = (ctx.collections = initCollections(ctx)), about = initAbout(ctx);
const peek = initPeek(ctx), marks = initMarks(ctx);
ctx.kinds = peek.kinds; ctx.toggleKind = peek.toggleKind;
ctx.openMark = marks.open;

let moved = null, moveFrame = 0, movedAt = [0, 0];
pagesEl.addEventListener("pointermove", (e) => {
  if (Math.hypot(e.clientX - movedAt[0], e.clientY - movedAt[1]) < 1) return;      // the page moved, not the pointer
  movedAt = [e.clientX, e.clientY];
  moved = e;
  if (!moveFrame) moveFrame = requestAnimationFrame(() => {
    moveFrame = 0;
    peek.hover(moved && !moved.buttons && !marks.busy() && getSelection().isCollapsed ? spot(moved) : null);
  });
});
pagesEl.addEventListener("pointerleave", () => { moved = null; cancelAnimationFrame(moveFrame); moveFrame = 0; peek.hover(null); });
pagesEl.addEventListener("click", (e) => {
  if (skip || e.button || !getSelection().isCollapsed || !V.pdf) return;
  const s = spot(e);
  if (!s) return peek.hide();
  const m = marks.find(s), under = m && peek.sizeAt(s);
  if (e.target.closest(".pins") || (under && marks.size(m) < 2.5 * under)) return marks.click(s, e);      // a highlight made just for this citation
  if (!peek.click(s, m)) marks.click(s, e);
});

/* keyboard */
document.addEventListener("keydown", (e) => {
  const typing = /INPUT|SELECT|TEXTAREA/.test(document.activeElement.tagName);
  if (collections.key(e, typing) || about.key(e) || peek.key(e) || marks.key(e, typing) || collections.lastKey(e, typing)) { e.preventDefault(); return; }
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "f" && V.pdf) { e.preventDefault(); $("#findq").focus(); $("#findq").select(); return; }
  if ((e.metaKey || e.ctrlKey) && !e.altKey && V.pdf) {
    const z = { "+": "in", "=": "in", "-": "out", "_": "out", "0": "fit", "1": "actual" }[e.key];
    if (z) { e.preventDefault(); zoom[z](); return; }
  }
  if ((e.metaKey || e.ctrlKey) && e.key === "\\") { e.preventDefault(); window.toggleSide(); return; }
  if (typing || e.metaKey || e.ctrlKey || e.altKey) return;
  if (e.key === "/") { e.preventDefault(); setSide(true); $("#q").focus(); $("#q").select(); }
  else if (!V.pdf) return;
  else if (e.key === "ArrowRight" && !e.shiftKey) { e.preventDefault(); goToPage(V.cur + 1); }
  else if (e.key === "ArrowLeft" && !e.shiftKey) { e.preventDefault(); goToPage(V.cur - 1); }
  else if (e.key === "+" || e.key === "=") zoom.in();
  else if (e.key === "-" || e.key === "_") zoom.out();
  else if (e.key === "0") zoom.fit();
  else if (e.key === "n" && V.hitPages.length) stepHit(1);
  else if (e.key === "N" && V.hitPages.length) stepHit(-1);
});

/* ───────────────────────── indexing progress ───────────────────────── */
let lastDone = -1, sortedAt = store.get("sortedAt", 0), learned = null;
async function pollStatus() {
  try {
    const s = await (await fetch("/api/status")).json();
    const bar = $("#indexbar");
    if (s.sorted && s.sorted.at > sortedAt) {
      sortedAt = s.sorted.at; store.set("sortedAt", sortedAt);
      const n = s.sorted.count, odd = s.sorted.unnamed.length, bad = s.sorted.problems.length;
      toast(`${fmt(n)} new PDF${n === 1 ? "" : "s"} added to your library.${odd ? ` ${odd === 1 ? "One kept its old name" : `${odd} kept their old names`}: title or author couldn’t be read for certain.` : ""}${bad ? ` ${bad} couldn’t be copied; the app will try again.` : ""}`, "Show", () => { collections.choose(null); $("#sort").value = "added"; $("#sort").onchange({ target: $("#sort") }); $("#q").value = ""; setMode("library"); setSide(true); $("#list").scrollTop = 0; }, 20000);
      setTimeout(loadLibrary, 1500);
    }
    if (s.running) {
      bar.hidden = false;
      const pct = s.total ? Math.round((s.done / s.total) * 100) : 5;
      $("#indexfill").style.width = pct + "%";
      $("#indexmsg").textContent = s.total
        ? `Reading your PDFs… ${fmt(s.done)} of ${fmt(s.total)} · ${s.current}`
        : s.message;
      if (s.done !== lastDone && s.done - lastDone >= 40 || lastDone < 0) { lastDone = s.done; await loadLibrary(); }
    } else {
      if (/^(Can|No PDFs|Indexing problem)/.test(s.message)) { $("#listInfo").textContent = s.message; $("#listInfo").title = s.message; }
      const l = s.learning;
      if (l?.total) {                                      // verses and citations, or scans
        bar.hidden = false;
        $("#indexfill").style.width = Math.round((l.done / l.total) * 100) + "%";
        $("#indexmsg").textContent = l.what === "scans" ? `Reading your scans… ${fmt(l.done)} of ${fmt(l.total)} pages` : l.what === "links" ? "Working out who cites whom…" : `Finding verses and citations… ${fmt(l.done)} of ${fmt(l.total)} PDFs`;
      } else if (!bar.hidden) { bar.hidden = true; await loadLibrary(); if (mode === "text" && !citing) update(true); }
      if (learned !== null && (s.learned || 0) !== learned) { await collections.load(); await loadLibrary(); if (V.id != null && V.pdf) { about.opened(V.id, true); peek.again(); } }
      learned = s.learned || 0;
    }
    setTimeout(pollStatus, s.running || s.learning || performance.now() < 60000 ? 2500 : 8000);
  } catch { setTimeout(pollStatus, 5000); }
}

/* the Mac app's Refresh Library */
window.refreshLibrary = async () => {
  await fetch("/api/reindex", { method: "POST" });
  for (let i = 0; i < 40; i++) {
    await new Promise((ok) => setTimeout(ok, 700));
    if (!(await (await fetch("/api/status")).json()).running) break;
  }
  await loadLibrary();
  update();
  toast(`Library refreshed: ${fmt(docs.length)} documents.`);
};

/* called by the Mac app when a PDF is opened from Finder */
window.openFromFinder = async (d, again = false) => {
  if (again && V.id != null) { closePDF(); V.token++; }    // the helper was restarted: read the file afresh, at the same place
  if (d.external) byId.set(d.id, d);
  else if (!byId.has(d.id)) await loadLibrary();           // it was added a moment ago
  openDoc(d.id);
};

/* ───────────────────────── go ───────────────────────── */
await Promise.all([collections.load(), loadLibrary()]);
if (mode === "library") renderLibrary();
pollStatus();
window.appReady = true;
