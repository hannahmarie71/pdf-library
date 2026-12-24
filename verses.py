"""Recognises Bible verses and Ugaritic tablet numbers, however they are written.

"Isa 27:1", "Isaiah 27.1", "Jes 27,1", "Isa. xxvii 1" and the 27:1 in "Isa 14:12; 27:1" are all
the same verse. So are "KTU 1.5 I 1-3", "KTU 1.5:I:1–3", "CAT 1.5.I.1–3" and "CTA 5 i 1-3".

A reference is (book, chapter, first verse, last verse, start, end). First verse 0 means the whole chapter;
the last verse then says how many more chapters were named with it ("Gen 6-9": 3), since that is less specific.
For tablets the "book" is 900 + the genre, the "chapter" is the tablet, and column and line are kept
in one number: column II line 14 = 2014.
"""
import re

ALL = 999
TABLET = 900

# name | short form | chapters | names that are clear by themselves | short names that need a clear "chapter:verse" after them
_BOOKS = """
Genesis|Gen|50|Genesis Gen Genèse 1.Mose|Gn
Exodus|Exod|40|Exodus Exod Exode Éxodo 2.Mose|Ex
Leviticus|Lev|27|Leviticus Lev Lévitique Levitikus Levítico 3.Mose|Lv Le
Numbers|Num|36|Numbers Numeri Nombres Números Num 4.Mose|Nm Nb Nu
Deuteronomy|Deut|34|Deuteronomy Deuteronomium Deutéronome Deuteronomio Deut Dtn 5.Mose|Dt De
Joshua|Josh|24|Joshua Josua Josué Josh|Jos
Judges|Judg|21|Judges Richter Juges Jueces Judg|Jdg Ri Jg Jue
Ruth|Ruth|4|Ruth|Rut Rt Ru
1 Samuel|1 Sam|31|1_Samuel 1_Sam|1_S 1_Sm
2 Samuel|2 Sam|24|2_Samuel 2_Sam|2_S 2_Sm
1 Kings|1 Kgs|22|1_Kings 1_Kgs 1_Könige 1_Kön 1_Rois 1_Reyes|1_Ki 1_Kg 1_R 1_Re
2 Kings|2 Kgs|25|2_Kings 2_Kgs 2_Könige 2_Kön 2_Rois 2_Reyes|2_Ki 2_Kg 2_R 2_Re
1 Chronicles|1 Chr|29|1_Chronicles 1_Chronik 1_Chroniques 1_Chron 1_Chr|1_Ch 1_Cr
2 Chronicles|2 Chr|36|2_Chronicles 2_Chronik 2_Chroniques 2_Chron 2_Chr|2_Ch 2_Cr
Ezra|Ezra|10|Ezra Esra Esdras|Esr Esd
Nehemiah|Neh|13|Nehemiah Nehemia Néhémie Neh|Ne
Esther|Esth|16|Esther Ester Esth|Est
Job|Job|42|Job Hiob Ijob|Hi Jb
Psalms|Ps|151|Psalms Psalm Psalmen Psalmus Psaume Psaumes Salmo Salmos Pss Psa Ps|Sal
Proverbs|Prov|31|Proverbs Proverbes Proverbios Sprüche Prov|Spr Pr Prv
Ecclesiastes|Eccl|12|Ecclesiastes Qoheleth Qohelet Qohélet Kohelet Eccles Eccl|Qoh Koh Qo Ecc
Song of Songs|Song|8|Song_of_Songs Song_of_Solomon Hoheslied Canticles Hohelied Cantique|Song Cant Hld Ct
Isaiah|Isa|66|Isaiah Jesaja Isaïe Ésaïe Esaïe Isaías Isa|Jes Is Es
Jeremiah|Jer|52|Jeremiah Jeremia Jérémie Jeremías Jer|Jr
Lamentations|Lam|5|Lamentations Klagelieder Lam|Klgl Thr Lm
Ezekiel|Ezek|48|Ezekiel Ezechiel Hesekiel Ézéchiel Ezequiel Ezek|Ezech Hes Ez
Daniel|Dan|14|Daniel Dan|Dn Da
Hosea|Hos|14|Hosea Osée Oseas Hos|Os
Joel|Joel|4|Joel Joël|Jl
Amos|Amos|9|Amos|Am
Obadiah|Obad|1|Obadiah Obadja Abdias Obad|Ob
Jonah|Jonah|4|Jonah Jona Jonas|Jon
Micah|Mic|7|Micah Micha Michée Miqueas Mic|Mi
Nahum|Nah|3|Nahum Nah|Na
Habakkuk|Hab|3|Habakkuk Habakuk Habacuc Hab|Ha
Zephaniah|Zeph|3|Zephaniah Zephanja Zefanja Sophonie Sofonías Zeph|Zef So
Haggai|Hag|2|Haggai Aggée Hag|Ag
Zechariah|Zech|14|Zechariah Sacharja Zacharie Zacarías Zech|Sach Za Zach
Malachi|Mal|4|Malachi Maleachi Malachie Malaquías Mal|Ml
Matthew|Matt|28|Matthew Matthäus Matthieu Mateo Matt|Mt
Mark|Mark|16|Mark Markus Marc Marcos|Mk Mc
Luke|Luke|24|Luke Lukas Luc Lucas|Lk Lc
John|John|21|John Johannes Jean Juan|Joh Jn
Acts|Acts|28|Acts Apostelgeschichte|Apg Ac Act
Romans|Rom|16|Romans Römer Romains Romanos Rom|Röm Rm
1 Corinthians|1 Cor|16|1_Corinthians 1_Korinther 1_Corinthiens 1_Cor|1_Kor 1_Co
2 Corinthians|2 Cor|13|2_Corinthians 2_Korinther 2_Corinthiens 2_Cor|2_Kor 2_Co
Galatians|Gal|6|Galatians Galater Galates Gal|Ga
Ephesians|Eph|6|Ephesians Epheser Éphésiens Eph|Ep
Philippians|Phil|4|Philippians Philipper Philippiens|Phil Ph
Colossians|Col|4|Colossians Kolosser Colossiens Col|Kol
1 Thessalonians|1 Thess|5|1_Thessalonians 1_Thessalonicher 1_Thess|1_Th
2 Thessalonians|2 Thess|3|2_Thessalonians 2_Thessalonicher 2_Thess|2_Th
1 Timothy|1 Tim|6|1_Timothy 1_Timotheus 1_Timothée 1_Tim|1_Tm
2 Timothy|2 Tim|4|2_Timothy 2_Timotheus 2_Timothée 2_Tim|2_Tm
Titus|Titus|3|Titus|Tit Tt
Philemon|Phlm|1|Philemon Phlm|Phm
Hebrews|Heb|13|Hebrews Hebräer Hébreux Heb|Hebr He
James|Jas|5|James Jakobus Jas|Jak Jc
1 Peter|1 Pet|5|1_Peter 1_Petrus 1_Pierre 1_Pet|1_Petr 1_P 1_Pt
2 Peter|2 Pet|3|2_Peter 2_Petrus 2_Pierre 2_Pet|2_Petr 2_P 2_Pt
1 John|1 John|5|1_John 1_Johannes 1_Jean|1_Joh 1_Jn
2 John|2 John|1|2_John 2_Johannes 2_Jean|2_Joh 2_Jn
3 John|3 John|1|3_John 3_Johannes 3_Jean|3_Joh 3_Jn
Jude|Jude|1|Jude|
Revelation|Rev|22|Revelation Offenbarung Apokalypse Rev|Offb Apk Ap Apoc
Tobit|Tob|14|Tobit Tob|Tb
Judith|Jdt|16|Judith Jdt|
Wisdom|Wis|19|Wisdom_of_Solomon Wis|Weish Sap
Sirach|Sir|51|Ben_Sira Sirach Ecclesiasticus Sir|
Baruch|Bar|6|Baruch|Bar
1 Maccabees|1 Macc|16|1_Maccabees 1_Makkabäer 1_Macc|1_Makk 1_M
2 Maccabees|2 Macc|15|2_Maccabees 2_Makkabäer 2_Macc|2_Makk 2_M
4 Maccabees|4 Macc|18|4_Maccabees 4_Macc|4_Makk
1 Esdras|1 Esd|9|1_Esdras 1_Esd|
4 Ezra|4 Ezra|16|4_Ezra 4_Esra 2_Esdras|
Jubilees|Jub|50|Jubilees Jubiläen Jub|
1 Enoch|1 En|108|1_Enoch 1_En|
2 Baruch|2 Bar|87|2_Baruch 2_Bar|
"""

