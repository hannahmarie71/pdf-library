"""Makes scanned PDFs searchable: the Mac reads the words on each picture of a page (offline).

The PDFs are only read. What was recognised is kept in `scans.db`, by the PDF's contents,
so a scan is only ever read once, even if it is renamed or the search index is rebuilt.
"""
import json
import os
import re
import sqlite3
import subprocess
from concurrent.futures import ThreadPoolExecutor

import system
import notes

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = [os.environ.get("PDFLIB_READSCAN") or os.path.join(HERE, "readscan")] + (["--read"] if system.WINDOWS else [])
CHUNK = 8            # pages handed to the reader at a time
AT_ONCE = 3
EMPTY = 40           # a page with fewer letters than this counts as a picture


STAMP = "Reproduced with permission of the copyright owner. Further reproduction prohibited without permission."      # on every page of some scanned dissertations


def check(folder, lib):
    """If scans.db is damaged, set it aside (it took long to make, so it is never deleted) and have the scans read again."""
    path = os.path.join(folder, "scans.db")
    if not os.path.exists(path):
        return
    con = None
    try:
        con = sqlite3.connect(path, timeout=60)
        if con.execute("PRAGMA quick_check(1)").fetchone()[0] == "ok":
            return
    except sqlite3.OperationalError:                  # busy: that is not damage
        return
    except sqlite3.DatabaseError:
        pass
    finally:
        if con:
            con.close()
    for end in ("", "-wal", "-shm"):
        if os.path.exists(path + end):
            os.replace(path + end, path + ".damaged" + end)
    lib.execute("UPDATE docs SET mtime=0 WHERE has_text=2")


def connect(folder):
    con = sqlite3.connect(os.path.join(folder, "scans.db"), timeout=60)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("CREATE TABLE IF NOT EXISTS scans(key TEXT, page INTEGER, lines TEXT, PRIMARY KEY(key, page)) WITHOUT ROWID")
    return con


def text_of(lines):
    t = "\n".join(l[0] for l in lines)
    return re.sub(r"\s+", " ", re.sub(r"-\n(?=[a-z])", "", t)).strip()


def pictures(lib):
    """PDFs that are scans, wholly or in good part: [(id, path, size, mtime, [pages without text], all pages)]"""
    good = {}
    for doc, page in lib.execute("SELECT c1, c2 FROM pages_content WHERE length(replace(c0, ?, '')) >= ? AND c1 IN (SELECT id FROM docs WHERE has_text < 2)", (STAMP, EMPTY)):
        good.setdefault(int(doc), set()).add(int(page))
    out = []
    for did, path, size, mtime, pages, has in lib.execute("SELECT id, path, size, mtime, pages, has_text FROM docs WHERE has_text < 2"):
        bare = [n for n in range(1, (pages or 0) + 1) if n not in good.get(did, ())]
        if bare and (not has or len(bare) >= 3 and len(bare) > 0.2 * pages):
            out.append((did, path, size, mtime, bare, pages))
    return sorted(out, key=lambda d: len(d[4]))        # short ones first: results appear sooner


def read(path, pages):
    try:
        out = subprocess.run(system.quietly(TOOL + [path] + [str(n) for n in pages]),
                             stdin=subprocess.DEVNULL, capture_output=True, timeout=60 + 20 * len(pages)).stdout.replace(b"\r\n", b"\n").decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError):
        return []
    found = []
    for row in out.splitlines():
        try:
            d = json.loads(row)
            found.append((d["n"], d["lines"]))
        except (ValueError, KeyError):
            continue
    return found


def fill(folder, lib, say=lambda done, total, title: None, after=lambda: None):
    """Read every scanned page that hasn't been read yet and add its words to the search index."""
    if not os.path.exists(TOOL[0]):
        return 0
    todo = pictures(lib)
    con = connect(folder)
    try:
        work = []
        for did, path, size, mtime, bare, pages in todo:
            key = notes.print_of(path)
            if not key:
                continue
            have = {r[0] for r in con.execute("SELECT page FROM scans WHERE key=?", (key,))}
            work.append((did, path, size, mtime, key, bare, [n for n in bare if n not in have]))
        total, done, added = sum(len(w[6]) for w in work), 0, 0
        for did, path, size, mtime, key, bare, left in work:
            parts = [left[i:i + CHUNK] for i in range(0, len(left), CHUNK)]
            with ThreadPoolExecutor(AT_ONCE) as ex:
                for asked, found in zip(parts, ex.map(lambda p: read(path, p), parts)):
                    con.executemany("INSERT OR REPLACE INTO scans VALUES(?,?,?)", [(key, n, json.dumps(lines, ensure_ascii=False)) for n, lines in found])
                    con.commit()
                    done += len(asked)
                    say(done, total, os.path.basename(path))
            if add(con, lib, did, path, size, mtime, key, bare):
                added += 1
                after()
        return added
    finally:
        con.close()


def add(con, lib, did, path, size, mtime, key, bare):
    """Put the recognised words into the search index, if the PDF is still the one that was read."""
    want = set(bare)
    rows = [(n, text_of(json.loads(lines))) for n, lines in con.execute("SELECT page, lines FROM scans WHERE key=?", (key,)) if n in want]
    rows = [(n, t) for n, t in rows if len(t) >= 3]
    if sum(len(t) for _, t in rows) < 80:
        return False
    with lib:
        lib.execute("BEGIN IMMEDIATE")
        if not lib.execute("SELECT 1 FROM docs WHERE id=? AND path=? AND size=? AND abs(mtime-?)<1 AND has_text<2", (did, path, size, mtime)).fetchone():
            return False
        old = {int(page): rid for rid, page in lib.execute("SELECT id, c2 FROM pages_content WHERE c1=?", (did,))}
        for n, t in rows:
            if n in old:
                lib.execute("DELETE FROM pages WHERE rowid=?", (old[n],))
            lib.execute("INSERT INTO pages(text,doc,page) VALUES(?,?,?)", (t, did, n))
        lib.execute("UPDATE docs SET has_text=2 WHERE id=?", (did,))
    return True


def lines_on(folder, path, page):
    """What was recognised on one page, with positions, so matches can be shown on the picture."""
    if not os.path.exists(os.path.join(folder, "scans.db")):
        return []
    con = connect(folder)
    try:
        row = con.execute("SELECT lines FROM scans WHERE key=? AND page=?", (notes.print_of(path), page)).fetchone()
        return json.loads(row[0]) if row else []
    finally:
        con.close()
