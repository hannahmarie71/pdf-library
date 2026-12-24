"""Goes through the library in the background and remembers, in `passages.db`:

  refs    every Bible verse and tablet number, and where it is
  spell   words written with special letters (Baʿal, Šeʾol), so other spellings can be found
  cites   which PDFs name which other PDFs
  topics  on how many pages each PDF mentions a subject, and the automatic tags that follow from it
  words   every Hebrew and Ugaritic word, by its consonants, and where it stands (at); see roots.py
  names   on how many pages each PDF mentions a god, person, place, text or idea, and where most of all

    python3 learn.py <data folder>

Runs as a separate, low-priority program started by server.py, so reading stays smooth. It stops
when the app does and picks up where it was. Everything here can be rebuilt; PDFs are only read.
"""
import json
import os
import re
import sqlite3
import sys
import threading
import time
import unicodedata
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

import names
import notes
import roots
import scans
import topics
import verses

VERSION = 11
TABLES = ("read", "refs", "spell", "cites", "topics", "names", "tags", "prints", "words", "at", "maybe", "about")
SCHEMA = """
CREATE TABLE IF NOT EXISTS read(doc INTEGER PRIMARY KEY, stamp TEXT, first INTEGER, last INTEGER);
CREATE TABLE IF NOT EXISTS refs(book INTEGER, ch INTEGER, v1 INTEGER, v2 INTEGER, doc INTEGER, page INTEGER, row INTEGER, pos INTEGER, len INTEGER);
CREATE INDEX IF NOT EXISTS refs_at ON refs(book, ch, v1);
CREATE INDEX IF NOT EXISTS refs_doc ON refs(doc, page);
CREATE TABLE IF NOT EXISTS spell(key TEXT, form TEXT, doc INTEGER, n INTEGER, shown TEXT);
CREATE INDEX IF NOT EXISTS spell_key ON spell(key);
CREATE INDEX IF NOT EXISTS spell_doc ON spell(doc);
CREATE TABLE IF NOT EXISTS cites(work INTEGER, doc INTEGER, same TEXT, page INTEGER, row INTEGER, pos INTEGER, len INTEGER);
CREATE INDEX IF NOT EXISTS cites_work ON cites(work);
CREATE INDEX IF NOT EXISTS cites_doc ON cites(doc);
CREATE TABLE IF NOT EXISTS topics(doc INTEGER, name TEXT, pages INTEGER);
CREATE INDEX IF NOT EXISTS topics_doc ON topics(doc);
CREATE TABLE IF NOT EXISTS names(name TEXT, doc INTEGER, pages INTEGER, times INTEGER, page INTEGER, row INTEGER, pos INTEGER, len INTEGER);
CREATE INDEX IF NOT EXISTS names_name ON names(name);
CREATE INDEX IF NOT EXISTS names_doc ON names(doc);
CREATE TABLE IF NOT EXISTS tags(doc INTEGER, name TEXT, kind TEXT, score REAL);
CREATE TABLE IF NOT EXISTS prints(doc INTEGER PRIMARY KEY, stamp TEXT, key TEXT);
CREATE TABLE IF NOT EXISTS words(id INTEGER PRIMARY KEY, k TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS at(word INTEGER, kind INTEGER, doc INTEGER, page INTEGER, row INTEGER, pos INTEGER, len INTEGER);
CREATE INDEX IF NOT EXISTS at_word ON at(word);
CREATE INDEX IF NOT EXISTS at_doc ON at(doc);
CREATE TABLE IF NOT EXISTS maybe(word INTEGER, lex INTEGER);
CREATE INDEX IF NOT EXISTS maybe_lex ON maybe(lex);
CREATE TABLE IF NOT EXISTS about(k TEXT PRIMARY KEY, v TEXT);
"""


def connect(folder):
    con = sqlite3.connect(os.path.join(folder, "passages.db"), timeout=60, isolation_level=None)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    if con.execute("PRAGMA user_version").fetchone()[0] != VERSION:
        for t in TABLES:
            con.execute("DROP TABLE IF EXISTS " + t)
        con.execute("PRAGMA user_version=%d" % VERSION)
    con.executescript(SCHEMA)
    return con


