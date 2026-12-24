// Run inside the real app on Windows: the answer goes to answer.json, the pictures beside it.
const wait = (ms) => new Promise((r) => setTimeout(r, ms)), $ = (s) => document.querySelector(s), $$ = (s) => [...document.querySelectorAll(s)], o = {};
const until = async (f, ms = 20000) => { const t = performance.now(); while (performance.now() - t < ms) { try { const v = f(); if (v) return v; } catch {} await wait(80); } return null; };
const shot = async (n) => { window.__shot = n; await until(() => !window.__shot, 8000); };
const put = (s, v) => { const e = $(s); e.focus(); e.value = v; e.dispatchEvent(new InputEvent("input", { bubbles: true })); };
const search = async (q) => { put("#q", q); await wait(500); await until(() => !/Searching/.test($("#listInfo").textContent)); await wait(150); return [$("#listInfo").textContent, $$("#list .item .t").map((x) => x.textContent)]; };
o.platform = navigator.platform; o.engine = navigator.userAgent.match(/Edg\/[\d.]+/)?.[0]; o.windows = document.documentElement.classList.contains("windows");
await until(() => /3 documents/.test($("#count").textContent), 60000); o.count = $("#count").textContent;
await until(async () => 1); for (let i = 0; i < 120; i++) { const s = await (await fetch("/api/status")).json(); if (!s.running && !s.learning && s.learned > 1) { o.status = s.learned; break; } await wait(500); }
await wait(2800); o.signs = document.body.innerText.match(/[⌘⌥⇧]/g); o.tips = $(".tips").innerText; await shot("1-start");
$('[data-mode="text"]').click(); o.word = await search("quicksilver"); o.verse = await search("Isa 27:1"); o.hebrew = await search("מלך"); o.scan = await search("lighthouse"); await search("memory"); await shot("2-search");
o.docs = $$("#list .item .t").map((x) => x.textContent); $$("#list .item").find((x) => /Cultural/.test(x.textContent)).querySelector(".sn").click(); await until(() => $(".pg canvas") && $(".textLayer span")); await until(() => $$(".cites i:not(.name):not(.verse)").length, 20000); await wait(400); o.open = [$("#vTitle").textContent, $$(".textLayer span").length, $$("mark.hit").length, $$(".cites i").length]; o.cover = $$(".cv img").length; await shot("3-open");
if (!$$(".cites i:not(.name):not(.verse)").length) throw Error("no citations on the page");
const c = await until(() => $$(".cites i:not(.name):not(.verse)").find((i) => { const r = i.getBoundingClientRect(), v = $("#scroller").getBoundingClientRect(); return r.top > v.top + 5 && r.bottom < v.bottom - 5 && r.left > v.left; }), 6000); if (c) { const r = c.getBoundingClientRect(), at = { bubbles: true, clientX: r.left + r.width / 2, clientY: r.top + r.height / 2, button: 0 }; document.elementFromPoint(at.clientX, at.clientY).dispatchEvent(new MouseEvent("click", at)); await until(() => !$("#card").hidden, 4000); await wait(200); o.citation = $("#card").innerText; await shot("4-citation"); }
const doc = (await (await fetch("/api/library")).json()).docs.find((d) => /Memory/.test(d.title)), n = await (await fetch("/api/notes?doc=" + doc.id)).json();
const m = await (await fetch("/api/notes", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ doc: doc.id, key: n.key, pages: 3, spots: [{ p: 1, r: [[0.1, 0.2, 0.3, 0.02]] }], color: "green", quote: "Remembering is a social act", note: "from Windows" }) })).json(); o.note = m.id > 0;
$("#collBtn").click(); await wait(200); o.menu = $("#shelf").innerText; $("#shelf [data-new] button").click(); await wait(300); put("[data-name]", "Memory books"); put(".cond [data-v]", "memory"); await wait(900); o.rule = $(".said").textContent; await shot("5-collection"); $("[data-save]").click(); await wait(900); o.collection = [$("#collBtn b").textContent, $$("#list .item").length];
// undo, the note in the Highlights tab, another PDF, back again
$('[data-mode="marks"]').click(); await wait(900); o.marks = $("#list").innerText.replace(/\s+/g, " ").slice(0, 160);
if (!/from Windows/.test($("#list").innerText)) o.marksMissing = true;
$("#themeBtn").click(); await wait(200); await shot("5b-dark"); $("#themeBtn").click();
o.unsaved = await window.saveNow();
return o;
