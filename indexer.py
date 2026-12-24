"""Builds and queries the full-text index of your PDFs.

Everything stays on this computer: PDF text is extracted with `pdftotext`
and stored in a local SQLite database (data/library.db).
"""
import os
import re
import shutil
import sqlite3
import subprocess
import threading
import time
import unicodedata
import uuid
from concurrent.futures import ThreadPoolExecutor

import system

HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("PDFLIB_DB") or os.path.join(HERE, "data", "library.db")

EXTRA_PATH = os.pathsep.join(p for p in (os.environ.get("PDFLIB_TOOLS"), "/opt/homebrew/bin", "/usr/local/bin", os.environ.get("PATH")) if p)      # the app's own tools first
PDFTOTEXT = shutil.which("pdftotext", path=EXTRA_PATH)

SCHEMA = """
CREATE TABLE IF NOT EXISTS docs(
  id INTEGER PRIMARY KEY,
  path TEXT UNIQUE,
  name TEXT,
  title TEXT,
  author TEXT,
  year TEXT,
  extra TEXT,
  pages INTEGER,
  size INTEGER,
  mtime REAL,
  has_text INTEGER,
  added REAL
);
CREATE VIRTUAL TABLE IF NOT EXISTS pages USING fts5(
  text, doc UNINDEXED, page UNINDEXED,
  tokenize = 'unicode61 remove_diacritics 2'
);
CREATE TABLE IF NOT EXISTS about(k TEXT PRIMARY KEY, v TEXT);
"""

status = {"running": False, "total": 0, "done": 0, "current": "", "message": "", "started": 0}
_lock = threading.Lock()


def connect():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    con = sqlite3.connect(DB_PATH, timeout=60)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    return con


def init_db():
    con = connect()
    con.executescript(SCHEMA)
    con.execute("INSERT OR IGNORE INTO about VALUES('id', ?)", (uuid.uuid4().hex,))      # so what was learned from this index is never used with another
    con.commit()
    con.close()


# ---------------------------------------------------------------- file names
YEAR = re.compile(r"^(1[5-9]\d\d|20\d\d)$")
SMALL_WORDS = {"and", "et", "al", "al.", "de", "der", "den", "van", "von", "ben", "bin", "el", "la", "le", "di", "du", "des", "ed", "ed.", "eds", "eds."}


PUBLISHER = re.compile(
    r"\b(press|universit\w*|brill|siebeck|gruyter|eerdmans|eisenbrauns|peeters|routledge|academic|publish\w*|books|verlag|"
    r"journal|review|testamentum|testament|studies|series|society|institute|library|monographs?|supplements?|dissertation|thesis|"
    r"blackwell|wiley|springer|harrassowitz|bloomsbury|baker|zondervan|sbl|jbl|bzaw|fat|vtsup|encyclopedia|handbook|bulletin|"
    r"quarterly|proceedings|commentary|volume|vol|chapter|draft|errata)\b", re.I)


def name_like(s):
    """True if the text looks like an author list ('Smith and Jones', 'Lopez-Ruiz (ed.)')."""
    if len(s) > 70 or ":" in s or re.search(r"\d", s) or PUBLISHER.search(s):
        return False
    words = s.replace(",", " ").split()
    if not words or len(words) > 9:
        return False
    for w in words:
        core = w.strip("()").lower()
        if core in SMALL_WORDS or re.match(r"^eds?\.?$", core):
            continue
        if not w.strip("()")[:1].isupper():
            return False
    return True


def parse_name(filename):
    """Split 'Title - Author - Year - Publisher.pdf' into its parts (best effort)."""
    base = re.sub(r"\.pdf$", "", filename, flags=re.I)
    parts = [p.strip() for p in base.split(" - ") if p.strip()]
    year = ""
    if len(parts) > 1 and YEAR.match(parts[0]):
        year = parts.pop(0)
    if len(parts) < 2:
        return {"title": (parts[0] if parts else base).replace("_", " ").strip(), "author": "", "year": year, "extra": ""}
    yi = next((i for i, p in enumerate(parts) if i >= 1 and YEAR.match(p)), None)
    tail = []
    if yi is not None:
        year = parts[yi]
        tail = parts[yi + 1:]
        before = parts[:yi]
    else:
        before = parts
    author = ""
    after = []
    for j in range(len(before) - 1, 0, -1):
        if name_like(before[j]):
            author, after = before[j], before[j + 1:]
            before = before[:j]
            break
    title = " — ".join(before)
    return {"title": title, "author": author, "year": year, "extra": " · ".join(after + tail)}


