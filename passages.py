"""Answers questions from what learn.py remembered: where a verse is discussed, which PDFs
name which, how else a word is spelled, and what a PDF is about."""
import math
import os
import re
import sqlite3
from collections import defaultdict

import indexer
import learn
import names
import roots
import verses

MARK, END = "\x02\x02", "\x03\x03"
NAMES = [                                              # the same name in other languages and spellings
    "yahweh yhwh jahwe jhwh jahweh yahwe yahve jahve jhvh yhvh iahweh יהוה",
    "baal בעל", "asherah aschera athirat אשרה", "anat anath ענת", "leviathan livyatan liwyatan leviatan לויתן", "behemoth בהמות",
    "sheol scheol שאול", "ugarit ougarit", "ugaritic ugaritisch ougaritique", "marduk מרדך", "ishtar ischtar", "chemosh kemosh kamosh kemosch kamosch כמש",
    "molech moloch molek", "elohim אלהים", "adonai adonay אדני", "shaddai schaddai shadday saddai saddaj שדי", "moses moshe moise משה", "aaron ahron אהרן",
    "jerusalem yerushalayim ירושלים", "zion sion ציון", "torah tora thora תורה", "sabbath shabbat sabbat schabbat שבת", "passover pesach pesah pessach פסח",
    "nebuchadnezzar nebuchadrezzar nebukadnezar nabuchodonosor", "hammurabi hammurapi", "gilgamesh gilgamesch", "qumran קומראן",
    "hezekiah hiskia ezechias חזקיהו", "josiah josia יאשיהו", "ezekiel hesekiel ezechiel יחזקאל", "isaiah jesaja esaie ישעיהו", "jeremiah jeremia jeremie ירמיהו", "deuteronomy deuteronomium",
    "psalms psalmen psaumes תהלים", "covenant bund ברית", "holiness heiligkeit", "cherubim kerubim cherubs keruvim כרובים", "kabod kavod כבוד", "herem cherem חרם",
    "pentateuch pentateuque", "septuagint septuaginta lxx", "balaam bileam בלעם", "tiamat tiamtu", "astarte ashtart athtart aschtarte עשתרת", "midian madian מדין", "chronicles chronik",
]
_SAME = defaultdict(set)
for _row in NAMES:
    for _w in _row.split():
        for _k in learn.keys(_w):
            _SAME[_k] |= set(_row.split())


def connect(folder):
    """The search index with the remembered things beside it (as `p`), or None when they aren't there yet."""
    path = os.path.join(folder, "passages.db")
    if not os.path.exists(path):
        return None
    con = indexer.connect()
    try:
        con.execute("ATTACH DATABASE ? AS p", (path,))
        if con.execute("PRAGMA p.user_version").fetchone()[0] == learn.VERSION:
            if con.execute("SELECT (SELECT v FROM p.about WHERE k='library') = (SELECT v FROM main.about WHERE k='id')").fetchone()[0]:
                return con
    except sqlite3.Error:
        pass
    con.close()
    return None


# ---------------------------------------------------------------- other spellings
def spellings(con, word, most=36):
    """[(as the search index knows it, as people write it, whether longer words may follow from it)] for the other ways this word is written."""
    own = learn.plain(word)
    if con is None or len(own) < 3 or any(c.isdigit() for c in own):
        return []
    look, out, seen = set(learn.keys(word)), [], {own}
    group = set().union(*(_SAME.get(k, set()) for k in look))
    for w in sorted(group):
        look |= set(learn.keys(w))
        if learn.plain(w) not in seen:
            seen.add(learn.plain(w))
            out.append((1 << 30, learn.plain(w), w, len(w) > 3))
    con.execute("CREATE VIRTUAL TABLE IF NOT EXISTS temp.vocab USING fts5vocab('main', 'pages', 'row')")
    held = defaultdict(lambda: [0, "", 0])
    for k in look:
        for form, n, shown in con.execute("SELECT form, n, shown FROM p.spell WHERE key=?", (k,)):
            h = held[form]
            h[0] += n
            if n > h[2]:
                h[1], h[2] = shown, n
    for k in {learn.plain(word)} | look if held else ():      # torah / tora: both, when it is a word of this kind
        for w in (k, k + "h" if k[-1:] in "aeiou" else k):
            if w not in seen and w not in held and len(w) > 3:
                r = con.execute("SELECT cnt FROM temp.vocab WHERE term=?", (w,)).fetchone()
                if r:
                    seen.add(w)
                    out.append((r[0], w, w, False))
    for form, (n, shown, _) in held.items():
        if form in seen or not form.strip():
            continue
        if " " in form:
            # "Is'a" is printed three times somewhere, but "is a" is mostly something else
            if n < 2 or n < 0.05 * con.execute("SELECT count(*) FROM pages WHERE pages MATCH ?", ('"%s"' % form,)).fetchone()[0]:
                continue
        else:                                                   # "še" is stored as "se": useless, since "se" is mostly something else
            r = con.execute("SELECT cnt FROM temp.vocab WHERE term=?", (form,)).fetchone()
            if not r or n < 0.3 * r[0]:
                continue
        seen.add(form)
        out.append((n, form, shown, len(form.split(" ")[-1]) > 3))
    out.sort(key=lambda x: -x[0])
    return [x[1:] for x in out[:most]]


