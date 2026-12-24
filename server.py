#!/usr/bin/env python3
"""PDF Library — a private, offline PDF viewer with full-text search.

Usage:  python3 server.py [path/to/your/pdf/folder] [--port 8765] [--no-browser]
Everything runs on this computer only (127.0.0.1). Nothing is uploaded anywhere.
"""
import argparse
import hashlib
import json
import mimetypes
import os
import re
import signal
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import system
import covers
import groups
import indexer
import learn
import names
import notes
import online
import passages
import refs
import roots
import scans
import sorter
import verses

HERE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(HERE, "static")
CONFIG = os.path.join(HERE, "data", "config.json")
for end, kind in ((".js", "text/javascript"), (".mjs", "text/javascript"), (".css", "text/css"), (".svg", "image/svg+xml"), (".html", "text/html")):      # Windows may have been told otherwise
    mimetypes.add_type(kind, end)
mimetypes.add_type("application/octet-stream", ".bcmap")

LIBRARY = ""
INBOX = ""                                   # new PDFs put here are copied into the library under a readable name
PORT = 8765
TOKEN = os.environ.get("PDFLIB_TOKEN", "")   # only the Mac app knows this
HELD = {}                                    # PDFs being read stay readable even if the file is renamed or re-saved meanwhile
EXTERNAL = {}                                # negative id -> path of a PDF opened from Finder
CODES = {}                                   # how such a PDF writes the special letters of Ugaritic


def settings():
    """What is in config.json; {} if there is none."""
    try:
        with open(CONFIG, encoding="utf-8") as f:
            saved = json.load(f)
        return saved if isinstance(saved, dict) else {}
    except FileNotFoundError:
        return {}
    except ValueError as e:                                  # keep a file that can't be read, so nothing in it is lost
        print("config.json can't be read: %s" % e)
        os.replace(CONFIG, CONFIG + ".damaged")
        return {}


def save_settings(new):
    """Change these settings and leave the others as they are."""
    now = dict(settings(), **new)
    part = CONFIG + ".part"
    with open(part, "w", encoding="utf-8") as f:
        json.dump(now, f, ensure_ascii=False, indent=2)
    os.replace(part, CONFIG)


def catalog_of(link):
    """A library's search page for any word, from the address of its results for the word pdflibrary: ("https://…{}…", name)"""
    link = str(link or "").strip()
    u = urllib.parse.urlparse(link)
    if len(link) > 2000 or u.scheme not in ("http", "https") or not u.hostname:
        raise ValueError("That isn’t a web address. Copy the whole address of the results page, from https:// on.")
    if not re.search("pdflibrary", link[len(u.scheme) + 3 + len(u.netloc):], re.I):
        raise ValueError("The word pdflibrary isn’t in that address, so the app can’t tell where to put a title. Some catalogs hide it; WorldCat always works.")
    return re.sub("pdflibrary", "{}", link, flags=re.I), re.sub(r"^www\.", "", u.hostname)


def load_library_arg():
    global LIBRARY, PORT, CONFIG, INBOX
    ap = argparse.ArgumentParser(description="Private, offline PDF library")
    ap.add_argument("library", nargs="?")
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--data", help="folder for the search index and settings")
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--watch-stdin", action="store_true", help="quit when the parent app quits")
    opts = ap.parse_args()
    PORT = opts.port
    if opts.data:
        data = os.path.abspath(os.path.expanduser(opts.data))
        CONFIG = os.path.join(data, "config.json")
        indexer.DB_PATH = os.path.join(data, "library.db")
    os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
    if opts.library:
        LIBRARY = os.path.abspath(os.path.expanduser(opts.library))
        save_settings({"library": LIBRARY})
    else:
        saved = settings()
        LIBRARY, INBOX = (os.path.expanduser(str(saved.get(k) or "")) for k in ("library", "inbox"))
    if not LIBRARY:
        LIBRARY = os.path.expanduser("~/Documents/PDF Library")
    LIBRARY, INBOX = os.path.normpath(LIBRARY), INBOX and os.path.normpath(INBOX)
    return opts


def quit_with_parent(line):
    try:
        while line.read(1024):
            pass
    finally:
        finish()