# -------------------------------------------------------------- extraction
def extract_pages(path):
    """Return the text of every page (a list of strings)."""
    if not PDFTOTEXT:
        return []
    try:
        out = subprocess.run(
            [PDFTOTEXT, "-enc", "UTF-8", path, "-"],
            capture_output=True, timeout=180,
        ).stdout.replace(b"\r\n", b"\n").decode("utf-8", "replace")
    except Exception:
        return []
    pages = out.split("\f")
    if pages and not pages[-1].strip():
        pages.pop()
    cleaned = []
    for t in pages:
        t = re.sub(r"-\n(?=[a-z])", "", t)
        t = re.sub(r"\s+", " ", t).strip()
        cleaned.append(t)
    return cleaned


def page_count(path):
    try:
        pdfinfo = shutil.which("pdfinfo", path=EXTRA_PATH)
        out = subprocess.run([pdfinfo, path], capture_output=True, timeout=30).stdout.replace(b"\r\n", b"\n").decode("utf-8", "replace")
        m = re.search(r"^Pages:\s+(\d+)", out, re.M)
        return int(m.group(1)) if m else 0
    except Exception:
        return 0


# ----------------------------------------------------------------- indexing
def scan(library):
    found = {}
    for dp, dn, fn in os.walk(library):
        dn[:] = [d for d in dn if not d.startswith(".")]
        for f in fn:
            if f.lower().endswith(".pdf") and not f.startswith("."):
                p = os.path.join(dp, f)
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                found[p] = (st.st_size, st.st_mtime)
    return found


