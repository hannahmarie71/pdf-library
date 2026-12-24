"""Hebrew and Ugaritic words and roots.

A word is known by its consonants, whether it is printed in Hebrew letters (מלך, מֶ֫לֶךְ) or in
transliteration (melek, mlk, ʾelōhîm, bʿl, yṯb, ỉlm). words/hebrew.tsv says which word every form in the
Hebrew Bible belongs to, and which root; words/ugaritic.tsv does so for Ugaritic, after DULAT.
"""
import os
import re
import unicodedata
from collections import Counter, defaultdict
from itertools import product
from math import log

HERE = os.path.dirname(os.path.abspath(__file__))
HEB = dict(zip("אבגדהוזחטיכלמנסעפצקרשתךםןףץ", "ʾbgdhwzḥṭyklmnsʿpṣqrštkmnpṣ"))
BACK = dict(zip("ʾbgdhwzḥṭyklmnsʿpṣqršt", "אבגדהוזחטיכלמנסעפצקרשת"))
ENDS = {"כ": "ך", "מ": "ם", "נ": "ן", "פ": "ף", "צ": "ץ"}
ALEPH, AYIN = "ʾʼʔˀˈ", "ʿʻʕˁ"
_LATIN = {**{c: c for c in "bgdhwzklmnspqrtyʾʿḥṭṣšḫṯḏẓġ"}, **{c: "ʾ" for c in ALEPH}, **{c: "ʿ" for c in AYIN}, "ś": "š", "ŝ": "š", "ḇ": "b", "ḡ": "g", "ḵ": "k", "f": "p", "v": "b", "ʸ": "y", "ʷ": "w", "ˢ": "s"}
_SHORT = set("aeiouəǝăĕĭŏŭᵃᵉⁱᵒᵘɛɔæáéíóúàèìòù")
_LONG_O, _LONG_E = set("ôōûūȏ"), set("êēîī")
_LONG_A = set("âā")
_VOWELS = _SHORT | _LONG_O | _LONG_E | _LONG_A | {"œ"}
POINTS = "\u0591-\u05bd\u05bf\u05c1\u05c2\u05c4\u05c5\u05c7\u200d\u200e\u200f\u034f"


def nfc(s):
    return s if s.isascii() or unicodedata.is_normalized("NFC", s) else unicodedata.normalize("NFC", s)


def heb_key(s):
    """The consonants of a word in Hebrew letters."""
    if any("\ufb1d" <= c <= "\ufb4f" for c in s):
        s = unicodedata.normalize("NFKD", s)
    return "".join(HEB[c] for c in s if c in HEB)


def in_hebrew(key):
    """מלך for mlk, if it can be written so."""
    out = "".join(BACK.get(c, "?") for c in key)
    return "" if "?" in out or not out else out[:-1] + ENDS.get(out[-1], out[-1]) if len(out) > 1 else out


# ---------------------------------------------------------------- the word lists
class Lists:
    """word number -> (language, as written, meaning, root, part of speech, how often); form -> {word number: how often}"""
    def __init__(self):
        self.lex, self.forms, self.uga, self.roots, self.lemma, self.cognate, self.sounds = {}, defaultdict(dict), defaultdict(dict), defaultdict(set), defaultdict(set), defaultdict(set), defaultdict(set)
        for r in self.rows("hebrew.tsv"):
            if r[0] == "L":
                n, w, xlit, pos, gloss, root, _, used, lang = int(r[1]), *r[2:10]
                k = heb_key(w)
                self.lex[n] = (lang, w, gloss, heb_key(root), pos, int(used))
                self.lemma[k].add(n)
                if root:
                    self.roots[heb_key(root)].add(n)
                if lang == "heb" and "Np" not in pos and xlit:
                    for s in spoken(xlit):
                        self.sounds[s].add(n)
            else:
                k = heb_key(r[1])
                for x in r[2].split():
                    a, b = x.split(":")
                    self.forms[k][int(a)] = self.forms[k].get(int(a), 0) + int(b)
        for k, ns in self.lemma.items():                 # the dictionary form, also of words that only occur in other forms
            for n in ns:
                if " " not in self.lex[n][1]:
                    self.forms[k].setdefault(n, 1)
        top, rows = 100000, list(self.rows("ugaritic.tsv"))
        verbs = {r[4].replace("-", "") for r in rows if r[2] == "vb"}
        for i, (w, no, pos, gloss, root, heb, forms) in enumerate(rows):
            n, k = top + i, uga_key(w.strip("/").replace("-", "")) if w[0] != "/" else root.replace("-", "")
            root = root.replace("-", "") or (k if k in verbs else "")
            if not root and heb and heb in self.lemma:   # bʕl has no verb in Ugaritic, but the Hebrew word has a root
                root = next((self.lex[h][3] for h in sorted(self.lemma[heb], key=lambda h: -self.lex[h][5]) if self.lex[h][3] == k), "")
            self.lex[n] = ("uga", w, gloss, root, pos, 0)
            if root:
                self.roots[root].add(n)
            self.lemma[k].add(n)
            for f in forms.split():
                self.uga[f][n] = 1
            if heb:
                self.cognate[heb].add(n)

    def rows(self, name):
        path = os.path.join(HERE, "words", name)
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                for line in f:
                    if line[0] != "#":
                        yield line.rstrip("\n").split("\t")


