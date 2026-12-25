"""Copies new PDFs from the inbox folder into the library under a readable name.

Names look like  "Title - Author - Year - Journal 69, pp. 1-18.pdf".
The original is never changed, moved or deleted, and nothing in the library is
ever overwritten. A PDF is handled once: if its copy is later renamed or thrown
away, it does not come back. When title and author can't be read with
confidence, the copy keeps its original name instead of getting a guess.
"""
import hashlib
import html
import json
import os
import re
import shutil
import sqlite3
import subprocess
import threading
import time
import unicodedata

import system
from indexer import EXTRA_PATH

PDFTOHTML = shutil.which("pdftohtml", path=EXTRA_PATH)
PDFTOTEXT = shutil.which("pdftotext", path=EXTRA_PATH)
PDFINFO = shutil.which("pdfinfo", path=EXTRA_PATH)
LOCK = threading.Lock()
PARTICLES = {"van", "von", "de", "der", "den", "del", "della", "di", "da", "du", "la", "le", "ter", "ten", "zu", "zur", "al", "el", "dos", "st.", "st"}
NOT_NAMES = re.compile(r"\b(universit\w*|systems?|finance|management|governance|college|school|seminary|faculty|fak[üu]lt\w*|[üu]yesi|department|institut\w*|press|editors?|author|paper|genre|attestation|contents|introduction|abstract|journal|studies|theology|society|academy|museum|review|edition|volume|chapter|bible|testament|israel|hebrew|house|street|avenue|austin|chicago|london|oxford|cambridge|jerusalem|berlin|leiden|paris|new york|bibliography|monographs|and others|unknown|admin|user)\b", re.I)
VAGUE = re.compile(r"^\W*(foreword|preface|contents|table of contents|introduction|conclusion|index|bibliography|acknowledge?ments|front ?matter|title page|presidential address\b.*|chapter \w+|of .*|and .*|.*\b(by|the|of|and)|.*\bsociety of america\b.*|journal of .*|.*\bmuseum publications|studi di .*|.*\bmonographs?|book review on .*|president of .*)\W*$", re.I)
LABELS = re.compile(r"^\W*(short notes?|notes?|articles?|research article|original article|review article|book reviews?|reviews?|m[ée]thodes et d[ée]bats|critical notes?|abstract|brill\.com/\w+|open access)\W*$", re.I)
HEADER = re.compile(r"^(?P<j>[^\d()]{3,110}?),?\s+(?:vol\.?\s*)?(?:(?P<v>\d{1,3}(?:[./]\d{1,2}|\(\d{1,2}\))?)\s*)?\((?:[A-Za-z]+\s+)?(?P<y>(?:19|20)\d\d)\),?:?\s*(?:pp?\.\s*)?(?P<a>\d{1,4})(?:\s*[-–—]\s*(?P<b>\d{1,4}))?\W*$")


def run(cmd):
    try:
        return subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=60).stdout.replace(b"\r\n", b"\n").decode("utf-8", "replace")
    except Exception:
        return ""


def letters(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s.lower()) if c.isalnum())


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for part in iter(lambda: f.read(1 << 20), b""):
            h.update(part)
    return h.hexdigest()


# ------------------------------------------------------------------ reading the first page
def first_page(path):
    """Lines of page 1 as {text, size, bold, italic, top, left}, top to bottom."""
    out = run([PDFTOHTML, "-xml", "-i", "-stdout", "-f", "1", "-l", "1", path])
    fonts = {m[0]: int(m[1]) for m in re.findall(r'<fontspec id="(\d+)" size="(-?\d+)"', out)}
    height = int((re.search(r'<page [^>]*height="(\d+)"', out) or [0, 1000])[1])
    bits = []
    for top, left, width, h, font, body in re.findall(r'<text top="(-?\d+)" left="(-?\d+)" width="(-?\d+)" height="(-?\d+)" font="(\d+)">(.*?)</text>', out, re.S):
        text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", body)))
        if text.strip():
            bits.append({"text": text, "size": fonts.get(font, 0), "bold": "<b>" in body, "italic": "<i>" in body and not re.search(r"[^\W\d_]{2}", re.sub(r"<[^>]+>", "", re.sub(r"<i>.*?</i>", "", body, flags=re.S))), "top": int(top), "left": int(left), "right": int(left) + int(width), "h": int(h)})
    rows = []
    for b in sorted(bits, key=lambda b: (b["top"], b["left"])):
        r = next((r for r in reversed(rows[-4:]) if abs(r["top"] + r["h"] / 2 - b["top"] - b["h"] / 2) < 0.35 * max(r["h"], b["h"]) and -3 <= b["left"] - r["right"] < 40), None)
        if r:
            r["text"] += ("" if b["left"] - r["right"] < 3 or r["text"].endswith(" ") else " ") + b["text"]
            r["size"], r["right"] = max(r["size"], b["size"]), max(r["right"], b["right"])
            r["bold"], r["italic"] = r["bold"] or b["bold"], r["italic"] and b["italic"]
        else:
            rows.append(dict(b))
    for r in rows:
        r["text"] = r["text"].strip()
    return rows, height


def join(lines):
    out = ""
    for t in lines:
        out = out[:-1] + t if re.search(r"[a-zäöüß]-$", out) and t[:1].islower() else (out + " " + t).strip()
    return out