def refresh(library):
    """Index new/changed PDFs and forget deleted ones."""
    with _lock:
        if status["running"]:
            return
        status.update(running=True, total=0, done=0, current="", message="Scanning…", started=time.time())
    try:
        init_db()
        con = connect()
        existing = {r["path"]: r for r in con.execute("SELECT id,path,name,size,mtime FROM docs")}
        try:
            os.listdir(library)
        except OSError as e:
            con.close()
            status["message"] = "Can't read %s (%s)" % (library, e.strerror)
            return
        found = scan(library)
        if existing and not found:  # unplugged drive or blocked folder: never wipe the index
            con.close()
            status["message"] = "No PDFs found in %s - keeping the existing index" % library
            return
        for r in existing.values():  # cheap: keeps titles current without re-reading PDFs
            m = parse_name(r["name"])
            con.execute("UPDATE docs SET title=?,author=?,year=?,extra=? WHERE id=?",
                        (m["title"], m["author"], m["year"], m["extra"], r["id"]))
        gone = [p for p in existing if p not in found]
        todo = [p for p, (sz, mt) in found.items()
                if p not in existing or existing[p]["size"] != sz or abs(existing[p]["mtime"] - mt) > 1]
        fresh = [p for p in todo if p not in existing]
        for p in list(gone):
            same = [n for n in fresh if found[n][0] == existing[p]["size"] and abs(found[n][1] - existing[p]["mtime"]) <= 1]
            if len(same) == 1:
                n, m = same[0], parse_name(os.path.basename(same[0]))
                con.execute("UPDATE docs SET path=?,name=?,title=?,author=?,year=?,extra=? WHERE id=?",
                            (n, os.path.basename(n), m["title"], m["author"], m["year"], m["extra"], existing[p]["id"]))
                gone.remove(p)
                todo.remove(n)
                fresh.remove(n)
        top = max(con.execute("PRAGMA user_version").fetchone()[0], con.execute("SELECT coalesce(max(id),0) FROM docs").fetchone()[0])
        for p in gone:
            did = existing[p]["id"]
            con.execute("DELETE FROM pages WHERE doc=?", (did,))
            con.execute("DELETE FROM docs WHERE id=?", (did,))
        con.commit()
        status.update(total=len(todo), message="Indexing…")
        todo.sort(key=lambda p: found[p][0])  # small files first: results appear sooner

        def work(p):
            return p, extract_pages(p)

        with ThreadPoolExecutor(max_workers=max(2, (os.cpu_count() or 4) - 1)) as ex:
            for i in range(0, len(todo), 16):
                batch = todo[i:i + 16]
                for p, pages in ex.map(work, batch):
                    status["current"] = os.path.basename(p)
                    sz, mt = found[p]
                    meta = parse_name(os.path.basename(p))
                    has_text = 1 if sum(len(t) for t in pages) > 80 else 0
                    n = len(pages) if pages else page_count(p)
                    if p in existing:
                        did = existing[p]["id"]
                        con.execute("DELETE FROM pages WHERE doc=?", (did,))
                        con.execute(
                            "UPDATE docs SET name=?,title=?,author=?,year=?,extra=?,pages=?,size=?,mtime=?,has_text=? WHERE id=?",
                            (os.path.basename(p), meta["title"], meta["author"], meta["year"], meta["extra"], n, sz, mt, has_text, did))
                    else:
                        cur = con.execute(
                            "INSERT INTO docs(id,path,name,title,author,year,extra,pages,size,mtime,has_text,added) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                            (top + 1, p, os.path.basename(p), meta["title"], meta["author"], meta["year"], meta["extra"], n, sz, mt, has_text, time.time()))
                        did = top = cur.lastrowid
                        con.execute("PRAGMA user_version=%d" % top)
                    if has_text:
                        con.executemany("INSERT INTO pages(text,doc,page) VALUES(?,?,?)",
                                        [(t, did, k + 1) for k, t in enumerate(pages) if t])
                    status["done"] += 1
                con.commit()
        con.commit()
        con.close()
        status["message"] = "Up to date"
    except Exception as e:  # keep the app alive whatever happens
        status["message"] = "Indexing problem: %s" % e
    finally:
        status.update(running=False, current="")


# ------------------------------------------------------------------ search
def parts_of(q):
    """What the user typed, as [(phrase in quotes, single word)]; one of the two is empty."""
    return re.findall(r'"([^"]+)"|(\S+)', q.replace("\u201c", '"').replace("\u201d", '"'))


def build_match(q):
    """Turn what the user typed into a safe FTS5 query. Last word matches as a prefix."""
    parts = parts_of(q)
    out = []
    for i, (phrase, word) in enumerate(parts):
        t = (phrase or word).replace('"', " ").replace("\0", " ").strip()      # "1.23", "39:11" and "Gog's" become exact phrases
        if re.search(r"[^\W_]", t):
            out.append('"%s"%s' % (t, "*" if word and i == len(parts) - 1 else ""))
    return " ".join(out)


def search(q, doc=None, limit_docs=80, match=None, only=None):
    """`match`: the query to use instead of the plain words; `only`: look in these PDFs and no others."""
    match = match or build_match(q)
    if not match:
        return {"docs": [], "total_pages": 0}
    con = connect()
    try:
        params = [match]
        extra = ""
        if doc:
            extra = " AND doc = ?"
            params.append(int(doc))
        elif only is not None:
            extra = " AND doc IN (%s)" % ",".join(str(int(d)) for d in only)
        sql = (
            "SELECT doc, page, snippet(pages, 0, char(2,2), char(3,3), ' … ', 30) AS sn, bm25(pages) AS r "      # doubled: some PDFs have stray ones
            "FROM pages WHERE pages MATCH ?%s ORDER BY r LIMIT 900" % extra)
        rows = con.execute(sql, params).fetchall()
        plain, typed = build_match(q), None
        if match != plain and not doc:                         # pages with the word as it was typed come first: a rare spelling would outweigh it
            first = con.execute(sql, [plain]).fetchall()
            seen = {(r["doc"], r["page"]) for r in first}
            typed = {r["doc"] for r in first}
            rows = first + [r for r in rows if (r["doc"], r["page"]) not in seen]
        counts = {r[0]: r[1] for r in con.execute(
            "SELECT doc, count(*) FROM pages WHERE pages MATCH ?%s GROUP BY doc" % extra, params)}
        grouped = {}
        order = []
        for r in rows:
            d = r["doc"]
            if d not in grouped:
                grouped[d] = []
                order.append(d)
            if len(grouped[d]) < (500 if doc else 4):
                grouped[d].append({"page": r["page"], "snippet": r["sn"]})
        if typed and len(order) > limit_docs:                  # but some places are kept for PDFs that only have another spelling
            others = [d for d in order if d not in typed][:15]
            order = [d for d in order if d in typed][:limit_docs - len(others)] + others
        docs = []
        for d in order[:limit_docs]:
            m = con.execute("SELECT id,title,author,year,extra,pages,name FROM docs WHERE id=?", (d,)).fetchone()
            if not m:
                continue
            docs.append(dict(dict(m), hits=counts.get(d, 0), snippets=grouped[d]))
        if doc:
            # in-document find: also return every hit page in order
            pages = sorted({r["page"] for r in rows})
            return {"docs": docs, "pages": pages, "total_pages": len(pages)}
        return {"docs": docs, "total_pages": sum(counts.values()), "total_docs": len(counts)}
    except sqlite3.OperationalError as e:
        return {"docs": [], "total_pages": 0, "error": str(e)}
    finally:
        con.close()


# ------------------------------------------- PDFs opened from outside the library
_external_text = {}


def _fold(s):
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def text_of_file(path):
    if path not in _external_text:
        _external_text[path] = extract_pages(path)
    return _external_text[path]


def search_file(asked, path):
    """Find pages of a single, un-indexed PDF that contain every search term. `asked`: for each term, the ways to write it."""
    terms = []
    for ways in asked:
        found = [r"\W+".join(map(re.escape, w)) for w in (re.findall(r"\w+", _fold(way)) for way in ways) if w]
        if found:
            terms.append(re.compile(r"\b(?:%s)" % "|".join(found)))
    pages = [i + 1 for i, t in enumerate(map(_fold, text_of_file(path))) if terms and all(r.search(t) for r in terms)]
    return {"docs": [], "pages": pages, "total_pages": len(pages)}
