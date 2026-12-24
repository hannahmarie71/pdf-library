"""Collections: groups of PDFs that can be searched on their own.

A collection is filled by a rule ("title contains Ugaritic, at least 100 pages"), by hand, or both.
What was put in or taken out by hand always wins over the rule. PDFs that are added to the
library later join by themselves when the rule fits them.

They are kept in notes.db with the highlights, so they have the same daily backups, and a PDF
stays in its collections when it is renamed, moved or saved again.
"""
import base64
import functools
import hashlib
import json
import os
import re
import sqlite3
import time
import unicodedata

import indexer
import learn
import notes
import passages

FIELDS = {"title": ("has", "not"), "author": ("has", "not"), "source": ("has", "not"), "year": ("min", "max"), "pages": ("min", "max"),
          "kind": ("is", "not"), "about": ("is", "not"), "says": ("has", "not")}
QUOTES = dict.fromkeys(map(ord, "ʿʾʼʻʹ'’‘`´′"))
_said = {}                                   # what was looked for inside the PDFs -> which PDFs have it
_said_when = None


# ------------------------------------------------------------------ rules
def clean_rule(rule):
    out = []
    for c in (rule or {}).get("if") or ():
        f, op, v = c.get("f"), c.get("op"), c.get("v")
        if f not in FIELDS or op not in FIELDS[f]:
            raise ValueError("that rule isn’t understood")
        if f in ("kind", "about"):
            v = [str(x).strip()[:80] for x in (v if isinstance(v, list) else [v] if v else []) if str(x).strip()][:60]
        elif f in ("year", "pages"):
            v = int(v) if re.fullmatch(r"[0-9]{1,6}", str(v if v is not None else "").strip()) else None
        else:
            v = str(v or "").strip()
            if len(v) > 400:
                raise ValueError("that condition is too long")
        if v not in (None, "", []):
            out.append({"f": f, "op": op, "v": v})
    if len(out) > 40:
        raise ValueError("a rule can have up to 40 conditions")
    return {"any": bool((rule or {}).get("any")), "if": out}


@functools.lru_cache(20000)
def fold(s):
    """Baʿal, Baal and BAAL are the same here."""
    s = "".join(c for c in unicodedata.normalize("NFKD", str(s or "").lower().translate(QUOTES)) if not unicodedata.combining(c))
    return " " + " ".join(re.findall(r"[^\W_]+", s))


def library(con):
    return {r["id"]: dict(r) for r in con.execute("SELECT id,title,author,year,extra,pages,size,mtime,path FROM docs")}


def subjects(con, ready):
    """{kind or subject in lower case: PDFs}, and how they are written: [(name, group)]"""
    have, written = {}, {}
    if ready:
        for d, name, group in con.execute("SELECT doc, name, kind FROM p.tags"):
            have.setdefault((group == "Type", name.lower()), set()).add(d)
            written[name, group] = written.get((name, group), 0) + 1
    return have, written


def said(con, folder, q):
    """Which PDFs have this inside. Remembered until the library changes."""
    global _said_when
    now = []
    for p in (indexer.DB_PATH, indexer.DB_PATH + "-wal", os.path.join(folder, "passages.db"), os.path.join(folder, "passages.db-wal")):
        try:
            st = os.stat(p)
            now.append((st.st_mtime_ns, st.st_size))
        except OSError:
            now.append(None)
    if now != _said_when or len(_said) > 200:
        _said.clear()
        _said_when = now
    if q not in _said:
        try:
            found = passages.saying(con, q)
        except sqlite3.Error:                                 # one line that can't be read must never hide the other collections
            found = ()
        _said[q] = frozenset(found) if found is not None else None
    return _said[q]


