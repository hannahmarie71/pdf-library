"""Finds citations and footnote numbers in a PDF and what each one points to.

Handles three things, using only the PDF's own text and word positions:
  * author-date citations      (Smith 2008)  ->  the entry in the bibliography
  * short-title citations      Smith, Title, 45  ->  bibliography, or first full citation
  * footnote / endnote numbers  ->  the note itself

A citation is only reported when its author AND year (or title words) are found
in the target, so anything uncertain is left alone rather than guessed.
"""
import html
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import threading
import unicodedata
import zlib
from collections import Counter, defaultdict
from statistics import median

import system

VERSION = 6
EXTRA_PATH = os.pathsep.join(p for p in (os.environ.get("PDFLIB_TOOLS"), "/opt/homebrew/bin", "/usr/local/bin", os.environ.get("PATH")) if p)      # the app's own tools first
PDFTOTEXT = shutil.which("pdftotext", path=EXTRA_PATH)

YEAR_AT = re.compile(r"^[(\[“\"'‘]*((?:1[5-9]|20)\d\d)([a-h])?(?:[,/–-]\s?([b-h])(?![a-z]))?(?![\d\w])")
YEAR_IN = re.compile(r"(?<![\d.:/-])((?:1[5-9]|20)\d\d)([a-h])?(?![\d\w])")
PARTICLES = {"van", "von", "de", "der", "den", "ten", "ter", "la", "le", "du", "del", "della", "di", "da", "dos", "ben", "bar", "ibn", "el", "al", "vom", "zu", "zur"}
JOINERS = {"and", "&", "und", "et", "y", "e", "en", "–", "—", "/", "-"}
NOT_NAMES = {"in", "on", "the", "see", "cf", "also", "ca", "circa", "since", "from", "by", "until", "after", "before", "during", "between", "ad", "ce", "bce", "bc",
             "january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december", "spring", "summer", "autumn",
             "fall", "winter", "press", "university", "vol", "no", "chapter", "table", "figure", "fig", "page", "pp", "copyright", "published", "accessed", "version", "ed", "eds"}
STOP = set("the a an of and or in on to for from with by at as is its der die das und des dem den ein eine zur zum im le la les de du et l d el los las y e in into between among".split())

BIB_HEAD = re.compile(
    r"^(?:\W*(?:\d+|[ivx]+|[a-z])[.\s:)]+)?\W*(?:selected |select |general |full |cited |consolidated |works |and |list of )*"
    r"(?:bibliograph(?:y|ie|ies)|references?(?: cited| list)?|works cited|literature(?: cited)?|literatur(?:verzeichnis)?|sources cited|"
    r"bibliography of works cited|references and (?:notes|further reading)|bibliographical references)\W*$", re.I)
NOTES_HEAD = re.compile(r"^\W*(?:end\s?notes?|notes|anmerkungen|notes to (?:chapter|pages?).*)\W*$", re.I)
END_HEAD = re.compile(
    r"^\W*(?:(?:general |subject |author |scripture |ancient |modern )*ind(?:ex|exes|ices)\b.*|appendi(?:x|ces)\b.*|end\s?notes|notes|acknowledge?ments?|about the (?:author|editor)s?|"
    r"(?:list of )?(?:contributors|abbreviations|figures|tables|plates)|chapter (?:\d+|[a-z]+)|part (?:\d+|[ivx]+)|plates|register|contributors.*)\W*$", re.I)
DASHES = re.compile(r"^\W{0,2}(?:[-–—―_‒]\s?){2,}[.,]?\s*|^—+[.,]?\s*")
UP = "A-ZÀ-ÖØ-ÞĀĂĄĆĈĊČĎĐĒĔĖĘĚĜĞĠĢĤĦĨĪĬĮİĴĶĹĻĽĿŁŃŅŇŊŌŎŐŒŔŖŘŚŜŞŠŢŤŦŨŪŬŮŰŲŴŶŸŹŻŽḤṢṬẒḪʾʿ"
_SUR = rf"(?:(?:{'|'.join(sorted(PARTICLES))})\s+|(?:Van|Von|VAN|VON|De|DE|Der|DER|La|LA|Le|LE|El|EL|Al|AL)[ -])*[{UP}][\w’'‘\-]+(?:[ -][{UP}][\w’'\-]+)?"
AUTHOR_START = re.compile(
    rf"^\W{{0,2}}(?:{_SUR}\s?,\s+[{UP}][\w’'\-]*\.?"                       # Smith, John / Smith, J.
    rf"|{_SUR}\s+(?:[{UP}]\.?[- ]?){{1,3}}(?:[,.(&]|\s\(?(?:1[5-9]|20)\d\d|\sand\s)"      # Smith J, / Smith J. (2008)
    rf"|(?:[{UP}]\.[- ]?){{1,3}}\s?{_SUR}\s?,"                               # J. A. Smith,
    rf"|{_SUR}(?:\s?(?:[–—/&-]|and)\s?{_SUR})*\s(?:1[5-9]|20)\d\d[a-h]?\s?[=:])", re.U)      # SMITH 2008 = J. Smith
KEYED = re.compile(rf"^\W{{0,2}}({_SUR}(?:\s?(?:[–—/&-]|and)\s?{_SUR})*)\s((?:1[5-9]|20)\d\d)([a-h])?\s?[=:]\s*", re.U)
NUMBERED = re.compile(r"^\W{0,2}\[?(\d{1,3})[\].)]?\s+(?=\S)")


# ------------------------------------------------------------------ text helpers
SPECIAL = str.maketrans({"ø": "o", "ł": "l", "ı": "i", "đ": "d", "ß": "ss", "æ": "ae", "œ": "oe", "ʾ": "", "ʿ": "", "’": "", "‘": "", "'": "", "ʼ": "", "`": "", "ˀ": "", "ˁ": ""})


def norm(s):
    s = unicodedata.normalize("NFKD", s.lower()).translate(SPECIAL)
    return "".join(c for c in s if not unicodedata.combining(c))


def toks(s):
    return re.findall(r"[^\W_]+", norm(s))


def sig(words):
    return [w for w in words if w not in STOP and len(w) > 1]


def bare(w):
    """A word without surrounding punctuation or a possessive ending."""
    w = w.strip("()[]{}“”\"'‘’.,;:!?*†‡§…")
    return re.sub(r"[’']s$", "", w)


# ------------------------------------------------------------------ page geometry
class Row:
    __slots__ = ("x0", "y0", "x1", "y1", "words", "h", "sup", "skip", "text")

    def __init__(self, words):
        self.words = words
        self.x0 = min(w[0] for w in words)
        self.y0 = min(w[1] for w in words)
        self.x1 = max(w[2] for w in words)
        self.y1 = max(w[3] for w in words)
        tall = [w[3] - w[1] for w in words if len(w[4]) > 1 and any(c.isalpha() for c in w[4])] or [w[3] - w[1] for w in words]
        self.h = median(tall)
        self.sup = set()
        self.skip = False
        base = median([w[3] for w in words if (w[3] - w[1]) > 0.9 * self.h] or [self.y1])
        for i, w in enumerate(words):
            h = w[3] - w[1]
            if h < 0.84 * self.h and base - w[3] > 0.10 * self.h and re.match(r"^\W?\d{1,3}\W{0,2}$", w[4]):
                self.sup.add(i)
        self.text = " ".join(w[4] for w in words)