def match(con, q, exact=False):
    """What someone typed, as a query for the search index that also finds other spellings.
    Returns (query, [other spellings found], [their index forms])."""
    plain = indexer.build_match(q)
    if exact or not plain or con is None:
        return plain, [], []
    parts = indexer.parts_of(q)
    out, also, forms = [], [], []
    for i, (phrase, word) in enumerate(parts):
        t = (phrase or word).replace('"', " ").replace("\0", " ").strip()
        if not re.search(r"[^\W_]", t):
            continue
        star = "*" if word and i == len(parts) - 1 else ""
        alt = ['"%s"%s' % (t, star)]
        bare = re.sub(r"^\W+|\W+$", "", word)
        if word and re.fullmatch(r"[^\W\d_]+(?:[%s][^\W\d_]+)*" % learn.HARD, bare) and not re.search(r"[’']s$", bare):
            for form, shown, longer in spellings(con, bare):
                alt.append('"%s"%s' % (form, star if longer else ""))
                forms.append(form)
                core = shown.strip(learn.SOFT + learn.HARD)      # "ʻGod" is only a stray quotation mark
                if len(also) < 40 and shown not in also and core.lower() != bare.lower():
                    also.append(shown)
        out.append(alt[0] if len(alt) == 1 else "(%s)" % " OR ".join(alt))
    return " AND ".join(out), also, forms


def forms_of(con, q, exact=False):
    """For a PDF that isn't in the index: every word typed, with its other spellings."""
    out = []
    for phrase, word in indexer.parts_of(q):
        bare = re.sub(r"^\W+|\W+$", "", word)
        more = [f for f, _, _ in spellings(con, bare)] if bare and not exact else []
        out.append([phrase or word] + more)
    return out


# ---------------------------------------------------------------- passages
def span(book, ch, a, b):
    """The passage as something that can be typed into the search box."""
    return verses.label(book, ch, a, b, short=True).replace("–end", "–%d" % verses.most(book) if book < verses.TABLET else "").replace("–", "-")


def around(text, at, size, before=95, after=125):
    a, b = max(0, at - before), min(len(text), at + size + after)
    if a:
        a = text.find(" ", a, at) + 1 or a
    if b < len(text):
        b = text.rfind(" ", at + size, b)
        b = b if b > 0 else min(len(text), at + size + after)
    return ("… " if a else "") + text[a:at] + MARK + text[at:at + size] + END + text[at + size:b] + (" …" if b < len(text) else "")


def card(con, did):
    r = con.execute("SELECT id,title,author,year,extra,pages,name FROM docs WHERE id=?", (did,)).fetchone()
    return dict(r) if r else None


def saying(con, q):
    """Every PDF in which this is found: a passage, a Hebrew or Ugaritic word or root, or other words in any spelling."""
    asked = verses.ask(q)
    if asked:
        return passage(con, asked, limit=None)
    word = roots.ask(q)
    if word:
        return semitic(con, q, word, limit=None)
    m = match(con, q)[0]
    if not q.rstrip().endswith("*"):                          # Mot, and not mother; Mot* finds both
        m = m.replace('"*', '"')
    return {int(r[0]) for r in con.execute("SELECT DISTINCT doc FROM pages WHERE pages MATCH ?", (m,))} if m else None


def within(only):
    return " AND doc IN (%s)" % ",".join(str(int(d)) for d in only) if only is not None else ""