_lists = None


def lists():
    global _lists
    if _lists is None:
        _lists = Lists()
    return _lists


def plain(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s.lower()) if c.isalpha() and not unicodedata.combining(c) and c not in ALEPH + AYIN)


def spoken(xlit):
    """The ways a Hebrew word is written with plain letters: ḥesed -> hesed, chesed."""
    x = xlit.lower()
    out = {plain(x)}
    for way in ({"ḥ": "ch", "ḵ": "kh", "k": "k", "š": "sh", "ṣ": "ts"}, {"ḥ": "ch", "š": "sh", "ṣ": "tz"}, {"š": "sh", "ṣ": "s"}):
        out.add(plain("".join(way.get(c, c) for c in x)))
    return {s for s in out | {s + "h" for s in out if s.endswith("a")} if len(s) > 3}


def uga_key(w):
    return "".join("ʾ" if c in "ảỉủ" else _LATIN.get(c, "") for c in nfc(w.lower()))


# ---------------------------------------------------------------- one word in transliteration
_QUOTES = {"’": "ʾ", "‘": "ʿ", "'": "ʾ", "`": "ʿ"}
_EITHER = {"’": ("ʾ", "ʿ", ""), "'": ("ʾ", "ʿ", ""), "‘": ("ʿ", ""), "`": ("ʿ", "")}      # b'l may be bʿl
SPECIAL = set("ʾʿʔʕˀˁḥṭṣšśḫṯḏẓġảỉủḵḇ")


def latin_key(word, known, ugaritic=False):
    """The consonants of a transliterated word, choosing the spelling that is a real form. "" if there is none."""
    w = nfc(word.lower())
    parts, quotes, vowels, spoken_ = [], [], 0, any(c in _SHORT or c in _LONG_A or c in _LONG_E or c in _LONG_O for c in w)
    for i, c in enumerate(w):
        if c in "ảỉủ":
            if parts and parts[-1] == ("ʾ",) and w[i - 1] in ALEPH:      # ʾa, ʾi, ʾu
                continue
            parts.append(("ʾ",))
        elif c in _LATIN:
            k = _LATIN[c]
            parts.append(("d", "ḏ") if c == "ḏ" and spoken_ else ("t", "ṯ") if c == "ṯ" and spoken_ else ("g", "ġ") if c == "ḡ" else ("b", "w") if c == "v" else (k,))
        elif c in _QUOTES:
            parts.append(_EITHER[c])
            quotes.append(len(parts) - 1)
        elif c in _LONG_O or c in _LONG_E or c in _LONG_A:
            vowels += 1
            parts.append(("", "w") if c in _LONG_O else ("", "y", "h") if c in _LONG_E else ("", "h", "ʾ") if i == len(w) - 1 else ("", "ʾ") if c == "â" else ("",))
        elif c in _SHORT:
            vowels += 1
            if ugaritic and c in "aiu" and not (i and w[i - 1] in ALEPH):
                parts.append(("ʾ",))                          # "ilm", "aliyn" in older works
            elif c == "e" and i == len(w) - 1 or c in "ao" and i == len(w) - 1:
                parts.append(("", "h"))
            else:
                parts.append(("",))
        elif c in "-–‑":
            continue
        elif unicodedata.combining(c):
            continue
        else:
            return "", vowels
    if sum(1 for p in parts if len(p) > 1) > 7 or not parts:
        return "", vowels
    best, most = "", (0, 0)
    for p in product(*parts):
        k = "".join(p)
        for x in {k, re.sub(r"(.)\1", r"\1", k)} if vowels and not ugaritic else {k}:
            n = known(x)
            if n and (sum(1 for i in quotes if p[i]), n) > most:
                best, most = x, (sum(1 for i in quotes if p[i]), n)
    return best, vowels


def known_form(k):
    L = lists()
    return sum(L.forms[k].values()) + (2 if k in L.uga else 0) if k in L.forms else 1 if k in L.uga else 0


def known_uga(k):
    return 1 if k in lists().uga else 0