PAGE = re.compile(r'<page width="([\d.]+)" height="([\d.]+)"')
WORD = re.compile(r'<word xMin="([\d.-]+)" yMin="([\d.-]+)" xMax="([\d.-]+)" yMax="([\d.-]+)">(.*?)</word>')


def read_pages(path):
    out = subprocess.run([PDFTOTEXT, "-bbox-layout", "-cropbox", "-enc", "UTF-8", path, "-"], capture_output=True, timeout=240).stdout.replace(b"\r\n", b"\n").decode("utf-8", "replace")
    pages, line = [], None
    for raw in out.split("\n"):
        s = raw.lstrip()
        if s.startswith("<word"):
            m = WORD.match(s)
            if m and line is not None:
                x0, y0, x1, y1 = (float(v) for v in m.groups()[:4])
                t = unicodedata.normalize("NFC", html.unescape(m.group(5))).replace("\u00ad", "-")
                t = re.sub(r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069]", "", t)
                if t and not (y1 - y0 > 2.5 * (x1 - x0) and len(t) > 3):      # skip sideways stamps
                    line.append((x0, y0, x1, y1, t))
        elif s.startswith("<line"):
            line = []
        elif s.startswith("</line"):
            if line:
                pages[-1]["raw"].append(join_small_caps(line))
            line = None
        elif s.startswith("<page"):
            m = PAGE.match(s)
            pages.append({"w": float(m.group(1)) or 1, "h": float(m.group(2)) or 1, "raw": []})
    for p in pages:
        p["rows"] = join_fragments(p.pop("raw"))
    mark_furniture(pages)
    return pages


def join_small_caps(line):
    """'B' + 'OEHM' set in two sizes is one word: close gaps too small to be a space."""
    out = [line[0]]
    for w in line[1:]:
        a = out[-1]
        ha, hw = a[3] - a[1], w[3] - w[1]
        if w[0] - a[2] < 0.09 * max(ha, hw) and w[0] > a[0] and a[4][-1:].isalpha() | (a[4][-1:] in "-’'") and re.match(r"[-’']?[^\W\d_]", w[4]) and abs(a[3] - w[3]) < 0.3 * max(ha, hw):
            t = a[4] + w[4]
            if w[4].isupper() and a[4][-1:].isupper() and ha > hw * 1.05:
                t = a[4] + w[4].lower()                       # small capitals: Boehm
                t = re.sub(r"-(\w)", lambda m: "-" + m.group(1).upper(), t) if "-" in w[4] else t
            out[-1] = (a[0], min(a[1], w[1]), w[2], max(a[3], w[3]), t)
        elif re.fullmatch(r"[,;:.)\]”’]{1,3}", w[4]) and a[4][-1:].isalnum() and -1 < w[0] - a[2] < 0.35 * ha:
            out[-1] = (a[0], a[1], w[2], a[3], a[4] + w[4])   # a comma set apart from its word
        else:
            out.append(w)
    return out


def join_fragments(lines):
    """Raised note numbers often come out as their own tiny line: put them back."""
    lines = [list(l) for l in lines]
    digits = [l for l in lines if len(l) == 1 and l[0][4].isdigit()]
    if len(digits) >= 12 and len(digits) >= 0.75 * (len(lines) - len(digits)):   # manuscript line numbers
        steps = [int(b[0][4]) - int(a[0][4]) for a, b in zip(digits, digits[1:])]
        if sum(1 for x in steps if x == 1) >= 0.8 * len(steps):
            lines = [l for l in lines if not (len(l) == 1 and l[0][4].isdigit())]
    small = [l for l in lines if len(l) == 1 and re.match(r"^\W?\d{1,3}\W?$", l[0][4])]
    keep = []
    big = [l for l in lines if l not in small]
    for l in small:
        w = l[0]
        host = None
        for b in big:
            by0, by1 = min(x[1] for x in b), max(x[3] for x in b)
            if w[1] >= by0 - 4 and w[3] <= by1 + 1 and (w[3] - w[1]) < 0.9 * (by1 - by0):
                if any(-1.5 <= w[0] - x[2] <= 4 for x in b) or 0 <= b[0][0] - w[2] <= 30 and abs((w[1] + w[3]) / 2 - (by0 + by1) / 2) < 0.6 * (by1 - by0):
                    host = b
                    break
        if host is None:
            keep.append(l)
        else:
            k = next((i for i, x in enumerate(host) if x[0] > w[0]), len(host))
            host.insert(k, w)
    lost = {id(l) for l in small} - {id(l) for l in keep}
    return [Row(l) for l in lines if id(l) not in lost]


def mark_furniture(pages):
    """Running heads, page numbers and download stamps are not part of the text."""
    seen = Counter()
    edge = []
    for p in pages:
        rows = sorted(p["rows"], key=lambda r: r.y0)
        e = rows[:2] + rows[-3:]
        edge.append(e)
        for k in {re.sub(r"[\d\W]+", " ", r.text.lower()).strip() for r in e}:
            seen[k] += 1
    for p, e in zip(pages, edge):
        for r in e:
            k = re.sub(r"[\d\W]+", " ", r.text.lower()).strip()
            alone = not re.fullmatch(r"\W*(?:1[5-9]|20)\d\d\W*", r.text) or not any(q is not r and min(q.y1, r.y1) - max(q.y0, r.y0) > 0.4 * min(q.y1 - q.y0, r.y1 - r.y0) and
                            seen[re.sub(r"[\d\W]+", " ", q.text.lower()).strip()] < 3 for q in p["rows"])      # a year beside its entry is not a page number
            if not k and alone and re.fullmatch(r"\W*\d{1,4}\W*", r.text) or k and len(r.text) < 160 and seen[k] >= 3 and not re.match(r"^\W*\d{1,3}\W?\s", r.text) or \
               re.match(r"^(downloaded from|this content downloaded|all use subject to|copyright ©|created from )", r.text, re.I):
                r.skip = True
            elif re.fullmatch(r"\W*[ivxlc]{1,7}\W*", r.text):
                r.skip = True


def box(rows, p):
    """The area some rows cover, as fractions of the page."""
    x0, y0, x1, y1 = min(r.x0 for r in rows), min(r.y0 for r in rows), max(r.x1 for r in rows), max(r.y1 for r in rows)
    return [round(x0 / p["w"], 4), round(y0 / p["h"], 4), round((x1 - x0) / p["w"], 4), round((y1 - y0) / p["h"], 4)]


def join_text(rows):
    """Readable text of some rows, with line-end hyphens closed and raised numbers dropped."""
    out = ""
    for r in rows:
        t = " ".join(w[4] for i, w in enumerate(r.words) if i not in r.sup)
        if re.search(r"[^\W\d_]-$", out[-3:]) and t[:1].islower():
            out = out[:-1] + t
        elif re.search(r"[–—/]$", out[-3:]):
            out += t
        else:
            out += (" " if out else "") + t
    return re.sub(r"\s+", " ", out).strip()


# ------------------------------------------------------------------ bibliography
def columns(rows, width):
    """Split a page's rows into one or two columns."""
    if len(rows) < 8:
        return [rows]
    best = None
    for g in range(38, 63):
        x = width * g / 100
        cross = sum(1 for r in rows if r.x0 < x - 2 and r.x1 > x + 2)
        left = sum(1 for r in rows if r.x1 <= x + 2)
        right = sum(1 for r in rows if r.x0 >= x - 2)
        if cross <= 0.08 * len(rows) and left >= 6 and right >= 6 and (best is None or cross < best[0]):
            best = (cross, x)
    if not best:
        return [rows]
    x = best[1]
    return [[r for r in rows if r.x0 < x - 2], [r for r in rows if r.x0 >= x - 2]]