def sound(folder):
    """The same, but if the file is damaged, begin a new one: everything in it can be worked out again."""
    path = os.path.join(folder, "passages.db")
    try:
        con = connect(folder)
        if con.execute("PRAGMA quick_check(1)").fetchone()[0] == "ok":
            return con
        con.close()
    except sqlite3.OperationalError:                  # busy, or no room: that is not damage
        raise
    except sqlite3.DatabaseError:
        pass
    for end in ("", "-wal", "-shm"):
        if os.path.exists(path + end):
            os.remove(path + end)
    return connect(folder)


def belongs(con, lib, wipe=True):
    """True if what is remembered came from this very search index. If not, start afresh."""
    mine, theirs = con.execute("SELECT v FROM about WHERE k='library'").fetchone(), lib.execute("SELECT v FROM about WHERE k='id'").fetchone()
    if mine == theirs:
        return True
    if wipe:
        con.execute("BEGIN IMMEDIATE")
        for t in TABLES:
            con.execute("DELETE FROM " + t)
        con.execute("INSERT INTO about VALUES('library', ?)", theirs)
        con.execute("COMMIT")
    return False


def library(path):
    con = sqlite3.connect(path, timeout=60, isolation_level=None)
    con.execute("PRAGMA journal_mode=WAL")
    return con


# ---------------------------------------------------------------- spelling
SOFT = "ʾʿʼʻʽˀˁʹ"                                    # letters as far as the search index is concerned
HARD = "’‘'`´῾᾽‛˓˒"                                  # these split a word in two there
MARKED = "šṣḥḫṭṯḏġśḵḇŠṢḤḪṬṮḎĠŚḴḆ"
_WORD = re.compile(r"(?<![^\W\d_])[%s]?[^\W\d_]*(?:[%s][^\W\d_]+)*" % (HARD, HARD))
_ODD = re.compile(r"(?<!\w)(?=\w*[%s%s%s])\w[\w%s]*\w" % (SOFT, HARD, MARKED, HARD))
_WAYS = (                                            # ways people write the marked letters without them
    {},
    {"š": "sh", "ṣ": "ts", "ḥ": "h", "ḫ": "kh", "ṯ": "th", "ḏ": "dh", "ġ": "gh", "ḵ": "kh", "ḇ": "v"},
    {"š": "sh", "ṣ": "z", "ḥ": "ch", "ḫ": "h", "ṯ": "th", "ḏ": "d", "ġ": "g", "ḵ": "ch", "ḇ": "v"},
    {"š": "sch", "ṣ": "z", "ḥ": "ch", "ḫ": "ch", "ṯ": "th", "ḏ": "d", "ġ": "g", "ḵ": "ch", "ḇ": "b"},
)
_ENGLISH = {"s", "t", "d", "m", "ll", "re", "ve"}
_FRENCH = {"l", "d", "n", "s", "c", "j", "m", "t", "qu", "jusqu", "lorsqu", "puisqu", "dell", "nell", "all", "un", "quell", "sull", "dall"}


def plain(s):
    """Lower case without accents, as the search index stores words."""
    return "".join(c for c in unicodedata.normalize("NFKD", s.lower()) if not unicodedata.combining(c)).replace("ı", "i")


def keys(word):
    """The plain-letter spellings a word can be looked up under."""
    w = "".join(c for c in unicodedata.normalize("NFC", word.lower()) if c not in SOFT and c not in HARD)
    out = []
    for way in (_WAYS if any(c in w for c in MARKED) else _WAYS[:1]):
        k = plain("".join(way.get(c, c) for c in w)).replace("ə", "e")
        k = re.sub(r"(?<=[aeiou])h$", "", k)              # torah = tora
        if k not in out:
            out.append(k)
    return out


def odd_words(text, into):
    if not unicodedata.is_normalized("NFC", text):
        text = unicodedata.normalize("NFC", text)
    for m in _ODD.finditer(text):
        w = re.sub(r"[%s]s?$" % HARD, "", m[0])           # Baʿal's
        parts = re.split("[%s]" % HARD, w)
        if any(c.isdigit() or c == "_" for c in w) or len(w) < 3 or len(w) > 24:
            continue
        if len(parts) > 1 and (parts[-1].lower() in _ENGLISH or parts[0].lower() in _FRENCH or not all(parts) or len(parts) > 4):
            continue
        if len(parts) == 1 and not any(c in SOFT or c in MARKED for c in w):
            continue
        into[w] += 1