def surname(name):
    name = re.sub(r"[\d*†‡§¹²³⁴⁵]+", "", name).strip(" ,.;")
    name = re.sub(r",?\s+(jr|sr|ii|iii|iv|ph\.?d|m\.?a)\.?$", "", name, flags=re.I)
    name = re.sub(r"\s+([ʾʿ’'])", r"\1", name)
    words = name.split()
    if NOT_NAMES.search(name) or not 2 <= len(words) <= 6 or any(re.search(r"\d|@", w) for w in words):
        return ""
    if words[0] in ("A", "An", "The", "On", "In") or any(w in ("of", "in", "on", "the", "a", "an", "for", "to", "as", "from", "with", "between", "into", "its", "their", "or") for w in words[1:]):
        return ""                                          # a phrase, not a person
    k = len(words) - 1
    while k > 1 and words[k - 1].lower() in PARTICLES:
        k -= 1
    last = " ".join(words[k:])
    if last.isupper() and len(last) > 2:
        last = last.title()
    return last if last[:1].isalpha() and words[0][:1].isupper() else ""


def people(lines):
    out = []
    for t in lines:
        t = re.sub(r"\|?\s*\bo(?:rc|cr)id.*$|,?\s*(?:Ph\.?\s?D|Th\.?D)\b\.?|\s+[–—-]\s+.*$", "", t, flags=re.I)
        for part in re.split(r"\s*(?:,|;|\band\b|\bund\b|\bet\b|&|\|)\s*", t):
            if part.strip():
                s = surname(part)
                if not s:
                    return []
                if s not in out:
                    out.append(s)
    return out


def by_line(names):
    if len(names) > 3:
        return names[0] + " et al."
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1] if names else ""


def journal(rows, height):
    """The running head: journal, volume, year and pages."""
    tops = [r for r in rows if r["top"] < 0.2 * height]
    for i, r in enumerate(tops):
        for t in (r["text"], (tops[i - 1]["text"] + " " + r["text"]) if i else ""):
            m = HEADER.match(t)
            if m and m["j"][0].isupper() and not re.search(r"https?:|doi", t, re.I):
                name = m["j"].strip(" ,|")
                return {"name": name.title() if name.isupper() or name.islower() else name, "v": (m["v"] or "").replace("/", "."), "y": m["y"], "a": int(m["a"]), "b": int(m["b"] or 0), "row": r}
    return None


ORCID = re.compile(r"\bO(?:RC|CR)ID\b", re.I)             # authors have one; a subtitle doesn't
RTL = re.compile(r"[\u0590-\u08ff\ufb1d-\ufdff]")
plain = lambda t: re.sub(r"\d", "", letters(RTL.sub("", t)))


def whole_hebrew(s):
    """Pointed Hebrew can come out with a gap after every vowel sign: put the words back together."""
    s = re.sub(r"(?<=[\u05d0-\u05ea\u05b0-\u05c7]) (?=[\u05b0-\u05bd\u05bf\u05c1\u05c2\u05c7]+(?: |$))", "", s)       # a sign standing alone belongs to the letter before it
    s = re.sub(r"(?<=[\u05b1-\u05b6\u05b9-\u05bb]) (?=[\u05d0-\u05ea])", "", s)                                     # and no word ends in these vowels without a letter after them
    def mend(m):
        run = m.group()
        return re.sub(r"(?<=[\u05b0-\u05bc\u05c1\u05c2\u05c7]) (?=[\u05d0-\u05ea])", "", run) if any(len(re.findall(r"[\u05d0-\u05ea]", w)) == 1 for w in run.split()) else run
    return re.sub(r"[\u05d0-\u05ea][\u0591-\u05ea ]*[\u05d0-\u05ea\u05b0-\u05c7]", mend, s)