def visual_rows(rows):
    """Merge pieces that sit on the same line (numbers in a margin, widely spaced words)."""
    out = []
    for r in sorted(rows, key=lambda r: (r.y0 + r.y1) / 2):
        mid = (r.y0 + r.y1) / 2
        if out and abs(mid - out[-1][0]) < 0.35 * max(r.h, 6):
            out[-1][1].append(r)
        else:
            out.append((mid, [r]))
    return [g[0] if len(g) == 1 else Row([w for q in sorted(g, key=lambda q: q.x0) for w in q.words]) for _, g in out]


def year_density(rows):
    return sum(1 for r in rows if YEAR_IN.search(r.text)) / max(1, len(rows))


def author_like(t):
    return bool(AUTHOR_START.match(t) or DASHES.match(t))


def find_sections(pages):
    """Locate every bibliography: a heading followed by pages that look like entries."""
    heads = []
    for i, p in enumerate(pages):
        for k, r in enumerate(p["rows"]):
            if len(r.text) < 60 and BIB_HEAD.match(r.text):
                heads.append((i, k))
    sections, busy = [], -1
    for i, k in heads:
        if i < busy or (i == busy and sections and k <= sections[-1]["end_k"]):
            continue
        part, last, gap = [], i, 0
        end_k = len(pages[i]["rows"])
        for j in range(i, len(pages)):
            rows = pages[j]["rows"][k + 1:] if j == i else pages[j]["rows"]
            stop = next((n for n, r in enumerate(rows) if n > (3 if j == i else -1) and len(r.text) < 60 and not r.skip and END_HEAD.match(r.text)), None)
            use = [r for r in (rows[:stop] if stop is not None else rows) if not r.skip]
            good = len(use) >= 2 and (year_density(use) >= 0.13 or sum(author_like(r.text) for r in use) >= 0.25 * len(use) and year_density(use) > 0.05)
            if not good:
                gap += 1
                if gap > 1 or stop is not None or j > i:
                    break
                continue
            part.append((j, use))
            last, end_k = j, (stop if stop is not None else 10 ** 6)
            if stop is not None:
                break
        if part:
            sections.append({"start": i, "start_k": k, "end": last, "end_k": end_k, "parts": part})
            busy = last
    if not sections:                              # no heading: look for pages made of entries
        run = []
        for j in range(len(pages) - 1, -1, -1):
            use = [r for r in pages[j]["rows"] if not r.skip]
            hit = sum(1 for r in use if author_like(r.text))
            if len(use) >= 6 and hit >= 5 and hit >= 0.22 * len(use) and year_density(use) >= 0.25:
                run.insert(0, (j, use))
            elif run:
                break
        if run:
            sections.append({"start": run[0][0], "start_k": -1, "end": run[-1][0], "end_k": 10 ** 6, "parts": run})
    return sections


def split_entries(section, pages):
    """Cut a bibliography into entries using indentation, spacing and how lines begin."""
    raw = []                                      # list of (page, [rows], inherited-author-header)
    for j, rows in section["parts"]:
        for col in columns(rows, pages[j]["w"]):
            col = visual_rows(col)
            if not col:
                continue
            xs = Counter(round(r.x0) for r in col)
            left = min((x for x in xs if sum(xs[x + d] for d in (-1, 0, 1)) >= max(2, 0.07 * len(col))), default=min(xs))
            at = [r for r in col if abs(r.x0 - left) <= 3.5]
            hang = [r for r in col if left + 5 < r.x0 < left + 75]
            years = [r for r in col if re.match(r"^\W{0,2}(?:1[5-9]|20)\d\d[a-h]?\b(?!\s?[–-])", r.text)]
            heads = [r for r in at if author_like(r.text)]
            by_year = len(years) >= 3 and len(years) >= 0.6 * max(1, len(heads)) and median([r.x0 for r in years]) > left - 2
            numbered = sum(1 for r in at if NUMBERED.match(r.text)) >= max(3, 0.12 * len(col)) and not by_year
            rate = lambda rs: sum(author_like(r.text) for r in rs) / max(1, len(rs))
            hanging = len(hang) >= 0.15 * len(col)
            reverse = hanging and rate(hang) > 1.5 * rate(at) and rate(hang) > 0.5
            lead = median([b.y0 - a.y0 for a, b in zip(col, col[1:]) if 0 < b.y0 - a.y0 < 40] or [12])
            yx = median([r.x0 for r in years]) if by_year else 0
            prev = None
            for r in col:
                is_left = abs(r.x0 - left) <= 3.5
                kind = None
                if by_year:
                    if r in years and abs(r.x0 - yx) < 12:
                        kind = "year"
                    elif is_left and yx - left > 4 or author_like(r.text) and is_left and (prev is None or re.search(r"[.\d)”]$", prev.text)):
                        kind = "head"
                elif numbered:
                    kind = "new" if is_left and NUMBERED.match(r.text) else None
                elif reverse:
                    kind = "new" if r in hang else None
                elif hanging:
                    kind = "new" if is_left else None
                else:
                    gap = prev is not None and r.y0 - prev.y0 > 1.3 * lead
                    done = prev is None or re.search(r"(?:[.\d)”»]|/\S*)$", prev.text)
                    kind = "new" if (author_like(r.text) and (done or gap)) or (gap and AUTHOR_START.match(r.text)) else None
                if kind or not raw:
                    raw.append((j, [r], kind or "new"))
                else:
                    raw[-1][1].append(r)
                prev = r
    return raw


def parse_entry(text, page, b, prev):
    text = NUMBERED.sub("", text) if NUMBERED.match(text) and not YEAR_AT.match(text) else text
    e = {"t": text[:1400], "p": page + 1, "b": b}
    m = DASHES.match(text)
    body = text[m.end():] if m else text
    first_year = YEAR_IN.search(body)
    quote = re.search(r"[“\"«„]", body)
    cut = min([x.start() for x in (first_year, quote) if x] + [220])
    head = body[:cut]
    keyed = KEYED.match(text)
    if keyed:
        people = re.split(r"\s?(?:[–—/&]|\band\b)\s?", keyed.group(1))
        rest = text[keyed.end():]
        e.update(s=norm(people[0]).strip(), names={norm(bare(w)) for x in people for w in x.split()}, lead=keyed.group(1),
                 years={(keyed.group(2), keyed.group(3) or "")}, main=(keyed.group(2), keyed.group(3) or ""), title=sig(toks(rest))[:60], all=sig(toks(rest))[:120])
        return e
    if m and prev:
        e["s"], names = prev["s"], set(prev["names"])
        e["t"] = (prev["lead"] + " " + body)[:1400]
        e["lead"] = prev["lead"]
    else:
        comma = head.find(",")
        init_first = re.match(rf"^\W*(?:[{UP}][\w’']{{0,12}}\.?[ -]?){{1,3}}", head)
        surname = head[:comma].strip() if 0 < comma < 60 else ""
        if surname and re.match(rf"^\W*(?:[{UP}]\.[ -]?)+", surname):              # "J. A. Smith, Title"
            surname = re.sub(rf"^\W*(?:[{UP}]\.[ -]?)+", "", surname)
        elif not surname:
            v = re.match(rf"^\W*((?:\w+ )?[{UP}][\w’'\-]+)\s+[{UP}]{{1,3}}\b", head)   # "Smith J (2008)"
            surname = v.group(1) if v else (bare(head.split()[0]) if head.split() else "")
        e["s"] = norm(surname).strip()
        names = {norm(bare(w)) for w in re.split(r"[\s]+", head) if len(bare(w)) > 2 and bare(w)[:1].isupper()}
        lead = re.split(r"(?<=[^\W\d_]{2}[.)])\s|\s(?=\(?(?:1[5-9]|20)\d\d)|\s(?=[“\"])", body, maxsplit=1)[0]
        e["lead"] = lead[:160]
        _ = init_first
    e["names"] = names
    ys = [(a, b or "") for a, b in YEAR_IN.findall(body)]
    e["years"] = set(ys)
    early = first_year and first_year.start() < 200 and (first_year.start() <= len(head) + 2)
    e["main"] = ys[0] if ys and (early or len(ys) == 1) else (ys[-1] if ys else None)
    after = body[first_year.end():] if early and first_year.start() < 120 else body[len(e.get("lead", "")) if not m else 0:]
    e["title"] = sig(toks(after))[:60]
    e["all"] = sig(toks(body))[:120]
    return e