# ---------------------------------------------------------------- one PDF
_lib = None


def _start(path, parent=0):
    global _lib
    os.nice(10)
    if parent:                                        # never outlive the program that asked
        def watch():
            while os.getppid() == parent:
                time.sleep(1)
            os._exit(0)
        threading.Thread(target=watch, daemon=True).start()
    _lib = sqlite3.connect("file:%s?mode=ro" % path.replace("%", "%25").replace("?", "%3f").replace("#", "%23"), uri=True, timeout=60)


def study(job):
    did, rows = job
    semitic = []
    style, texts, odd, about, who = {":": 0, ",": 0, ".": 0}, [], defaultdict(int), defaultdict(int), {}
    for row, page in rows:
        got = _lib.execute("SELECT c0 FROM pages_content WHERE id=?", (row,)).fetchone()
        if got and got[0]:
            found = list(verses.BOOK.finditer(got[0]))
            texts.append((row, page, got[0], found))
            for k, n in verses.style_of(got[0], found).items():
                style[k] += n
            odd_words(got[0], odd)
            words = topics.words(got[0])
            here = defaultdict(list)
            for name, a, b in names.find(got[0], words[1]):
                here[name].append((a, b - a))
            for name in topics.on_page(got[0], words, here):
                about[name] += 1
            for name, at in here.items():                # best page: most mentions, but not an index that lists everyone
                w, have = who.setdefault(name, [0, 0, -1, None]), len(at) if len(here) < 40 else 0.5
                w[0] += 1
                w[1] += len(at)
                if have > w[2]:
                    w[2], w[3] = have, (page, row) + at[0]
    refs, code = [], roots.code_of([t for _, _, t, _ in texts])
    for row, page, t, found in texts:
        semitic.extend((k, kind, did, page, row, a, b - a) for k, kind, a, b in roots.on_page(t, code))
        refs.extend((b, c, x, y, did, page, row, at, end - at) for b, c, x, y, at, end in verses.find(t, style, found))
    forms = {}                                        # spelling as the index sees it -> [count, best-looking example]
    for w, n in odd.items():
        f = " ".join(re.split("[%s]" % HARD, plain(w)))
        have = forms.setdefault((f, tuple(keys(w))), [0, w, 0])
        have[0] += n
        if n > have[2]:
            have[1], have[2] = w, n
    return did, refs, [(k, f, did, n, shown) for (f, ks), (n, shown, _) in forms.items() for k in ks if len(k) > 2], [(did, name, n) for name, n in about.items()], [(name, did, n, times) + at for name, (n, times, _, at) in who.items()], semitic