def passage(con, asked, doc=None, only=None, limit=120):
    """PDFs that discuss a passage, best first; without a limit, only which ones they are."""
    book, ch, a, b, rest = asked
    where, args = "book=? AND ch=?", [book, ch]
    if a:
        where, args = where + " AND v1>0 AND v1<=? AND v2>=?", args + [b, a]
    if doc:
        where, args = where + " AND doc=?", args + [doc]
    rows = con.execute("SELECT v1, v2, doc, page, row, pos, len FROM p.refs WHERE %s%s" % (where, within(only)), args).fetchall()
    also, forms = [], []
    if rest:
        m, also, forms = match(con, rest)
        both = {r[0] for r in con.execute("SELECT rowid FROM pages WHERE pages MATCH ?", (m,))} if m else set()
        rows = [r for r in rows if r["row"] in both]
    if limit is None:
        return {r["doc"] for r in rows}
    pages = {}
    for r in rows:
        wide = r["v2"] - r["v1"]
        if not a:
            w = (3.0 if not r["v1"] and r["v2"] == b else 0.1) if b else 1.0 if r["v1"] else 1.6 / (1 + 0.8 * r["v2"])      # b: "Gen 1-11" was asked for
        elif r["v1"] == a and r["v2"] == b:
            w = 3.0
        else:
            w = max(0.12, 3.0 / (1 + 0.3 * max(0, wide - (b - a))))
        old = pages.get(r["row"])
        if old is None or w > old[0]:
            pages[r["row"]] = (w, r, (old[2] if old else 0) + 1)
        else:
            pages[r["row"]] = (old[0], old[1], old[2] + 1)
    if doc:
        texts = {row: con.execute("SELECT c0 FROM pages_content WHERE id=?", (row,)).fetchone() for row in pages}
        exact = {texts[r["row"]][0][r["pos"]:r["pos"] + r["len"]] for r in rows if texts.get(r["row"])}
        nums = sorted({r["page"] for r in rows})
        return {"docs": [], "pages": nums, "total_pages": len(nums), "exact": sorted(exact, key=len, reverse=True)[:200], "forms": forms, "rest": rest}
    by = defaultdict(list)
    for row, (w, r, n) in pages.items():
        by[r["doc"]].append((w, r, n))
    busy = {}
    for did, hits in by.items():
        if len(pages) < 6000:
            nums = {r["page"] for _, r, _ in hits}
            if len(nums) > 60:
                counts = con.execute("SELECT page, count(*) FROM p.refs WHERE doc=? GROUP BY page", (did,))
            else:
                counts = con.execute("SELECT page, count(*) FROM p.refs WHERE doc=? AND page IN (%s) GROUP BY page" % ",".join(map(str, nums)), (did,))
            busy[did] = dict(counts.fetchall())
    ranked = []
    for did, hits in by.items():
        d = card(con, did)
        if not d:
            continue
        total = 0
        scored = []
        for w, r, n in hits:
            many = busy.get(did, {}).get(r["page"], 0)
            w = w * (1 + 0.25 * math.log(n)) * (0.12 if many > 60 else 0.5 if many > 35 else 1)      # an index of passages lists them all
            total += w
            scored.append((w, r))
        named = 0
        for x in verses.find(d["title"]):
            if x[0] == book and x[1] == ch:
                named = max(named, 45 if not a and x[3] == b or not a and not b or x[2] and x[2] <= b and x[3] >= a else 9)
        scored.sort(key=lambda s: (-s[0], s[1]["page"]))
        d["best"] = scored[0][1]["page"]
        best = sorted(scored[:4], key=lambda s: s[1]["page"])
        ranked.append((named + total / (1 + 0.004 * (d["pages"] or 0)), did, d, best, len(hits), named))
    ranked.sort(key=lambda x: (-x[0], x[1]))
    ranked = one_copy(ranked, lambda x: x[2])
    docs = []
    for _, did, d, best, n, named in ranked[:limit]:
        sn = []
        for w, r in best:
            t = con.execute("SELECT c0 FROM pages_content WHERE id=?", (r["row"],)).fetchone()
            if t:
                sn.append({"page": r["page"], "snippet": around(t[0], r["pos"], r["len"])})
        docs.append(dict(d, hits=n, snippets=sn, named=named > 9))
    far = str(ch + b) if b and not a else ""
    info = {"label": verses.label(book, ch, a, b) + (far and "–" + far), "q": span(book, ch, a, b) + (far and "-" + far), "rest": rest}
    if a:
        whole = {r[0] for r in con.execute("SELECT DISTINCT doc FROM p.refs WHERE book=? AND ch=?%s" % within(only), (book, ch))} - set(by)
        if whole:
            info["chapter"] = {"label": verses.label(book, ch), "q": span(book, ch, 0, 0), "more": len(whole)}
    elif not b:
        info["verses"] = busiest(con, book, ch, only)
    return {"docs": docs, "total_pages": len(pages), "total_docs": len(ranked), "passage": info, "also": also}