# ---------------------------------------------------------------- books whose fonts hide the special letters
# Many grammars look right on the page, but underneath bʿl is "b}l", "bºl", "b'l" or "b\x05l", each in its own way.
# Which sign stands for which letter is worked out for every PDF on its own: the reading that turns most of its
# words into words DULAT knows, and clearly more than any other reading does.
_PLAIN, _VOWEL = set("bgdhwzyklmnspqrt"), set("aiu")
_DOTTED = {"h": "ḥḫ", "t": "ṭṯ", "s": "ṣš", "d": "ḏ", "z": "ẓ", "g": "ġ"}
_ALONE = "ʾʿḥḫṭṯṣšḏẓġ"
_EDGE = ".,;:?!\"“”/—–|-·•=…"
_COUNTING = re.compile(r"\d+(?:st|nd|rd|th|[mfc]?[spd]|[mfc]\.?[spd]\.?|pl|sg|du)\.?")
_TWIN = {"š": "ṣ", "ṣ": "š", "ḥ": "ḫ", "ḫ": "ḥ", "ṭ": "ṯ", "ṯ": "ṭ"}
_WHOLE, _PIECE = re.compile(r"\S+"), re.compile(r"(?:[^\s.]|(?<=\{)\.(?=\}))+")      # tablets are often printed with a dot, not a space, between words
_GOES_ON = re.compile(r" (?:the|a|an|of|to|and|is|was|not|this|that|which|be|order|some|at|as)\b(?! \w*['’])| [^'’‘`]{0,120}(?<=[\w.,;:!?])['’](?![\w’'])")
_COMMON = set("ing and any all ally van ask art act add aid aim air ant apt arm ass its ill inn ink upon until unit us up is it in if as at an am sum sun hut hub but run gut put cut nut rub tub dug mug bin tin sin win kin pin din big dig pig bit hit sit lit kit wit him his did lid rid kid bid dim rim aus und ist mit bis ihn ihr zum zur nur hin ein man was hat mal das dans par pas sur aux qui iv vi vii viii ix xi xii xiv xvi vgl vss vv lxx jps jbl inv imv mng".split())


def _tokens(text, pieces=False, keep=""):
    """[(word, start, end)]. `pieces`: full stops part words too; `keep`: signs that are letters in this PDF, also at the edge of a word"""
    edge = "".join(c for c in _EDGE if c not in keep)
    for m in (_PIECE if pieces else _WHOLE).finditer(text):
        a, b = m.span()
        while a < b and text[a] in edge + "(":
            a += 1
        while b > a and (text[b - 1] in edge or text[b - 1] == ")" and ("(" not in text[a:b] or a > m.start() and text[a - 1] == "(")):      # m(n) keeps its bracket
            b -= 1
        if b - a > 2 and text[a] in "'‘’\"" and text[b - 1] in "'’\"":        # in quotation marks
            a, b = a + 1, b - 1
        if 2 <= b - a <= 11 and not _COUNTING.fullmatch(text, a, b):
            yield text[a:b], a, b


def _signs(w):
    """The letters and odd signs ("?" before them) of a word, or None if it can't be Ugaritic."""
    out = []
    for i, c in enumerate(w):
        if c in "[]⌈⌉\u00ad":
            continue
        if c in _PLAIN or c in _VOWEL:
            out.append(c)
        elif c in "eoEOAIUﬁﬂﬀﬃ" or c in "fvxjcFVXJC" and w[i + 1:i + 2] in _VOWEL:      # find, far, All
            return None
        else:
            out.append("?" + c)
    if out and out[0][1:].isupper() and _VOWEL.intersection(out):      # Day, Part, Paul
        return None
    return out


def _slot(us, i):
    """An odd sign is known by itself, and by whether a vowel follows: 'il has aleph, b'l has ayin."""
    return us[i] + (">" if i + 1 < len(us) and us[i + 1] in _VOWEL else "")


def _read(us, code):
    """The consonants a word may have under a code {(letter before or "", sign): letters}, the likeliest first."""
    outs = [""]
    for i, u in enumerate(us):
        if u[0] == "?":
            x = _slot(us, i)
            if i and (us[i - 1], x) in code:                 # a dot or line belonging to the letter before
                outs = [o[:-1] + c for o in outs for c in code[us[i - 1], x]]
            elif ("", x) in code:
                outs = [o + c for o in outs for c in code["", x]]
            else:
                return []
        elif u in _VOWEL:
            outs = [o if o.endswith("ʾ") else o + "ʾ" for o in outs]
        else:
            outs = [o + u for o in outs]
        if len(outs) > 24:
            return []
    return list(dict.fromkeys(outs))


_heads, _often = None, {}


def _worth(ks, short=False, lost=False):
    """(how good, consonants) of the best known reading. The first of equals, unless another is far commoner in DULAT;
    where letters are lost altogether (slm: slm or šlm?) simply the commonest."""
    global _heads
    L = lists()
    if _heads is None:
        _often.update((r[0], int(r[1])) for r in L.rows("often.tsv"))
        _heads = {k for k, ns in list(L.lemma.items()) + list(L.roots.items()) if any(L.lex[n][0] == "uga" for n in ns)}
    good = [(1.0 if k in _heads else 0.6, k) for k in ks if (len(k) > 2 or short and len(k) == 2) and (k in _heads or k in L.uga and len(k) > 2)]
    if not good:
        return 0, ""
    often = lambda x: _often.get(x[1], 0)
    if lost:
        return max(good, key=lambda x: (often(x), x[0]))
    first, top = max(good, key=lambda x: x[0]), max(good, key=lambda x: (x[0], often(x)))
    return top if often(top) > 5 * often(first) else first