def fits(con, folder, docs, have, rule, ready):
    """The PDFs a rule finds."""
    every, sets = set(docs), []
    for c in rule["if"]:
        f, op, v = c["f"], c["op"], c["v"]
        if f in ("title", "author", "source"):
            col = "extra" if f == "source" else f
            ways = [w for w in map(fold, v.split(",")) if w.strip()]        # commas mean "or"
            if not ways:
                continue
            got = {d for d, r in docs.items() if any(w in fold(r[col]) for w in ways)}
        elif f in ("year", "pages"):
            got = set()
            for d, r in docs.items():
                m = re.search(r"[0-9]{3,4}", str(r["year"] or "")) if f == "year" else None
                n = r["pages"] if f == "pages" else int(m.group()) if m else None
                if n and (n >= v if op == "min" else n <= v):
                    got.add(d)
        elif f in ("kind", "about"):
            got = set().union(*(have.get((f == "kind", x.lower()), ()) for x in v)) & every
        else:
            ways = [w for w in re.findall(r'(?:"[^"]*"|“[^”]*”|,(?!\s+[^\s\d])|[^,])+', v) if w.strip()]      # here too, but not in "Isa 27, 1"
            found = [said(con, folder, w.strip()) for w in ways] if ready else [frozenset()]
            if all(f is None for f in found):
                continue
            got = set().union(*(f for f in found if f)) & every
        sets.append(every - got if op == "not" else got)
    if not sets:
        return set()
    return set().union(*sets) if rule["any"] else set.intersection(*sets)


def waits(rule):
    """Does it need what learn.py finds out?"""
    return any(c["f"] in ("kind", "about", "says") for c in rule["if"])


# ------------------------------------------------------------------ what is in them
class Shelf:
    """The library and everything the reader decided about collections, read once."""
    def __init__(self, folder):
        self.folder = folder
        con = passages.connect(folder)
        self.ready = con is not None
        self.con = con or indexer.connect()
        try:
            self.docs = library(self.con)
            self.have, self.written = subjects(self.con, self.ready)
            self.rows, self.hand, self.gone, self.present = [], {}, [], {}
            self.whole = self.ready and str((self.con.execute("SELECT v FROM p.about WHERE k='tags'").fetchone() or [""])[0]).startswith("%d " % learn.VERSION)      # everything was read at least once
            if os.path.exists(notes.db_path(folder)):
                with notes.LOCK:
                    own = notes.connect(folder)
                    try:
                        self.rows = [dict(r, rule=clean_rule(json.loads(r["rule"]))) for r in own.execute("SELECT * FROM collections WHERE deleted IS NULL ORDER BY id")]
                        self.gone = [dict(r) for r in own.execute("SELECT id, name FROM collections WHERE deleted IS NOT NULL ORDER BY deleted DESC LIMIT 20")]
                        for r in own.execute("SELECT coll, key, state FROM members"):
                            self.hand.setdefault(r["coll"], {})[r["key"]] = r["state"]
                    finally:
                        own.close()
            self.where = self.places() if self.hand else {}
        except BaseException:
            self.close()
            raise

    def places(self):
        """Fingerprint of a PDF -> where it is in the library. One that another program saved since the library was read
        is known by both its fingerprints; what was decided under the present one counts."""
        prints, out = {}, {}
        if self.ready:
            for d, stamp, key in self.con.execute("SELECT doc, stamp, key FROM p.prints"):
                r = self.docs.get(d)
                if r and stamp == "%s|%s|%s" % (r["path"], r["size"], r["mtime"]):
                    prints[d] = key
        for d, r in self.docs.items():
            key = prints.get(d)
            try:
                st = os.stat(r["path"])
                if key and (st.st_size, st.st_mtime) != (r["size"], r["mtime"]):
                    self.present[d] = notes.print_of(r["path"])
                    out.setdefault(self.present[d], []).append(d)
            except OSError:
                pass
            out.setdefault(key or notes.print_of(r["path"]), []).append(d)
        return out

    def by_hand(self, cid, on):
        hand = self.hand.get(cid, {})
        return {d for key, state in hand.items() if key and bool(state) == on for d in self.where.get(key, ()) if self.present.get(d, key) == key or self.present[d] not in hand}

    def by_rule(self, rule):
        return fits(self.con, self.folder, self.docs, self.have, rule, self.ready)

    def inside(self, cid, rule, back=False):
        """(all PDFs in it, those put in by hand, those the rule finds but the reader took out)"""
        ruled, mine, out = self.by_rule(rule), self.by_hand(cid, True), self.by_hand(cid, False)
        gone = out & ruled
        return (ruled | mine if back else (ruled - out) | mine), mine, gone

    def close(self):
        self.con.close()