# ---------------------------------------------------------------- Hebrew and Ugaritic words and roots
def lead_of(asked):
    """What to say above the list: which words, which roots, what else may be meant."""
    L = roots.lists()
    if "phrase" in asked:
        return {"phrase": True, "words": []}
    root = "root" in asked
    words = roots.words_of_root(asked["root"]) if root else asked["words"]
    shown = roots.titles(words, 10 if root else 5)
    info = {"root": roots.in_hebrew(asked["typed"]) or "-".join(asked["typed"]) if root else "", "words": shown, "more": []}
    if root:
        have = set(asked["root"])
        kin = {n for k in L.cognate if any(L.lex[h][3] in have for h in L.lemma.get(k, ()) if L.lex[h][4] == "V") for n in L.cognate[k]}
        for r in sorted({L.lex[n][3] for n in kin if L.lex[n][3] and L.lex[n][3] not in have and L.lex[n][1][0] == "/"}):
            n = next(n for n in kin if L.lex[n][3] == r)
            info["more"].append({"l": "Ugaritic %s" % L.lex[n][1].strip("/"), "g": L.lex[n][2], "q": "√" + "-".join(L.lex[n][3])})
        for n in words:                                      # from Ugaritic to Hebrew
            if L.lex[n][0] == "uga" and L.lex[n][1][0] == "/":
                for k, ns in L.cognate.items():
                    if n in ns:
                        for h in L.lemma.get(k, ()):
                            r = L.lex[h][3]
                            if r and r not in have and L.lex[h][4] == "V" and not any(x["q"] == "√" + roots.in_hebrew(r) for x in info["more"]):
                                info["more"].append({"l": "Hebrew " + roots.in_hebrew(r), "g": L.lex[h][2], "q": "√" + roots.in_hebrew(r)})
        info["more"] = info["more"][:4]
    else:
        seen = []
        for n in sorted(words, key=lambda n: (L.lex[n][0] == "uga", -L.lex[n][5])):
            r = L.lex[n][3]
            if r and r not in seen:
                seen.append(r)
        info["roots"] = [{"l": roots.in_hebrew(r) or "-".join(r), "q": "√" + (roots.in_hebrew(r) or "-".join(r))} for r in seen[:3]]
    return info


def semitic_keys(asked, exact=False):
    """({form of the word, or of any word from the root: whether it may stand in Hebrew letters}; the root itself)"""
    if "root" in asked:
        keys = roots.forms_of(roots.words_of_root(asked["root"]))
        for r in asked["root"]:
            keys.setdefault(r, bool(roots.in_hebrew(r)))
        return keys, set(asked["root"])
    if exact:
        return {asked["key"]: True}, set()
    keys = roots.forms_of(asked["words"])
    if not asked.get("pointed"):
        keys.setdefault(asked["key"], bool(roots.in_hebrew(asked["key"])))
    return keys, {asked["key"]}