def code_of(texts):
    """How this PDF writes the special letters of Ugaritic; {} if it isn't about Ugaritic or needs no such thing."""
    n = sum(1 for t in texts if _UGARIT.search(t))
    if n < 3 or n < 0.3 * len(texts) and (n < 10 or n < 0.08 * len(texts)):
        return {}
    count = Counter(w for t in texts for w, _, _ in _tokens(t))
    for t in texts:
        whole = {(a, b) for _, a, b in _tokens(t)}
        count.update(w for w, a, b in _tokens(t, True) if (a, b) not in whole)
    words = {w: us for w, us in ((w, _signs(w)) for w in count) if us and len(us) > 2 and any(u[0] == "?" for u in us) and any(u[0] != "?" for u in us)}
    at, real = defaultdict(set), {}                           # real: letters that are what they look like
    for w, us in words.items():
        for i, u in enumerate(us):
            if u[1:] and (u[1] in _LATIN and u[1] not in "fv" or u[1] in "ảỉủ"):
                real["", _slot(us, i)] = _LATIN.get(u[1], "ʾ")
            elif u[0] == "?" and not ((u[1:].isupper() or u[1] == "*") and not i):      # Krt and Hbr say nothing about k and h
                if not (u[1] in ".)‘" or unicodedata.normalize("NFD", u[1])[0] in "aeiouəɛɔ" and u[1] not in "ảỉủ") or _slot(us, i) == "?)>":      # brackets, full stops, other vowels
                    at["", _slot(us, i)].add(w)
                elif u[1] == "‘" and _slot(us, i) == "?‘":
                    at["", "?‘"].add(w)
                if i and us[i - 1] in _DOTTED:
                    at[us[i - 1], _slot(us, i)].add(w)
    at = {k: ws for k, ws in at.items() if len(ws) > 3 and k[1][1] != "?"}
    weigh = {}
    for w, us in words.items():
        v = sum(1 for u in us if u in _VOWEL)
        weigh[w] = (1 + log(count[w])) * (1 if v < 2 else 0.3 if v < 3 else 0.1)      # /baʿlu/ is not how Ugaritic itself is written
    code, strong = dict(real), 0
    for _ in range(4):
        new, strong = {}, 0
        for key, ws in at.items():
            tries = []
            for c in _DOTTED[key[0]] if key[0] else _ALONE:
                now = dict(code)
                now[key] = c
                if not key[0]:
                    now = {k: v for k, v in now.items() if k[1] != key[1] or k == key}
                all_ = good = 0
                for w in ws:
                    ks = _read(words[w], now)
                    if ks:
                        all_ += weigh[w]
                        good += weigh[w] * _worth(ks)[0]
                tries.append((good, good / all_ if all_ else 0, c))
            tries.sort(reverse=True)
            good, share, c = tries[0]
            mean = sum(x[1] for x in tries[1:]) / max(1, len(tries) - 1)
            least = 9 if key[1][1].isupper() or key[1][1].isdigit() else 20 if key[1][1] in "fvxj" else 4
            if good < least or not (share >= 0.3 or share >= 0.2 and good > 10 and share > 4 * mean) or not key[0] and share < 1.6 * mean + 0.05:
                continue
            if c not in "ʾʿ" and key[1][1] in _VOWELS and c in real.values():      # æ in a book that prints ṯ as ṯ
                continue
            strong = max(strong, good)
            both = c + "".join(x[2] for x in tries[1:2] if x[0] > 0.62 * good and x[0] >= least)
            twin = _TWIN.get(c)
            if twin and twin not in both:                     # one sign for š and ṣ? Then ṣ explains most of what š leaves over
                left, others = [w for w in ws if not _worth(_read(words[w], {**code, key: c}))[0]], {k: v for k, v in code.items() if key[0] or k[1] != key[1]}
                got = {x: sum(weigh[w] * _worth(_read(words[w], {**others, key: x}))[0] for w in left) for x in (_DOTTED[key[0]] if key[0] else _ALONE) if x != c}
                if got.get(twin, 0) >= 2 * least and got[twin] > 2 * max((v for x, v in got.items() if x != twin), default=0):
                    both += twin
            new[key] = (both, share)
        for key in list(new):                                 # a mark on the letter before, only if that explains more
            if key[0] and ("", key[1]) in new and new["", key[1]][1] >= new[key][1]:
                del new[key]
        new = {k: v[0] for k, v in new.items()}
        for key in [k for k in new if k[1][-1] == ">"]:       # before a vowel it is aleph, or what it is elsewhere too
            new[key] = "".join(c for c in new[key] if c == "ʾ" or c in new.get((key[0], key[1][:-1]), ""))
            if not new[key]:
                del new[key]
        new.update(real)
        if new == code:
            break
        code = new
    if strong < 12:                                           # it writes them as they are, or hardly writes any
        return {}
    have = set("".join(code.values()))
    if not have & {"ʾ", "ʿ"}:                                 # every book on Ugaritic has these; vocalised Hebrew and Akkadian texts don't pass
        return {}
    code["signs"] = {k[1][1] for k in code if k not in real}
    code["lost"] = {p: "".join(c for c in cs if c not in have) for p, cs in _DOTTED.items()}      # letters whose sign is gone altogether: "qds"
    return code