def update(con, lib, lib_path, say=lambda done, total: None):
    """Read the pages of new or changed PDFs. Returns how many there were."""
    docs = {r[0]: "%s|%s|%s" % r[1:] for r in lib.execute("SELECT id, size, mtime, has_text FROM docs WHERE has_text > 0")}
    known = dict(con.execute("SELECT doc, stamp FROM read"))
    old = [d for d in known if docs.get(d) != known[d]]
    new = [d for d in docs if docs[d] != known.get(d)]
    if old or new:
        con.execute("BEGIN IMMEDIATE")
        for d in set(old) | set(new):                 # also anything a stopped run left half-written
            for t in ("refs", "spell", "topics", "names", "at", "read"):
                con.execute("DELETE FROM %s WHERE doc=?" % t, (d,))
        con.execute("COMMIT")
    if not new:
        return len(old)
    rows = defaultdict(list)
    for row, doc, page in lib.execute("SELECT id, c1, c2 FROM pages_content"):
        rows[int(doc)].append((row, int(page)))
    new.sort(key=lambda d: -len(rows[d]))
    jobs = [(d, rows[d]) for d in new]
    say(0, len(jobs))
    if len(jobs) < 12:
        _start(lib_path)
        results = map(study, jobs)
        pool = None
    else:
        pool = ProcessPoolExecutor(min(4, max(1, (os.cpu_count() or 2) - 2)), initializer=_start, initargs=(lib_path, os.getpid()))
        results = pool.map(study, jobs)
    try:
        done = 0
        number = dict(con.execute("SELECT k, id FROM words"))
        for did, refs, words, about, who, semitic in results:
            con.execute("BEGIN IMMEDIATE")
            con.executemany("INSERT INTO refs VALUES(?,?,?,?,?,?,?,?,?)", refs)
            con.executemany("INSERT INTO spell VALUES(?,?,?,?,?)", words)
            con.executemany("INSERT INTO topics VALUES(?,?,?)", about)
            con.executemany("INSERT INTO names VALUES(?,?,?,?,?,?,?,?)", who)
            new_ones = sorted({x[0] for x in semitic} - number.keys())
            for k in new_ones:
                number[k] = len(number) + 1
            con.executemany("INSERT INTO words VALUES(?,?)", [(number[k], k) for k in new_ones])
            con.executemany("INSERT INTO at VALUES(?,?,?,?,?,?,?)", [(number[x[0]],) + x[1:] for x in semitic])
            at = [row for row, _ in rows[did]]                 # where its pages are in the search index
            con.execute("INSERT OR REPLACE INTO read VALUES(?,?,?,?)", (did, docs[did], min(at, default=0), max(at, default=0)))
            con.execute("COMMIT")
            done += 1
            say(done, len(jobs))
    finally:
        if pool:
            pool.shutdown()
    return len(new) + len(old)


# ---------------------------------------------------------------- which PDF names which
_W = re.compile(r"[^\W_]+")
_ARTICLES = {"the", "a", "an", "der", "die", "das", "le", "la", "les", "el", "il"}


_NOBODY = set("interpretation composition reception ritual adaptation change religion gender culture personality differences analysis evidence history notes edition unpublished elements essentials backgrounds".split())


def surnames(author):
    out = []
    if _NOBODY & set(_W.findall(plain(author or ""))):          # part of a title, not a person
        return out
    for a in re.split(r",| and | & | und | et | y ", re.sub(r"\((?:eds?|trans|hg|hrsg)\.?\)|\bet al\.?|\b(?:Jr|Sr|eds?)\b\.?|\bI{2,3}\b", "", author or "")):
        w = _W.findall(plain(a))
        if w and len(w[-1]) > 1:
            out.append(w[-1])
    return out[:4]


def same(title):
    """The same for every copy of a work."""
    return " ".join(_W.findall(plain(title))[:7])


def copy_key(title, pages):
    """The same for second copies of one PDF, even if one of the names was cut short."""
    return "%s|%s" % (" ".join(_W.findall(plain(title or ""))[:5]), pages)


_TAIL = re.compile(r"\s*\((?:[^()]*\b(?:edition|ed|chapter|ch|excerpt|offprint|scan|draft|part|volume|vol|set|modernized|unpublished|reprint|expanded|revised|BHS)\b[^()]*|\d+)\)\s*$"
                   r"|,?\s+(?:Vol(?:ume)?\.?|Band|Teil|Part)\s+(?:\d+|[IVX]+)\s*$|,?\s+(?:\d+(?:st|nd|rd|th)|First|Second|Third|Fourth|Fifth|Revised|Expanded)\s+(?:\w+\s+)?Edition\s*$", re.I)
_VOLUME = re.compile(r"\b(?:Vol(?:ume)?\.?|Band|Teil|Part)\s+(\d+|[IVX]+)\b", re.I)


def main_title(title):
    """Without subtitle, volume and edition: others leave those out."""
    t = re.split(r" — | - |: |\? ", title)[0]
    while True:
        s = t if "review" in t.lower() else _TAIL.sub("", t).strip()
        if s == t or len(_W.findall(plain(s))) < 2:
            return t
        t = s


def one_work(a, b):
    """Copies or parts of the same book? a, b: (title, author)"""
    if not set(surnames(a[1])) & set(surnames(b[1])):
        return False
    va, vb = _VOLUME.search(a[0]), _VOLUME.search(b[0])
    if va and vb and va[1].lower() != vb[1].lower():
        return False
    x, y = (_W.findall(plain(main_title(t))) for t in (a[0], b[0]))
    p, q = (_W.findall(plain(t)) for t in (a[0], b[0]))
    return len(x) > 1 and q[:len(x)] == x or len(y) > 1 and p[:len(y)] == y


