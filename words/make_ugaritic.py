"""Makes the Ugaritic word lists from your own copy of DULAT (del Olmo Lete and Sanmartín, A Dictionary of the
Ugaritic Language in the Alphabetic Tradition, 3rd ed.), for use on your own computer. The dictionary is under
copyright, so neither it nor the lists come with this program: please don't share them.

    pdftotext DULAT.pdf dulat.txt
    python3 words/make_ugaritic.py dulat.txt

ugaritic.tsv: headword, number, part of speech, meaning, root, Hebrew cognate, attested forms
often.tsv:    how often each form stands in the dictionary
"""
import collections
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
L = open(sys.argv[1], encoding="utf-8").read().split("\n")
C = "ʔʕảỉủbgdḏhwzḥḫṭẓyklmnsśʿġpṣqršṯt"
MAP = {"ʔ": "ʾ", "ả": "ʾ", "ỉ": "ʾ", "ủ": "ʾ", "ʕ": "ʿ", "ś": "š"}
def key(w): return "".join(MAP.get(c, c) for c in w if c in C)
ROOT = re.compile(r"^/((?:[%s]{1,2}(?:\([^)]*\)|:\w)?-?){2,5})/ (?:\(([IVX]+)\) )?vb\b" % C)
HEAD = re.compile(r"^([%s]{1,12}(?:/[%s]{1,3}[%s]*)?(?:\([%s]\))?) (?:\(([IVX]+)\) )?(n\. (?:m|f)|n\.|adj\.|adv\.|prep\.|conj\.|pers\. pn|pn\.|num|card|interj|DN|TN|PN|GN|MN|functor|deictic|interr|neg|(?=1\) “))" % (C, C, C, C))
ents, cur = [], None
for l in L:
    m = ROOT.match(l) or HEAD.match(l)
    if m:
        cur = [m, l[m.end():] + " "]; ents.append(cur)
    elif cur and len(cur[1]) < 6000: cur[1] += l + " "
out, n = [], collections.Counter()
for m, text in ents:
    isroot = m.re is ROOT
    pos = "vb" if isroot else m[3]
    if pos in ("PN",): continue                          # personal names
    head = m[1]
    if isroot:
        rad = [re.sub(r"\(.*?\)|:\w", "", x) for x in head.split("-")]
        root = "-".join(key(r) for r in rad if r); w = "/%s/" % "-".join(r for r in rad if r)
    else:
        r = re.search(r"\(\s*<\s*(?:\(\?\)\s*)?(?:[\w. ]{0,14})?/((?:[%s]{1,2}(?:\([^)]*\)|:\w)?-?){2,5})/" % C, text[:900])
        root = "-".join(key(re.sub(r"\(.*?\)|:\w", "", x)) for x in r[1].split("-")) if r else ""; w = head
    g = re.search(r"“([^”]{1,160})”", text[:500]); gloss = g[1].strip(" ,;") if g else ""
    if len(gloss) > 44: gloss = gloss[:44].rsplit("," if "," in gloss[:44] else " ", 1)[0]
    if pos in ("DN", "TN", "GN", "MN"): gloss = {"DN": "divine name", "MN": "name of a month"}.get(pos, "place name")
    h = re.search(r"\bHb\.(?:,[^“”()]{0,40}?)? ([ʔʕbgdhwzḥṭyklmnsśpṣqršt/()]{2,9})[ ,;]", text[:900])
    heb = key(re.sub(r"\(.*?\)|/.*", "", h[1])) if h else ""
    forms = set()
    k = key(re.sub(r"/.*|\(.*?\)", "", head)) if not isroot else ""
    if k: forms.add(k)
    f = re.search(r"¶ Forms: (.*?)(?:\. (?=[A-ZGDŠN1★]|\d\))|$)", text)
    if f:
        body = re.sub(r"\([^)]*\)", " ", f[1])
        for t in re.findall(r"(?<![\w.])[%s]+(?:\{\.\}[%s]+)?(?![\w.])" % (C, C), body):
            if len(key(t)) > 1 or t in "ảỉủ": forms.add(key(t.replace("{.}", "")))
    forms -= {"šg", "pl", "sg", "g", "d", "n"}
    n["root" if isroot else "word"] += 1; n["with root"] += bool(root); n["with Hebrew"] += bool(heb)
    out.append("\t".join([w, m[2] or "", pos, gloss, root, heb, " ".join(sorted(forms))]))
open(os.path.join(HERE, "ugaritic.tsv"), "w", encoding="utf-8").write("# From the reader's own copy of DULAT (3rd ed.), for private use on this computer.\n" + "\n".join(out) + "\n")
print(dict(n))

sys.path.insert(0, os.path.dirname(HERE))
import roots  # noqa: E402  (it reads the list made above)
often = collections.Counter(k for a in range(0, len(L), 60) for k, _, _, _ in roots.on_page(" ".join(L[a:a + 60])))
with open(os.path.join(HERE, "often.tsv"), "w", encoding="utf-8") as f:
    f.write("# How often each Ugaritic form stands in the reader's own copy of DULAT; for private use on this computer.\n")
    f.writelines("%s\t%d\n" % (k, c) for k, c in sorted(often.items(), key=lambda x: (-x[1], x[0])) if c > 1)
print(len(often), "forms counted")