def coded(text, code):
    """The Ugaritic words on a page of such a PDF: [(consonants, 1, start, end)]"""
    out, bare = [], []
    known = lambda w: _worth(_read(_signs(w) or ["?"], code))[0]
    keep = "".join(code["signs"] & set(_EDGE) - set(".,;:?!"))      # “p“ is špš where “ is š
    dotted = [x for x in _tokens(text) if "." in x[0] and known(x[0])] if "." in code["signs"] else []      # t. for ṯ
    for w, a, b in sorted(dotted + [x for x in _tokens(text, True, keep) if not any(p < x[2] and x[1] < q for _, p, q in dotted)], key=lambda x: x[1]):
        if keep and (w[0] in keep or w[-1] in keep) and not known(w):      # an ordinary quotation mark after all
            while a < b and text[a] in keep:
                a += 1
            while b > a and text[b - 1] in keep:
                b -= 1
            w = text[a:b]
            if len(w) < 2:
                continue
        core = w.strip("[]⌈⌉'’‘`")
        if core in _COMMON and (core == w or w[0] not in "'’‘`" or _GOES_ON.match(text, b, b + 130)) or w == "'al" and text[max(0, a - 3):a] == "Ba ":      # [and], 'in the time of'
            continue
        us = _signs(w)
        if not us:
            continue
        if any(u[0] == "?" for u in us):
            good, k = _worth(_read(us, code), not any(u[1:].isupper() or u[1:].isdigit() for u in us))
            if good:
                out.append((k, 1, a, b))
        elif len(us) > 2 and w not in _NOISE and not (len(_VOWEL.intersection(us)) and us[0] not in _VOWEL and us[-1] not in _VOWEL):
            bare.append((w, us, a, b))
    if len({x[0] for x in out}) > 1 or len(out) == 1 and _UGARIT.search(text):
        for w, us, a, b in bare:                              # mlk, ilm: nothing odd about them, but Ugaritic is being quoted here
            good, k = _worth(_read(us, code))
            if not _VOWEL.intersection(us) or not good and us[0] in _VOWEL and not _VOWEL.intersection(us[1:]):      # ars: ʾrṣ
                good, k = _worth(["".join(p) for p in product(*("ʾ" if u in _VOWEL else u + code["lost"].get(u, "") for u in us))], lost=True)
            if good:
                out.append((k, 1, a, b))
    return out


# ---------------------------------------------------------------- finding them on a page
_HEBREW = re.compile(r"[\u05d0-\u05ea\ufb1d-\ufb4f][\u05d0-\u05ea\ufb1d-\ufb4f%s\u05f3\u05f4]*(?:[\"'׳״][\u05d0-\u05ea])?" % POINTS)
_POINTED = re.compile(r"[\u05b0-\u05bc]")
_WORD = re.compile(r"(?<![\w’‘'`\u200b-\u200d-])[ʾʿʔʕˀˁʼʻ’‘'`]?[^\W\d_][\w\u0300-\u036fʾʿʔʕˀˁʼʻ’‘'`]*")
_R = "[ʾʿʔʕˀˁʼʻʾbgdhwzḥḫṭẓyklmnsġpfṣqrśšṯtḏ’‘]"
_ROOT = re.compile(r"(?P<sign>√\s?|\*?/)?(?<![\w-])(?P<r>%s(?:[-‑–]%s){1,3})(?![\w-])(?P<end>/)?(?P<vb> (?:\([IVX]+\) )?vb\b)?" % (_R, _R))
_NAMED = re.compile(r"(?:√\s?|\b(?:[Rr]oots?|[Rr]acines?|Wurzeln?|[Vv]erbs?|Verbum)\s(?:[IVX]+[- ])?[*\"“‘(√]?)(?P<r>[\u05d0-\u05ea%s\ufb1d-\ufb4f]{2,14}|[ʾʿʔʕˀˁʼʻbgdhwzḥḫṭẓyklmnsġpṣqrśšṯtḏ]{2,4})(?![\w-])" % POINTS)
_AKKADIAN = re.compile(r"\bša\b|\bšumma\b|\b(?:šarr|bēl|awīl)[ui]|\bi-na\b|\ba-na\b")
_UGARIT = re.compile(r"Ugarit|Ougarit|KTU|CTA|\bCAT\b|DULAT|\bRS \d")
_ENTRY = re.compile(r"\s(?:\([IVX]+\)\s)?(?:n\.|adj\.|adv\.|vb\b|prep\.)")
_NOISE = set("pl sg ms mss ps st pr ph hb gn dn ld bk ln lw nt mt kg km cm mm ml ng th nd rd vs ns pp pn tn bh qh rh mh gk lxx tdnt bdb ktb bkn rdg msg ctx sbl bzaw vt".split()) - {"ktb"}
_NOISE |= set("my by try why dry spy sly shy ply pry cry fly sky gym lynx myth hymn nymph pygmy gypsy syzygy tryst lyn lynn kyd wyn wynn hyp lys".split())
_STOP = set("être même fête tête hôtel rôle dû où là à für über können müssen".split())