def proper(text, page):
    """The same words as pdftotext reads them, which gets Hebrew and verse numbers right. '' if not found."""
    want, lines = plain(text), [l.strip() for l in page.splitlines() if l.strip()]
    for i in range(len(lines)):
        got = ""
        for k in range(i, min(i + 8, len(lines))):
            got = join([got, lines[k]]) if got else lines[k]
            have = plain(got)
            if have == want:
                if k + 1 < len(lines) and RTL.search(text) and not RTL.search(got) and not plain(lines[k + 1]) and RTL.search(lines[k + 1]):
                    got += " " + lines[k + 1]
                return re.sub(r"\s+", " ", re.sub(r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069]", " ", got)).strip()
            if not want.startswith(have):
                break
    return ""


def cover_sheet(text):
    """JSTOR and Taylor & Francis put a page of details in front."""
    flat = re.sub(r"\s+", " ", text)
    m = re.search(r"^\s*(?:JSTOR\s+)?(.{4,300}?)\s+(?:Author|Editor|Reviewed Work)\(s\):\s*(.{3,160}?)\s+(?:Review by:.*?)?Source:\s*(.{3,140}?),?\s+Vol\.\s*(\d+)(?:,\s*No\.\s*([\d/]+))?[^()]{0,40}\((?:[^()]*?)((?:18|19|20)\d\d)\),?\s*pp?\.\s*(\d+)(?:\s*[-–]\s*(\d+))?", flat)
    if m and "Reviewed Work" not in flat[:600]:
        who = people([re.sub(r"\s+Review by.*$", "", m.group(2))])
        a, b = m.group(7), m.group(8)
        if not b and len(a) in (6, 8):                    # the dash was lost: 757771
            a, b = a[:len(a) // 2], a[len(a) // 2:]
        if who:
            return {"title": m.group(1), "author": by_line(who), "year": m.group(6), "where": "%s %s%s, pp. %s%s" % (re.sub(r"\s*,\s*(?:[A-Z][a-z.]{2,9}(?:\s*[-–/]\s*[A-Z][a-z.]{2,9})?,?\s*)?(?:(?:18|19|20)\d\d)?$", "", m.group(3)), m.group(4), "." + m.group(5) if m.group(5) else "", a, "-" + b if b else "")}
    m = re.search(r"To cite this article:\s*(.{3,160}?)\s*\(((?:19|20)\d\d)\):?\s*(.{6,300}?),\s*([A-Z][^,]{3,90}(?:, [A-Z][^,\d]{3,60}){0,2}),\s*(\d+)\s*:\s*([\d-]+),\s*(\d+)\s*[-–]\s*(\d+)", flat)
    if m:
        who = people([m.group(1)])
        if who:
            return {"title": m.group(3), "author": by_line(who), "year": m.group(2), "where": "%s %s.%s, pp. %s-%s" % m.group(4, 5, 6, 7, 8)}
    return None


def details(path):
    return facts(run([PDFINFO, path]))


def facts(out):
    d = {}
    for k in ("Title", "Author", "Pages"):
        m = re.search(r"^%s:[ \t]*(.*)$" % k, out, re.M)
        d[k] = m.group(1).strip() if m else ""
    d["Pages"] = int(d["Pages"] or 0)
    return d


NAME = r"(?:[A-ZÀ-Þ][\w.’'-]*\s+|(?:%s)\s+){1,5}[A-ZÀ-Þ][\w’'-]+" % "|".join(sorted(PARTICLES))
MORE = r"(?:\s*(?:,\s+and|,|and|&)\s+[A-ZÀ-Þ][^,:]{4,40}?)*"
REVIEWED = [                                              # Name(s) (eds.), Title (Place: Press, 2019)   and   Name(s), eds. Title. Series. Place: Press, 2019.
    re.compile(r"^(?P<who>%s(?:\s*\(eds?\.\))?(?:\s*(?:,\s+and|,|and|&)\s+[A-ZÀ-Þ][^,:]{4,40}?(?:\s*\(eds?\.\))?)*),\s+(?P<title>[A-ZÀ-Þ“‘].{8,220}?)\s*(?:\([^()]*(?:\([^()]*\)[^()]*)*(?:19|20)\d\d[^()]*\))" % NAME),
    re.compile(r"^(?P<who>%s%s(?:,\s*eds?\.|(?<!\b[A-Z])\.|,))\s+(?P<title>(?![^.]{0,60}\beds?\.)[A-ZÀ-Þ“‘][^.]{8,220}?)(?:\.\s+(?:[^:]{2,120}?[.\d]\s+)?[A-ZÀ-Þ][^:]{2,50}:\s+[A-ZÀ-Þ][^:]{2,60},\s+(?:19|20)\d\d\.\s|\s\([^()]*(?:19|20)\d\d\))" % (NAME, MORE)),
]


def review(rows, j, info):
    """One review out of a journal's review section: name it after the reviewed book."""
    lines = [r["text"] for r in rows]
    found = None
    for i in range(len(lines)):
        whole = join(lines[i:i + 7])
        for style in REVIEWED:
            m = style.match(whole)
            if m and len(m["who"]) < 140:
                bare = re.sub(r"\s*\(eds?\.\)|,?\s*\beds?\.$|[.,]$", "", m["who"])
                who = people([bare])
                if who and not NOT_NAMES.search(bare) and not (found and found[1] == m["title"]):      # a line further down would lose the first editors
                    found = (who, m["title"], bool(re.search(r"\beds?\.", m["who"])))
                break
    if not found:
        return None
    who, title, ed = found
    return {"title": "Book Review of " + title.strip(" ,"), "author": by_line(who) + ((" (eds.)" if len(who) > 1 else " (ed.)") if ed else "")}


def mended(rows, page):
    """Some fonts lose digits in one reading (2018 comes out as ?0?8). The other reading has them."""
    lines = [re.sub(r"\s+", " ", l).strip() for l in page.splitlines()]
    for r in rows:
        if "\ufffd" in r["text"]:
            want = re.compile("".join("." if c == "\ufffd" else r"\s?" if c == " " else "[-–—]" if c in "-–—" else re.escape(c) for c in r["text"]))
            r["text"] = next((l for l in lines if want.fullmatch(l)), r["text"])
    return rows


def gather(path):
    rows, height = first_page(path)
    text = run([PDFTOTEXT, "-f", "1", "-l", "9", path, "-"])[:60000]
    return {"rows": mended(rows, text.split("\f")[0]), "height": height, "info": details(path), "text": text, "file": os.path.basename(path)}


def describe(path):
    """{title, author, year, where} read from the PDF itself, or None when it isn't certain enough."""
    return judge(gather(path))


def judge(g):
    for read in (from_page, from_clues):
        d = read(g)
        if d and d["author"] and not VAGUE.match(d["title"]) and not HEADER.match(d["title"]) and not re.match(r"^\W*(announcements?|errat(?:um|a)|corrigend(?:um|a)|books received|editorial|obituary|back matter|index)\W*$", d["title"], re.I) and "\ufffd" not in "".join(d.values()) and not re.search(r"\bISBN\b|\$|https?:", d["title"]):
            return d
    return None


def from_page(g):
    """Journal articles: the running head and the type sizes say it all."""
    rows, height, info, page = g["rows"], g["height"], g["info"], g["text"].split("\f")[0]
    if not rows:
        return None
    sheet = cover_sheet(page)
    if sheet:
        return sheet
    j = journal(rows, height)
    if j and not j["v"] and not (j["a"] == 1 and abs(j["b"] - info["Pages"]) <= 1):
        j = None                                          # without a volume it is an advance article, "Vetus Testamentum (2026) 1–28", or no running head at all
    section = any(re.match(r"^\W*(?:\d+\s+)?book reviews?(?:\s+\d+)?\W*$", r["text"], re.I) for r in rows[:12])
    if section:
        if not j:                                         # inner page of a review section: the volume is in the file's own details
            m, n = re.match(r"^VT_0?(\d+)_", info["Title"]), next((int(x) for r in rows[:6] for x in re.findall(r"^(?:\D*\s)?(\d{1,4})(?:\s\D*)?$", r["text"])), 0)
            if not (m and n):
                return None
            j = {"name": "Vetus Testamentum", "v": m.group(1).lstrip("0"), "y": str(1950 + int(m.group(1))), "a": n, "b": 0}
        r = review(rows, j, info)
        if not r:
            return None
        end = j["a"] + max(info["Pages"], 1) - 1          # the head gives the whole section; this file is one review
        return dict(r, year=j["y"], where="%s %s, pp. %d%s" % (j["name"], j["v"], j["a"], "-%d" % end if end > j["a"] else ""))
    if not j:
        return None
    body = [r for r in rows if r["top"] > j["row"]["top"] and r["top"] < 0.75 * height and not LABELS.match(r["text"]) and re.search(r"[^\W\d_]", r["text"])]
    if not body:
        return None
    big = max(r["size"] for r in body)
    normal = sorted(r["size"] for r in rows)[len(rows) // 2]
    if big < normal * 1.15:
        return None
    start = next(i for i, r in enumerate(body) if r["size"] == big)
    k = start
    while k < len(body) and (body[k]["size"] >= big - 1 or not plain(body[k]["text"])) and (k == start or (body[k]["italic"] == body[start]["italic"] and body[k]["bold"] == body[start]["bold"]) or RTL.search(body[k]["text"] + body[k - 1]["text"])):
        k += 1
    title, sub = join([r["text"] for r in body[start:k]]), []
    rest = body[k:]
    stop = next((i for i, r in enumerate(rest) if re.match(r"^\W*(abstract|keywords|introduction|\d+\.?\s+introduction|zusammenfassung|r[ée]sum[ée])\b", r["text"], re.I)), min(len(rest), 14))
    rest = rest[:stop]
    apart = lambda r: RTL.search(r["text"]) and not plain(r["text"])      # a Hebrew word from the line above, in its own font
    while rest and (sub and apart(rest[0]) or (rest[0]["bold"] or rest[0]["size"] >= big - 1) and rest[0]["size"] >= normal) and (sub and apart(rest[0]) or not ORCID.search(rest[0]["text"]) and any(ORCID.search(r["text"]) for r in rest[1:4]) or not people([re.sub(r",?\s*(?:Ph\.?\s?D|M\.?A|Th\.?D)\b\.?|\d", "", rest[0]["text"])])):
        sub.append(rest.pop(0)["text"])
    if not rest:
        return None
    look = (rest[0]["size"], rest[0]["italic"])            # names share one style; affiliations and e-mail have another
    names, seen = [], False
    for i, r in enumerate(rest):
        if (r["size"], r["italic"]) == look and "@" not in r["text"] and (i == 0 or (rest[i - 1]["size"], rest[i - 1]["italic"]) != look or re.search(r"(,|and|&)$", rest[i - 1]["text"])):
            who = people([re.sub(r"(,|\band|&)$", "", r["text"])])
            if not who:
                break
            names += [w for w in who if w not in names]
        seen = seen or (r["size"], r["italic"]) != look
    if not names or not 6 <= len(title) <= 260 or len(letters(title)) < 5:
        return None
    if RTL.search(title) or re.search(r"\d", title):
        title = whole_hebrew(proper(title, page))
        if not title:
            return None
        if re.search(r"[\u0590-\u05ff] [\u0591-\u05c7]", title):      # Hebrew letters came apart
            return None
    if sub:
        under = join(sub)
        if RTL.search(under) or re.search(r"\d", under):
            under = whole_hebrew(proper(under, page) or proper(title + " " + under, page)[len(title):].strip(" :")) or None
        if not under or re.search(r"[\u0590-\u05ff] [\u0591-\u05c7]", under):
            return None
        title = title.rstrip(" :") + (" " if title.rstrip()[-1] in ",;" or under[0] in "([" else ": ") + under
    title = whole_hebrew(title)
    end = j["b"] or j["a"] + max(info["Pages"], 1) - 1
    if not j["v"]:                                        # its page numbers aren't final yet
        return {"title": title, "author": by_line(names), "year": j["y"], "where": j["name"] + ", advance article"}
    return {"title": title, "author": by_line(names), "year": j["y"], "where": "%s %s, pp. %d%s" % (j["name"], j["v"], j["a"], "-%d" % end if end > j["a"] else "")}


# ------------------------------------------------------------------ books, chapters and everything else
PRESSES = ["Brill", "Eisenbrauns", "Eerdmans", "Mohr Siebeck", "De Gruyter", "Peeters", "Harrassowitz", "Routledge", "Bloomsbury", "T&T Clark", "Oxford University Press", "Cambridge University Press",
           "Yale University Press", "Harvard University Press", "Princeton University Press", "University of Chicago Press", "University of California Press", "Penn State University Press", "Pennsylvania State University Press",
           "Edinburgh University Press", "Fortress Press", "Baker Academic", "Zondervan", "IVP Academic", "InterVarsity Press", "SBL Press", "Society of Biblical Literature", "Scholars Press", "Vandenhoeck & Ruprecht", "Ugarit-Verlag",
           "Hendrickson", "Westminster John Knox", "Sheffield Academic Press", "Catholic Biblical Association", "Pontifical Biblical Institute", "Wiley-Blackwell", "Springer", "Kohlhammer", "Academic Press Fribourg", "Oriental Institute"]
YEAR_OK = lambda y: bool(y) and 1500 <= int(y) <= time.localtime().tm_year + 1
OLD_LETTERS = str.maketrans({"ﬁ": "fi", "ﬂ": "fl", "ﬀ": "ff", "ﬃ": "ffi", "ﬄ": "ffl"})


def last_names(s):
    """Surnames from any way of writing an author list."""
    s = re.sub(r"\((?:author|editor|ed|eds|translator|trans|hrsg)\.?\)|\b(?:eds?|hrsg|trans)\.|,?\s*\b\d{4}\s*-\s*(?:\d{4})?|\[.*?\]", "", s, flags=re.I).replace("_", ".")
    s = re.sub(r"\bet al\b\.?", "", s).strip(" ;,.-")
    if not s or re.search(r"\d|@|https?:|\.(?:com|org|indd|docx?)\b", s) or len(s) > 160:
        return []
    out = []
    groups = [x for x in re.split(r"\s*(?:;|&|\band\b|\bund\b|\bet\b)\s*", s) if x.strip(" ,.")]
    for part in groups:
        bits = [b.strip() for b in part.split(",") if b.strip()]
        if not bits:
            continue
        if len(bits) == 1:
            out.append(surname(bits[0]) or (bits[0] if re.match(r"^(?:(?:%s)\s+)?[A-ZÀ-Þ][\w’'-]+$" % "|".join(PARTICLES), bits[0]) else ""))
        elif len(bits) == 2 and len(bits[0].split()) <= 3 and (len(bits[1].split()) <= 3 and not surname(bits[0])):
            out.append(bits[0])                            # Smith, Mark S.
        else:
            out += [surname(b) for b in bits]
    out = [o.title() if o.isupper() and len(o) > 2 else o for o in out]
    return [] if not out or not all(out) else list(dict.fromkeys(out))


def name_clues(file):
    """What the file's own name claims: (title, author names, year). It still has to be confirmed by the pages."""
    base = re.sub(r"\.pdf$", "", file, flags=re.I)
    base = re.sub(r"(?:\s*\(\d{1,2}\)|\s+copy(?:\s*\d+)?|\s*\[[A-Z0-9]{8,}\])+$", "", base).strip()
    out = []
    m = re.match(r"^(.{2,80}?) - ((?:1[5-9]|20)\d\d) - (.{6,})$", base)                 # Zotero: Author - 2021 - Title
    if m and last_names(m.group(1)):
        out.append((m.group(3), last_names(m.group(1)), m.group(2), "et al" in m.group(1)))
    parts = [x.strip() for x in re.split(r"\s--\s", base)]
    if len(parts) >= 2 and last_names(parts[1]):                                            # Title -- Author -- 2018 -- ...
        year = next((y for x in parts[2:] for y in re.findall(r"\b((?:1[5-9]|20)\d\d)\b", x)), "")
        out.append((parts[0], last_names(parts[1]), year, False))
    parts = [x.strip() for x in base.split(" - ")]
    if len(parts) == 2:                                                                     # Title - Author, or the other way round
        for t, a in ((parts[0], parts[1]), (parts[1], parts[0])):
            if last_names(a) and len(t.split()) >= 3:
                out.append((t, last_names(a), "", False))
    out.append((base, [], "", False))
    return [(re.sub(r"\s+", " ", t.replace("_", " ")).strip(" -"), a, y, more) for t, a, y, more in out]


def blocks(rows):
    """Runs of lines in one type size: the title is one of them."""
    out = []
    for r in rows:
        if out and abs(out[-1][-1]["size"] - r["size"]) <= 1 and r["top"] - out[-1][-1]["top"] < 3.2 * max(r["h"], 12):
            out[-1].append(r)
        else:
            out.append([r])
    return out


def full_title(start, g):
    """The complete title as printed, given how it begins (Academia and Zotero cut long names short)."""
    want = letters(start)
    if len(want) < 10:
        return ""
    best = ""
    for b in blocks(g["rows"]):
        texts = [r["text"] for r in b]
        for i in range(len(texts)):
            whole = join(texts[i:i + 7])
            have = letters(whole)
            if have[:len(want)] == want or (len(have) >= 10 and want.startswith(have) and len(have) > 0.6 * len(want)):
                k = i + 1                                  # where the title stops: another style, a name, or the text itself
                while k < min(len(texts), i + 7):
                    if letters(join(texts[i:k])) and len(letters(join(texts[i:k]))) >= len(want) and (b[k]["bold"] != b[i]["bold"] or b[k]["italic"] != b[i]["italic"] or people([texts[k]]) or LABELS.match(texts[k]) or re.match(r"^(by|von|par|edited|abstract|introduction|\d|[*†])", texts[k], re.I) or len(texts[k]) > 75):
                        break
                    k += 1
                got = join(texts[i:k])
                if len(letters(got)) <= 230 and len(got) > len(best):
                    best = got
    return best


def shown(title, flat, least=12):
    """Is this title really printed in the first pages? Compares letters only, in chunks, so line ends don't matter."""
    t = letters(title.translate(OLD_LETTERS))
    if len(t) < 6:
        return False
    head = t[:60]
    return head in flat or (len(t) >= least and sum(w in flat for w in {t[i:i + 12] for i in range(0, max(1, len(t) - 11), 6)}) >= 0.85 * len({t[i:i + 12] for i in range(0, max(1, len(t) - 11), 6)}))


def is_series(title, words):
    """The page before the title page often names the series and its editors ("Key Themes in Ancient History, editors: …")."""
    return bool(re.search(r"\b(?:other|previous) (?:books|titles|volumes) (?:published )?in (?:the|this) series\b|\balso in (?:the|this) series\b", words, re.I)
                and re.search(re.escape(" ".join(title.split())) + r"\W+(?:(?:series|general|founding) )?editors?\b", words, re.I))


def names_near(title, g):
    """Author names printed right under (or over) the title on the first page."""
    want, rows = letters(title)[-25:], g["rows"]
    end = next((i for i in range(len(rows)) if letters(rows[i]["text"]) and want.endswith(letters(rows[i]["text"])[-25:]) and len(letters(rows[i]["text"])) > 3), None)
    if end is None:
        return []
    out = []
    for r in rows[end + 1:end + 9]:
        t = re.sub(r"^(?:by|von|par|edited by|herausgegeben von)\s*:?\s*", "", r["text"], flags=re.I)
        t = re.sub(r"(?<=[a-zé])[\d*†‡,\s]*\d[*†‡]*(?=\s|,|$)|,?\s+(?:PhD|Ph\.D\.|MA|M\.A\.)\b\.?|\([^)]{2,40}\)", "", t).strip(" *†‡:")
        t = re.sub(r",\s*(?:[A-Z][\w.]+\s+)*(?:University|College|Seminary|Institute|Universit)\b.*$", "", t)
        if not t or LABELS.match(t) or re.fullmatch(r"\W*(?:by|von)\W*", t, re.I):
            continue
        who = people([re.sub(r"(,|\band|&)$", "", t)])
        if not who or re.search(r"\b(University|College|Seminary|Press|Studies|Theology|Department|Journal|Introduction|Testament|Bible|Israel|Hebrew)\b", t):
            break
        out += [w for w in who if w not in out]
        if len(out) > 8:
            break
    return out


def catalog(text):
    """Library of Congress data on a book's copyright page: author or editor, title and year."""
    m = re.search(r"Catalogu?ing[- ]in[- ]Publication[^\n]*\n(.{40,1200})", text, re.I | re.S)
    if not m:
        return None
    flat = re.sub(r"\s+", " ", m.group(1))
    y = re.search(r"(?:©|[Cc]opyright|\bc)\s*(?:©\s*)?((?:19|20)\d\d)", text)
    who = re.search(r"(?:^|Data:?\s|Names?:\s|\.\s)\s*([A-ZÀ-Þ][\w’'-]+(?: [A-ZÀ-Þ][\w’'-]+)?), ([A-ZÀ-Þ][^,/:|]{0,40}?)(?=[,.]|\s\d|\s[|(])", flat)
    if not who or NOT_NAMES.search(who.group(0)):
        return None
    rest = flat[who.end():]
    m = re.search(r"Title:\s*(.{6,260}?)\s*/\s", rest)
    if m:
        names, title = rest[:m.start()], m.group(1)
    else:                                                  # older cards: name line, then the title
        m = re.match(r"(?:[,.]?\s*(?:\([^)]*\)|[A-Z]\.|\d{4}\s*[-–]\s*(?:\d{4})?\.?|ca\.|author\.?|editor\.?))*[,.]?\s*(?:\[[^\]]*\]\s*)?([A-ZÀ-Þ“‘\"'].{6,260}?)\s*/\s", rest)
        if not m:
            return None
        names, title = "", m.group(1)
    if re.search(r"Library of Congress|\bdc\d\d|editor\b|author\b", title):
        return None
    people_ = [who.group(1)] + [a for a in re.findall(r"\|\s*([A-ZÀ-Þ][\w’'-]+(?: [A-ZÀ-Þ][\w’'-]+)?), [A-ZÀ-Þ]", names)]
    return {"title": re.sub(r"\s+:\s+", ": ", title).strip(), "who": list(dict.fromkeys(people_)), "year": y.group(1) if y else "", "editor": bool(re.search(r"\beditor\b", names)) and not re.search(r"\bauthor\b", names)}


def printed_year(g, claimed):
    text = g["text"][:30000]
    if claimed and claimed in text:
        return claimed
    found = [y for y in re.findall(r"(?:©|\(c\)|[Cc]opyright|\bPublished|\bPublication Date:?|\bLeiden,|\bleiden,)[^\n]{0,60}?\b((?:19|20)\d\d)\b", text) if YEAR_OK(y)]
    return max(found) if found and not claimed else claimed or ""


def publisher(g):
    pages = g["text"].split("\f")[:6]
    front = " ".join(" ".join(p.split()) for p in pages if len(p) < 3500)[:9000]
    hits = [(front.lower().find(p.lower()), p) for p in PRESSES if re.search(r"\b%s\b" % re.escape(p), front, re.I)]
    return min(hits)[1] if hits else ""


def from_clues(g):
    """File name, the PDF's own details, library data and the printed pages: at least two have to agree."""
    text, info = g["text"].translate(OLD_LETTERS), g["info"]
    flat = letters(text)
    if len(flat) < 150:
        return None
    first = " ".join(text[:2500].split())
    if info["Pages"] <= 15 and re.search(r"\breview(ed)?\b\W+(by|of|on)\b|\(review\)|book review|\breviewed work|\b\d+\s*(pp\.|pages)\W.{0,60}(\$|£|€|isbn|cloth|paper|hardback)", first + " " + g["file"].replace("_", " "), re.I):
        return None                                        # reviews name two people and two titles: easy to mix up
    lib = catalog(text) if info["Pages"] > 80 else None
    meta_title = "" if re.search(r"\.(indd|docx?|pdf|tex|qxd|dvi|ps)\b|untitled|microsoft|^\W*$", info["Title"], re.I) or len(info["Title"].split()) < 2 else re.sub(r"\s+:\s+", ": ", info["Title"])
    meta_who = [w for w in last_names(info["Author"]) if letters(w) in flat]
    tries = [(t, a, y, more, "file") for t, a, y, more in name_clues(g["file"])]
    if meta_title:
        tries.append((meta_title, meta_who, "", False, "details"))
    if lib:                                                # only when the file name, details or first page says the same
        claims = [letters(t) for t, *_ in tries] + [letters(join([r["text"] for r in b])) for b in blocks(g["rows"])]
        t = letters(lib["title"])
        if any(len(c) > 7 and (c[:16] == t[:16] or (len(c) > 11 and c in t)) for c in claims):
            tries.append((lib["title"], lib["who"], lib["year"], False, "library"))
        else:
            lib = None
    good, front = [], " ".join(text[:12000].split())
    for title, who, year, more, source in tries:
        if source == "file":
            for number_at in (r"[\s_]+\d{1,2}$", r"^\d{1,2}[\s_.]+(?=[A-Z])"):
                bare = re.sub(number_at, "", title)
                if bare == title:
                    continue
                number = title.replace(bare, " ").strip(" ._")      # "Phonology 2": a second download, unless the page says so too
                near = letters(bare)[-10:] if title.startswith(bare) else letters(bare)[:10]
                words = " ".join(text[:1500].split())
                printed_so = title.startswith(bare) and re.search(re.escape(bare[-8:]) + r"\W{1,3}" + re.escape(number) + r"\b", words, re.I)
                if near and not printed_so and shown(bare, flat[:60000]):
                    title = bare
            if title.count("(") > title.count(")"):
                title = title[:title.rindex("(")].strip()
        cut = source == "file" and len(title) >= 30        # may have been cut off
        long = full_title(title, g) or (full_title(re.sub(r"\W?\w{1,3}$", "", title), g) if cut else "")
        ok = bool(long) or shown(title, flat[:60000])
        if not ok:
            continue
        best = long if len(letters(long)) >= len(letters(title)) - 3 else title
        if is_series(best, front):
            continue
        printed = names_near(best, g)
        who = [w for w in who if letters(w) in flat]
        support = 1 + bool(printed) + bool(who) + bool(meta_title and letters(meta_title)[:18] == letters(best)[:18] and source != "details") + bool(lib and letters(lib["title"])[:18] == letters(best)[:18] and source != "library")
        agree = who and printed and letters(who[0]) in [letters(x) for x in printed]
        names = printed if agree or (printed and not who) else who
        if not names and meta_who and support > 1:
            names = meta_who
        if not names and lib and letters(lib["title"])[:18] == letters(best)[:18]:
            names = lib["who"]
        if not names or len(letters(best)) < 8 or VAGUE.match(best) or len(people([best])) > 1 or any(NOT_NAMES.search(n) for n in names):
            continue
        good.append((support + bool(agree), source == "file" and bool(who), len(best), best, names, year, more and len(names) == 1))
    if not good:
        return None
    score, _, _, title, names, year, more = max(good, key=lambda x: x[:3])
    if score < 2:
        return None
    year = printed_year(g, year or (lib or {}).get("year", ""))
    editor = bool(lib and lib["editor"] and letters(lib["title"])[:14] == letters(title)[:14]) or bool(re.search(r"\b(?:edited by|herausgegeben von)\s+(?:\S+\s+){0,4}?%s" % re.escape(names[0]), " ".join(text[:1500].split()), re.I) and info["Pages"] > 80)
    if re.search(r"\b(?:the|of|and|in)\b", title) and len(title.split()) > 3 and sum(w[:1].isupper() for w in title.split()[1:]) < 0.34 * (len(title.split()) - 1):
        title = headline(title, keep=True)                 # library cards write titles in small letters
    if title.isupper() or sum(c.isupper() for c in title) > 0.6 * sum(c.isalpha() for c in title):
        title = headline(title)
    return {"title": title, "author": (names[0] + " et al." if more else by_line(names)) + ((" (eds.)" if more or len(names) > 1 else " (ed.)") if editor else ""), "year": year if YEAR_OK(year or 0) else "", "where": publisher(g)}


def headline(s, keep=False):
    small = {"a", "an", "and", "as", "at", "but", "by", "for", "from", "in", "into", "of", "on", "or", "the", "to", "with", "und", "der", "die", "das", "des", "im", "et", "de", "la", "le", "du"}
    words = s.split() if keep else s.lower().split()
    return " ".join(w if k and w in small and not words[k - 1].endswith((":", "?", "!")) else re.sub(r"[^\W\d_]", lambda m: m.group().upper(), w, count=1) if not re.fullmatch(r"[ivxl]+[.:,]?", w) else w.upper() for k, w in enumerate(words))


# ------------------------------------------------------------------ file names
def tidy(s):
    s = unicodedata.normalize("NFC", s)
    s = re.sub(r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]|[\u0591-\u05bd\u05bf\u05c1\u05c2\u05c4\u05c5\u05c7]", "", s)
    s = re.sub(r"(?<=\d):(?=\d)", ".", s)                  # Gen 1:2 -> Gen 1.2
    s = re.sub(r"‚([^‘’]*)[‘’]", r"\1", s)
    s = re.sub(r"[?!]\W{0,3}\s*:\s|\?[”’\"']?\s+(?=\S)", ": ", s)
    s = re.sub(r"[“”„\"«»?*<>|⸪∵]", "", s).replace("’", "'").replace("‘", "'").replace("ʼ", "'").replace("‚", "")
    s = re.sub(r"\s*:\s*|\s*[—]\s*", " - ", s).replace("/", "-").replace("\\", "-")
    s = re.sub(r"(?<=\d)–(?=\d)", "-", s)
    s = "".join(c for c in s if unicodedata.category(c)[0] != "C")
    return re.sub(r"(?:\s-)+(?=\s-\s)", "", re.sub(r"\s+", " ", s)).strip(" -").rstrip(".") + ("." if s.rstrip().endswith("et al.") else "")


def filename(d):
    tail = " - ".join(tidy(x) for x in (d["author"], d["year"], d["where"]) if x)
    title = tidy(d["title"])
    room = 235 - len((" - " + tail + ".pdf").encode("utf-8"))
    if len(title.encode("utf-8")) > room:
        while len(title.encode("utf-8")) > room:
            title = title.rsplit(" ", 1)[0] if " " in title else title[:-1]
        title = title.rstrip(" ,-(")
    return title + " - " + tail + ".pdf"


def readable(name):
    """A file name that already says what the PDF is."""
    base = re.sub(r"\.pdf$", "", name, flags=re.I)
    return len(re.findall(r"[^\W\d_]{3,}", base.replace("_", " "))) >= 4


# ------------------------------------------------------------------ the round
def ledger(data):
    con = sqlite3.connect(os.path.join(data, "sorted.db"), timeout=30)
    con.execute("CREATE TABLE IF NOT EXISTS done(sha TEXT PRIMARY KEY, original TEXT, name TEXT, how TEXT, at REAL)")
    con.execute("CREATE TABLE IF NOT EXISTS seen(path TEXT PRIMARY KEY, size INTEGER, mtime REAL, sha TEXT)")
    return con


def pdfs(folder):
    for dp, dn, fn in os.walk(folder):
        dn[:] = sorted(d for d in dn if not d.startswith("."))
        for f in sorted(fn):
            if f.lower().endswith(".pdf") and not f.startswith((".", "~")):
                yield os.path.join(dp, f)


def same_text(a, b):
    """Two downloads of one article differ only in hidden details or a download stamp."""
    x, y = (letters(re.sub(r"(?im)^.*(downloaded from|via .* university|ip address).*$", "", run([PDFTOTEXT, p, "-"]))) for p in (a, b))
    if min(len(x), len(y)) < 800 or abs(len(x) - len(y)) > 0.03 * max(len(x), len(y)):
        return False
    bits = [x[i:i + 40] for i in range(200, len(x) - 60, max(60, len(x) // 40))]
    return sum(b in y for b in bits) > 0.85 * len(bits)


def place(source, library, name):
    """Copy without ever overwriting; the copy is checked before it gets its name."""
    name = system.safe_name(name[:-4]) + ".pdf"
    base, k, target = name[:-4], 1, os.path.join(library, name)
    while os.path.exists(target):
        k += 1
        target = os.path.join(library, "%s (%d).pdf" % (base, k))
    part = os.path.join(library, ".incoming-%d.part" % os.getpid())
    try:
        shutil.copy2(source, part)
        if sha(part) != sha(source):
            raise OSError("the copy didn't match the original")
        (os.rename if system.WINDOWS else os.link)(part, target)      # fails, rather than overwrites, if the name was just taken
    finally:
        if os.path.exists(part):
            os.remove(part)
    return target


def sort_new(inbox, library, data, dry=False):
    """Handle every PDF in the inbox that hasn't been handled before. Returns what was done."""
    if not PDFTOHTML or not os.path.isdir(inbox) or not os.path.isdir(library) or os.path.realpath(inbox) == os.path.realpath(library):
        return []
    with LOCK:
        con, out = ledger(data), []
        try:
            before = {r[0]: r[1:] for r in con.execute("SELECT path,size,mtime,sha FROM seen")}
            done = {r[0] for r in con.execute("SELECT sha FROM done")}
            todo = []
            for p in pdfs(inbox):
                st = os.stat(p)
                old = before.get(p)
                if old and old[0] == st.st_size and abs(old[1] - st.st_mtime) < 1 and old[2] in done:
                    continue
                if any(0 <= time.time() - t < 4 for t in (st.st_mtime, st.st_ctime)) and not dry:
                    continue                               # perhaps still being copied in; next round. (A date in the future says nothing: some PDFs from a zip have one)
                todo.append((p, st))
            if not todo:
                return []
            sizes = {}
            for p in pdfs(library):
                sizes.setdefault(os.path.getsize(p), []).append(p)
            for p, st in todo:
                try:
                    h = sha(p)
                    if h not in done:
                        twin = next((q for q in sizes.get(st.st_size, []) if sha(q) == h), None)
                        name, how = (os.path.basename(twin), "already there") if twin else (None, "")
                        if not twin:
                            if not details(p)["Pages"]:
                                continue                   # unfinished or damaged: try again next time
                            d = describe(p)
                            name = filename(d) if d else os.path.basename(p)
                            how = "named" if d else "kept name" if readable(name) else "needs a name"
                            if d:                          # another download of an article that is already there?
                                t, a = letters(tidy(d["title"]))[:45], letters(d["author"].split(" and ")[0].split(",")[0])
                                near = [q for q in pdfs(library) if letters(os.path.basename(q))[:len(t) - 12] == t[:-12] and a in letters(os.path.basename(q))
                                        and (", advance article" in name or ", advance article" not in os.path.basename(q))]      # the final version is wanted beside the advance one
                                twin = next((q for q in near if same_text(p, q)), None)
                                if twin:
                                    name, how = os.path.basename(twin), "already there"
                            if not twin and not dry:
                                got = place(p, library, name)
                                name = os.path.basename(got)
                                sizes.setdefault(st.st_size, []).append(got)
                        out.append({"original": os.path.relpath(p, inbox), "name": name, "how": how})
                        done.add(h)
                        if not dry:
                            con.execute("INSERT OR REPLACE INTO done VALUES(?,?,?,?,?)", (h, os.path.relpath(p, inbox), name, how, time.time()))
                    if not dry:
                        con.execute("INSERT OR REPLACE INTO seen VALUES(?,?,?,?)", (p, st.st_size, st.st_mtime, h))
                        con.commit()
                except OSError as e:
                    out.append({"original": os.path.relpath(p, inbox), "name": "", "how": "problem: %s" % (e.strerror or e)})
            return out
        finally:
            con.close()


def remember(inbox, data, shas):
    """Mark PDFs that were sorted before this existed as handled. `shas` maps path in the inbox -> sha256."""
    con = ledger(data)
    try:
        with con:
            for rel, h in shas.items():
                p = os.path.join(inbox, rel)
                if os.path.exists(p):
                    st = os.stat(p)
                    con.execute("INSERT OR IGNORE INTO done VALUES(?,?,?,?,?)", (h, rel, "", "before", time.time()))
                    con.execute("INSERT OR REPLACE INTO seen VALUES(?,?,?,?)", (p, st.st_size, st.st_mtime, h))
    finally:
        con.close()


if __name__ == "__main__":
    import sys
    print(json.dumps(sort_new(sys.argv[1], sys.argv[2], sys.argv[3], dry="--dry" in sys.argv), ensure_ascii=False, indent=1))