def everything(folder):
    """For the page: all collections with their PDFs, and what a rule can choose from."""
    s = Shelf(folder)
    try:
        out = []
        for r in s.rows:
            docs, mine, gone = s.inside(r["id"], r["rule"])
            out.append({"id": r["id"], "name": r["name"], "rule": r["rule"], "docs": sorted(docs), "mine": sorted(mine), "out": sorted(gone), "waiting": not s.whole and waits(r["rule"])})
        out.sort(key=lambda c: fold(c["name"]))
        return {"collections": out, "gone": s.gone, "kinds": sorted([n, k] for (n, g), k in s.written.items() if g == "Type"),
                "subjects": sorted([g, n, k] for (n, g), k in s.written.items() if g != "Type"), "ready": s.ready}
    finally:
        s.close()


def contents(folder, cid):
    """The PDFs in one collection, or None if there is no such collection."""
    s = Shelf(folder)
    try:
        r = next((r for r in s.rows if r["id"] == cid), None)
        return s.inside(cid, r["rule"])[0] if r else None
    finally:
        s.close()


# ------------------------------------------------------------------ changes
def clean_name(s):
    s = "".join(c for c in unicodedata.normalize("NFC", str(s or "")) if unicodedata.category(c) not in ("Cf", "Cs") and (c in "\t\n" or unicodedata.category(c) != "Cc"))
    s = re.sub(r"\s+", " ", s).strip()
    if not s:
        raise ValueError("a collection needs a name")
    if len(s) > 80:
        raise ValueError("that name is too long")
    return s


def change(folder, b):
    """One change by the reader. Nothing here ever touches a PDF."""
    do = b["do"]
    if do == "try":                          # what would this rule find?
        s = Shelf(folder)
        try:
            docs, mine, gone = s.inside(int(b.get("id") or 0), clean_rule(b.get("rule")), bool(b.get("back")))
            return {"docs": sorted(docs), "mine": len(mine), "out": len(gone), "waiting": not s.whole and waits(clean_rule(b.get("rule")))}
        finally:
            s.close()
    if do == "which":                        # a file dragged in from Finder: is it in the library?
        size, head, tail = int(b["size"]), base64.b64decode(b["head"]), base64.b64decode(b["tail"])
        key = hashlib.sha1(str(size).encode() + head + tail).hexdigest()
        con = indexer.connect()
        try:
            rows = con.execute("SELECT id, path FROM docs WHERE size=? ORDER BY length(path)", (size,)).fetchall()
        finally:
            con.close()
        return {"doc": next((r["id"] for r in rows if notes.print_of(r["path"]) == key), None)}
    if do == "save":
        return save(folder, b)
    if do == "put":
        return put(folder, int(b["id"]), bool(b["on"]), [int(d) for d in b["docs"]])
    if do == "restore":
        return restore(folder, int(b["id"]), {int(d): was for d, was in b["was"].items()})
    if do in ("delete", "undelete"):
        with write(folder) as con:
            n = con.execute("UPDATE collections SET deleted=?, changed=? WHERE id=?", (time.time() if do == "delete" else None, time.time(), int(b["id"]))).rowcount
            if not n:
                raise ValueError("that collection no longer exists")
        return {"id": int(b["id"])}
    raise ValueError("unknown change")


class write:
    """One change to notes.db: the day's backup first, then all of it or nothing."""
    def __init__(self, folder):
        self.folder = folder

    def __enter__(self):
        notes.LOCK.acquire()
        try:
            notes.backup(self.folder)
            self.con = notes.connect(self.folder)
            self.con.__enter__()
            return self.con
        except BaseException:
            notes.LOCK.release()
            raise

    def __exit__(self, *e):
        try:
            self.con.__exit__(*e)
            if not e[0]:
                notes.changed(self.folder)
        finally:
            self.con.close()
            notes.LOCK.release()