def bibliography(pages, sections):
    entries = []
    for si, sec in enumerate(sections):
        prev, header = None, ""
        for page, rows, kind in split_entries(sec, pages):
            text = join_text(rows)
            if kind == "head" and not YEAR_IN.search(text):
                header = text
                continue
            if kind == "head":                               # author and first year share a line
                m = YEAR_IN.search(text)
                header = text[:m.start()].strip()
            if kind == "year":
                if not header:
                    continue
                text = header.rstrip(" .,") + ". " + text
            if len(text) < 18:
                continue
            first = [r for r in rows if r.y0 >= rows[0].y0 - 2 and r.x0 < rows[0].x1 + 40] or rows[:1]   # leave out lines carried to a new column
            e = parse_entry(text, page, box(first, pages[page]), prev)
            if not e["s"] or not (e["years"] or re.search(r"forthcoming|in press|n\.d\.|im Druck", text, re.I) or author_like(text)):
                continue
            e["sec"] = si
            entries.append(e)
            prev = e
    return entries


# ------------------------------------------------------------------ notes
START = re.compile(r"^[^\w(\[/]?(\d{1,3})[.):–-]?$")              # "12", "12.", "12)" – not "(12)", which numbers examples
JOINED = re.compile(r"^(.*?[^\W\d_][.,;:!?]?[”\"’'»)\]]{0,2}[.,;:]?)(\d{1,3})$")
SHORT = re.compile(r"^\W*(?:\w{1,2}|vol|bd|nos?|nr|pp?|figs?|cf|vgl|pl|sec|ch|chap|col|ps|gen|ex|lev|num|deut|josh|isa|jer|ezek|hos|abb|tab|taf|kap|art)\W*$", re.I)


def note_starts(rows, body):
    """Rows that begin a footnote: a small or raised number, then text."""
    found = []
    for k, r in enumerate(rows):
        if r.skip or not r.words:
            continue
        m = START.match(r.words[0][4])
        if not m or len(r.words) < 2 or not int(m.group(1)) or r.words[1][4][0] == "/":
            continue
        if 0 in r.sup or r.h < 0.95 * body:
            found.append((k, int(m.group(1)), 0 in r.sup))
    best = []                                        # longest run of rising numbers
    for i in range(len(found)):
        run = [found[i]]
        for f in found[i + 1:]:
            if 0 < f[1] - run[-1][1] <= 2:
                run.append(f)
        if len(run) > len(best):
            best = run
    if len(best) == 1 and not best[0][2]:
        r = rows[best[0][0]]
        if any(q.y0 > r.y0 and q.h >= 0.97 * body and len(q.text) > 40 for q in rows if not q.skip):
            return []
    return best


def markers(p):
    """Raised numbers in the text: (row, word, number, is it stuck to the word before it)."""
    out = []
    for k, r in enumerate(p["rows"]):
        for i in r.sup:
            n = int(re.search(r"\d+", r.words[i][4]).group())
            if n and (i or len(r.words) == 1):
                out.append((k, i, n, False))
        for i, w in enumerate(r.words):
            m = None if i in r.sup or r.skip else JOINED.match(w[4])       # 'paper.58'
            if m and int(m.group(2)) and not SHORT.match(m.group(1)) and (re.search(r"\W$", m.group(1)) or len(m.group(1)) > 3):
                out.append((k, i, int(m.group(2)), True))
    return sorted(out)


def chapters_of_notes(pages, j0, k0, until):
    """Endnotes after a "Notes" heading, as one list per chapter (numbers start again at 1)."""
    rows, starts = [], []
    for j in range(j0, min(len(pages), until[0] + 1)):
        for k, r in enumerate(pages[j]["rows"]):
            if (j == j0 and k <= k0) or r.skip:
                continue
            if (j, k) >= until or len(r.text) < 60 and (BIB_HEAD.match(r.text) or re.match(r"^\W*(?:(?:general |subject |author |scripture )*ind(?:ex|exes|ices)|bibliography.*)\W*$", r.text, re.I)):
                break
            m = START.match(r.words[0][4])
            if m and len(r.words) > 1 and int(m.group(1)):
                starts.append((len(rows), int(m.group(1))))
            rows.append((j, k, r))
        else:
            continue
        break
    groups, cur = [], []
    for q, (at, n) in enumerate(starts):
        ahead = [x for _, x in starts[q + 1:q + 9]]
        if cur and cur[-1][1] < n <= cur[-1][1] + 2 and (n == cur[-1][1] + 1 or n + 1 in ahead):
            cur.append((at, n))
        elif n == 1 and (not cur or len(cur) >= 2) and 2 in ahead and (3 in ahead or len(starts) - q < 4):
            if cur:
                groups.append(cur)
            cur = [(at, n)]
    if cur:
        groups.append(cur)
    marks = sorted(at for g in groups for at, _ in g)
    out = []
    for g in groups:
        one = {}
        for at, n in g:
            stop = next((m for m in marks if m > at), len(rows))
            block = [rows[at]]
            for j, k, r in rows[at + 1:stop]:
                if r.h > 1.15 * rows[at][2].h and len(r.text) < 70:       # the next chapter's title
                    break
                block.append((j, k, r))
            one[n] = block
        if len(one) >= 3:
            out.append(one)
    return out


def marker_runs(seq):
    """Split the note numbers met while reading into chapters: 1, 2, 3 … then 1 again."""
    runs = []
    for x in seq:
        n = x[3]
        if runs and runs[-1][-1][3] < n <= runs[-1][-1][3] + 3:
            runs[-1].append(x)
        elif n == 1:
            runs.append([x])
    return [r for r in runs if len(r) >= 3]