def handle(title):
    """The words that identify a work when someone else names it, and whether they need extra care."""
    parts = [main_title(title)]
    w = _W.findall(plain(parts[0]))
    if len(w) == 3 and w[0] in _ARTICLES:                    # "The Semitic Languages": three everyday words
        return w, True
    if len(w) > 3 and w[0] in _ARTICLES:
        w = w[1:]
    if len(w) >= 4 or len(w) == 3 and sum(map(len, w)) > 15:
        return w[:7], False
    if len(w) >= 2:
        return w, True
    whole = _W.findall(plain(title))
    return (whole[:5], False) if len(whole) >= 4 else ([], True)


_PIECE = re.compile(r"(?<!\w)([A-ZÄÖÜ]\w*)\s+(?:of|in|to|on|and|for|from|with)\s+(?:(?:the|a|an)\s+)?$")


def cite_links(con, lib):
    docs = lib.execute("SELECT id, title, author, year, pages, size, mtime, has_text FROM docs ORDER BY id").fetchall()
    stamp = "%d %d" % (VERSION, hash_of(docs))
    if con.execute("SELECT v FROM about WHERE k='cites'").fetchone() == (stamp,):
        return
    about = {d[0]: (d[1] or "", d[2] or "") for d in docs}
    group, twin = {d[0]: same(d[1] or "") for d in docs}, {d[0]: copy_key(d[1], d[4]) for d in docs}
    found, texts = [], {}
    for did, title, author, year, *_ in docs:
        who = surnames(author)
        if not who or not title or re.match(r"(?:Book )?Review(?:s)? of\b", title, re.I):
            continue
        w, careful = handle(title)
        if not w:
            continue
        ask = '"%s" AND (%s)' % (" ".join(w), " OR ".join('"%s"' % s for s in who))
        phrase = re.compile(r"(?<!\w)" + r"[\W_]+".join(map(re.escape, w)) + r"(?!\w)")
        name = re.compile(r"(?<!\w)(?:%s)(?!\w)" % "|".join(map(re.escape, who)))
        seen, kin = defaultdict(int), {}
        for row, doc, page, text in lib.execute("SELECT rowid, doc, page, text FROM pages WHERE pages MATCH ? ORDER BY rowid", (ask,)):
            doc = int(doc)
            if group.get(doc) == group[did] or seen[doc] > 2 or doc not in group:
                continue
            if doc not in kin:
                kin[doc] = one_work((title, author), about[doc])
            if kin[doc]:
                continue
            if row not in texts:
                if len(texts) > 3000:
                    texts.clear()
                texts[row] = even(text)
            t = texts[row]
            for m in phrase.finditer(t):
                before, after = t[max(0, m.start() - (70 if careful else 170)):m.start()], t[m.end():m.end() + (0 if careful else 90)]
                if not (name.search(before) or name.search(after)):
                    continue
                piece = _PIECE.search(text[max(0, m.start() - 60):m.start()])      # "Studies in the Akkadian of Ugarit" is another book
                if piece and piece[1] not in ("Review", "In", "See", "Cf"):
                    continue
                if careful and not (text[m.start()].isupper() and (not year or year in t[max(0, m.start() - 60):m.end() + 160])):
                    continue
                found.append((did, doc, twin[doc], int(page), row, m.start(), m.end() - m.start()))
                seen[doc] += 1
                break
    con.execute("BEGIN IMMEDIATE")
    con.execute("DELETE FROM cites")
    con.executemany("INSERT INTO cites VALUES(?,?,?,?,?,?,?)", found)
    con.execute("INSERT OR REPLACE INTO about VALUES('cites', ?)", (stamp,))
    con.execute("COMMIT")


def even(text):
    """Plain letters, one for one, so positions stay the same as in the original."""
    if text.isascii():
        return text.lower()
    return "".join((unicodedata.normalize("NFKD", c)[0] if ord(c) > 127 else c).lower()[:1] or c for c in text)


def hash_of(rows):
    n = 0
    for r in rows:
        for c in repr(tuple(r)):
            n = (n * 131 + ord(c)) % (1 << 61)
    return n


