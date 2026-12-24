/* Hover cards: what a citation or note number points to, who else discusses a Bible verse or
   writes about a god, person, place, text or subject, plus links inside the PDF and the "Back" button that returns you to where you were reading. */
export function initPeek(ctx) {
  const { V, $, esc, fmt, scroller, byId, goTo, openDoc, flash, copyText } = ctx;
  const card = $("#card"), backEl = $("#back");
  let asking = null, data = null, links = new Map(), back = [];
  let edit = null, current = null, pinned = false, showTimer, hideTimer, waitingFor = null, shownAt = 0;
  let spots = new Map(), answers = new Map();             // page -> where its verses and names stand; passage or name -> which PDFs discuss it
  let kinds = new Set(ctx.store.get("intext", ["verse", 0, 1, 2]));      // what is clickable in the text
  const wanted = (z) => kinds.has(z.k === "verse" ? "verse" : z.p.k);

  /* ── data for the open PDF ── */
  function reset() { asking?.abort(); asking = null; data = null; links = new Map(); spots = new Map(); answers.clear(); works.clear(); hide(); }
  async function load(id) {
    const token = V.token, ask = (asking = new AbortController());
    try {
      const r = await fetch(`/api/refs?doc=${id}`, { signal: ask.signal });
      const d = await r.json();
      if (token !== V.token) return;
      if (!r.ok) return r.status === 409 || console.warn("citations", d.error);
      data = d;
      for (const n of V.rendered.keys()) draw(n);
    } catch (err) { if (err.name !== "AbortError") console.warn("citations", err); }
  }
  const zonesOn = (n) => {
    if (!data?.pages[n]) return [];
    const mine = V.shapes.get(n), theirs = data.shape[n];
    return mine && Math.abs(mine - theirs) / theirs > 0.02 ? [] : data.pages[n];   // turned page: positions wouldn't line up
  };

  function draw(n) {
    const div = V.divs[n - 1];
    if (!div || !V.rendered.has(n)) return;
    if (!links.has(n)) readLinks(n);
    div.querySelector(".cites")?.remove();
    const zones = zonesOn(n), named = spots.get(n) || [];
    if (!zones.length && !named.some(wanted)) return;
    const layer = document.createElement("div");
    layer.className = "cites";
    const side = (r) => div.dataset.scan && r[3] > 2 * r[2] * (V.shapes.get(n) || 1);       // on a page scanned on its side
    const boxes = (z, k) => z.r.map((r) => `<i class="${z.k}${z.first ? " first" : ""}${side(r) ? " side" : ""}" data-k="${k}" style="left:${r[0] * 100}%;top:${r[1] * 100}%;width:${r[2] * 100}%;height:${r[3] * 100}%"></i>`).join("");
    layer.innerHTML = zones.map(boxes).join("") + named.map((z, k) => (wanted(z) ? boxes(z, "v" + k) : "")).join("");
    div.append(layer);
  }

  /* ── Bible verses, tablet numbers and names on the page ── */
  async function verses(n, tl) {
    if (spots.has(n)) return draw(n);
    const token = V.token;
    try {
      const d = await (await fetch(`/api/passages?doc=${V.id}&page=${n}`)).json();
      if (token !== V.token || !tl.isConnected || d.waiting) return;
      spots.set(n, d.passages?.length || d.names?.length ? locate(tl, d.passages || [], d.names || []) : []);
      if (spots.get(n).length) draw(n);
    } catch (err) { if (token === V.token) console.warn("verses", err); }
  }
  /* the library has been read further meanwhile: look at the open pages again */
  function again() {
    spots.clear(); answers.clear();
    for (const n of V.rendered.keys()) { const tl = V.divs[n - 1]?.querySelector(".textLayer"); if (tl) verses(n, tl); }
  }
  const safe = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  /* The server knows which passages a page names, as printed; find those letters in the page's own text. */
  function locate(tl, list, names) {
    let text = "";
    const from = [];                                       // for each letter: its piece of text, and which letter of it
    for (const el of tl.querySelectorAll("span[data-t], br")) {
      if (el.tagName === "BR") { text += " "; from.push(null); continue; }
      const t = el.dataset.t;
      for (let i = 0; i < t.length; i++) from.push([el, i]);
      text += t;
    }
    const page = tl.parentElement.getBoundingClientRect(), taken = [], out = [], same = new Map();
    for (const p of list) { if (!same.has(p.t)) same.set(p.t, []); same.get(p.t).push(p); }
    for (const [t, refs] of [...same].sort((a, b) => b[0].length - a[0].length)) {
      const bits = t.match(/[\p{L}\p{M}]+|\p{N}+|[^\s\p{L}\p{N}\p{M}]/gu);
      if (!bits || (bits.length < 2 && !/\p{L}/u.test(t) && refs.length < 2 && t.length < 2)) continue;
      const re = new RegExp(`(?<!${/^\p{N}/u.test(t) ? "\\p{N}|\\p{N}[.:,]" : "\\p{L}"})${bits.map(safe).join("\\s*")}${/\p{N}$/u.test(t) ? "(?!\\p{N})" : ""}`, "gu");
      const found = [...text.matchAll(re)].map((m) => [m.index, m.index + m[0].length]).filter(([a, b]) => !taken.some(([c, d]) => a < d && b > c));
      const one = refs.every((r) => r.q === refs[0].q);
      if (!one && found.length !== refs.length) continue;  // which is which can't be told
      if (one && !/\p{L}/u.test(t) && found.length > refs.length) continue;
      found.forEach(([a, b], i) => {
        taken.push([a, b]);
        const r = boxesOf(from.slice(a, b), page);
        if (r.length) out.push({ k: "verse", r, p: one ? refs[0] : refs[i] });
      });
    }
    const who = [];
    for (const p of [...names].sort((a, b) => b.t.length - a.t.length)) {
      const bits = p.t.match(/[\p{L}\p{M}]+|\p{N}+|[^\s\p{L}\p{N}\p{M}]/gu);
      if (!bits) continue;
      const found = [...text.matchAll(new RegExp(`(?<!\\p{L})${bits.map(safe).join("\\s*")}(?!\\p{L})`, "gu"))].map((m) => [m.index, m.index + m[0].length]);
      for (const at of found.length === p.of ? p.at.map((i) => found[i]) : p.at.length === p.of ? found : []) {       // David the king, not David the author
        if (taken.some(([c, d]) => at[0] < d && at[1] > c)) continue;
        taken.push(at);
        const r = boxesOf(from.slice(...at), page);
        if (r.length) who.push({ k: "name", r, p, at: at[0] });
      }
    }
    const met = new Set();
    for (const z of who.sort((a, b) => a.at - b.at)) { z.first = !met.has(z.p.q); met.add(z.p.q); out.push(z); }        // only the first on a page is underlined
    return out;
  }
  function boxesOf(letters, page) {
    const runs = [];
    for (const x of letters) {
      if (!x) continue;
      const last = runs[runs.length - 1];
      if (last && last[0] === x[0]) last[2] = x[1] + 1; else runs.push([x[0], x[1], x[1] + 1]);
    }
    const rows = [];
    for (const [el, a, b] of runs) {
      const range = document.createRange(), walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
      let at = 0, open = false;
      for (let t = walk.nextNode(); t; t = walk.nextNode()) {
        if (!open && a <= at + t.length) { range.setStart(t, a - at); open = true; }
        if (open && b <= at + t.length) { range.setEnd(t, b - at); break; }
        at += t.length;
      }
      const r = range.getBoundingClientRect(), last = rows[rows.length - 1];
      if (r.width < 1) continue;
      if (last && Math.abs(last.top - r.top) < 0.5 * r.height && r.left - last.right < r.height) { last.right = r.right; last.bottom = Math.max(last.bottom, r.bottom); }
      else rows.push({ left: r.left, top: r.top, right: r.right, bottom: r.bottom });
    }
    return rows.map((r) => [(r.left - page.left) / page.width, (r.top - page.top) / page.height, (r.right - r.left) / page.width, (r.bottom - r.top) / page.height]);
  }
  async function showVerse(hit, pin = false, m = null) {
    const { q, l } = hit.z.p, token = V.token;
    if (!answers.has(q)) answers.set(q, fetch(`/api/search?q=${encodeURIComponent(q)}`).then((r) => r.json()));
    waitingFor = hit.key;
    let d;
    try { d = await answers.get(q); } catch { answers.delete(q); return; }
    if (token !== V.token || waitingFor !== hit.key) return;
    const others = (d.docs || []).filter((x) => x.id !== V.id), n = Math.max(0, (d.total_docs || 0) - (others.length < (d.docs || []).length ? 1 : 0));
    const best = (x) => x.snippets.find((s) => s.page === x.best) || x.snippets[0] || { page: 1, snippet: "" };
    hit.html = `<div class="card-h"><span>${esc(l)}</span><span>${n ? `in ${fmt(n)} other PDF${n === 1 ? "" : "s"}` : ""}</span></div>` +
      (others.slice(0, 4).map((x) => [x, best(x)]).map(([x, s]) => `<button class="who" data-doc="${x.id}" data-page="${s.page}"><b>${esc(x.title)}</b><small>${esc([x.author, x.year].filter(Boolean).join(", "))}${x.author || x.year ? " · " : ""}p. ${s.page}</small><span>${ctx.snippetHTML(s.snippet)}</span></button>`).join("") || `<p class="small">None of your other PDFs mention it.</p>`) +
      `<div class="card-f">${n > 4 ? `<button class="strong" data-see="${esc(q)}">See all ${fmt(n + (n < d.total_docs ? 1 : 0))}</button>` : ""}<button data-find="${esc(q)}">Find in this PDF</button></div>`;
    show(hit, pin, m);
  }

  async function showName(hit, pin = false, m = null) {
    const { q } = hit.z.p, token = V.token, key = "name:" + q;
    if (!answers.has(key)) answers.set(key, fetch(`/api/named?q=${encodeURIComponent(q)}`).then((r) => r.json()));
    waitingFor = hit.key;
    let d;
    try { d = await answers.get(key); } catch { answers.delete(key); return; }
    if (d.waiting) answers.delete(key);
    if (token !== V.token || waitingFor !== hit.key) return;
    const others = (d.docs || []).filter((x) => x.id !== V.id), n = Math.max(0, (d.total_docs || 0) - (others.length < (d.docs || []).length ? 1 : 0));
    hit.html = `<div class="card-h"><span>${esc(d.kind || "")}</span><span>${n ? `in ${fmt(n)} other PDF${n === 1 ? "" : "s"}` : ""}</span></div><p class="entry name">${esc(q)}</p>` +
      (others.slice(0, 3).map((x) => `<button class="who" data-doc="${x.id}" data-page="${x.best}"><b>${esc(x.title)}</b><small>${esc([x.author, x.year].filter(Boolean).join(", "))}${x.author || x.year ? " · " : ""}${x.pages > 1 ? `on ${fmt(x.hits)} of its ${fmt(x.pages)} pages` : "1 page"}</small><span>${ctx.snippetHTML(x.snippets[0]?.snippet || "")}</span></button>`).join("") ||
        `<p class="small">${d.waiting ? "Your PDFs are still being read. Try again in a minute." : "None of your other PDFs mention this name."}</p>`) +
      `<div class="card-f">${n > 3 ? `<button class="strong" data-thing="${esc(q)}">See all ${fmt(n + (n < d.total_docs ? 1 : 0))}</button>` : ""}<button data-findname="${esc(q)}">Find in this PDF</button></div>`;
    show(hit, pin, m);
  }
  /* which kinds of names respond in the text */
  function toggleKind(k) {
    kinds.has(k) ? kinds.delete(k) : kinds.add(k);
    ctx.store.set("intext", [...kinds]);
    hide();
    for (const n of V.rendered.keys()) draw(n);
  }

  /* ── links the PDF itself contains ── */
  async function readLinks(n) {
    links.set(n, []);
    const token = V.token;
    try {
      const page = await V.pdf.getPage(n);
      const notes = await page.getAnnotations({ intent: "display" });
      if (token !== V.token) return;
      const vp = page.getViewport({ scale: 1 });
      links.set(n, notes.filter((a) => a.subtype === "Link" && (a.dest || /^https?:/i.test(a.url || ""))).map((a) => {
        const [x0, y0, x1, y1] = vp.convertToViewportRectangle(a.rect);
        return { r: [Math.min(x0, x1) / vp.width, Math.min(y0, y1) / vp.height, Math.abs(x1 - x0) / vp.width, Math.abs(y1 - y0) / vp.height], dest: a.dest, url: a.dest ? null : a.url };
      }));
    } catch {}
  }
  const inside = (r, s, px = 2) => s.x >= r[0] - px / s.w && s.x <= r[0] + r[2] + px / s.w && s.y >= r[1] - px / s.h && s.y <= r[1] + r[3] + px / s.h;
  function find(s) {
    const zones = zonesOn(s.n);
    for (let k = 0; k < zones.length; k++) {
      const z = zones[k], r = z.r.find((q) => inside(q, s, z.k === "note" ? 4 : 2));
      if (r) return { key: `${s.n}:${k}`, n: s.n, k, z, r };
    }
    const named = findLink(s) ? [] : spots.get(s.n) || [];       // a line of the contents leads to its page
    for (let k = 0; k < named.length; k++) {
      const r = wanted(named[k]) && named[k].r.find((q) => inside(q, s));
      if (r) return { key: `${s.n}:v${k}`, n: s.n, k: "v" + k, z: named[k], r };
    }
    return null;
  }
  const boxArea = (r) => r[2] * r[3];
  function sizeAt(s) {                                     // how big the citation or link under the pointer is
    const hit = find(s), link = !hit && findLink(s);
    return hit ? hit.z.r.reduce((a, r) => a + boxArea(r), 0) : link ? boxArea(link.r) : 0;
  }
  const findLink = (s) => (links.get(s.n) || []).find((l) => inside(l.r, s));
  function openWeb(url) {
    const app = window.webkit?.messageHandlers?.doc;
    if (app) app.postMessage({ open: url }); else window.open(url, "_blank", "noopener");
  }
  async function follow(link) {
    if (link.url) return openWeb(link.url);
    const token = V.token;
    try {
      const dest = typeof link.dest === "string" ? await V.pdf.getDestination(link.dest) : link.dest;
      if (!Array.isArray(dest)) return;
      const n = (typeof dest[0] === "number" ? dest[0] : await V.pdf.getPageIndex(dest[0])) + 1;
      const page = await V.pdf.getPage(n), vp = page.getViewport({ scale: 1 });
      if (token !== V.token) return;
      const top = dest[1]?.name === "XYZ" ? dest[3] : /^FitB?H$/.test(dest[1]?.name) ? dest[2] : null;
      const y = typeof top === "number" ? Math.max(0, Math.min(1, vp.convertToViewportPoint(0, top)[1] / vp.height)) : null;
      jump(n, y == null || y < 0.05 ? null : [0.04, y, 0.92, 0.022]);
    } catch (err) { console.warn("link", err); }
  }

  /* ── going somewhere and coming back ── */
  function jump(n, box) {
    remember();
    hide();
    goTo(n, box ? { y: box[1], x: box[0] } : {});
    if (box) flash(n, box);
  }
  function remember() {
    const p = ctx.place();
    if (p) back.push({ id: V.id, ...p });
    showBack();
  }
  function showBack() {
    const b = back[back.length - 1];
    backEl.hidden = !b;
    if (b) $("#backText").textContent = b.id === V.id ? `Back to p. ${b.n}` : `Back to ${byId(b.id)?.title || "the last PDF"}`;
  }
  function goBack() {
    const b = back.pop();
    if (!b) return;
    hide();
    if (b.id === V.id) goTo(b.n, { y: b.y, at: b.at });
    else openDoc(b.id, b.n, "", { y: b.y, at: b.at, keepBack: true });
    showBack();
  }
  function clearBack() { back = []; showBack(); }
  $("#backBtn").onclick = goBack;
  $("#backClose").onclick = clearBack;
  window.goBack = goBack;      // used by the Mac app's View menu

  /* ── finding a work online: DOI, library catalog, Google Scholar ── */
  let library = { catalog: "", catalogName: "" };            // the reader's own library: a search address with {} for the words
  fetch("/api/settings").then((r) => r.json()).then((d) => (library = d)).catch(() => {});
  const SCHOLAR = "https://scholar.google.com/scholar?q=";
  const DOI = /\b10\.\d{4,9}\/[^\s"<>“”]+/;
  const clean = (d) => d.replace(/[.,;:)\]]+$/, "");
  /* Pull the title out of a bibliography entry, and say whether it is an article, a chapter or a book. */
  function work(e) {
    let t = e.t;
    const keyed = t.match(/^.{2,70}?\s=\s/);
    if (keyed) t = t.slice(keyed[0].length); else if (e.a > 2) t = t.slice(e.a);
    t = t.replace(/^[\s.,:;(]*(?:(?:1[5-9]|20)\d\d[a-h]?(?:\s?[–-]\s?\d{2,4})?[).,:;\s]*)?/, "");
    const q = t.match(/[“"„«]\s*(.{6,300}?)[.,]?\s*[”"“»](?=[\s.,;(]|$)/) || t.match(/^[‘‚']\s*(.{6,300}?)[.,]?\s*[’‘'](?=[\s.,;(]|$)/);
    const doi = e.t.replace(/(10\.\d{4,9}\/\S*-) (?=\d)/, "$1").match(DOI);
    const url = !doi && e.t.match(/https?:\/\/[^\s"<>“”]+/);
    const o = { author: e.s || "", year: e.yr || "", doi: e.doi || (doi ? clean(doi[0]) : ""), url: url ? clean(url[0]) : "" };
    const hostIn = (rest) => {                            // "in Title of the Book (ed. …)"
      const m = rest.split(/\.\s(?:See|Cf)\b/)[0].match(/^(?:.{0,40}?\s|[\s.,]*)[Ii]n:?\s+(?:[^“”"]{0,90}?\(eds?\.?\),?\s+)?([^,.(]{8,160})/);
      const h = m ? m[1].trim() : "";
      return /^[^:]{3,40}:.*(?:Press|Verlag|University|Publish)|\s\d+:\s?\d/.test(h) || h.split(/\s+/).length < 2 ? "" : h;
    };
    if (q) {
      const host = hostIn(t.slice(t.indexOf(q[0]) + q[0].length));
      return { ...o, title: q[1], kind: host ? "chapter" : "article", host };
    }
    if (keyed) t = t.replace(/^(?:[^,“"]{2,60}),\s+/, "");
    const article = /\d{1,4}\s?(?:\(\d[^)]*\))?\s?[:,]\s?(?:pp?\.\s?)?\d{1,4}\s?[–-]\s?\d{1,4}\.?\s*$/.test(t);
    const title = (t.match(/^(.{4,}?)(?:[.?!](?=\s|$)|\s\(|;|,?\s[Ii]n:\s|,\s(?=[A-Z][\w./-]+(?:\s\d|:|,|\s(?:1[5-9]|20)\d\d))|,\s\d)/) || [0, t])[1];
    const host = hostIn(t.slice(title.length));
    return { ...o, title: title.slice(0, 240), kind: host ? "chapter" : article ? "article" : "book", host };
  }
  const short = (t) => (t.split(/:\s|\s[–—]\s/)[0].split(/\s+/).length > 1 ? t.split(/:\s|\s[–—]\s/)[0] : t).split(/\s+/).slice(0, 9).join(" ").replace(/["“”„«»]/g, "");
  const catalogWords = (w) => (w.host ? short(w.host) : `${short(w.title)} ${w.author}`.trim());
  const catalogURL = (words) => library.catalog.split("{}").join(encodeURIComponent(words));
  const scholarURL = (w) => SCHOLAR + encodeURIComponent(`"${w.title.replace(/["“”]/g, "")}" ${w.author}`.trim());
  function onlineButtons(w, key) {
    if (!w.title || w.title.length < 4) return "";
    return `<button data-doi="${key}" title="${w.doi ? esc("https://doi.org/" + w.doi) : "Looks up this work’s DOI and opens it in your browser"}">DOI ↗</button>` +
      (w.url ? `<button data-web="${esc(w.url)}" title="${esc(w.url)}">Web page ↗</button>` : "") +
      (w.kind === "article" ? "" : `<button data-library="${esc(catalogWords(w))}" title="${esc(`Search ${library.catalogName || "your library"}${w.kind === "chapter" ? " for the book this is in" : ""}`)}">Library ↗</button>`) +
      (w.kind === "book" ? "" : `<button data-web="${esc(scholarURL(w))}" title="Search Google Scholar, which also has a Cite button">Scholar ↗</button>`);
  }
  const works = new Map();
  async function openDOI(b, key) {
    const w = works.get(key);
    if (!w) return;
    if (!w.doi) {
      b.disabled = true; b.textContent = "Looking…";
      try {
        const d = await ctx.post("/api/doi", { title: w.title, author: w.author, year: w.year });
        w.doi = d.found?.doi || "";
      } catch { b.disabled = false; b.textContent = "DOI ↗"; return ctx.toast("The DOI registry couldn’t be reached. Are you online?"); }
      b.disabled = false; b.textContent = w.doi ? "DOI ↗" : "No DOI found";
      if (!w.doi) {
        b.disabled = true;
        if (!b.parentElement.querySelector('[data-web*="scholar.google"]')) b.insertAdjacentHTML("afterend", `<button data-web="${esc(scholarURL(w))}">Scholar ↗</button>`);
        return;
      }
      b.title = "https://doi.org/" + w.doi;
    }
    openWeb("https://doi.org/" + encodeURI(w.doi).replace(/#/g, "%23").replace(/\?/g, "%3F"));
  }
  /* the same for the PDF being read */
  function showOwn(btn) {
    const d = byId(V.id);
    if (!d) return;
    if (!card.hidden && current?.own) return hide();
    ctx.closePanels(); hide();
    const w = { title: d.title.replace(/\s+—\s+/g, ": "), author: (d.author || "").split(/,| and | & /)[0].trim().split(/\s+/).pop() || "", year: String(d.year || ""), doi: data?.doi || "", url: "", kind: "own", host: "" };
    works.set("own", w);
    card.innerHTML = `<div class="card-h"><span>Find this online</span></div><p class="entry"><b>${esc(d.author || "")}</b>${d.author ? ". " : ""}${esc(w.title)}${d.year ? `. ${esc(d.year)}` : ""}</p>
      <div class="card-f">${onlineButtons(w, "own")}</div><p class="more-src">Opens in your browser. ${library.catalog ? `Library searches ${esc(library.catalogName)}. ` : ""}<button class="quiet" data-library>${library.catalog ? "Change" : "Choose your library"}</button></p>`;
    current = { own: true }; pinned = true; shownAt = scroller.scrollTop;
    card.classList.add("pinned"); card.hidden = false;
    ctx.beside(card, btn.getBoundingClientRect());
  }
  $("#citeBtn").onclick = (e) => showOwn(e.currentTarget);
  /* Any library will do: its catalog shows by itself where the words go in the address of a search. */
  function chooseLibrary(words) {
    pinned = true; card.classList.add("pinned"); shownAt = scroller.scrollTop;
    card.innerHTML = `<div class="card-h"><span>Which library do you use?</span></div>
      <p class="entry small">1. In your browser, search your library’s catalog for the word <b>pdflibrary</b>. It’s fine if nothing is found.<br>2. Copy the address of that results page, and paste it here.</p>
      <form class="lib"><input type="text" placeholder="https://" spellcheck="false" autocomplete="off" aria-label="Address of the results page"><p class="said" role="status"></p>
      <div class="card-f"><button class="strong" type="submit">Use this library</button><button type="button" data-worldcat title="WorldCat lists which libraries near you have a book">Use WorldCat instead</button></div></form>`;
    const form = card.querySelector("form"), input = form.querySelector("input"), said = form.querySelector(".said");
    const save = async (what) => {
      try {
        library = await ctx.post("/api/settings", what);
        hide();
        if (words) openWeb(catalogURL(words));
        ctx.toast(`The Library button now searches ${library.catalogName}.`);
      } catch (err) { said.textContent = err.message || String(err); input.focus(); }
    };
    form.onsubmit = (e) => { e.preventDefault(); save({ link: input.value }); };
    form.querySelector("[data-worldcat]").onclick = () => save({ worldcat: true });
    input.focus();
  }

  /* ── the card ── */
  const entryHTML = (e) => `<p class="entry">${e.a > 2 && e.a < 140 ? `<b>${esc(e.t.slice(0, e.a))}</b>${esc(e.t.slice(e.a))}` : esc(e.t)}</p>`;
  const buttons = (i, e) => { const w = works.get(i) || work(e); works.set(i, w); return `<div class="card-f">
      <button data-go="${i}">${e.first ? `Go to p. ${e.p}` : "Show in bibliography"}</button>
      ${e.lib ? `<button data-open="${e.lib}" class="strong" title="${esc(byId(e.lib)?.title || "")}">Open this PDF</button>` : ""}
      ${onlineButtons(w, i)}<button data-copy="${i}">Copy</button></div>`; };
  function refHTML(ids, loose) {
    const list = ids.map((i) => [i, data.entries[i]]).filter((x) => x[1]);
    const head = list.length > 1 ? `${list.length} works fit this citation` : (loose ? "Possible match · " : "") + (list[0][1].first ? "First cited in full" : "Bibliography");
    return `<div class="card-h"><span>${head}</span>${list.length === 1 ? `<span>p. ${list[0][1].p}</span>` : ""}</div>` +
      list.map(([i, e]) => `<div class="one">${entryHTML(e)}${buttons(i, e)}</div>`).join("");
  }
  function noteHTML(idx) {
    const note = data.notes[idx];
    let extra = "", from = note;
    if (/^(ibid|idem|id\.)/i.test(note.t)) {                 // "Ibid." – show the note it refers back to
      let k = idx - 1;
      while (k >= 0 && idx - k < 8 && data.notes[k] && /^(ibid|idem|id\.)/i.test(data.notes[k].t)) k--;
      const before = data.notes[k];
      if (before && before.n < note.n) from = before, extra = `<div class="one faint"><div class="card-h"><span>Note ${before.n}</span></div><p class="entry">${esc(before.t.slice(0, 700))}</p></div>`;
    }
    const src = [...new Set([...note.refs, ...from.refs])].map((i) => [i, data.entries[i]]).filter((x) => x[1]);
    const more = src.length > 4 ? `<p class="more-src">and ${src.length - 4} more</p>` : "";
    return `<div class="card-h"><span>Note ${note.n}</span>${note.p ? `<span>p. ${note.p}</span>` : ""}</div>
      <div class="one"><p class="entry">${esc(note.t)}</p><div class="card-f"><button data-note="${idx}">Go to note</button><button data-copynote="${idx}">Copy</button></div></div>${extra}` +
      (src.length ? `<div class="card-h sub"><span>${src.length === 1 ? "Source" : "Sources"} it cites</span></div>` + src.slice(0, 4).map(([i, e]) => `<div class="one src">${entryHTML(e)}${buttons(i, e)}</div>`).join("") + more : "");
  }
  function show(hit, pin = false, m = null) {
    clearTimeout(showTimer); clearTimeout(hideTimer);
    const html = hit.html ? hit.html : hit.link ? `<div class="card-h"><span>Opens in your web browser</span></div><p class="entry url">${esc(hit.link.url)}</p>` : hit.z.k === "ref" ? refHTML(hit.z.i, hit.z.q) : noteHTML(hit.z.i);
    current = hit; pinned = pin; waitingFor = null; shownAt = scroller.scrollTop;
    card.classList.toggle("pinned", pin);
    card.innerHTML = html + (m ? `<div class="card-f mine"><button data-edit>Edit highlight</button></div>` : "");
    edit = m;
    card.hidden = false;
    card.scrollTop = 0;
    const p = V.divs[hit.n - 1].getBoundingClientRect(), r = hit.r;
    ctx.beside(card, { left: p.left + r[0] * p.width, top: p.top + r[1] * p.height, width: r[2] * p.width, height: r[3] * p.height });
    mark(hit, true);
  }
  function mark(hit, on) {
    document.querySelectorAll(".cites i.on").forEach((i) => i.classList.remove("on"));
    if (on && !hit.link && !hit.own) V.divs[hit.n - 1]?.querySelectorAll(`.cites i[data-k="${hit.k}"]`).forEach((i) => i.classList.add("on"));
  }
  function hide() {
    clearTimeout(showTimer); clearTimeout(hideTimer);
    if (reading()) getSelection().removeAllRanges();
    card.hidden = true; pinned = false; current = null; waitingFor = null;
    mark(null, false);
  }
  const reading = () => { const g = getSelection(); return !g.isCollapsed && card.contains(g.anchorNode); };      // text in the card is selected
  const hideSoon = () => { clearTimeout(hideTimer); if (!pinned && !reading()) hideTimer = setTimeout(hide, 260); };

  /* called for every mouse movement over the pages */
  function hover(s) {
    let hit = s && find(s);
    const link = s && !hit && findLink(s);
    if (link?.url) hit = { key: `${s.n}:${link.url}:${link.r[1]}`, n: s.n, link, r: link.r };
    ctx.pagesEl.classList.toggle("pointing", !!(hit || link));
    if (pinned) return;
    if (!hit) { clearTimeout(showTimer); waitingFor = null; if (current) hideSoon(); return; }
    if (current?.key === hit.key) { clearTimeout(hideTimer); clearTimeout(showTimer); waitingFor = null; return; }
    if (waitingFor === hit.key) return;
    clearTimeout(showTimer);
    waitingFor = hit.key;
    clearTimeout(hideTimer);
    if (current && hit.link) { hide(); waitingFor = hit.key; }
    showTimer = setTimeout(() => (hit.z?.k === "verse" ? showVerse(hit) : hit.z?.k === "name" ? showName(hit) : show(hit)), hit.link ? 450 : { verse: 380, name: 520 }[hit.z.k] || 120);
  }
  function click(s, m) {
    const hit = find(s);
    if (hit?.z.k === "verse") { clearTimeout(showTimer); clearTimeout(hideTimer); showVerse(hit, true, m); return true; }
    if (hit?.z.k === "name") {
      if (m) return false;                                 // inside a highlight: the highlight opens
      clearTimeout(showTimer); clearTimeout(hideTimer);
      showTimer = setTimeout(() => { if (getSelection().isCollapsed) showName(hit, true); }, 220);      // unless it becomes a double click, which selects the word
      return true;
    }
    if (hit) { show(hit, true, m); return true; }
    const link = findLink(s);
    if (link) { follow(link); return true; }
    if (!card.hidden) hide();
    return false;
  }

  card.addEventListener("mouseenter", () => clearTimeout(hideTimer));
  card.addEventListener("mouseleave", (e) => { if (!e.buttons) hideSoon(); });
  card.addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b) { pinned = true; card.classList.add("pinned"); return; }
    if ("edit" in b.dataset) { const m = edit; hide(); ctx.openMark(m); }
    else if (b.dataset.doc) { const q = current.z.p.q, plain = current.z.k === "name" && "name", id = +b.dataset.doc, page = +b.dataset.page; remember(); hide(); openDoc(id, page, q, { keepBack: true, plain }); }
    else if (b.dataset.thing) { const q = b.dataset.thing; hide(); ctx.searchName(q); }
    else if (b.dataset.findname) { const q = b.dataset.findname; hide(); ctx.findHere(q, "name"); }
    else if (b.dataset.see) { const q = b.dataset.see; hide(); ctx.searchFor(q); }
    else if (b.dataset.find) { const q = b.dataset.find; hide(); ctx.findHere(q); }
    else if (b.dataset.web) openWeb(b.dataset.web);
    else if ("library" in b.dataset) { if (b.dataset.library && library.catalog) openWeb(catalogURL(b.dataset.library)); else chooseLibrary(b.dataset.library); }
    else if (b.dataset.doi) { pinned = true; card.classList.add("pinned"); openDOI(b, b.dataset.doi === "own" ? "own" : +b.dataset.doi); }
    else if (b.dataset.go) { const x = data.entries[b.dataset.go]; jump(x.p, x.b); }
    else if (b.dataset.note) { const x = data.notes[b.dataset.note]; jump(x.p, x.b); }
    else if (b.dataset.open) { const id = +b.dataset.open; remember(); hide(); openDoc(id, null, "", { keepBack: true }); }
    else if (b.dataset.copy || b.dataset.copynote) {
      copyText(b.dataset.copy ? data.entries[b.dataset.copy].t : data.notes[b.dataset.copynote].t);
      b.textContent = "Copied";
    }
  });
  scroller.addEventListener("scroll", () => {
    if (waitingFor) { clearTimeout(showTimer); waitingFor = null; } if (!card.hidden && Math.abs(scroller.scrollTop - shownAt) > (pinned ? 80 : 6)) hide(); });
  document.addEventListener("pointerdown", (e) => { if (!card.hidden && !card.contains(e.target) && !ctx.pagesEl.contains(e.target) && !e.target.closest("#citeBtn")) hide(); });

  function key(e) {
    if (e.key === "Escape" && !card.hidden) { hide(); return true; }
    if (e.key === "[" && (e.metaKey || e.ctrlKey) && back.length) { goBack(); return true; }
    return false;
  }
  return { load, reset, draw, verses, again, hover, click, sizeAt, hide, key, clearBack, showBack, jump, kinds: () => kinds, toggleKind };
}