NAMES, SHORT, LAST = {}, {}, {}
_clear, _weak = {}, {}
for _i, _row in enumerate(_BOOKS.strip().splitlines(), 1):
    _name, _short, _n, _a, _b = _row.split("|")
    NAMES[_i], SHORT[_i], LAST[_i] = _name, _short, int(_n)
    for _w in _a.split():
        _clear[_w.replace("_", " ")] = _i
        if len(_w) > 5 and _w[0] not in "1234":
            _clear[_w.replace("_", " ").upper()] = _i          # GENESIS 1 in a heading
    for _w in _b.split():
        _weak[_w.replace("_", " ")] = _i
_SECTIONED = {i for i, n in LAST.items() if n == 1}            # one chapter only: "Obad 10" is a verse

_ROMAN_1 = {"1": r"(?:1|I|First)", "2": r"(?:2|II|Second)", "3": r"(?:3|III|Third)", "4": r"(?:4|IV)", "5": r"(?:5|V)"}


def _pattern(names):
    out = []
    for w in sorted(names, key=len, reverse=True):
        m = re.match(r"([1-5])(\.| )(.+)", w)
        if m:                                                    # "1 Sam", "1Sam", "I Sam.", "1. Mose"
            out.append(r"(?<!\d)%s\.?\s?%s" % (_ROMAN_1[m[1]], re.escape(m[3])))
        else:
            out.append(re.escape(w).replace(r"\ ", r"\s"))
    return "|".join(out)