def semitic(con, q, asked, doc=None, only=None, exact=False, limit=120):
    """PDFs with a Hebrew or Ugaritic word, in any form and either script, or with any word from a root."""
    where = (" AND a.doc=%d" % doc if doc else "") + within(only).replace(" doc ", " a.doc ")
    if "phrase" in asked:
        rows = phrase(con, asked["phrase"], where)
        keys, own = set(), set()
    else:
        keys, own = semitic_keys(asked, exact)
        words = roots.words_of_root(asked["root"]) if "root" in asked else asked["words"]
        con.execute("CREATE TEMP TABLE IF NOT EXISTS want(k TEXT PRIMARY KEY, how INTEGER)")
        con.execute("DELETE FROM temp.want")
        con.executemany("INSERT OR IGNORE INTO temp.want VALUES(?,?)", list(keys.items()))
        rows = con.execute("SELECT a.kind, a.doc, a.page, a.row, a.pos, a.len, w.k FROM temp.want t JOIN p.words w ON w.k=t.k JOIN p.at a ON a.word=w.id WHERE (a.kind>0 OR t.how)" + where).fetchall()
        if not exact:
            con.execute("DELETE FROM temp.want")
            con.executemany("INSERT OR IGNORE INTO temp.want VALUES(?,1)", [(str(n),) for n in words])
            rows += con.execute("SELECT a.kind, a.doc, a.page, a.row, a.pos, a.len, '' AS k FROM (SELECT DISTINCT m.word FROM temp.want t JOIN p.maybe m ON m.lex=CAST(t.k AS INTEGER)) m JOIN p.at a ON a.word=m.word WHERE a.kind=0" + where).fetchall()
        rows = [r for r in rows if r["kind"] != 2 or r["k"] in own]
    pages = {}
    for r in rows:
        w = {2: 2.5, 3: 6.0}.get(r["kind"], 1.0) if r["k"] in own or r["kind"] < 2 else 1.0
        old = pages.get(r["row"])
        pages[r["row"]] = (w, r, 1) if old is None else (max(w, old[0]), r if (w, -r["pos"]) > (old[0], -old[1]["pos"]) else old[1], old[2] + 1)
    extra = {}
    if not exact and "words" in asked and not roots.SEMITIC.search(q):      # also as an everyday word: hesed, chesed
        q = q.replace('"', " ").strip()                      # one stray quotation mark
        ways = ['"%s"' % learn.plain(q)] + ['"%s"' % f for f, _, _ in spellings(con, q)]
        for rid, d, p in con.execute("SELECT rowid, doc, page FROM pages WHERE pages MATCH ?%s" % (within(only) + (" AND doc=%d" % doc if doc else "")), (" OR ".join(ways),)):
            if rid not in pages:
                extra[rid] = (int(d), int(p))
        ask_fts = " OR ".join(ways)
    if doc:
        texts, ways = {}, set()
        for r in rows:
            if r["row"] not in texts:
                t = con.execute("SELECT c0 FROM pages_content WHERE id=?", (r["row"],)).fetchone()
                texts[r["row"]] = t[0] if t else ""
            ways.add(texts[r["row"]][r["pos"]:r["pos"] + r["len"]])
        if extra:
            forms = {learn.plain(q)} | {f for f, _, _ in spellings(con, q)}
            for rid in list(extra)[:300]:
                t = con.execute("SELECT c0 FROM pages_content WHERE id=?", (rid,)).fetchone()[0]
                ways |= {w for w in re.findall(r"[^\W\d_][\w’‘'`]*", t) if " ".join(re.split("[%s]" % learn.HARD, learn.plain(w))) in forms}
        nums = sorted({r["page"] for r in rows} | {p for _, p in extra.values()})
        return {"docs": [], "pages": nums, "total_pages": len(nums), "named": sorted(ways, key=len, reverse=True)[:500], "phrase": "phrase" in asked}
    by = defaultdict(list)
    for row, (w, r, n) in pages.items():
        by[r["doc"]].append((w * (1 + 0.3 * math.log(n)), r["page"], r))
    for rid, (d, p) in extra.items():
        by[d].append((0.7, p, rid))
    if limit is None:
        return set(by)
    kinds = {r[0] for r in con.execute("SELECT doc FROM p.tags WHERE kind='Type' AND name='Dictionary'")}
    ranked = []
    for did, hits in by.items():
        d = card(con, did)
        if not d:
            continue
        hits.sort(key=lambda h: (-h[0], h[1]))
        entry = 60 if did in kinds and hits[0][0] >= 6 else 0      # a dictionary with an entry for it
        ranked.append((entry + sum(h[0] for h in hits) / (12 + 0.05 * (d["pages"] or 0)) * math.log(2 + len(hits)), did, d, sorted(hits[:4], key=lambda h: h[1]) if not entry else hits[:4], len(hits)))
    ranked.sort(key=lambda x: (-x[0], x[1]))
    ranked = one_copy(ranked, lambda x: x[2])
    docs = []
    for _, did, d, best, n in ranked[:limit]:
        sn = []
        for _, page, r in best:
            if isinstance(r, int):
                s = con.execute("SELECT snippet(pages, 0, char(2,2), char(3,3), ' … ', 30) FROM pages WHERE pages MATCH ? AND rowid=?", (ask_fts, r)).fetchone()
                sn.append({"page": page, "snippet": s[0] if s else ""})
            else:
                t = con.execute("SELECT c0 FROM pages_content WHERE id=?", (r["row"],)).fetchone()
                sn.append({"page": page, "snippet": around(t[0], r["pos"], r["len"]) if t else ""})
        docs.append(dict(d, hits=n, best=best[0][1], snippets=sn))
    out = {"docs": docs, "total_docs": len(ranked), "total_pages": len(pages) + len(extra), "word": lead_of(asked), "also": []}
    if "words" in asked:                                       # לויתן is also Leviathan, who has other names
        who = next((n for k in learn.keys(roots.in_hebrew(asked["key"])) + learn.keys(q) for w in sorted(_SAME.get(k, ())) for n in [names.called(w)] if n), None)
        n = how_many(con, who, only) if who else 0
        if n:
            out["thing"] = {"name": who, "n": n}
    return out