def finish(*_):
    """Leave with an up-to-date backup of the highlights."""
    notes.latest(data_folder())
    os._exit(0)


def register_external(path):
    """Make a PDF outside the library viewable; returns its details. If the library has the very same PDF
    under a better name, that one is shown, with its citations and the place where the reader was."""
    path = os.path.realpath(path)
    if not path.lower().endswith(".pdf") or not os.path.isfile(path):
        return None
    con = indexer.connect()
    try:
        row = con.execute("SELECT id FROM docs WHERE path=?", (path,)).fetchone()
        if not row and notes.print_of(path):
            row = next((r for r in con.execute("SELECT id, path FROM docs WHERE size=? ORDER BY length(path)", (os.path.getsize(path),)) if notes.print_of(r["path"]) == notes.print_of(path)), None)
    finally:
        con.close()
    if row:
        return {"id": row["id"]}
    did = next((k for k, v in EXTERNAL.items() if v == path), None)
    if did is None:
        did = -(int(hashlib.sha1(path.encode('utf-8', 'surrogatepass')).hexdigest()[:12], 16) + 1)      # the same after a restart
        EXTERNAL[did] = path
    name = os.path.basename(path)
    return dict(indexer.parse_name(name), id=did, name=name, path=path, pages=0, has_text=1, external=True)


def doc_row(doc_id):
    if doc_id < 0:
        return {"path": EXTERNAL[doc_id]} if doc_id in EXTERNAL else None
    con = indexer.connect()
    try:
        return con.execute("SELECT * FROM docs WHERE id=?", (doc_id,)).fetchone()
    finally:
        con.close()


def data_folder():
    return os.path.dirname(CONFIG)


def library_docs():
    con = indexer.connect()
    try:
        return [dict(r) for r in con.execute("SELECT id,title,author,year,path,size,pages,mtime FROM docs")]
    finally:
        con.close()


def doc_info(row):
    """Title and author of a library PDF, or of one opened from Finder."""
    row = dict(row)
    return row if "title" in row else dict(indexer.parse_name(os.path.basename(row["path"])), path=row["path"])


# ---------------------------------------------------------------- searching
def look_up(q, doc=None, exact=False, only=None):
    """A search: for a passage if one was typed, otherwise for words in any spelling. `only`: in these PDFs and no others."""
    asked = None if exact else verses.ask(q)
    con = passages.connect(data_folder())
    reading = indexer.status.get("learning", {}).get("what") == "passages" or con is None and _learning["run"] is not None and _learning["run"].poll() is None
    try:
        if doc is not None and doc < 0:                           # a PDF opened from Finder
            path = EXTERNAL[doc]
            word = roots.ask(q) if not asked else None
            if word and (not exact or roots.SEMITIC.search(q)):
                text = indexer.text_of_file(path)
                if path not in CODES:
                    CODES[path] = roots.code_of(text)
                return passages.semitic_in(enumerate(text, 1), word, exact, CODES[path])
            if asked:
                text, pages, seen = indexer.text_of_file(path), [], set()
                rest = [re.compile(re.escape(w), re.I) for w in asked[4].split()]
                for n, t in enumerate(text, 1):
                    here = {t[r[4]:r[5]] for r in verses.find(t) if r[:2] == asked[:2] and (not asked[2] or r[2] and r[2] <= asked[3] and r[3] >= asked[2])}
                    if here and all(w.search(t) for w in rest):
                        pages.append(n)
                        seen |= here
                return {"docs": [], "pages": pages, "total_pages": len(pages), "exact": sorted(seen, key=len, reverse=True), "forms": [], "rest": asked[4]}
            ways = passages.forms_of(con, q, exact)
            return dict(indexer.search_file(ways, path), forms=[f for w in ways for f in w[1:]])
        word = roots.ask(q) if con and not asked else None        # a Hebrew or Ugaritic word or root
        if word and (not exact or roots.SEMITIC.search(q)):
            return dict(passages.semitic(con, q, word, doc, only, exact), reading=reading)
        if asked and con:
            return dict(passages.passage(con, asked, doc, only), reading=reading)
        match, also, forms = passages.match(con, q, exact)
        found = dict(indexer.search(q, doc, match=match, only=only), also=also, forms=forms, reading=bool(asked) and reading)
        if con and doc is None and not exact:
            found["words"] = roots.titles(roots.hints(q), 3)
        who = names.called(q) if con and doc is None and not exact else None
        if who:                                                   # the word is also the name of someone or something
            n = passages.how_many(con, who, only)
            found["thing"] = {"name": who, "n": n} if n else None
        return found
    finally:
        if con:
            con.close()