def find_notes(pages, body, no_notes):
    notes, links = [], []                            # links: (page, row, word, note index)
    where = {}                                       # (page, row) -> note index
    pending = []
    for j, p in enumerate(pages):
        rows = p["rows"]
        starts = note_starts(rows, body)
        here = {}
        for a, (k, n, _) in enumerate(starts):
            stop = starts[a + 1][0] if a + 1 < len(starts) else len(rows)
            block = [rows[k]]
            for q in range(k + 1, stop):
                r = rows[q]
                if r.skip:
                    continue
                if a + 1 == len(starts) and (r.h > 1.12 * rows[k].h or r.y0 < rows[k].y0 - 2 and r.x0 < rows[k].x1):
                    break
                block.append(r)
                where[(j, q)] = len(notes)
            where[(j, k)] = len(notes)
            text = join_text(block)
            text = re.sub(r"^\W?\d{1,3}[.):–-]?\s+", "", text) if 0 not in rows[k].sup else text
            if len(text) > 2:
                here[n] = len(notes)
                notes.append({"n": n, "t": text[:3000], "p": j + 1, "b": box(block, p), "refs": []})
        for k, i, n, stuck in markers(p) if j not in no_notes else []:
            if (j, k) in where:
                continue
            if n in here:
                links.append((j, k, i, here[n], stuck))
            else:
                pending.append((j, k, i, n, stuck))
        # a number whose note was pushed to the top of the next page
        for item in [x for x in pending if x[0] == j - 1 and x[3] in here and x[3] == min(here) and not x[4]]:
            links.append((item[0], item[1], item[2], here[item[3]], False))
            pending.remove(item)
    # endnotes: a "Notes" heading followed by 1, 2, 3 ...
    ends = []
    for j, p in enumerate(pages):
        for k, r in enumerate(p["rows"]):
            if len(r.text) < 60 and NOTES_HEAD.match(r.text) and not r.skip:
                ends.append((j, k))
    floor = -1
    for h, (j0, k0) in enumerate(ends):
        chapters = chapters_of_notes(pages, j0, k0, ends[h + 1] if h + 1 < len(ends) else (len(pages), 0))
        if not chapters:
            continue
        ids = []
        for one in chapters:
            mine = {}
            for n, block in one.items():
                first = block[0][2]
                text = join_text([r for _, _, r in block])
                text = text if 0 in first.sup else re.sub(r"^\W?\d{1,3}[.):–-]?\s+", "", text)
                mine[n] = len(notes)
                for j, k, _ in block:
                    where[(j, k)] = len(notes)
                same = [r for j, _, r in block if j == block[0][0]]
                notes.append({"n": n, "t": text[:3000], "p": block[0][0] + 1, "b": box(same[:12], pages[block[0][0]]), "refs": []})
            ids.append(mine)
        # pair the chapters of the text with the chapters of the notes, in order, by how many notes each has
        runs = marker_runs([x for x in pending if floor < x[0] <= j0 and (x[0], x[1]) not in where])
        fits = lambda r, c: abs(r[-1][3] - max(c)) <= max(1, 0.04 * max(c)) and len(r) >= 0.5 * len(c)
        best = [[0] * (len(ids) + 1) for _ in range(len(runs) + 1)]
        for a in range(len(runs) - 1, -1, -1):
            for b in range(len(ids) - 1, -1, -1):
                best[a][b] = max(best[a + 1][b], best[a][b + 1], (len(runs[a]) + best[a + 1][b + 1]) if fits(runs[a], ids[b]) else 0)
        a = b = 0
        while a < len(runs) and b < len(ids):
            if fits(runs[a], ids[b]) and best[a][b] == len(runs[a]) + best[a + 1][b + 1]:
                links += [(x[0], x[1], x[2], ids[b][x[3]], x[4]) for x in runs[a] if x[3] in ids[b]]
                a, b = a + 1, b + 1
            elif best[a][b] == best[a + 1][b]:
                a += 1
            else:
                b += 1
        floor = j0
    # a note number has neighbours; a lone one is usually a subscript, a section number or a misread
    seen = {(x[0], notes[x[3]]["n"]) for x in links}
    near = lambda j, n: any((j + d, n + e) in seen for d in (-2, -1, 0, 1, 2) for e in (-1, 1))
    small = {i for i, n in enumerate(notes) if n["n"] == 1}
    links = [x for x in links if near(x[0], notes[x[3]]["n"]) or x[3] in small and not x[4] and notes[x[3]]["p"] == x[0] + 1 and len(notes[x[3]]["t"]) > 12]
    return notes, links, where


# ------------------------------------------------------------------ citations
class Page:
    """All words of a page in reading order, with where each one sits."""

    def __init__(self, p):
        self.w = []
        for k, r in enumerate(p["rows"]):
            if r.skip:
                continue
            for i, w in enumerate(r.words):
                if i not in r.sup:
                    self.w.append((w[4], k, i))
        # close hyphenated line ends for matching ("Levin-" + "son")
        self.t = [w[0] for w in self.w]
        self.span = [1] * len(self.t)
        for n in range(len(self.t) - 1):
            a, b = self.t[n], self.t[n + 1]
            if len(a) > 2 and a.endswith("-") and self.w[n][1] != self.w[n + 1][1] and b[:1].islower():
                self.t[n], self.t[n + 1], self.span[n] = a[:-1] + b, "", 2


def is_name(w):
    b = bare(w)
    return len(b) > 1 and b[:1].isupper() and not any(c.isdigit() for c in b) and b.lower() not in NOT_NAMES and any(c.islower() for c in b[1:]) or \
        (len(b) > 2 and b.isupper() and b.isalpha() and b.lower() not in NOT_NAMES and len(b) > 3)


def names_before(t, i):
    """Walk back from a year: returns [(surname, start index)] left to right, and 'et al.' flag."""
    j, etal, out, joined = i - 1, False, [], False
    while j >= 0:
        while j >= 0 and not t[j]:
            j -= 1
        if j < 0:
            break
        w = t[j]
        b = bare(w).lower()
        if not out and b in ("al", "al.") and j and bare(t[j - 1]).lower() == "et":
            etal, j = True, j - 2
            continue
        if not out and b in ("eds", "ed", "forthcoming") :
            j -= 1
            continue
        if not is_name(w) or (out and re.search(r"[.;:)\]]$", w) and not re.match(r"^\W*\w\.$", w)):
            break
        if out and not joined and not w.endswith(","):
            break
        start, name = j, bare(w)
        while start and bare(t[start - 1]).lower() in PARTICLES and not re.search(r"[,.;)]$", t[start - 1]):
            start -= 1
            name = bare(t[start]) + " " + name
        k = start
        while k and re.match(rf"^\W*(?:[{UP}]\.-?)+$", t[k - 1]):
            k -= 1
        parts = [q for q in re.split(r"[–—/]", name) if len(q) > 1]
        for q in reversed(parts if len(parts) > 1 else [name]):
            out.insert(0, (q, k))
        j = k - 1
        if k and re.search(r"[(\[]", t[k][:1]):
            break
        if j >= 0 and t[j].lower().strip(",") in JOINERS:
            joined, j = True, j - 1
        elif j >= 0 and t[j].endswith(",") and joined and is_name(t[j]):
            pass
        else:
            break
    return out, etal