_MAIN = r"(?=[1-5A-ZÉÖ])(?<![^\W\d_])(?:(?P<clear>%s)|(?P<weak>%s))(?P<dot>\.?)(?P<gap>\s{0,2})(?=(?P<num>\d{1,3}(?!\d)|[ivxlc]{1,8}\b|[IVXLC]{1,8}\b))" % (_pattern(_clear), _pattern(_weak))
BOOK = re.compile(_MAIN)
BOOK_ANY = re.compile(_MAIN, re.I)
COLON = "[:\u2236\uff1a]"
_STYLE = re.compile(r"\s?(?:(%s)|(,)|(\.))(\s?)\d" % COLON)
_DASH = r"\s?[-\u2010-\u2015\u2212]\s?"
_NUM = re.compile(r"(\d{1,3})(?!\d)")
_LETTER = re.compile(r"[a-d](?:[a-dαβ])?(?![^\W\d_])")
_FF = re.compile(r"\s?(ff?)\b\.?")
_RANGE = re.compile(_DASH + r"(\d{1,3})(?!\d)")
_VALUES = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}
_NEXT_BOOK = re.compile(r"\s?(?:Sam|Kgs|Kings|Kön|Rois|Chr|Cor|Kor|Thess|Tim|Pet|John|Joh|Macc|Makk|Esd|Ezra|En|Bar|Mose|S|R|Ch|P|Th|Ki|K)\b")
_ENDS = re.compile(r"\s*(?:$|[^\w\s%°$€£]|(?:and|und|et|y|e|or|oder|ou|with|in|is|as|the|to|of|on|which|where|has|was|are|for|by|from|mit|im|ist|der|die|das|where)\b)")


def roman(s):
    total, s = 0, s.lower()
    for a, b in zip(s, s[1:] + " "):
        v = _VALUES[a]
        total += -v if _VALUES.get(b, 0) > v else v
    return total