def on_page(text, code=None):
    """Every Hebrew and Ugaritic word on a page: [(consonants, kind, start, end)].
    kind 0: Hebrew letters, 1: transliteration, 2: named as a root, 3: heading of its own entry in a dictionary"""
    if code:                                                  # what the code explains counts before anything read letter by letter
        plain_ = on_page(text)
        was = {(k, a): kind for k, kind, a, _ in plain_}
        ours = [(k, max(kind, was.get((k, a), 0)), a, b) for k, kind, a, b in coded(text, code)]      # an entry of DULAT stays one
        taken = [(a, b) for _, _, a, b in ours]
        rest = [x for x in plain_ if not (x[1] == 1 and _cut(text, x[2], x[3], code["signs"])) and not any(a < x[3] and x[2] < b for a, b in taken)]
        return sorted(ours + rest, key=lambda x: x[2])
    out = []
    if text.isascii() and "-" not in text:
        return out
    for m in _ROOT.finditer(text):
        r = m["r"]
        k = "".join(_QUOTES.get(c) or _LATIN.get(c, "") for c in re.sub("[-‑–]", "", r))
        n = len(re.split("[-‑–]", r))
        if n < 3 and not (m["sign"] and (m["end"] or "√" in m["sign"])):
            continue
        out.append((k, 3 if m["vb"] else 2, m.start("r"), m.end("r")))
    for m in _NAMED.finditer(text):
        r = m["r"]
        k = heb_key(r) if r[0] >= "\u0590" and r[0] not in ALEPH + AYIN else "".join(_LATIN.get(c, "") for c in r)
        if 1 < len(k) < 5:
            out.append((k, 2, m.start("r"), m.end("r")))
    if any("\u05d0" <= c <= "\ufb4f" and (c <= "\u05ea" or c >= "\ufb1d") for c in text):
        hebrew(text, out)
    words = [m for m in _WORD.finditer(text) if m[0].lstrip(ALEPH + AYIN + "ʾʿ’‘'`")[:1].islower() or len(m[0]) == 1]
    odd = [m for m in words if SPECIAL.intersection(m[0]) or "ʾ" in m[0]]
    if odd:
        uga = bool(_UGARIT.search(text)) or sum(1 for m in odd if set("ảỉủ").intersection(m[0])) > 2
        rich, akkadian = len(odd) > 2, bool(_AKKADIAN.search(text))
        for m in words:
            w = m[0].rstrip("’‘'`")
            low = nfc(w).lower()
            special = SPECIAL.intersection(low)
            if len(low) < 2 or low in _STOP or len(low) > 18:
                continue
            bare = not any(c in _SHORT or c in _LONG_A or c in _LONG_E or c in _LONG_O for c in low)
            if not special and not (rich and bare and low.isascii() and (len(low) > 2 or uga) and low not in _NOISE) and not (rich and any(c in "āēīōūâêîôûǝəĕăŏ" for c in low)) and not (uga and rich and low.isascii() and re.fullmatch(r"[aiu]?[bgdhwzklmnspqrty]+(?:[aiu][bgdhwzklmnspqrty]*)?", low) and low[0] in "aiu" and len(low) > 2 and low not in ("in", "is", "it", "if", "us", "up", "un", "ill", "all", "and", "any", "ask", "arm", "art", "act", "ad", "add", "its", "inn", "ink", "until", "upon", "am", "an", "as", "at", "ab", "im", "ist", "und", "aus", "ihr", "ihn", "ins", "il", "la")):
                continue
            if akkadian and not bare and not re.search("[ʾʿʔʕˀˁḥ]", low):
                continue
            if special <= {"ʾ", "ʿ"} and w[0] in "’‘'`" and not bare:
                continue
            marked = set("ảỉủ").intersection(low)
            k = ""
            if marked or uga and bare:
                k, _ = latin_key(w, known_uga)
            elif uga and special and not re.search("[eoāēīōūâêîôûǝə]", low):      # arṣ, ʾaliyn
                k, _ = latin_key(w, known_uga, True)
            if not k and not marked:
                if not bare and re.search(r"(?:[ui]|um)$", low) and not re.search("[/*]$", text[max(0, m.start() - 1):m.start()]):
                    continue                                  # šarru, bēlum: Akkadian or Arabic
                k, _ = latin_key(w, known_form)
                if not k and uga and special and re.search("[aiu]", low):
                    k, _ = latin_key(w, known_uga, True)
            if not k and uga and low.isascii():
                k, _ = latin_key(w, known_uga, True)
            if len(k) < 2 or len(k) == 2 and not bare and not special:
                continue
            end = m.start() + len(w)
            out.append((k, 3 if uga and _ENTRY.match(text, end) and (k in lists().lemma) else 1, m.start(), end))
    out.sort(key=lambda x: (x[2], -x[1]))
    clean, last = [], -1
    for x in out:                                             # a root named as such is not counted again as a word
        if x[2] >= last:
            clean.append(x)
            last = x[3]
    return clean


def _cut(text, a, b, signs):
    """Is this only a piece of a word with odd signs in it? ("lm" in "¡lm")"""
    return text[a - 1:a] in signs or text[b:b + 1] in signs