class Resolver:
    def __init__(self, entries, sections):
        self.e, self.sections = entries, sections
        self.by = defaultdict(list)
        for i, e in enumerate(entries):
            self.by[e["s"]].append(i)
            last = e["s"].split()[-1] if e["s"] else ""
            if last and last != e["s"]:
                self.by[last].append(i)

    def near(self, ids, page):
        """In a volume with a bibliography per chapter, use the chapter's own."""
        if len(self.sections) < 2 or not ids:
            return ids
        ahead = [s for s in sorted({self.e[i]["sec"] for i in ids}) if self.sections[s]["end"] >= page]
        order = [next((k for k, s in enumerate(self.sections) if s["end"] >= page), None)]
        if order[0] in ahead:
            return [i for i in ids if self.e[i]["sec"] == order[0]]
        pick = ahead[0] if ahead else max(self.e[i]["sec"] for i in ids)
        return [i for i in ids if self.e[i]["sec"] == pick]

    def author_date(self, names, etal, year, letter, page):
        first = norm(names[0])
        ids = self.by.get(first) or self.by.get(first.split()[-1]) or []
        scored = []
        for i in dict.fromkeys(ids):
            e = self.e[i]
            if (year, letter) in e["years"]:
                s = 3
            elif letter and (year, "") in e["years"]:
                s = 1.5
            elif not letter and any(y == year for y, _ in e["years"]):
                s = 2.5
            else:
                continue
            main = e["main"] and e["main"][0] == year
            s += 1 if main else -0.8
            others = {n.split()[-1] for n in map(norm, names[1:])}
            if others:
                s += 1 if others <= e["names"] | {w for n in e["names"] for w in n.split()} else -2
            if etal and len(e["names"]) < 3:
                s -= 0.7
            if not others and not etal and re.search(r"(?:,| )(?:and|&|und) ", e["lead"]):
                s -= 0.6                                       # single-author citation, co-written entry
            scored.append((s, i))
        if not scored:
            return []
        top = max(s for s, _ in scored)
        if top < 1.5:
            return []
        return self.near([i for s, i in scored if s >= top - 0.05], page)[:4]

    def short_title(self, surname, words, page, before=None):
        ids = self.by.get(norm(surname)) or []
        want = sig([x for w in words for x in toks(w)])
        want = [w for w in want if not w.isdigit()]
        if not ids or not want:
            return [], 0, False
        best, score, late = [], 0, 9
        numbered = {re.sub(r"\d", "", w): w for w in want if re.fullmatch(r"\d+[a-z]{1,3}", w)}      # "Actes du 8e congrès"
        for i in dict.fromkeys(ids):
            e = self.e[i]
            if before is not None and (e["p"] - 1, e.get("at", 0)) >= before:
                continue
            if any(re.fullmatch(r"\d+[a-z]{1,3}", h) and numbered.get(re.sub(r"\d", "", h), h) != h for h in e["title"]):
                continue
            for hay in (e["title"], e["all"]):
                run = where = 0
                for s in range(len(hay)):
                    n = 0
                    while n < len(want) and s + n < len(hay) and (hay[s + n] == want[n] or len(want[n]) > 5 and hay[s + n].startswith(want[n][:-1])):
                        n += 1
                    if n > run:
                        run, where = n, s
                if run:
                    break
            if run > score or run == score and run and where == 0 < late:      # the start of a title beats words inside one
                best, score, late = [i], run, where
            elif run == score and run and (where == 0) == (late == 0):
                best.append(i)
        ok = score >= min(2, len(want)) and (score >= 2 or len(want[0]) >= 5) and score >= 0.5 * min(len(want), 6)
        return (self.near(best, page)[:3], score, late > 3) if ok else ([], 0, False)


def full_citations(pages, texts, skip):
    """For works without a bibliography: remember each source's first full citation."""
    name = rf"(?:[{UP}][\w’'\-]*\.?[ -]){{1,3}}(?:(?:van|von|de|der|den|ben|la|le) )*[{UP}][\w’'\-]+"
    start = re.compile(rf"(?:^|(?<=[.;:,(—–\]]) |(?<=\bsee )|(?<=\bSee )|(?<=\bcf\. )|(?<=\bCf\. )|(?<=\balso )|(?<=\bby )|(?<=\bin )|(?<=\band ))({name}(?:, {name})*(?:,? and {name})?), (?=[“\"‘{UP}])")
    paren = re.compile(r"\(([^()]{0,140}?\b((?:1[6-9]|20)\d\d))\)(?:: ?[\d–-]+(?:[–-]\d+)?)?")
    inits = rf"(?:[{UP}][a-z]?\.[ -]?){{1,3}}"                    # Schmitt, H.-C., Elisa. ..., Gütersloh 1972
    person = rf"(?:(?:van|von|de|der|den|ten|VAN|VON|DE) )?[{UP}][\w’'\-]+, {inits}"
    euro = re.compile(rf"(?:^|(?<=[.;:,(–—]) |(?<=\b[Ss]ee )|(?<=\b[Cc]f\. )|(?<=\b[Vv]gl\. )|(?<=\band )|(?<=\bund )|(?<=\bby ))"
                      rf"({person}(?: ?(?:/|–|&|and|und) ?{person})*),? ?(?=[“\"‘„»«{UP}])([^;]{{8,280}}?[ ,(]((?:1[6-9]|20)\d\d))(?![\d–-])(?:, \d+(?:[–-]\d+)?)?")
    plain = re.compile(rf"(?:^|(?<=[.;:,(–—]) |(?<=\b[Ss]ee )|(?<=\b[Cc]f\. )|(?<=\b[Vv]gl\. )|(?<=\band )|(?<=\bund )|(?<=\bby ))"
                       rf"((?:{inits} ?(?:(?:van|von|de|der|den|ten) )*[{UP}][\w’'\-]+(?:, | ?[/–&] ?| and | und )?){{1,3}})(?<=, )(?=[“\"‘„»«{UP}])([^;()]{{8,220}}?[ ,]((?:1[6-9]|20)\d\d))(?![\d–-])(?:, \d+(?:[–-]\d+)?)?")
    out = []

    def keep(j, pt, at, start, end, text, sur, people, year, lead, title):
        words = [w for w in sig(toks(title)) if not w.isdigit()]
        if len(words) < 2 or re.match(r"^\W*[\w.]+: ", title):          # "Weilerswist, 2012" or "Mich.: Zondervan": a place, not a title
            return
        word = next((n for a, n in reversed(at) if a <= start + 1), 0)
        until = next((n for a, n in reversed(at) if a < end), word)
        ks = list(dict.fromkeys(pt.w[n][1] for n in range(word, until + 1)))
        out.append({"t": text[:900], "p": j + 1, "b": box([pages[j]["rows"][k] for k in ks], pages[j]), "s": sur, "from": word, "at": until,
                    "names": {norm(bare(w)) for w in people.split() if len(bare(w)) > 2}, "years": {(year, "")}, "main": (year, ""),
                    "lead": lead, "title": sig(toks(title))[:60], "all": [], "sec": 0, "first": True})

    for j, pt in enumerate(texts):
        if j in skip or pt is None:
            continue
        s, at = "", []
        for n, w in enumerate(pt.t):
            if w:
                at.append((len(s), n))
                s += w + " "
        for m in paren.finditer(s):
            ctx = s[max(0, m.start() - 340):m.start()]
            c = [x for x in start.finditer(ctx)]
            c = [x for x in c if len(ctx) - x.end() >= 8]
            if not c:
                continue
            x = c[-1]
            for q in reversed(c[:-1]):                         # keep stepping back inside one citation
                between = ctx[q.end():x.start()]
                quoted = between.count("“") > between.count("”") or between.count('"') % 2
                if quoted and ";" not in between and not re.search(r"\([^()]*(?:1[6-9]|20)\d\d\)", between):
                    x = q
            off = max(0, m.start() - 340) + x.start()
            more = re.search(rf"(?:{name}(?:, {name})*,? (?:and|&) |(?:[{UP}]\. ?){{1,3}})$", s[max(0, off - 120):off])
            if more:                                           # a co-author or initials just before
                off -= len(more.group(0))
            done = list(paren.finditer(s, off, m.start()))
            if done:                                           # another citation ends first …
                again = re.search(r"[;.,)\]] (?:and |see also |cf\. )?(?:idem|ders\.|eadem|dies\.|id\.),? (?=[“\"‘A-ZÀ-Þ])", s[done[-1].end() - 1:m.start()], re.I)
                if not again or ";" in s[done[-1].end() - 1 + again.end():m.start()].split("(")[0]:
                    continue                                   # … and this one's author wasn't recognised
                off = done[-1].end() - 1 + again.end()         # "; idem, Title (…)": same author, next work
                who = re.split(r",? and |, ", x.group(1))[0]
                keep(j, pt, at, off, m.end(), who + ", " + s[off:m.end()].strip(" ,;:"), norm(who.split()[-1]), who, m.group(2), who, s[off:m.end()])
                continue
            if ";" in s[off:m.start()]:                        # ran into the next reference
                continue
            text = s[off:m.end()].strip(" ,;:")
            people = re.split(r",? and |, ", x.group(1))
            if people[0].split()[0].lower() in NOT_NAMES | STOP:
                continue
            keep(j, pt, at, off, m.end(), text, norm(people[0].split()[-1]), x.group(1), m.group(2), x.group(1), ctx[x.end():] + " " + m.group(1))
        for m in euro.finditer(s):
            sur = norm(m.group(1).split(",")[0])
            keep(j, pt, at, m.start(), m.end(), m.group(0).strip(" ,;:"), sur.split()[-1], m.group(1), m.group(3), m.group(1), m.group(2))
        for m in plain.finditer(s):                            # J. Assmann, Das kulturelle Gedächtnis, München 1992
            who = m.group(1).rstrip(", ")
            first = re.split(r",| ?[/–&] ?| and | und ", who)[0]
            keep(j, pt, at, m.start(), m.end(), m.group(0).strip(" ,;:"), norm(first.split()[-1]), who, m.group(3), who, m.group(2))
    out.sort(key=lambda e: (e["p"], e["at"]))
    return out