def _plain_roman(n):
    out = ""
    for v, r in ((100, "c"), (90, "xc"), (50, "l"), (40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")):
        while n >= v:
            out, n = out + r, n - v
    return out


def _book_of(m):
    w = re.sub(r"\s+", " ", m["clear"] or m["weak"])
    table = _clear if m["clear"] else _weak
    if w in table:
        return table[w]
    n = re.match(r"(1|2|3|4|5|I{1,3}|IV|V|First|Second|Third)\.?\s?(.+)", w, re.I)
    if n and not (w.lower() in _lower):
        d = {"i": "1", "ii": "2", "iii": "3", "iv": "4", "v": "5", "first": "1", "second": "2", "third": "3"}.get(n[1].lower(), n[1])
        for sep in (" ", "."):
            if (d + sep + n[2]).lower() in _lower:
                return _lower[(d + sep + n[2]).lower()]
    return _lower.get(w.lower())


_lower = {}
for _t in (_weak, _clear):
    for _w, _i in _t.items():
        _lower[_w.lower()] = _i


def most(book):
    """The highest verse number a chapter of this book can have (generously)."""
    return 176 if NAMES[book] == "Psalms" else 110


def style_of(text, found=None):
    """How a text writes chapter and verse: counts of ':', ',' and '.'"""
    n = {":": 0, ",": 0, ".": 0}
    for m in found if found is not None else BOOK.finditer(text):
        if m["clear"] and m["num"].isdigit():
            s = _STYLE.match(text, m.end() + len(m["num"]))
            if s and not (s[4] and not s[1]):
                n[":" if s[1] else "," if s[2] else "."] += 1
    return n


def _winner(*counts):
    for n in counts:
        if sum(n.values()) >= 2:
            return max(n, key=n.get)
    return ":"


def find(text, doc_style=None, found=None):
    """Every reference in a text, in order."""
    out = []
    if text:
        found = list(BOOK.finditer(text)) if found is None else found
        if found:
            style = _winner(style_of(text, found), doc_style or {})
            for k, m in enumerate(found):
                _read(text, m, style, found[k + 1].start() if k + 1 < len(found) else len(text), out)
        n = len(out)
        _tablets(text, out)
        if len(out) > n:
            out.sort(key=lambda r: r[4])
    return out


# "T. Job", "Asc. Isa.", "3 Bar.", "m. Hag.", "Ag. Ap.": other works, not the books of the Bible
_OTHER = re.compile(r"(?:(?P<a>(?<!A\. )(?<!A\.)\b(?:T|Test|Asc|Ascen|Mart)\.\s?|\b(?:Testament|Ascension|Martyrdom) of\s)|(?P<b>(?<!\d)[34]\s)|(?P<c>\b[mtyb]\.\s?)|(?P<d>\b(?:Ag|C)\.\s?))\Z")
_MINE = {"a": {"Daniel", "Job", "Joshua", "Isaiah", "Jeremiah"}, "b": {"Baruch"}, "c": {"Haggai"}, "d": {"Revelation"}}


_FULL = {w for n in NAMES.values() for w in n.split() if not w[0].isdigit()} | {"Psalm"}


def _read(text, m, style, stop, out):
    book, clear = _book_of(m), bool(m["clear"])
    if not book:
        return
    at, start = m.end(), m.start()
    k = _OTHER.search(text[max(0, start - 16):start])
    if k and NAMES[book] in _MINE[k.lastgroup] or NAMES[book] == "Colossians" and re.match(r"[IVXLC]+\s(?!:)", text[m.start("num"):]):
        return
    if m["num"].isdigit():
        ch, at = int(m["num"]), at + len(m["num"])
        if m["dot"] and not m["gap"] and m["clear"] and m["clear"].split()[-1] in _FULL and not re.match(r"\s?[:.,]\s?\d", text[at:]):
            return                                              # "of Deuteronomy.19 In Hosea": the number of a note
        if style == ":" and clear and 0 < ch <= LAST[book] and book not in _SECTIONED and re.match(r"\.\d{1,3}\s[A-ZÄÖÜ]", text[at:]):
            out.append((book, ch, 0, 0, start, at))              # "in Genesis 1.64 All": chapter 1, note 64
            return
        s = _sep(text, at, style, clear)
    else:                                                       # "Isa. xxvii 1", "II Sam. VII. 14"
        ch = roman(m["num"])
        if _plain_roman(ch) != m["num"].lower() or not clear or m["gap"] == "" and not m["dot"]:
            return
        at += len(m["num"])
        s = re.compile(r"(?:\s?[:.,]\s?|\s)(?=\d{1,3}(?!\d))").match(text, at)
        if not s:
            return
    if not 0 < ch <= LAST[book] and book not in _SECTIONED:
        return
    if not s:
        if clear:
            _chapters(text, book, ch, start, at, m, out)
            n = re.compile(r"(?:%s\d{1,3})?\s?;\s?(\d{1,3})(?=%s\d)" % (_DASH, COLON)).match(text, at)
            if n and n.end() < stop and 0 < int(n[1]) <= LAST[book] and m["num"].isdigit():
                ch, start, at = int(n[1]), n.start(1), n.end()
                s = _sep(text, at, style, clear)
        if not s:
            return
    sign = s[0].strip() or ":"
    sign = ":" if sign in "\u2236\uff1a" else sign
    if ch < 1 or ch > LAST[book]:
        return
    more = "." if sign == "," else ","
    again = re.compile(r"\s?%s\s?(\d{1,3})(?!\d)" % (COLON if sign == ":" else re.escape(sign)))
    at = s.end()
    begin = start
    while True:
        at = _verses(text, at, book, ch, begin, again, out)
        if at is None or at >= stop:
            return
        # what follows: another verse of the chapter, or another chapter of the book
        j = re.compile(r"\s?([;,.·])\s?(?:(?:and|und|et|y|&|also|cf\.|u\.)\s)?|\s(?:and|und|et|y|&|or|oder|ou|u\.)\s").match(text, at)
        if not j or j.end() >= stop:
            return
        n = _NUM.match(text, j.end())
        if not n or _NEXT_BOOK.match(text, n.end()):
            return
        value, c = int(n[1]), again.match(text, n.end())
        if c and 0 < value <= LAST[book] and not (more == "." and j[1] == "."):
            ch, begin, at = value, n.start(), c.start(1)         # "…; 51:9"
            continue
        if j[1] in (more, None) and out and out[-1][0] == book and out[-1][1] == ch and out[-1][3] < value <= most(book) and _follows(text, n.end()):
            at = n.start()                                       # "27:1, 5"
            continue
        if j[1] == ";" and value < ch and out and out[-1][:2] == (book, ch) and out[-1][3] < value and _follows(text, n.end()):
            at = n.start()
            continue
        if j[1] == ";" and value <= LAST[book] and clear and _follows(text, n.end()):
            _chapters(text, book, value, n.start(), n.end(), None, out)
        return


def _follows(text, at):
    r = _RANGE.match(text, at)
    e = _LETTER.match(text, at) or _FF.match(text, at)
    return bool(r or e or _ENDS.match(text, at))


def _sep(text, at, style, clear):
    m = re.compile(r"(\s?)(%s|,|\.)(\s?)(?=\d{1,3}(?!\d))" % COLON).match(text, at)
    if not m:
        return None
    if m[2] not in ",.":
        return re.compile(r"\s?.\s?").match(text, at)
    if style != m[2] and (not clear or m[3] or m[1]):
        return None
    if m[2] == "." and re.match(r"\d{1,3}\.\d", text[m.end():]) and (style != "." or not clear):
        return None                                              # 1.2.3 is a section number
    if m[2] == "." and m[3] and re.match(r"(?:1[4-9]|20)\d\d", text[m.end():]):
        return None
    return re.compile(r"\s?.\s?").match(text, at)


def _verses(text, at, book, ch, begin, again, out):
    """Read "1", "1a", "1-4", "1ff." or "1-28:2" and note it. Returns where it ends."""
    n = _NUM.match(text, at)
    if not n:
        return None
    a, at = int(n[1]), n.end()
    if not 0 <= a <= most(book):
        return None
    if a == 0:
        return None
    b = a
    e = _LETTER.match(text, at)
    if e:
        at = e.end()
    r = _RANGE.match(text, at)
    if r:
        last, c = int(r[1]), again.match(text, r.end())
        if c and ch <= last <= LAST[book]:                       # "1:1-2:4"
            v = int(c[1])
            e = _LETTER.match(text, c.end())
            end = e.end() if e else c.end()
            if last == ch and v >= a:
                out.append((book, ch, a, v, begin, end))
            elif ch < last <= ch + 12 and v <= most(book):
                out.append((book, ch, a, ALL, begin, end))
                out.extend((book, x, 1, ALL, begin, end) for x in range(ch + 1, last))
                out.append((book, last, 1, v, begin, end))
            return end
        if last < a and len(r[1]) < len(n[1]):                   # "121-4"
            last = int(n[1][:-len(r[1])] + r[1])
        if a < last <= most(book):
            b, at = last, r.end()
            e = _LETTER.match(text, at)
            if e:
                at = e.end()
    else:
        f = _FF.match(text, at)
        if f:
            b, at = a + (2 if f[1] == "ff" else 1), f.end()
    out.append((book, ch, a, b, begin, at))
    return at


def _chapters(text, book, ch, start, at, m, out):
    """Whole chapters: "Psalm 82", "Gen 6-9", "Pss 74, 89 and 104"."""
    if book in _SECTIONED:
        if 0 < ch <= 30 and _follows(text, at):
            r = _RANGE.match(text, at)
            last = int(r[1]) if r and ch < int(r[1]) <= 30 else ch
            out.append((book, 1, ch, last, start, r.end() if last != ch else at))
        return
    if not 0 < ch <= LAST[book]:
        return
    r = _RANGE.match(text, at)
    if r and ch < int(r[1]) <= LAST[book] and not re.match(r"[:.,]\d", text[r.end():]):
        if int(r[1]) - ch <= 12:
            out.extend((book, x, 0, int(r[1]) - ch, start, r.end()) for x in range(ch, int(r[1]) + 1))
        at = r.end()
    elif r or re.match(r"[^\W\d_]|\d|%|°|/\d|\.\d", text[at:at + 2]):
        return
    else:
        out.append((book, ch, 0, 0, start, at))
    if NAMES[book] == "Psalms":
        while True:
            j = re.compile(r"(?:\s?[,;]\s?(?:and\s|und\s|et\s|&\s)?|\s(?:and|und|et|&)\s)(\d{1,3})(?!\d)(?!\s?[:.,]\d)(?!%s\d)" % _DASH).match(text, at)
            if not j or not 0 < int(j[1]) <= 150 or _NEXT_BOOK.match(text, j.end()) or not _ENDS.match(text, j.end()) or re.search(r"\s", text[j.start():j.end()]) is None:
                return
            if m is not None and not re.match(r"(?:Pss|Psalms|Psalmen|Psaumes|Salmos)", m["clear"] or ""):
                return
            out.append((book, int(j[1]), 0, 0, j.start(1), j.end()))
            at = j.end()


# ---------------------------------------------------------------- Ugaritic tablets
_TAB = re.compile(r"(?<![A-Za-z])(KTU|CAT|CTA|ktu|cat|cta|Ktu)(?:\s?[²³⁴⁵¹]|[234](?=[\s:.]))?[\s:.]{0,3}(?=\d)")
_BARE = re.compile(r"(?<![\w.:/\u2013-])()(?=1\.\d{1,3}\s(?:VIII|VII|VI|IV|V|III|II|I)(?:\s|[:.]\s?)\d{1,3}(?!\d|\.\d))")
_ID = re.compile(r"([1-9])\.(\d{1,3})(?!\d)")
_SAME = set([1, 2, 3, 4, 5, 6, 10, 12, 14, 15, 16, 17, 18, 19, 23, 24])       # CTA numbers that became KTU 1.n
_COL = re.compile(r"(?:[\s.:,]{1,3}|\s?\()(?:cols?\.?\s)?(VIII|VII|VI|IV|V|III|II|I|viii|vii|vi|iv|v|iii|ii|i)(?![^\W_])\)?")
_LINE = re.compile(r"[\s.:,]{1,3}(?:lines?\s|ll?\.\s?)?(\d{1,3})(?![\d])(?!\.\d)")
_LINE_ONLY = re.compile(r"(?:\s?[:.]\s?|,?\s(?:lines?\s|ll?\.\s?))(\d{1,3})(?!\d)(?!\.\d)")


def _tablets(text, out):
    done = 0
    for m in sorted([*_TAB.finditer(text), *_BARE.finditer(text)], key=lambda m: m.start()):
        at, start = m.end(), m.start()
        if start < done:
            continue
        if m[1].upper() == "CTA":
            n = re.compile(r"(\d{1,3})(?!\d)").match(text, at)
            if not n or int(n[1]) not in _SAME:
                continue
            genre, tab, at = 1, int(n[1]), n.end()
            c = re.compile(r"\.([1-8])\.(\d{1,3})(?!\d)").match(text, at)      # CTA 5.1.14 = column I, line 14
            if c:
                _line(text, genre, tab, int(c[1]), int(c[2]), start, c.end(), out)
                continue
            _place(text, genre, tab, start, at, out)
            continue
        n = _ID.match(text, at)
        if not n:
            continue
        while n:
            genre, tab, at = int(n[1]), int(n[2]), n.end()
            r = re.compile(_DASH + r"(?:([1-9])\.)?(\d{1,3})(?!\d)(?!\.\d)").match(text, at)
            if r and (r[1] is None or int(r[1]) == genre) and tab < int(r[2]) <= tab + 40:
                out.extend((TABLET + genre, t, 0, int(r[2]) - tab, start, r.end()) for t in range(tab, int(r[2]) + 1))      # KTU 1.1-6
                at = r.end()
            else:
                at = _place(text, genre, tab, start, at, out)
            j = re.compile(r"\s?[;,]\s?(?:(?:and|cf\.|und|et)\s)?(?=[1-9]\.\d)|\s(?:and|or|und|et|&)\s(?=[1-9]\.\d)").match(text, at)
            n = _ID.match(text, j.end()) if j else None                             # "KTU 1.3 III 38; 1.5 I 1"
            if n:
                start = n.start()
        done = at


def _place(text, genre, tab, start, at, out):
    c = _COL.match(text, at)
    if not c:
        l = _LINE_ONLY.match(text, at)
        if l:
            return _line(text, genre, tab, 0, int(l[1]), start, l.end(), out)
        out.append((TABLET + genre, tab, 0, 0, start, at))
        return at
    while c:
        col, at = roman(c[1]), c.end()
        l = _LINE.match(text, at)
        if not l:
            out.append((TABLET + genre, tab, col * 1000, col * 1000 + ALL, start, at))
            return at
        at = _line(text, genre, tab, col, int(l[1]), start, l.end(), out)
        c = re.compile(r"\s?[;,]\s?(?:and\s)?()(VIII|VII|VI|IV|V|III|II|I|viii|vii|vi|iv|iii|ii)(?=[\s.:]{1,2}\d)").match(text, at)      # "; VI 3"
        if c:
            start, c = c.end(1), re.compile(r"(VIII|VII|VI|IV|V|III|II|I|viii|vii|vi|iv|iii|ii)").match(text, c.end(1))
    return at


def _line(text, genre, tab, col, line, start, at, out):
    book, base = TABLET + genre, col * 1000
    x = re.compile(_DASH + r"(VIII|VII|VI|IV|V|III|II|I|viii|vii|vi|iv|v|iii|ii|i)[\s.:]{1,2}(\d{1,3})(?!\d)").match(text, at)
    if x and roman(x[1]) >= col:                                  # "I 14-II 3"
        out.append((book, tab, base + line, roman(x[1]) * 1000 + int(x[2]), start, x.end()))
        return x.end()
    last = line
    r = _RANGE.match(text, at)
    if r:
        b = int(r[1])
        if b < line and len(r[1]) < len(str(line)):
            b = int(str(line)[:-len(r[1])] + r[1])
        if b > line:
            last, at = b, r.end()
    else:
        f = _FF.match(text, at)
        if f:
            last, at = line + (2 if f[1] == "ff" else 1), f.end()
    out.append((book, tab, base + line, base + last, start, at))
    while True:                                                   # further lines: "II 3, 12-15"
        j = re.compile(r",\s?(\d{1,3})(?!\d)(?!\s?[.:]\s?\d)").match(text, at)
        if not j or int(j[1]) <= last or not _follows(text, j.end()):
            return at
        line, at = int(j[1]), j.end()
        r = _RANGE.match(text, at)
        last = line
        if r and int(r[1]) > line:
            last, at = int(r[1]), r.end()
        out.append((book, tab, base + line, base + last, start, at))


# ---------------------------------------------------------------- what someone typed
def ask(q):
    """Read a search as a passage. Returns (book, chapter, first, last, other words) or None."""
    q = re.sub(r"\s+", " ", q.replace("\u201c", '"').replace("\u201d", '"')).strip()
    if '"' in q[:1] and '"' in q[-1:]:
        return None
    q = re.sub(r"^(ktu|cat|cta)[\s²³⁴⁵]*(?=\d\.\d)", r"\1 ", q, flags=re.I)
    t = re.match(r"(?:ktu|cat|cta)\b.*", q, re.I)
    if t:
        body = re.sub(r"^\w+", lambda m: m[0].upper(), q)
        body = re.sub(r"(?<=[\d\s.:])(viii|vii|vi|iv|v|iii|ii|i)(?=[\s.:]|$)", lambda m: m[0].upper(), body, flags=re.I)
        body = re.sub(r"^(\w+[²³⁴]?\s?\d\.\d{1,3})\s(\d)", r"\1:\2", body)         # "ktu 1.23 8"
        got = []
        _tablets(body, got)
        if not got or got[0][4] != 0:
            return None
        rest = body[max(g[5] for g in got):].strip(" ,;:.")
        g = got[0]
        return (g[0], g[1], g[2], got[-1][3] if got[-1][1] == g[1] else g[3], rest)
    for m in BOOK_ANY.finditer(q):
        if m.start() and q[m.start() - 1] != " ":
            continue
        book, before = _book_of(m), q[:m.start()].strip()
        if not book:
            continue
        after = q[m.end():]
        n = re.match(r"(\d{1,3}|[ivxlc]{1,8}\b)(?:\s?[:.,\u2236]\s?|\s)(\d{1,3})(?![\d])[a-d]?(?:%s(\d{1,3})(?!\d)[a-d]?(:\d{1,3}[a-d]?)?|\s?ff?\b\.?)?(?=$|[\s,;.])" % _DASH, after, re.I)
        if n:
            ch = int(n[1]) if n[1].isdigit() else roman(n[1])
            a, b = int(n[2]), ALL if n[4] else int(n[3] or n[2])      # "1:1-2:4" is looked up as the rest of chapter 1
            if b < a and len(n[3]) < len(n[2]):
                b = int(n[2][:-len(n[3])] + n[3])
            if 0 < ch <= LAST[book] and 0 < a <= b and (b == ALL or b <= most(book)):
                return (book, ch, a, b, _join(before, after[n.end():]))
        n = re.match(r"(\d{1,3})(?:%s(\d{1,3}))?(?=$|\s(?!\d))" % _DASH, after)
        far = int(n[2]) - int(n[1]) if n and n[2] else 0
        if n and n[2] and not (0 < far <= 12 and int(n[2]) <= LAST[book] or book in _SECTIONED and 0 < far <= 30):
            n = None                                           # longer ranges are not kept with their chapters
        if n and (m["clear"] or not before and not after[n.end():].strip()) and 0 < int(n[1]) <= (LAST[book] if book not in _SECTIONED else 30):
            rest = _join(before, after[n.end():])
            if rest and not (m["clear"] and len(m["clear"]) > 2):
                return None
            return (book, 1, int(n[1]), int(n[1]) + far, rest) if book in _SECTIONED else (book, int(n[1]), 0, far, rest)
    return None


def _join(a, b):
    return " ".join(x for x in (a.strip(" ,;:."), b.strip(" ,;:.")) if x)


def label(book, ch, a=0, b=0, short=False):
    """'Isaiah 27:1', 'Psalm 82', 'KTU 1.5 I 1–3'"""
    if book > TABLET:
        t = "KTU %d.%d" % (book - TABLET, ch)
        if not a:
            return t
        col = ("", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX")
        c, d, x, y = a // 1000, b // 1000, a % 1000, b % 1000
        if x == 0 and y == ALL:
            return "%s %s" % (t, col[c])
        t += (" %s " % col[c]) if c else ":"
        return t + str(x) + ("" if a == b else "–%d" % y if c == d else "–%s %d" % (col[d], y))
    name = (SHORT if short else NAMES)[book]
    if name == "Psalms":
        name = "Psalm"
    if not a:
        return "%s %d" % (name, ch)
    if b == ALL:
        return "%s %d:%d–end" % (name, ch, a)
    return "%s %d:%d%s" % (name, ch, a, "–%d" % b if b > a else "")