def hebrew(text, out):
    """Words in Hebrew letters. In pointed text some PDFs put a space after every other letter: pieces are joined when that gives a real form."""
    toks = [(m.start(), m.end(), m[0]) for m in _HEBREW.finditer(text)]
    front = sum(1 for _, _, t in toks if t[0] in "ךםןףץ" and len(heb_key(t)) > 1)
    turned = front > 2 and front > 2 * sum(1 for _, _, t in toks if t[-1] in "ךםןףץ")      # printed backwards
    known = lists().forms
    i = 0
    while i < len(toks):
        a, b, t = toks[i]
        k = heb_key(t)[::-1] if turned else heb_key(t)
        j, best = i, None
        if _POINTED.search(t) and not turned and (len(k) == 1 or k not in known):
            kk, e = k, b
            while j + 1 < len(toks) and j - i < 5 and toks[j + 1][0] - e <= 1 and text[e:toks[j + 1][0]] in ("", " "):
                j += 1
                kk, e = kk + heb_key(toks[j][2]), toks[j][1]
                if kk in known and len(kk) > 1:
                    best = (kk, e, j)
                    if len(heb_key(toks[j + 1][2]) if j + 1 < len(toks) else "xx") > 1:
                        break
        elif not turned and i + 1 < len(toks) and _POINTED.search(toks[i + 1][2]) and len(heb_key(toks[i + 1][2])) == 1 and toks[i + 1][0] - b <= 1 and k + heb_key(toks[i + 1][2]) in known and t[-1] not in "ךםןףץ":
            best = (k + heb_key(toks[i + 1][2]), toks[i + 1][1], i + 1)
        if best:
            k, b, i = best
        if len(k) > 1:
            out.append((k, 0, a, b))
        i += 1


# ---------------------------------------------------------------- forms that are not in the Bible: Qumran, inscriptions, scholars' examples
_PRE = re.compile("(w?(?:kš|mš|lš|bš|š)?[hbklm]?h?)(?=..)")
_SUF = sorted("y k h w m n t km kn hm hn nw ym yn wt yw yk yh hw nh ty tm tn yhm yhn ykm ynw wtyw wtyk wtyh wtyhm wtynw wtm kh ykh wn th nm".split(), key=len, reverse=True)
_VERB = re.compile("([yt]|ʾ|n|ht|hn|h|yt|tt|nt|mt|m)(?=..)")


def guess(k):
    """The words an unknown form may belong to, by taking off prefixes and endings."""
    L, seen = lists(), []
    fronts = {""} | {m[0][:n] for m in [_PRE.match(k)] if m for n in range(1, len(m[0]) + 1)}
    for p in sorted(fronts, key=len):
        for s in [""] + _SUF:
            if s and not k.endswith(s) or len(k) - len(p) - len(s) < (2 if len(p) + len(s) < 2 else 3):
                continue
            core = k[len(p):len(k) - len(s) if s else None]
            if p + s and core in L.forms:
                seen.append((len(p) + len(s), core))
    if not seen:
        return {}
    least = min(n for n, _ in seen)
    out = {}
    for n, core in seen:
        if n == least:
            for w, c in L.forms[core].items():
                out[w] = max(out.get(w, 0), c)
    return out


# ---------------------------------------------------------------- what someone typed
SEMITIC = re.compile(r"[\u05d0-\u05ea\ufb1d-\ufb4f]")
_ASKED_ROOT = re.compile(r"(?:√\s*|(?:the\s+)?(?:root|racine|wurzel)\s+)(.+)|(.+?)\s+(?:root|wurzel)|/(\S+)/|(\S(?:[-‑–]\S){1,3})", re.I)


def strip_accents(w):
    """A pointed word without cantillation, to compare: מֶ֫לֶךְ = מֶלֶךְ"""
    return "".join(c for c in unicodedata.normalize("NFKD", w) if "\u05b0" <= c <= "\u05ea" and c != "\u05bd" and c != "\u05bf" or c in "\u05c1\u05c2")


def typed_key(w):
    """Consonants of a typed word in either script."""
    if SEMITIC.search(w):
        return heb_key(w)
    k = "".join("ʾ" if c in "ảỉủ" else _QUOTES.get(c) or _LATIN.get(c, "") for c in nfc(w.lower()) if c not in "-‑–")
    return k


def typed_roots(k):
    """The ways a root may be given: bnh = bny, qm = qwm, šwb."""
    L, out = lists(), [k]
    for x in ([k[:-1] + "y"] if k.endswith("h") else [k[:-1] + "h"] if k.endswith("y") else []) + ([k[0] + v + k[1] for v in "wy"] + [k + k[-1]] if len(k) == 2 else []) + ([k[0] + k[2]] if len(k) == 3 and k[1] in "wy" else []):
        if x in L.roots:
            out.append(x)
    return out