def index_pages(pages, bib_pages):
    """Back-of-book index pages: most lines end in page numbers."""
    out = set()
    for j in range(len(pages) // 2, len(pages)):
        rows = [r for r in pages[j]["rows"] if not r.skip]
        ends = sum(1 for r in rows if re.search(r"[^\d\W]\W{0,3} \d{1,3}(?:[–-]\d{1,3})?(?:n\d*)?(?:, ?\d{1,3}(?:[–-]\d{1,3})?(?:n\d*)?)*,?$", r.text))
        if j not in bib_pages and len(rows) >= 12 and ends >= 0.4 * len(rows):
            out.add(j)
    return out


DOI = re.compile(r"\b10\.\d{4,9}/[^\s\"<>“”]+")


def own_doi(pages):
    """The DOI printed on the PDF's own first page, if there is exactly one."""
    for p in pages[:2]:
        found = {re.sub(r"[.,;:)\]]+$", "", m).lower(): m for m in DOI.findall(" ".join(r.text for r in p["rows"]))}
        if len(found) == 1:
            return re.sub(r"[.,;:)\]]+$", "", next(iter(found.values())))
        if found:
            return ""
    return ""


def analyse(path):
    pages = read_pages(path)
    empty = {"v": VERSION, "entries": [], "match": [], "notes": [], "pages": {}, "shape": {}, "stats": {}}
    if not pages:
        return empty
    weights = Counter()
    for p in pages:
        for r in p["rows"]:
            weights[round(r.h, 1)] += len(r.text)
    if not weights:
        return empty
    body = weights.most_common(1)[0][0]
    sections = find_sections(pages)
    entries = bibliography(pages, sections)
    counts = Counter(e["sec"] for e in entries)
    entries = [e for e in entries if counts[e["sec"]] >= 3]
    bib_rows = {(j, id(r)) for s in sections for j, rows in s["parts"] for r in rows} if entries else set()
    bib_pages = {j for j in range(len(pages)) if pages[j]["rows"] and
                 sum(1 for r in pages[j]["rows"] if (j, id(r)) in bib_rows) > 0.8 * len(pages[j]["rows"])}
    index = index_pages(pages, bib_pages)
    notes, note_links, note_rows = find_notes(pages, body, bib_pages | index)
    texts = [Page(p) for p in pages]
    res = Resolver(entries, sections)
    firsts = full_citations(pages, texts, bib_pages)
    fres = Resolver(firsts, [])
    own = defaultdict(list)
    for e in firsts:
        own[e["p"] - 1].append((e["from"], e["at"]))
    base = len(entries)

    def rects(j, a, b):
        """Boxes (as fractions of the page) around words a..b, one per line."""
        pt, p, byrow = texts[j], pages[j], {}
        for n in range(a, min(b + pt.span[b], len(pt.w)) if b < len(pt.span) else b + 1):
            _, k, i = pt.w[n]
            w = p["rows"][k].words[i]
            q = byrow.get(k)
            byrow[k] = (min(q[0], w[0]), min(q[1], w[1]), max(q[2], w[2]), max(q[3], w[3])) if q else w[:4]
        return [[round(x0 / p["w"], 4), round(y0 / p["h"], 4), round((x1 - x0) / p["w"], 4), round((y1 - y0) / p["h"], 4)] for x0, y0, x1, y1 in byrow.values()]

    peeks = defaultdict(list)
    seen_years = missed = 0
    used = set()
    for j, pt in enumerate(texts):
        if j in bib_pages or j in index:
            continue
        t, taken, last = pt.t, set(), None
        for i, w in enumerate(t):
            m = YEAR_AT.match(w) if w else None
            if not m or (bib_rows and (j, id(pages[j]["rows"][pt.w[i][1]])) in bib_rows):
                continue
            year, letters = m.group(1), [m.group(2) or ""] + ([m.group(3)] if m.group(3) else [])
            names, etal = names_before(t, i)
            hit, start = [], i
            if names and entries:
                seen_years += 1
                for drop in range(len(names)):
                    trial = [n for n, _ in names[drop:]]
                    for l in letters:
                        hit += [x for x in res.author_date(trial, etal, year, l, j) if x not in hit]
                    if hit:
                        start = names[drop][1]
                        last = (trial, etal, i)
                        break
                if not hit:
                    missed += 1
                    last = None
            elif last and entries and i - last[2] <= 9 and all(re.match(r"^[\W\d]*(?:and|n|nn|p|pp|esp|with|fig|figs|ff?|[a-h])?\W*$", x) or YEAR_AT.match(x) for x in t[last[2]:i]):
                for l in letters:                             # "(Smith 1998, 2008)"
                    hit += [x for x in res.author_date(last[0], last[1], year, l, j) if x not in hit]
                if hit:
                    last = (last[0], last[1], i)
            if hit:
                peeks[j].append({"k": "ref", "r": rects(j, start, i), "i": hit, "_": (start, i)})
                taken.update(range(start, i + 1))
                used.update(hit)
        # short titles: "Levine, Presence of the Lord, 45"
        for i, w in enumerate(t):
            if not w or i in taken or not w.endswith(",") or not is_name(w) or (bib_rows and (j, id(pages[j]["rows"][pt.w[i][1]])) in bib_rows):
                continue
            sur = bare(w)
            key = norm(sur)
            if key not in res.by and key not in fres.by:
                continue
            words, stop, ended = [], i, False
            for q in range(i + 1, min(i + 13, len(t))):
                x = t[q]
                if not x:
                    continue
                quoted = words and re.match(r"^[“\"‘‚„«»]", words[0]) and not any(re.search(r"[”\"’“‘»«],?$", z) for z in words[1:])
                if re.match(r"^\W*\d", x) and words and not (quoted and re.search(r"[”\"’“‘»«],?$|^\d+$", x)):
                    ended = True
                    break
                if q in taken or re.match(r"^\W*[(;]", x):
                    break
                words.append(x)
                stop = q
                if re.search(r"[”\"’“‘»«],?$|,[”\"’“‘]$|[,;]$", x) and len(words) >= 1:
                    nxt = next((t[z] for z in range(q + 1, min(q + 3, len(t))) if t[z]), "")
                    if re.match(r"^\W*(?:\d|n\.|pp?\.|esp|[ivxlc]+\W*$)", nxt) or re.search(r"[”\"“‘»«],?$", x):
                        ended = True
                        break
            if not words or not ended:
                continue
            title_like = bare(words[0])[:1].isupper() or re.match(r"^[“\"‘‚„«»]", words[0]) or bare(words[0]).lower() in ("der", "die", "das", "la", "le", "les", "el")
            if not title_like:
                continue
            ids, sc, loose = res.short_title(sur, words, j)
            shift = 0
            if not ids and any(x <= i <= y for x, y in own[j]):       # this is itself a full citation
                continue
            if not ids:
                ids, sc, loose = fres.short_title(sur, words, j, before=(j, i))
                ids = ids[-1:]
                shift = base
            if ids:
                peeks[j].append({"k": "ref", "r": rects(j, i, stop), "i": [x + shift for x in ids], "_": (i, stop), **({"q": 1} if loose else {})})
                taken.update(range(i, stop + 1))
                used.update(x + shift for x in ids)
        # tell each note which sources it mentions
        for k in peeks[j]:
            a = pt.w[k["_"][0]][1]
            n = note_rows.get((j, a))
            if n is not None:
                notes[n]["refs"] += [x for x in k["i"] if x not in notes[n]["refs"]]
    for j, k, i, n, stuck in note_links:
        p, w = pages[j], pages[j]["rows"][k].words[i]
        if stuck:                                              # 'paper.58': only the digits at the end
            share = 0.7 * len(str(notes[n]["n"])) / (len(w[4]) - 0.3 * len(str(notes[n]["n"])))
            w = (w[2] - share * (w[2] - w[0]), w[1], w[2], w[1] + 0.62 * (w[3] - w[1]), w[4])
        peeks[j].append({"k": "note", "r": [[round(w[0] / p["w"], 4), round(w[1] / p["h"], 4), round((w[2] - w[0]) / p["w"], 4), round((w[3] - w[1]) / p["h"], 4)]], "i": n})
    everything = entries + firsts
    slim = [{"t": e["t"], "p": e["p"], "b": e["b"], "a": len(e["lead"]) if e["t"].startswith(e["lead"]) else 0, "s": e["s"], "yr": e["main"][0] if e["main"] else "", **({"first": 1} if e.get("first") else {})} if (i < base or i in used) else None for i, e in enumerate(everything)]
    matchers = [{"s": e["s"], "w": (e["all"] or e["title"])[:60]} if slim[i] else None for i, e in enumerate(everything)]
    linked = {x[3] for x in note_links}
    return {
        "v": VERSION, "entries": slim, "match": matchers,
        "notes": [n if i in linked else None for i, n in enumerate(notes)],
        "pages": {str(j + 1): [{k: v for k, v in x.items() if k != "_"} for x in ps] for j, ps in peeks.items() if ps},
        "shape": {str(j + 1): round(pages[j]["w"] / pages[j]["h"], 4) for j, ps in peeks.items() if ps},
        "doi": own_doi(pages),
        "stats": {"pages": len(pages), "bib": [[s["start"] + 1, s["end"] + 1] for s in sections] if entries else [], "entries": base,
                  "cites": sum(1 for ps in peeks.values() for x in ps if x["k"] == "ref"), "unmatched": missed, "looked": seen_years, "notelinks": len(note_links)},
    }


# ------------------------------------------------------------------ cache + library links
BUSY = threading.Lock()                       # one PDF at a time
wanted = ""                                   # the PDF opened last: older requests give way to it


class Superseded(Exception):
    pass


def _cache(folder):
    con = sqlite3.connect(os.path.join(folder, "refs.db"), timeout=30)
    con.execute("CREATE TABLE IF NOT EXISTS refs(path TEXT PRIMARY KEY, stamp TEXT, data BLOB)")
    return con


def for_file(path, folder):
    global wanted
    wanted = path
    st = os.stat(path)
    stamp = "%d-%d-%.0f" % (VERSION, st.st_size, st.st_mtime)
    con = _cache(folder)
    try:
        row = con.execute("SELECT data FROM refs WHERE path=? AND stamp=?", (path, stamp)).fetchone()
        if row:
            return json.loads(zlib.decompress(row[0]))
        with BUSY:
            if wanted != path:
                raise Superseded()
            try:
                out = subprocess.run(system.quietly([sys.executable, os.path.abspath(__file__), path], 5), capture_output=True, timeout=120)
                if out.returncode:
                    raise RuntimeError(out.stderr.decode("utf-8", "replace")[-400:])
                data = json.loads(out.stdout)
            except subprocess.TimeoutExpired:                  # remember it, so it isn't tried on every opening
                data = {"v": VERSION, "entries": [], "match": [], "notes": [], "pages": {}, "shape": {}, "stats": {}, "doi": ""}
        con.execute("INSERT OR REPLACE INTO refs VALUES(?,?,?)", (path, stamp, zlib.compress(json.dumps(data, ensure_ascii=False).encode())))
        con.commit()
        return data
    finally:
        con.close()


def link_library(data, docs, own_id):
    """Mark entries for works that are also PDFs in the reader's own library."""
    by = defaultdict(list)
    for d in docs:
        title = sig(toks(d["title"].split(" — ")[0]))
        if not title or len(title) == 1 and len(title[0]) < 9:
            continue
        for w in set(toks(d["author"])):
            if len(w) > 2:
                by[w].append((title, d["id"]))
    for e, m in zip(data["entries"], data.get("match") or []):
        if not e or not m:
            continue
        hay = m["w"]
        best = None
        for title, did in by.get(m["s"].split()[-1] if m["s"] else "", []):
            need = title[:7]
            if did != own_id and any(hay[s:s + len(need)] == need for s in range(len(hay) - len(need) + 1)):
                if best is None or len(need) > best[0]:
                    best = (len(need), did)
        if best:
            e["lib"] = best[1]
    data.pop("match", None)
    return data


if __name__ == "__main__":
    sys.stdout.buffer.write(json.dumps(analyse(sys.argv[1]), ensure_ascii=False).encode("utf-8", "replace"))
