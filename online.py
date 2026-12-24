"""Looks up a work's DOI, only when the reader presses the DOI button.

The title, author and year of that one work are sent to Crossref, the public
registry of DOIs. Nothing else is sent, and nothing is sent at any other time.
"""
import json
import subprocess
import threading

import system
from refs import norm, sig, toks

ONE = threading.Lock()              # the registry asks for one question at a time
BOOKS = {"book", "monograph", "edited-book", "reference-book", "book-set", "book-series"}


def same_work(item, title, author, year):
    """How sure we are that a registry record is this work (0 = it is not)."""
    want = sig(toks(title))
    have = sig(toks(" ".join((item.get("title") or [""])[:1] + (item.get("subtitle") or [])[:1])))
    main = sig(toks((item.get("title") or [""])[0]))
    if not want or not main:
        return 0
    shared = len(set(want) & set(have))
    close = max(shared / len(set(want)), shared / len(set(main)) if len(set(main)) >= 3 else 0)
    if close < 0.75 or shared < min(2, len(set(want))):
        return 0
    people = {w for a in (item.get("author") or []) + (item.get("editor") or []) for w in toks((a.get("family") or "") + " " + (a.get("name") or ""))}
    if author and people and not set(toks(author)) & people:
        return 0
    if not people and close < 0.95:
        return 0
    when = ((item.get("issued") or {}).get("date-parts") or [[None]])[0][0]
    if year and when and abs(int(year) - when) > 1 and not (item.get("type") in BOOKS and close >= 0.9):
        return 0                                    # same title, other year: usually a review of the book
    return close + (0.2 if year and when and abs(int(year) - when) <= 1 else 0) + (0.1 if people else 0)


def find_doi(title, author="", year=""):
    title, author = " ".join(str(title).split())[:300], " ".join(str(author).split())[:80]
    year = str(year)[:4] if str(year)[:4].isdigit() else ""
    if not title:
        return None
    cmd = [system.curl(), "-sS", "--fail", "-m", "20", "--retry", "3", "--retry-delay", "2", "--retry-max-time", "30", "-A", "PDFLibrary/1.0", "-G", "https://api.crossref.org/works",
           "--data-urlencode", "query.bibliographic=" + (title + " " + year).strip(), "--data-urlencode", "rows=6",
           "--data-urlencode", "select=DOI,title,subtitle,author,editor,issued,container-title,type"]
    if author:
        cmd += ["--data-urlencode", "query.author=" + author]
    with ONE:
        out = subprocess.run(cmd, capture_output=True, timeout=60)
    if out.returncode:
        raise OSError("the DOI registry couldn’t be reached")
    best = max(((same_work(i, title, author, year), -n, i) for n, i in enumerate(json.loads(out.stdout)["message"]["items"])), key=lambda x: x[:2], default=(0, 0, None))
    if not best[0]:
        return None
    i = best[2]
    return {"doi": i["DOI"], "title": (i.get("title") or [""])[0], "where": (i.get("container-title") or [""])[0]}
