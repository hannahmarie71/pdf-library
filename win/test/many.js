const wait = (ms) => new Promise((r) => setTimeout(r, ms)), o = {}, t0 = performance.now();
for (let i = 0; i < 200; i++) { const s = await (await fetch("/api/status")).json(); o.learned = s.learned; if (!s.running && !s.learning && s.learned > 1) break; await wait(500); }
o.seconds = Math.round((performance.now() - t0) / 1000);
const r = await (await fetch("/api/search?q=" + encodeURIComponent("Isa 27:1"))).json(), l = await (await fetch("/api/library")).json();
o.docs = l.docs.length; o.verse = [r.total_docs, r.total_pages];
if (o.docs !== 40 || r.total_docs !== 40) o.failed = "not everything was read";
return o;