def save(folder, b):
    """A new collection, or another name or rule for one."""
    name, rule, now, cid = clean_name(b["name"]), clean_rule(b.get("rule")), time.time(), int(b.get("id") or 0)
    with write(folder) as con:
        if any(r["id"] != cid and fold(r["name"]) == fold(name) and r["name"].lower() == name.lower() for r in con.execute("SELECT id, name FROM collections WHERE deleted IS NULL")):
            raise ValueError("you already have a collection with that name")
        text = json.dumps(rule, ensure_ascii=False)
        if cid:
            if not con.execute("UPDATE collections SET name=?, rule=?, changed=? WHERE id=? AND deleted IS NULL", (name, text, now, cid)).rowcount:
                raise ValueError("that collection no longer exists")
        else:
            cid = con.execute("INSERT INTO collections(name,rule,created,changed) VALUES(?,?,?,?)", (name, text, now, now)).lastrowid
    did = {"id": cid, "name": name}
    if b.get("back"):                        # what was taken out by hand comes back
        s = Shelf(folder)
        try:
            did["was"] = forgive(folder, cid, [s.docs[d] for d in s.inside(cid, rule)[2]])
        finally:
            s.close()
    if b.get("docs"):
        put(folder, cid, True, [int(d) for d in b["docs"]])
    return did


def forgive(folder, cid, docs):
    """What was taken out follows the rule again. Returns what had been decided, for undo."""
    was = {}
    with write(folder) as con:
        for d in docs:
            if notes.print_of(d["path"]):
                con.execute("DELETE FROM members WHERE coll=? AND key=? AND state=0", (cid, notes.key_for(con, d["path"])[0]))
                was[d["id"]] = 0
    return was


def put_all(folder, cid, on, docs):
    """Writes the reader's decision about these PDFs. Returns what had been decided before, so it can be undone exactly."""
    was, before, now = {}, {}, time.time()                    # before: by fingerprint, as two copies of a PDF share one
    with write(folder) as con:
        if not con.execute("SELECT 1 FROM collections WHERE id=? AND deleted IS NULL", (cid,)).fetchone():
            raise ValueError("that collection no longer exists")
        for d in docs:
            if not notes.print_of(d["path"]):
                continue
            key = notes.key_for(con, d["path"])[0]       # first of all, whatever it had under an earlier version comes along
            old = con.execute("SELECT state FROM members WHERE coll=? AND key=?", (cid, key)).fetchone()
            con.execute("INSERT OR REPLACE INTO members VALUES(?,?,?,?)", (cid, key, int(on), now))
            if not con.execute("SELECT 1 FROM files WHERE key=? AND pages>0", (key,)).fetchone():
                con.execute("INSERT OR REPLACE INTO files VALUES(?,?,?,?,?,?,?)", (key, d["path"], d["title"] or "", d["author"] or "", str(d["year"] or ""), int(d["pages"] or indexer.page_count(d["path"]) or 0), int(d["size"] or 0)))
            was[d["id"]] = before.setdefault(key, old["state"] if old else None)
    return was


def put(folder, cid, on, ids):
    """Put PDFs into a collection or take them out. Those that are already so are left alone."""
    s = Shelf(folder)
    try:
        r = next((r for r in s.rows if r["id"] == cid), None)
        if not r:
            raise ValueError("that collection no longer exists")
        there = s.inside(cid, r["rule"])[0]
        docs = [s.docs[d] for d in dict.fromkeys(ids) if d in s.docs and (d in there) != on]
    finally:
        s.close()
    was = put_all(folder, cid, on, docs) if docs else {}
    return {"id": cid, "docs": list(was), "was": was}


def restore(folder, cid, was):
    """Undo: exactly what the reader had decided about these PDFs before."""
    con = indexer.connect()
    try:
        docs = library(con)
    finally:
        con.close()
    now = time.time()
    with write(folder) as con:
        for d, state in was.items():
            if d not in docs or not notes.print_of(docs[d]["path"]):
                continue
            key = notes.key_for(con, docs[d]["path"])[0]
            if state is None:
                con.execute("DELETE FROM members WHERE coll=? AND key=?", (cid, key))
            else:
                con.execute("INSERT OR REPLACE INTO members VALUES(?,?,?,?)", (cid, key, int(bool(state)), now))
    return {"id": cid}