def ask(q):
    """Read a search as a Hebrew or Ugaritic word or root: {root: [roots]} or {words: {numbers}, key} or {phrase: [keys]}, or None."""
    q = re.sub(r"\s+", " ", q).strip().strip("\"“”")
    if not q or len(q) > 120:
        return None
    L = lists()
    m = _ASKED_ROOT.fullmatch(q)
    if m:
        w = next(g for g in m.groups() if g)
        k = typed_key(w) if not re.search(r"\s", w) else ""
        if m[4] and not all(x in _LATIN or x in _QUOTES or SEMITIC.match(x) for x in re.split("[-‑–]", w.lower())):
            return None
        if not 1 < len(k) < 5 or not SEMITIC.search(w) and len(k) != len(re.sub("[-‑–]", "", nfc(w))):
            return None
        return {"root": typed_roots(k), "typed": k}
    if SEMITIC.search(q):
        ws = [x for x in re.split(r"[\s\u05be]+", q) if heb_key(x)]
        if len(ws) > 1:
            return {"phrase": [heb_key(x) for x in ws]}
        k = heb_key(q)
        if len(k) < 2:
            return None
        same = L.lemma.get(k, set())
        if _POINTED.search(q):
            exact = {n for n in same if L.lex[n][0] != "uga" and strip_accents(L.lex[n][1]) == strip_accents(q)}
            same = exact or same
        return {"words": {n for n in same if L.lex[n][0] != "uga"} or likely(k), "key": k, "pointed": bool(_POINTED.search(q) and same)}
    if re.search(r"\s", q) or q.lstrip(ALEPH + AYIN + "ʾʿ’‘'`")[:1].isupper() or any(c.isdigit() for c in q):
        return None
    low = nfc(q.lower())
    bare = all(c in _LATIN or c in _QUOTES or c in "ảỉủ" for c in low)
    if not SPECIAL.intersection(low) and not (bare and low.isascii() and len(low) > 1 and low not in _NOISE and not set("fv").intersection(low)):
        return None
    marked = set("ảỉủ").intersection(low)
    k = latin_key(q, known_uga)[0] if marked or set("ḫṯẓġ").intersection(low) else ""
    if not k and low[0] in "aiu" and not re.search("[eoāēīōūâêîôûǝə]", low):
        k = latin_key(q, known_uga, True)[0]                 # arṣ
    k = k or latin_key(q, known_form)[0] or latin_key(q, known_uga, True)[0]
    if len(k) < 2:
        return None
    if bare:
        words = L.lemma.get(k) or likely(k)
    else:                                                    # with vowels: the very word, if the list writes it so
        words = {n for n in L.lemma.get(k, ()) if plain(low) in L.sounds and n in L.sounds[plain(low)]} or {n for n in L.lemma.get(k, ()) if L.lex[n][0] != "uga" or not re.search("[eoāēīōūâêîôûǝə]", low)} or likely(k)
    return {"words": set(words), "key": k} if words else None


def likely(k):
    """The words a form belongs to, without the far-fetched ones."""
    L = lists()
    f = dict(L.forms.get(k, {})) if k in L.forms else {} if k in L.uga else guess(k)
    all_ = sum(f.values()) or 1
    return {n for n, c in f.items() if c >= 0.1 * all_} | set(L.uga.get(k, ()))


def forms_of(words):
    """Every form of these words: {consonants: can it stand in Hebrew letters?}, leaving out forms that are nearly always something else."""
    L, out = lists(), {}
    words = set(words)
    for k, f in L.forms.items():
        mine = sum(c for n, c in f.items() if n in words)
        if mine and mine >= 0.2 * sum(f.values()):
            out[k] = True
    for k, f in L.uga.items():
        if words.intersection(f):
            out.setdefault(k, False)
    return out


def words_of_root(roots):
    L = lists()
    return set().union(*(L.roots.get(r, set()) for r in roots))


def hints(q):
    """Words that an everyday spelling may stand for: melek, hesed, rpum."""
    low, L = nfc(q.lower()), lists()
    if re.search("[āēīōūâêîôûəǝĕăŏ]", low) and low.isalpha():      # tôrâ
        low = plain(low)
    if not re.fullmatch(r"[a-z]{3,14}", low):
        return set()
    out = {n for n in L.sounds.get(low, ()) if L.lex[n][5] > 2}
    if not re.search("[eocfvxj]", low) and re.search("[aiu]", low) and len(low) > 3:
        k = latin_key(low, known_uga, True)[0]
        out |= {n for n in L.lemma.get(k, set()) | set(L.uga.get(k, ())) if L.lex[n][0] == "uga"} if "ʾ" in k else set()
    return out


def titles(words, most=8):
    """[{w: as written, g: meaning, l: language, q: what to search for}] for showing"""
    L, out, seen = lists(), [], {}
    for n in sorted(words, key=lambda n: (L.lex[n][0] == "uga", -L.lex[n][5], n)):
        lang, w, gloss, root, pos, used = L.lex[n]
        w = unicodedata.normalize("NFC", w).replace("\u05ab", "")
        gloss = "the name of God" if gloss == "Jehovah" else "" if len(gloss) < 2 or gloss[:3] in ("and", "the") and used < 3 else gloss
        if "Np" in pos and len(words) > 3 or lang != "uga" and not used:
            continue
        if w in seen:                                         # the same spelling: one entry with both meanings
            if gloss and gloss not in seen[w]["g"] and len(seen[w]["g"]) < 40:
                seen[w]["g"] += "; " + gloss
            continue
        seen[w] = {"w": w, "g": gloss, "l": lang, "q": "√" + root if w[0] == "/" else w}
        out.append(seen[w])
    return out[:most]