# ---------------------------------------------------------------- automatic tags
def tag(con, lib):
    """Decide the automatic tags of every PDF, and note which PDF is which (tags follow a renamed file)."""
    docs = lib.execute("SELECT id, path, size, mtime, title, author, extra, name, pages, has_text FROM docs ORDER BY id").fetchall()
    stamp = "%d %d" % (VERSION, hash_of(docs))
    if con.execute("SELECT v FROM about WHERE k='tags'").fetchone() == (stamp,):
        return
    known = {d: (s, k) for d, s, k in con.execute("SELECT doc, stamp, key FROM prints")}
    prints = []
    for did, path, size, mtime, *_ in docs:
        s = "%s|%s|%s" % (path, size, mtime)
        prints.append((did, s, known[did][1] if did in known and known[did][0] == s and known[did][1] else notes.print_of(path)))
    long = dict(lib.execute("SELECT c1, count(*) FROM pages_content GROUP BY c1"))
    about = {d[0]: (d[4], d[5], d[6], d[7], d[8] or 0, long.get(d[0], 0)) for d in docs}
    counts, books = defaultdict(dict), defaultdict(dict)
    for d, name, n in con.execute("SELECT doc, name, pages FROM topics"):
        counts[name][d] = n
    pages = defaultdict(set)
    for d, page, book in con.execute("SELECT DISTINCT doc, page, book FROM refs WHERE book < ?", (verses.TABLET,)):
        pages[topics.BIBLE[book], d].add(page)
    for (name, d), p in pages.items():
        books[name][d] = len(p)
    found = topics.decide(about, counts, books)
    con.execute("BEGIN IMMEDIATE")
    con.execute("DELETE FROM tags")
    con.execute("DELETE FROM prints")
    con.executemany("INSERT INTO tags VALUES(?,?,?,?)", [(d, n, g, s) for d, tags in found.items() for n, g, s in tags])
    con.executemany("INSERT INTO prints VALUES(?,?,?)", prints)
    con.execute("INSERT OR REPLACE INTO about VALUES('tags', ?)", (stamp,))
    con.execute("COMMIT")


# ---------------------------------------------------------------- Hebrew forms that are not in the Bible
def guess_words(con):
    """Note which words such forms may belong to: והנחשים -> נחש"""
    done = int((con.execute("SELECT v FROM about WHERE k='guessed'").fetchone() or ("0",))[0])
    new = con.execute("SELECT id, k FROM words WHERE id>? AND id IN (SELECT word FROM at WHERE kind=0) ORDER BY id", (done,)).fetchall()
    last = con.execute("SELECT max(id) FROM words").fetchone()[0] or 0
    known = roots.lists().forms
    found = [(i, n) for i, k in new if k not in known and len(k) < 14 for n in roots.guess(k)]
    con.execute("BEGIN IMMEDIATE")
    con.executemany("INSERT INTO maybe VALUES(?,?)", found)
    con.execute("INSERT OR REPLACE INTO about VALUES('guessed', ?)", (str(last),))
    con.execute("COMMIT")


# ---------------------------------------------------------------- the program
def main(folder):
    def out(**d):
        print(json.dumps(d), flush=True)

    def with_parent():                                # the app has quit: stop
        while sys.stdin.buffer.read(1024):
            pass
        os._exit(0)

    threading.Thread(target=with_parent, daemon=True).start()
    path = os.path.join(folder, "library.db")
    lib, con = library(path), sound(folder)
    scans.check(folder, lib)
    belongs(con, lib)

    def catch_up():
        new = update(con, lib, path, lambda done, total: total > 20 and out(what="passages", done=done, total=total))
        if new:
            out(what="changed")
        if new > 20:
            out(what="links", done=1, total=1)
    catch_up()
    guess_words(con)
    cite_links(con, lib)
    tag(con, lib)
    out(what="changed")
    if scans.fill(folder, lib, lambda done, total, title: out(what="scans", done=done, total=total, title=title), catch_up):
        catch_up()
        guess_words(con)
        cite_links(con, lib)
        tag(con, lib)
        out(what="changed")
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    os._exit(0)


if __name__ == "__main__":
    main(sys.argv[1])