def phrase(con, keys, where):
    """Hebrew words one after another, with or without vowel points."""
    lists_ = []
    for k in keys:
        lists_.append({(r["row"], r["pos"]): r for r in con.execute("SELECT a.kind, a.doc, a.page, a.row, a.pos, a.len, w.k FROM p.words w JOIN p.at a ON a.word=w.id WHERE w.k=? AND a.kind=0" + where, (k,))} if len(k) > 1 else None)
    first = next((x for x in lists_ if x is not None), {})
    if any(x is None for x in lists_):                         # single letters aren't kept
        lists_ = [x for x in lists_ if x is not None]
    near = []
    for x in lists_[1:]:
        at = defaultdict(list)
        for row, pos in x:
            at[row].append(pos)
        near.append((x, at))
    out = []
    for (row, pos), r in first.items():
        end = pos + r["len"]
        for x, at in near:
            nxt = min((p for p in at.get(row, ()) if 0 <= p - end <= 6), default=None)
            if nxt is None:
                break
            end = nxt + x[row, nxt]["len"]
        else:
            out.append({"kind": 0, "doc": r["doc"], "page": r["page"], "row": row, "pos": pos, "len": end - pos, "k": ""})
    return out


def semitic_in(texts, asked, exact=False, code=None):
    """The same in a PDF that isn't in the library. `texts`: [(page, text)]; `code`: how it writes the special letters"""
    keys, own = semitic_keys(asked, exact) if "phrase" not in asked else ({k: True for k in asked["phrase"]}, set())
    pages, ways = [], set()
    for page, t in texts:
        here = {t[a:b] for k, kind, a, b in roots.on_page(t, code) if k in keys and (kind or keys[k]) and (kind != 2 or k in own)}
        if here and ("phrase" not in asked or len({roots.heb_key(w) for w in here}) >= len(set(asked["phrase"]))):
            pages.append(page)
            ways |= here
    return {"docs": [], "pages": pages, "total_pages": len(pages), "named": sorted(ways, key=len, reverse=True)[:500], "phrase": "phrase" in asked}


def one_copy(items, card_of):
    """Leave out second copies of the same PDF."""
    seen, out = set(), []
    for x in items:
        k = learn.copy_key(card_of(x)["title"], card_of(x)["pages"])
        if k not in seen:
            seen.add(k)
            out.append(x)
    return out


