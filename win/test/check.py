"""On Windows, with the Python and the tools that are shipped: does each part work by itself?"""
import os, sqlite3, sys, tempfile, time
app, pdfs = sys.argv[1], sys.argv[2]
sys.path.insert(0, app)
import system, indexer, learn, notes, passages, sorter, groups, covers, online, roots, scans, refs      # noqa
bad = 0
def check(name, ok, more=""):
    global bad
    bad += not ok
    print("ok  " if ok else "FAIL", name, more)
check("Windows is recognised", system.WINDOWS)
check("Python and SQLite", sqlite3.connect(":memory:").execute("SELECT sqlite_compileoption_used('ENABLE_FTS5')").fetchone()[0] == 1, sys.version.split()[0] + " " + sqlite3.sqlite_version)
check("the tools are the shipped ones", "poppler" in (indexer.PDFTOTEXT or "").lower() and "poppler" in (sorter.PDFTOHTML or "").lower(), str(indexer.PDFTOTEXT))
names = sorted(os.listdir(pdfs)); print("    ", [n.encode("unicode_escape").decode() for n in names])
for n in names:
    text = indexer.extract_pages(os.path.join(pdfs, n))
    check("text of " + n.encode("unicode_escape").decode(), bool(text) and (len(text[0]) > 200 or "Letter" in n), "%d pages, %d letters" % (len(text), sum(map(len, text))))
hebrew = next(n for n in names if any("\u05d0" <= c <= "\u05ea" for c in n))
check("Hebrew in the text", "\u05de\u05dc\u05da" in " ".join(indexer.extract_pages(os.path.join(pdfs, hebrew))) or "\u05da\u05dc\u05de" in " ".join(indexer.extract_pages(os.path.join(pdfs, hebrew))))
check("number of pages", indexer.page_count(os.path.join(pdfs, names[0])) > 0)
T = tempfile.mkdtemp()
os.makedirs(T + "/lib")
source = os.path.join(pdfs, names[0])
a = sorter.place(source, os.path.join(T, "lib"), 'Memory: "What Is It?" - Example - 2015.pdf'); b = sorter.place(source, os.path.join(T, "lib"), 'Memory: "What Is It?" - Example - 2015.pdf')
check("names Windows accepts, and nothing overwritten", sorted(os.listdir(T + "/lib")) == ["Memory - 'What Is It' - Example - 2015 (2).pdf", "Memory - 'What Is It' - Example - 2015.pdf"], str(os.listdir(T + "/lib")))
D = os.path.join(T, "data"); os.makedirs(D)
key = notes.for_doc(D, a)["key"]
m = notes.add(D, a, {"title": "x"}, {"spots": [{"p": 1, "r": [[.1, .1, .2, .02]]}], "color": "yellow", "quote": "Remembering is a social act", "note": "caf\u00e9 \u05de\u05dc\u05da", "pages": 3, "key": key})
notes.latest(D)
check("a note and its backup", notes.for_doc(D, a)["marks"][0]["note"] == "caf\u00e9 \u05de\u05dc\u05da" and notes.healthy(os.path.join(D, "backups", "notes-latest.db")) == 1)
open(os.path.join(D, "notes.db"), "wb").write(b"rubbish" * 500); notes._prints.clear(); notes.start(D)
check("a damaged notes file is restored", len(notes.for_doc(D, a)["marks"]) == 1, notes.notice[:60])
new = os.path.join(T, "lib", "renamed.pdf"); os.rename(a, new)
notes.follow(D, [{"id": 1, "path": new, "size": os.path.getsize(new)}])
check("a renamed PDF keeps its highlight", len(notes.for_doc(D, new)["marks"]) == 1)
check("this program is alive, a finished one isn't", system.alive(os.getpid()) and not system.alive(999999))
found = scans.read(os.path.join(pdfs, next(n for n in names if "Letter" in n)), [1]) if os.path.exists(scans.TOOL[0]) else None
words = " ".join(l[0] for l in found[0][1]) if found else ""
check("Windows reads a scan", "lighthouse" in words.lower(), words[:90])
check("curl is there", os.path.exists(system.curl()))
r = refs.for_file(os.path.join(pdfs, next(n for n in names if "Memory" in n)), D)
check("citations in an article", len([e for e in r["entries"] if e]) >= 10 and len(r["pages"]) > 0, "%d works, on %d pages" % (len(r["entries"]), len(r["pages"])))
print("%d failed" % bad)
sys.exit(1 if bad else 0)