def look_up_name(name, doc=None, only=None):
    """Where a god, person, place, text or subject is mentioned, whatever it is called there."""
    if name not in names.INFO:
        return {"docs": [], "pages": [], "total_docs": 0, "total_pages": 0}
    if doc is not None and doc < 0:
        return passages.named_in(enumerate(indexer.text_of_file(EXTERNAL[doc]), 1), name)
    con = passages.connect(data_folder())
    if not con:
        return {"docs": [], "pages": [], "total_docs": 0, "total_pages": 0, "waiting": True}
    try:
        return passages.named_in(passages.pages_of(con, doc), name) if doc else passages.named(con, name, only)
    finally:
        con.close()


# ---------------------------------------------------------------- reading the library in the background
_learning = {"run": None, "again": False}
_learn_lock = threading.Lock()


def start_learning():
    """Go through new PDFs for verses, citations, spellings, subjects and scans, in a separate quiet program."""
    with _learn_lock:
        if _learning["run"] and _learning["run"].poll() is None:
            _learning["again"] = True
            return
        _learning["again"] = False
        _learning["run"] = run = subprocess.Popen([sys.executable, os.path.join(HERE, "learn.py"), data_folder()], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    threading.Thread(target=follow_learning, args=(run,), daemon=True).start()


def follow_learning(run):
    for line in run.stdout:
        try:
            said = json.loads(line)
        except ValueError:
            continue
        if said.get("what") == "changed":
            indexer.status["learned"] = indexer.status.get("learned", 0) + 1
            indexer.status.pop("learning", None)
        else:
            indexer.status["learning"] = said
    run.wait()
    indexer.status.pop("learning", None)
    if _learning["again"]:
        start_learning()


class Handler(BaseHTTPRequestHandler):
    server_version = "PDFLibrary/1.0"

    def log_message(self, fmt, *args):  # keep the terminal quiet
        pass

    # --- helpers
    def host_ok(self):
        host = (self.headers.get("Host") or "").split(":")[0]
        return host in ("127.0.0.1", "localhost")

    def send_json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, path, ctype=None, ranged=False, cache="no-cache", held=None):
        try:
            f = os.fdopen(os.dup(held.fileno()), "rb") if held else open(path, "rb")
            size = os.fstat(f.fileno()).st_size
        except OSError:
            self.send_error(404)
            return
        ctype = ctype or mimetypes.guess_type(path)[0] or "application/octet-stream"
        start, end, code = 0, size - 1, 200
        rng = self.headers.get("Range") if ranged else None
        if rng and rng.startswith("bytes="):
            a, _, b = rng[6:].partition("-")
            try:
                start = int(a) if a else max(0, size - int(b))
                end = int(b) if (a and b) else size - 1
                end = min(end, size - 1)
                code = 206
            except ValueError:
                start, end, code = 0, size - 1, 200
        length = end - start + 1
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(length))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", cache)
        if code == 206:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
        self.end_headers()
        try:
            left = length
            while left > 0:
                chunk = system.read_at(f, min(1 << 20, left), start + length - left)
                if not chunk:
                    break
                self.wfile.write(chunk)
                left -= len(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            f.close()

    # --- routes
    def do_GET(self):
        if not self.host_ok():
            self.send_error(403)
            return
        u = urllib.parse.urlparse(self.path)
        path = urllib.parse.unquote(u.path)
        q = urllib.parse.parse_qs(u.query, keep_blank_values=True)

        if path == "/api/library":
            con = indexer.connect()
            rows = con.execute(
                "SELECT id,title,author,year,extra,pages,size,has_text,name,path,added FROM docs").fetchall()
            con.close()
            con, cited = passages.connect(data_folder()), {}
            if con:
                cited = passages.cited_counts(con)
                con.close()
            return self.send_json({"library": LIBRARY, "docs": [dict(r, cited=cited.get(r["id"], 0)) for r in rows]})
        if path == "/api/status":
            return self.send_json(dict(indexer.status, library=LIBRARY))
        if path == "/api/settings":
            return self.send_json({k: str(settings().get(k) or "") for k in ("catalog", "catalogName")})
        if path in ("/api/search", "/api/named"):
            term = (q.get("q") or [""])[0]
            doc = (q.get("doc") or [None])[0]
            try:
                doc = int(doc) if doc else None
            except ValueError:
                return self.send_error(400)
            if doc is not None and doc < 0 and doc not in EXTERNAL:
                return self.send_error(404)
            only = None
            if "only" in q and doc is None:                       # in these PDFs: a collection that is still being made
                only = {int(d) for d in q["only"][0].split(",") if d.isdigit()}
            elif q.get("in") and doc is None:                       # only in this collection
                try:
                    only = groups.contents(data_folder(), int(q["in"][0]))
                except ValueError:
                    return self.send_error(400)
                except Exception as e:
                    return self.send_json({"docs": [], "total_pages": 0, "total_docs": 0, "error": str(e)})
                if only is None:
                    return self.send_error(404)
            if path == "/api/named":
                return self.send_json(look_up_name(term, doc, only))
            return self.send_json(look_up(term, doc, (q.get("exact") or [""])[0] == "1", only))
        if path == "/api/collections":
            try:
                return self.send_json(groups.everything(data_folder()))
            except Exception as e:
                return self.send_json({"error": str(e)}, 500)
        if path in ("/api/about", "/api/cited", "/api/passages", "/api/scan"):
            try:
                doc, page = int((q.get("doc") or [""])[0]), int((q.get("page") or ["0"])[0])
            except ValueError:
                return self.send_error(400)
            row = doc_row(doc)
            if not row:
                return self.send_error(404)
            if path == "/api/scan":
                return self.send_json({"lines": scans.lines_on(data_folder(), row["path"], page) if doc > 0 and row["has_text"] == 2 else []})
            if doc < 0:
                text = indexer.text_of_file(row["path"]) if path == "/api/passages" else []
                t = text[page - 1] if 0 < page <= len(text) else ""
                return self.send_json({"passages": passages.listed(verses.find(t), t), "names": names.on_page(t)} if path == "/api/passages" else {"by": 0, "to": 0, "passages": [], "names": [], "docs": [], "total_docs": 0})
            con = passages.connect(data_folder())
            if not con:
                return self.send_json({"passages": [], "names": [], "by": 0, "to": 0, "docs": [], "total_docs": 0, "waiting": True})
            try:
                if path == "/api/passages":
                    t = passages.pages_of(con, doc, page) if page > 0 else []
                    return self.send_json({"passages": passages.on_page(con, doc, page), "names": names.on_page(t[0][1]) if t else []})
                if path == "/api/about":
                    return self.send_json(passages.about(con, doc))
                return self.send_json((passages.cites if (q.get("way") or [""])[0] == "to" else passages.cited)(con, doc) or {"docs": [], "total_docs": 0})
            finally:
                con.close()
        if path in ("/api/refs", "/api/notes"):
            try:
                doc = int((q.get("doc") or [""])[0])
            except ValueError:
                return self.send_error(400)
            row = doc_row(doc)
            if not row or not os.path.exists(row["path"]):
                return self.send_error(404)
            try:
                if path == "/api/notes":
                    said, notes.notice = notes.notice, ""
                    return self.send_json(dict(notes.for_doc(data_folder(), row["path"]), notice=said))
                return self.send_json(refs.link_library(refs.for_file(row["path"], data_folder()), library_docs(), doc))
            except refs.Superseded:
                return self.send_json({"error": "another PDF was opened"}, 409)
            except Exception as e:
                return self.send_json({"error": str(e)}, 500)
        if path == "/api/notes/history":
            try:
                return self.send_json({"notes": notes.history(data_folder(), int((q.get("id") or ["0"])[0]))})
            except Exception as e:
                return self.send_json({"error": str(e)}, 500)
        if path == "/api/notes/all":
            try:
                return self.send_json(notes.everything(data_folder(), library_docs()))
            except Exception as e:
                return self.send_json({"error": str(e)}, 500)
        if path == "/api/sizes" or path.startswith("/api/cover/"):
            try:
                row = doc_row(int((q.get("doc") or [""])[0] if path == "/api/sizes" else path.rsplit("/", 1)[1]))
                if not row or not os.path.exists(row["path"]):
                    return self.send_error(404)
                if path == "/api/sizes":
                    return self.send_json({"runs": covers.sizes(row["path"])})
                pic = covers.cover(data_folder(), row["path"])
            except (ValueError, OSError, subprocess.SubprocessError):
                return self.send_error(404)
            return self.send_file(pic, "image/jpeg", cache="private, max-age=31536000") if pic else self.send_error(404)
        if path.startswith("/api/pdf/"):
            covers.last_used[0] = time.time()
            try:
                did = int(path.rsplit("/", 1)[1])
                row = doc_row(did)
            except ValueError:
                return self.send_error(404)
            f = HELD.get(did) if self.headers.get("Range") else None      # a new reading starts without a Range
            if f is None:
                if not row or not os.path.exists(row["path"]):
                    return self.send_error(404)
                try:
                    f = open(row["path"], "rb")
                except OSError:
                    return self.send_error(404)
                HELD.pop(did, None)
                HELD[did] = f
                for old in list(HELD)[:-6]:
                    HELD.pop(old, None)
            return self.send_file(row["path"] if row else "", "application/pdf", ranged=True, held=f)

        # static files
        rel = "index.html" if path in ("/", "") else path.lstrip("/")
        if rel.startswith("static/"):
            rel = rel[len("static/"):]
        full = os.path.normpath(os.path.join(STATIC, rel))
        if not full.startswith(STATIC + os.sep) or not os.path.isfile(full):
            return self.send_error(404)
        self.send_file(full)

    def do_POST(self):
        if not self.host_ok():
            self.send_error(403)
            return
        origin = self.headers.get("Origin")
        if origin and origin not in ("http://127.0.0.1:%d" % PORT, "http://localhost:%d" % PORT):
            return self.send_error(403)  # other websites may not drive this app
        path = urllib.parse.urlparse(self.path).path
        if path == "/api/external":
            if not TOKEN or self.headers.get("X-Token") != TOKEN:
                return self.send_error(403)
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            info = register_external(json.loads(body)["path"])
            return self.send_json(info) if info else self.send_error(404)
        if path == "/api/settings":                            # which library the Library button searches
            try:
                b = json.loads(self.rfile.read(min(20000, int(self.headers.get("Content-Length") or 0))))
                link, name = ("https://search.worldcat.org/search?q={}", "WorldCat") if b.get("worldcat") else catalog_of(b.get("link"))
                save_settings({"catalog": link, "catalogName": name})
                return self.send_json({"catalog": link, "catalogName": name})
            except (AttributeError, TypeError, ValueError) as e:
                return self.send_json({"error": str(e)}, 400)
            except OSError as e:
                return self.send_json({"error": str(e)}, 500)
        if path == "/api/doi":                                 # the only thing that ever goes online, and only when asked
            try:
                b = json.loads(self.rfile.read(min(20000, int(self.headers.get("Content-Length") or 0))))
                return self.send_json({"found": online.find_doi(b.get("title") or "", b.get("author") or "", b.get("year") or "")})
            except Exception as e:
                return self.send_json({"error": str(e)}, 502)
        if path == "/api/collections":
            try:
                return self.send_json(groups.change(data_folder(), json.loads(self.rfile.read(min(4_000_000, int(self.headers.get("Content-Length") or 0))))))
            except (KeyError, TypeError, ValueError, AttributeError) as e:
                return self.send_json({"error": str(e)}, 400)
            except Exception as e:
                return self.send_json({"error": str(e)}, 500)
        if path.startswith("/api/notes"):
            try:
                size = int(self.headers.get("Content-Length") or 0)
                if size > 8_000_000:
                    return self.send_error(413)
                body = json.loads(self.rfile.read(size))
                if path == "/api/notes":
                    row = doc_row(int(body["doc"]))
                    if not row and not body.get("key"):
                        return self.send_error(404)
                    return self.send_json(notes.add(data_folder(), row["path"] if row else "", doc_info(row) if row else {}, body))
                if path == "/api/notes/update":
                    notes.update(data_folder(), body)
                    return self.send_json({"ok": True})
                if path == "/api/notes/open":                    # a highlighted PDF kept outside the library
                    where = notes.path_of(data_folder(), str(body["key"]))
                    info = register_external(where) if where else None
                    return self.send_json(info) if info else self.send_error(404)
            except (KeyError, TypeError, ValueError) as e:
                return self.send_json({"error": str(e)}, 400)
            except Exception as e:
                return self.send_json({"error": str(e)}, 500)
            return self.send_error(404)
        if path == "/api/reindex":
            threading.Thread(target=read_library, daemon=True).start()
            return self.send_json({"ok": True})
        if path.startswith("/api/reveal/") or path.startswith("/api/open/"):
            try:
                row = doc_row(int(path.rsplit("/", 1)[1]))
            except ValueError:
                row = None
            if not row:
                return self.send_error(404)
            system.show(row["path"], path.startswith("/api/reveal/"))
            return self.send_json({"ok": True})
        self.send_error(404)


def bring_in():
    """Copy PDFs that are new in the inbox into the library. Says how many there were."""
    try:
        new = [x for x in sorter.sort_new(INBOX, LIBRARY, data_folder()) if x["how"] != "already there"] if INBOX else []
    except Exception as e:
        print("sorting:", e)
        return 0
    if new:
        indexer.status["sorted"] = {"at": time.time(), "count": sum(1 for x in new if x["name"]), "unnamed": [x["original"] for x in new if x["how"] == "needs a name"],
                                    "problems": [x["original"] for x in new if x["how"].startswith("problem")]}
    return len(new)


def follow():
    try:
        notes.follow(data_folder(), library_docs())
        indexer.status["learned"] = indexer.status.get("learned", 0) + 1      # the page asks for the collections again
    except (OSError, sqlite3.Error, subprocess.SubprocessError) as e:
        print("following:", e)


def watch_inbox():
    while True:
        time.sleep(20)
        if bring_in():
            indexer.refresh(LIBRARY)
            follow()
            start_learning()
            covers.warm(data_folder(), [d["path"] for d in library_docs()])


def read_library():
    """Bring in new PDFs, index them, then prepare covers in the background."""
    bring_in()
    indexer.refresh(LIBRARY)
    follow()
    start_learning()
    covers.warm(data_folder(), [d["path"] for d in library_docs()])


class Server(ThreadingHTTPServer):
    request_queue_size = 64
    allow_reuse_address = not system.WINDOWS                  # there it would let two programs share one port
    daemon_threads = True


def main():
    opts = load_library_arg()
    if opts.watch_stdin:
        threading.Thread(target=quit_with_parent, args=(system.lifeline(),), daemon=True).start()
    signal.signal(signal.SIGTERM, finish)
    try:
        indexer.init_db()
    except sqlite3.OperationalError:
        raise
    except sqlite3.DatabaseError:                     # damaged search index: set it aside and read the PDFs again
        for end in ("", "-wal", "-shm"):
            if os.path.exists(indexer.DB_PATH + end):
                os.replace(indexer.DB_PATH + end, indexer.DB_PATH + ".damaged" + end)
        indexer.init_db()
    notes.start(data_folder())
    threading.Thread(target=read_library, daemon=True).start()
    if INBOX:
        threading.Thread(target=watch_inbox, daemon=True).start()
    srv = Server(("127.0.0.1", PORT), Handler)
    url = "http://127.0.0.1:%d/" % PORT
    print("PDF Library is running at %s" % url)
    print("Library folder: %s" % LIBRARY)
    print("Leave this window open while you use it. Press Ctrl+C (or close the window) to quit.")
    if not opts.no_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        finish()


if __name__ == "__main__":
    main()