def busiest(con, book, ch, only=None):
    """The verses (or columns of a tablet) of a chapter that are discussed most."""
    n = defaultdict(set)
    tablet = book > verses.TABLET
    for v1, v2, d in con.execute("SELECT v1, v2, doc FROM p.refs WHERE book=? AND ch=? AND v1>0%s" % within(only), (book, ch)):
        if tablet and v1 >= 1000:
            n[v1 // 1000].add(d)
        elif not tablet and v2 - v1 <= 2:
            for v in range(v1, v2 + 1):
                n[v].add(d)
    top = sorted(sorted(n, key=lambda v: -len(n[v]))[:10])
    if tablet:
        if len(top) < 2:                                           # a tablet with one column
            return []
        return [{"v": verses.label(book, ch, v * 1000, v * 1000 + verses.ALL).split()[-1], "q": verses.label(book, ch, v * 1000, v * 1000 + verses.ALL), "n": len(n[v])} for v in top]
    least = max([2] + [0.06 * len(n[v]) for v in top])             # fewer than that are mostly misprints
    return [{"v": str(v), "q": span(book, ch, v, v), "n": len(n[v])} for v in top if len(n[v]) >= least]


def on_page(con, doc, page):
    """The passages named on one page: [{t: as printed, l: name, q: what to search for}] in order."""
    rows = con.execute("SELECT book, ch, v1, v2, row, pos, len FROM p.refs WHERE doc=? AND page=? ORDER BY pos, rowid", (doc, page)).fetchall()
    if not rows:
        return []
    t = con.execute("SELECT c0 FROM pages_content WHERE id=?", (rows[0]["row"],)).fetchone()
    return listed([(r["book"], r["ch"], r["v1"], r["v2"], r["pos"], r["pos"] + r["len"]) for r in rows], t[0]) if t else []


def listed(refs, text):
    out, last = [], None
    for book, ch, a, b, at, end in refs:
        if last and last[0] == at and last[1] == end:           # one range over several chapters
            last[2]["l"] = last[2]["l"].split("–")[0] + "–" + verses.label(book, ch, a, b).split(" ")[-1]
            if not a and book < verses.TABLET:
                last[2]["q"] = last[2]["q"].split("-")[0] + "-" + str(ch)
            continue
        d = {"t": text[at:end], "l": verses.label(book, ch, a, b), "q": span(book, ch, a, b)}
        out.append(d)
        last = (at, end, d)
    return out


# ---------------------------------------------------------------- gods, people, places, texts and subjects by name
def named(con, name, only=None, limit=120):
    """The PDFs that mention a name, those that say most about it first, each with the page where it comes up most."""
    kinds = {r[0]: r[1] for r in con.execute("SELECT doc, name FROM p.tags WHERE kind='Type'")}
    docs = []
    for r in con.execute("SELECT doc, pages, times, page, row, pos, len FROM p.names WHERE name=?%s" % within(only), (name,)).fetchall():
        d = card(con, r["doc"])
        if d:
            size = max(1, d["pages"] or 1)
            says = any(n == name for n, _, _ in names.find(d["title"], title=True))
            worth = r["pages"] / (size + 14) * math.log(2 + r["pages"]) + (2 if says else 0)
            docs.append((worth * (0.25 if kinds.get(r["doc"]) == "Dictionary" else 1), r["times"], d, r))
    docs.sort(key=lambda x: (-x[0], -x[1], x[2]["id"]))
    docs = one_copy(docs, lambda x: x[2])
    out = []
    for _, _, d, r in docs[:limit]:
        t = con.execute("SELECT c0 FROM pages_content WHERE id=?", (r["row"],)).fetchone()
        out.append(dict(d, hits=r["pages"], best=r["page"], snippets=[{"page": r["page"], "snippet": around(t[0], r["pos"], r["len"])}] if t else []))
    return {"docs": out, "total_docs": len(docs), "total_pages": sum(x[3]["pages"] for x in docs), "name": name, "kind": names.KINDS[names.INFO[name][0]]}


def how_many(con, name, only=None):
    """How many PDFs mention a name, second copies left out."""
    return len({learn.copy_key(t, n) for t, n in con.execute("SELECT d.title, d.pages FROM p.names n JOIN docs d ON d.id=n.doc WHERE n.name=?%s" % within(only), (name,))})


def named_in(texts, name):
    """Where one PDF mentions a name. `texts`: [(page, text)]. Same form as for a verse."""
    pages, ways = [], set()
    for page, t in texts:
        here = {t[a:b] for n, a, b in names.find(t) if n == name} if names.may_have(t, name) else ()
        if here:
            pages.append(page)
            ways |= here
    return {"docs": [], "pages": sorted(pages), "total_pages": len(pages), "named": sorted(ways, key=len, reverse=True)[:60]}


def pages_of(con, doc, page=None):
    """The text of a PDF, or of one page of it: [(page, text)]."""
    at = con.execute("SELECT first, last FROM p.read WHERE doc=?", (doc,)).fetchone()
    if not at:
        return []
    return [(int(r["page"]), r["text"]) for r in con.execute("SELECT c2 AS page, c0 AS text FROM pages_content WHERE id BETWEEN ? AND ? AND c1=?" + (" AND c2=%d" % page if page else ""), (at["first"], at["last"], doc)) if r["text"]]


# ---------------------------------------------------------------- which PDF names which
_SMALL = {"the", "a", "an", "of", "and", "in", "on", "to", "for", "from", "with", "der", "die", "das", "und", "des", "zur", "im", "la", "le", "les", "de", "et", "du", "new", "some", "is", "as"}


_GENERAL = {"introduction", "grammar", "history", "egyptian", "ugaritic", "assyrian", "hebrew", "ancient", "testament", "dictionary", "handbook", "studies"}


def shorthand(d):
    """How others refer to a work once they have named it in full: "Knohl 1995", "Knohl, Sanctuary"."""
    who = learn.surnames(d["author"])
    if not who:
        return ""
    ask = []
    if re.fullmatch(r"(1[5-9]|20)\d\d", str(d["year"] or "")):
        ask.append('"%s %s"' % (who[0], d["year"]))
    words = learn.handle(d["title"])[0]
    good = [i for i, w in enumerate(words) if w not in _SMALL and len(w) > 3]
    if good:                                                # "Lambdin, Introduction to Biblical": the first word alone says too little
        last = good[1] if words[good[0]] in _GENERAL and len(good) > 1 else good[0]
        ask.append('NEAR("%s" "%s", 5)' % (who[0], " ".join(words[good[0]:last + 1])))
    return " OR ".join(ask)


def cited(con, doc, limit=150):
    """PDFs in the library that name this one."""
    me = con.execute("SELECT id, title, author, year FROM docs WHERE id=?", (doc,)).fetchone()
    if not me:
        return None
    first = {}
    for r in con.execute("SELECT c.doc, c.same, c.page, c.row, c.pos, c.len FROM p.cites c JOIN docs d ON d.id=c.doc WHERE c.work=? ORDER BY c.doc, c.page", (doc,)):
        have = first.setdefault(r["same"], [r["doc"], {}])
        if have[0] == r["doc"]:
            have[1].setdefault(r["page"], ("full", r["row"], r["pos"], r["len"]))
    pages = {v[0]: v[1] for v in first.values()}
    ask = shorthand(me)
    if ask and pages:
        for row, d, page in con.execute("SELECT rowid, doc, page FROM pages WHERE pages MATCH ?%s" % within(pages), (ask,)):
            pages[int(d)].setdefault(int(page), ("short", row))
    docs = []
    for did, found in pages.items():
        d = card(con, did)
        if not d:
            continue
        order = sorted(found, key=lambda p: (found[p][0] == "full", p))
        chosen = sorted(order[:3] + [p for p in order if found[p][0] == "full"][:1]) if len(order) > 3 else sorted(order)
        sn = []
        for p in dict.fromkeys(chosen):
            f = found[p]
            if f[0] == "full":
                t = con.execute("SELECT c0 FROM pages_content WHERE id=?", (f[1],)).fetchone()
                s = around(t[0], f[2], f[3]) if t else ""
            else:
                r = con.execute("SELECT snippet(pages, 0, char(2,2), char(3,3), ' … ', 34) FROM pages WHERE pages MATCH ? AND rowid=?", (ask, f[1])).fetchone()
                s = r[0] if r else ""
            sn.append({"page": p, "snippet": s})
        docs.append(dict(d, hits=len(found), snippets=sn))
    docs.sort(key=lambda d: (-d["hits"], d["title"]))
    return {"docs": docs[:limit], "total_docs": len(docs), "total_pages": sum(d["hits"] for d in docs), "title": me["title"], "find": ask_plain(me)}


def ask_plain(d):
    who = learn.surnames(d["author"])
    return who[0] if who else ""


def cites(con, doc, limit=200):
    """PDFs in the library that this one names."""
    docs, seen = [], set()
    for r in con.execute("SELECT work, page, row, pos, len FROM p.cites WHERE doc=? ORDER BY page, pos", (doc,)):
        d = card(con, r["work"])
        if not d or learn.same(d["title"]) in seen:
            continue
        seen.add(learn.same(d["title"]))
        t = con.execute("SELECT c0 FROM pages_content WHERE id=?", (r["row"],)).fetchone()
        docs.append(dict(d, hits=0, at=r["page"], snippets=[{"page": r["page"], "snippet": around(t[0], r["pos"], r["len"]), "doc": doc}] if t else []))
    docs.sort(key=lambda d: (d["author"] or "~").lower())
    me = con.execute("SELECT title FROM docs WHERE id=?", (doc,)).fetchone()
    return {"docs": docs[:limit], "total_docs": len(docs), "total_pages": 0, "title": me["title"] if me else ""}


def cited_counts(con):
    return {r[0]: r[1] for r in con.execute("SELECT work, count(DISTINCT same) FROM p.cites GROUP BY work")}


# ---------------------------------------------------------------- one PDF at a glance
def about(con, doc):
    by = con.execute("SELECT count(DISTINCT same) FROM p.cites WHERE work=?", (doc,)).fetchone()[0]
    to = len({learn.same(r[0]) for r in con.execute("SELECT d.title FROM p.cites c JOIN docs d ON d.id=c.work WHERE c.doc=?", (doc,))})
    n = defaultdict(set)
    for book, ch, v1, v2, page in con.execute("SELECT book, ch, v1, v2, page FROM p.refs WHERE doc=?", (doc,)):
        n[book, ch, 0, 0].add(page)
        if v1 and v2 - v1 <= 25:
            n[book, ch, v1, v2].add(page)
    top = []
    for k in sorted(n, key=lambda k: (-len(n[k]) * (1.35 if k[2] else 1), k)):       # a verse says more than its chapter
        if len(n[k]) < 2 or len(top) == 6:
            break
        if not any(t[0] == k[0] and t[1] == k[1] for t in top):
            top.append(k)
    every = con.execute("SELECT count(*) FROM docs").fetchone()[0]
    who = []                                                # names this PDF keeps coming back to, more than others do
    for name, k in con.execute("SELECT name, pages FROM p.names WHERE doc=? AND pages > 1", (doc,)).fetchall():
        spread = con.execute("SELECT count(*) FROM p.names WHERE name=?", (name,)).fetchone()[0]
        who.append((k * math.log(1.6 + every / spread), name, k))
    who.sort(key=lambda x: (-x[0], x[1]))
    return {"by": by, "to": to, "names": [{"q": n, "n": k} for _, n, k in who[:8]], "passages": [{"l": verses.label(*k), "q": span(*k), "n": len(n[k])} for k in top]}
