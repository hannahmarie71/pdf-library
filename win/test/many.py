"""Makes 40 small PDFs, enough for the app to read several at the same time."""
import os, sys
os.makedirs(sys.argv[1])
for n in range(40):
    pages = 1 + n % 3
    objs = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Count %d/Kids[%s]>>" % (pages, b" ".join(b"%d 0 R" % (4 + 2 * i) for i in range(pages))), b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    for i in range(pages):
        lines = ["Study number %d, page %d, on Gen %d:%d and Isa 27:1." % (n, i + 1, n % 50 + 1, i + 1)] + ["The argument goes on for a while with ordinary words, line %d of this page." % k for k in range(30)]
        text = b"BT /F1 11 Tf 60 780 Td 14 TL " + b" ".join(b"(%s) Tj T*" % l.encode() for l in lines) + b" ET"
        objs += [b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Resources<</Font<</F1 3 0 R>>>>/Contents %d 0 R>>" % (5 + 2 * i), b"<</Length %d>>stream\n%s\nendstream" % (len(text), text)]
    out, at = b"%PDF-1.4\n", []
    for k, o in enumerate(objs, 1):
        at.append(len(out)); out += b"%d 0 obj%s endobj\n" % (k, o)
    x = len(out); out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1) + b"".join(b"%010d 00000 n \n" % a for a in at) + b"trailer<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % (len(objs) + 1, x)
    open(os.path.join(sys.argv[1], "Study Number %d - Writer%d - %d.pdf" % (n, n, 1980 + n)), "wb").write(out)
