// The second start, with a PDF from Explorer: is everything still there?
const wait = (ms) => new Promise((r) => setTimeout(r, ms)), $ = (s) => document.querySelector(s);
for (let i = 0; i < 100 && !document.querySelector(".pg canvas"); i++) await wait(150);
await wait(900); window.__shot = "6-from-explorer"; await wait(1500);
const all = await (await fetch("/api/notes/all")).json(), c = await (await fetch("/api/collections")).json();
return { opened: $("#vTitle").textContent, count: $("#count").textContent, notes: all.files.flatMap((f) => f.marks.map((m) => m.note)), collections: c.collections.map((x) => x.name + " " + x.docs.length) };
