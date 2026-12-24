"""Automatic tags: what each PDF is mostly about.

A tag is given when a PDF comes back to a subject on far more of its pages than PDFs in this
library usually do, or when its title says so. Bible books come from the verses it discusses.
To change what is recognised, edit the lists below (plain lower-case letters, no accents).
"""
import re
import unicodedata
from collections import defaultdict

import names
import verses

SUBJECTS = """
Divine Council: divine council, divine assembly, sons of god, bene elohim, bene elim, heavenly court, heavenly council, council of el, assembly of the gods, divine beings
Combat Myth: chaoskampf, combat myth, divine warrior, conflict myth, chaos monster, sea monster, sea monsters, primordial combat, battle with the sea, chaos
Creation: creation, cosmology, cosmogony, cosmogonic, cosmological, primeval, schopfung, enuma elish
Monotheism: monotheism, monotheistic, monolatry, henotheism, polytheism, polytheistic, monotheismus
Divine Names: tetragrammaton, divine name, divine names, name theology, theonym, theonyms, epithet, epithets, name of yhwh, name of god
Divine Presence & Body: anthropomorphism, anthropomorphic, kabod, kavod, divine presence, theophany, theophanies, divine body, gods body, embodiment, divine image, cult image, cult statue
Temple: temple, temples, sanctuary, sanctuaries, tabernacle, shrine, shrines, high places, tempel
Priests & Holiness: priestly, holiness code, holiness school, holiness, priesthood, priests, zadokite, zadokites, aaronide, aaronides, levites, high priest
Sacrifice & Atonement: sacrifice, sacrifices, sacrificial, burnt offering, burnt offerings, hattat, kipper, kippur, atonement, suhne, expiation, sin offering, purification offering, scapegoat, offerings
Purity: impurity, purity, impure, pollution, purification, defilement, defiled, unclean, uncleanness
Ritual: ritual, rituals, rite, rites, ritualized, ritualization, ritually, liturgy, liturgical
Covenant: covenant, covenants, covenantal, berit, treaty, treaties, bund, vassal
Law: covenant code, laws, legal, law code, law codes, talion, casuistic, apodictic, jurisprudence, hammurabi, courts
Slavery: slavery, slave, slaves, enslaved, enslavement, manumission, debt slavery
Sabbath & Calendar: sabbath, sabbaths, shabbat, calendar, calendars, festival, festivals, passover, pesach, new year, akitu, sukkot
Prophecy: prophecy, prophecies, prophet, prophets, prophetic, oracle, oracles, prophetie
Wisdom Literature: wisdom literature, sapiential, wisdom, sage, sages, weisheit
Apocalyptic: apocalyptic, apocalypse, apocalypses, eschatology, eschatological, son of man, end times
Kingship: kingship, royal ideology, monarchy, monarchic, davidic, enthronement, coronation, konigtum
Pentateuch & Sources: pentateuch, pentateuchal, documentary hypothesis, yahwist, elohist, hexateuch, source criticism, source critical, nonpriestly, non priestly, neo documentarian, redaction
Deuteronomistic History: deuteronomistic, deuteronomist, deuteronomists, deuteronomistic history, dtrh, dtr
Textual Criticism: textual criticism, text critical, textual critics, vorlage, textual variants, variant readings, urtext, textkritik, textual history
Septuagint: septuagint, lxx, old greek, septuaginta
Masoretes & Pronunciation: masoretic, tiberian, masorah, masoretes, ketiv, kethiv, qere, tiberian vocalization, babylonian vocalization, reading tradition, saadya, cantillation
Dead Sea Scrolls: dead sea scrolls, qumran, 1qs, 1qm, 1qha, 11q19, 4qmmt, essene, essenes, yahad
Second Temple Judaism: second temple, hellenistic, hasmonean, hasmoneans, maccabean, josephus, philo, pseudepigrapha
Scribes & Literacy: scribal, scribes, scribe, literacy, scribalism, orality, scribal culture, scribal education, scribal school
Alphabet & Writing: alphabet, alphabetic, alphabets, abecedary, abecedaries, palaeography, paleography, paleographic, palaeographic, writing system, writing systems, script, scripts
Inscriptions: inscription, inscriptions, epigraphic, epigraphy, ostraca, ostracon, stele, stela, graffiti, graffito, bilingual
Historical Linguistics: proto semitic, sound change, sound changes, historical linguistics, comparative semitic, west semitic, northwest semitic, cognate, cognates, proto indo european, proto west semitic, language change
Phonology: phonology, phonological, phoneme, phonemes, vowel, vowels, consonant, consonants, sibilants, gemination
Grammar & Syntax: syntax, syntactic, morphology, morphological, clause, clauses, participle, infinitive, imperfect, wayyiqtol, qatal, yiqtol, noun, nouns, verbal system
Words & Etymology: etymology, etymological, etymologies, lexicography, lexical, lexicon, semantics, semantic, semantic field, lexeme, lexemes, polysemy
Metaphor & Mind: conceptual metaphor, metaphor, metaphors, metaphorical, cognitive linguistics, blending, conceptual blending, image schema, image schemas, frame semantics, source domain, target domain
Cognitive Science of Religion: cognitive science of religion, agency detection, counterintuitive, modes of religiosity, minimally counterintuitive, theory of mind, religious cognition, cognitive science
Anthropology: anthropology of religion, anthropological, anthropologist, anthropologists, ethnography, ethnographic, shaman, shamans, shamanism, totemism, animism, kinship, fieldwork
Magic & Divination: magic, magical, divination, divinatory, incantation, incantations, amulet, amulets, omens, omen, witchcraft, exorcism, sorcery, spell, spells, apotropaic
Demons & Evil: demon, demons, demonic, satan, belial, evil spirits, evil spirit, watchers, fallen angels, nephilim, giants, demonology
Angels: angel, angels, angelic, archangel, archangels, cherub, cherubim, seraphim, angelology, archangel michael, archangel gabriel, metatron
Death & Afterlife: sheol, netherworld, underworld, afterlife, resurrection, mortuary, ancestor cult, ancestor cults, funerary, rephaim, necromancy, the dead
Women & Gender: gender, women, woman, feminist, masculinity, female, goddess, goddesses, wives, femininity
War: warfare, herem, holy war, military, conquest, battle, war, wars, warrior
Exile & Persian Period: exile, exilic, persian period, achaemenid, yehud, postexilic, post exilic, diaspora, deportation
Canon & Reception: canon, canonical, canonization, reception history, intertextuality, intertextual, inner biblical, allusion, allusions, rewritten
Rabbinic Judaism: midrash, midrashic, talmud, talmudic, rabbinic, mishnah, rabbis, targum, targums, targumim, tannaitic, bavli, tosefta, genesis rabbah
Jewish Mysticism: kabbalah, kabbalistic, mysticism, mystical, zohar, merkavah, merkabah, hekhalot, sefer yetzirah, kabbalists
Christology & Early Church: christology, christological, trinity, early christianity, church fathers, patristic, nicene, creed, logos, incarnation
New Testament: new testament, gospel, gospels, pauline, paul, synoptic, jesus, disciples
Islam & Qur'an: quran, quranic, qurans, islam, islamic, hadith, surah, sura, suras, muslim, muslims, tafsir, muhammad, koran
Pre-Islamic Arabia: pre islamic, preislamic, safaitic, nabataean, nabatean, nabataeans, jahiliyya, thamudic, lihyanite, dadanitic, ancient north arabian, south arabian, sabaic, himyar, hismaic
Moon & Stars: moon, lunar, moon god, crescent, astral, zodiac, astronomy, astronomical, sun god, solar, stars, constellations
Storm Gods: storm god, storm gods, weather god, stormgod, hadad, adad, haddu, teshub, tarhunt, tarhunna, thunder
Myth: myth, myths, mythology, mythological, mythic, mythos, mythologies
Scripture & Theology: old testament theology, biblical theology, systematic theology, theology of, doctrine, theological interpretation, dogmatics
Archaeology: archaeology, archaeological, excavation, excavations, excavated, stratum, strata, pottery, iconography, seal impressions, material culture
Assyrian Empire: neo assyrian, assyrian empire, sennacherib, esarhaddon, ashurbanipal, tiglath, sargon, assyrians
Names & Onomastics: onomastics, onomastic, onomasticon, theophoric, personal names, personal name, anthroponyms, toponyms
Psychology & Brain: psychology, psychological, brain, neuroscience, neural, neuro, personality, cortex, emotion, emotions, participants
Philosophy & Theory: philosophy, philosophical, hermeneutics, hermeneutical, structuralism, lacan, foucault, derrida, phenomenology, epistemology, ontology, descartes, heidegger, wittgenstein
Curses & Blessings: curse, curses, cursed, blessing, blessings, imprecation, imprecations, priestly blessing
Ethnicity & Identity: ethnicity, ethnic, ethnogenesis, identity, identities, ioudaios, ethnos
Honor & Shame: honor, honour, shame, glory, dignity, honorable
"""

BEINGS = """
Yahweh: yahweh, yhwh, jahwe, jhwh, yahwism, yahwistic
El: el, el elyon, elyon, ilu, el shaddai, shaddai, el berith, el olam
Baal: baal, baalu, baals, baal cycle
Asherah: asherah, athirat, aschera, atirat, asherahs, asherim
Anat: anat, anath, anatu
Ishtar & Astarte: ishtar, astarte, athtart, inanna, ashtart, ashtoret, ashtoreth, attart
Mot & Yam: mot, yam, nahar
Leviathan: leviathan, litan, lotan, livyatan, behemoth, rahab
Marduk & Tiamat: marduk, tiamat, esagila
Mesopotamian Gods: enlil, enki, shamash, anu, ninurta, nergal, ea, dumuzi, tammuz, nanna, nabu
Egyptian Gods: osiris, horus, isis, amun, seth, thoth, hathor, aten, ptah, anubis, atum
Chemosh & Mesha: chemosh, kemosh, mesha, mesha stele, mesha inscription
Moses: moses, mose, mosaic
Abraham & Patriarchs: abraham, patriarchs, patriarchal, isaac, abram, sarah, hagar, ishmael
Jacob: jacob, esau, laban, penuel
David & Solomon: david, solomon, saul, davids, solomonic, absalom, bathsheba
Hezekiah & Josiah: hezekiah, josiah, manasseh, hezekiahs, josianic, josiahs
Enoch: enoch, enochic, azazel, 1 enoch, shemihazah
Jesus: jesus, christ, messiah, messianic
Paul: paul, pauline, pauls, paulus
Muhammad: muhammad, prophet muhammad, mohammed, meccan, medinan
Allah: allah, al lah, allat, al lat, al uzza, manat, hubal
Adam & Eve: adam, eve, garden of eden, eden, serpent
Balaam: balaam, balak, bileam
"""

PLACES = """
Ugarit: ugarit, ras shamra, ougarit
Kuntillet ʿAjrud: kuntillet, kuntillat, ajrud, khirbet el qom
Deir ʿAlla: deir alla, deir calla, deir allah, tell deir alla
Elephantine: elephantine, yeb, syene
Jerusalem: jerusalem, zion, city of david, temple mount, silwan
Babylon: babylon, babylonia, babylonian, babylonians, nebuchadnezzar
Assyria: assyria, assyrian, nineveh, assur, ashur
Sumer: sumer, sumerian, sumerians, uruk, nippur, lagash
Egypt: egypt, egyptian, egyptians, pharaoh, pharaohs, pharaonic, nile
Hittites & Anatolia: hittite, hittites, hatti, hattusa, anatolia, anatolian, luwian, hurrian, hurrians, urartu, urarteos, hurritas
Moab & Edom: moab, moabite, moabites, edom, edomite, edomites, ammon, ammonite, seir, teman
Midian & Sinai: midian, midianite, midianites, kenite, kenites, sinai, horeb, shasu, paran, timna
Philistines: philistine, philistines, philistia, ashkelon, ekron, gath, ashdod
Phoenicia: phoenicia, phoenician, phoenicians, tyre, sidon, byblos, punic, carthage, carthaginian
Aram & Syria: aram, arameans, aramaeans, damascus, zincirli, samal, hamath, syria, syrian
Mari, Ebla & Emar: mari, ebla, emar, eblaite
Canaan: canaan, canaanite, canaanites, amarna
Samaria: samaria, samaritan, samaritans, gerizim, shechem, bethel
Persia: persia, persian, achaemenid, cyrus, darius, xerxes
Greece & Rome: greece, roman empire, rome, homer, hesiod, homeric, athens, augustus, hellenistic
Arabia: arabia, arabian, arabs, mecca, hijaz, yemen, petra, tayma
"""

LANGUAGES = """
Hebrew: biblical hebrew, hebrew, late biblical hebrew, standard biblical hebrew, classical hebrew, hebraisch
Ugaritic: ugaritic, ktu, ugaritica, ugaritisch
Akkadian: akkadian, old babylonian, assyrian dictionary, akk, akkadisch
Aramaic: aramaic, imperial aramaic, targumic, aramaisch
Syriac: syriac, peshitta
Arabic: arabic, classical arabic
Egyptian: middle egyptian, late egyptian, old egyptian, demotic, hieroglyphs, hieroglyphic, hieroglyphics, hieratic
Coptic: coptic, sahidic, bohairic
Greek: ancient greek, koine, greek text, classical greek, greek verb
Sumerian: sumerian, emesal
Hittite & Luwian: hittite, luwian, hurrian, urartian
Phoenician & Punic: phoenician, punic
Ethiopic: ethiopic, geez, ethiopian semitic, amharic, tigrinya
South Arabian: sabaic, old south arabian, epigraphic south arabian, minaic, qatabanic, mehri, soqotri, jibbali
"""

GROUPS = (("Subjects", SUBJECTS, 5), ("Gods & people", BEINGS, 3), ("Places", PLACES, 2), ("Languages", LANGUAGES, 2))
MOST = 7
CONCEPTS = {}                                           # name -> (group, words)
for _group, _rows, _n in GROUPS:
    for _row in _rows.strip().splitlines():
        _name, _words = _row.split(": ", 1)
        CONCEPTS[_name] = (_group, [w.strip() for w in _words.split(",")])
_single, _phrase, _named = defaultdict(set), defaultdict(list), defaultdict(set)
for _name, (_group, _words) in CONCEPTS.items():
    for _w in _words:
        _who = names.called(_w)
        if _who and names.INFO[_who][0] < 2:             # a god, person or place: names.py knows the king from the author
            _named[_who].add(_name)
        elif " " in _w:
            _phrase[_w.split(" ")[0]].append((_w, _name))
        else:
            _single[_w].add(_name)
_known = set(_single) | set(_phrase)
_NOTHING = re.compile(r"\bin hono(?:u)?r of\b|exported from logos bible study|privacy policy and legal notice")      # a Festschrift isn't about honor
_TOKEN = re.compile(r"[^\W_]+")
_drop = {ord(c): None for c in "ʾʿʼʻʽˀˁʹ’‘'`´῾᾽‛˓˒"}
_drop.update({c: None for c in range(0x300, 0x370)})
_drop.update({0x1DC4: None, ord("-"): " ", ord("‐"): " ", ord("‑"): " ", ord("–"): " "})


def smooth(text):
    if text.isascii():
        return text.lower().replace("'", "").replace("-", " ")
    return unicodedata.normalize("NFKD", text.lower()).translate(_drop)


def words(text):
    """A text in plain letters, and the set of its words."""
    t = smooth(text)
    return t, set(_TOKEN.findall(t))


def on_page(text, known=None, who=None, title=False):
    """The names of the subjects mentioned in a text. `who`: the names in it, if they are known already."""
    t, every = known or words(text)
    if "honor of" in t or "honour of" in t or "logos bible" in t or "legal notice" in t:
        t = _NOTHING.sub(" ", t)
        every = set(_TOKEN.findall(t))
    if "war" in every and "und" in every and "der" in every:      # German: "was"
        every = every - {"war"}
    words_ = _known & every
    if who is None:
        who = {n for n, _, _ in names.find(text, every, title)}
    out, whole = set().union(*(_named[n] for n in who if n in _named)), None
    for w in words_:
        if w in _single:
            out |= _single[w]
        for p, name in _phrase.get(w, ()):
            if name not in out:
                if whole is None:
                    whole = (" %s " % " ".join(_TOKEN.findall(t))).replace(" the dead sea ", " dead sea ")
                if " %s " % p in whole:
                    out.add(name)
    return out


# ---------------------------------------------------------------- what kind of thing it is
def kind(title, author, extra, name, pages):
    t, x = (title or "").lower(), " %s " % (extra or "").lower()
    if re.match(r"(book )?reviews? (of|essay)\b|(book )?review( |:| —)|rezension", t) or re.search(r"\((book )?review\)|\breviewed by\b|^book reviews?$|\s[-–—]\s+review(?: by .*)?$|\((?:book )?review (?:by|of|article)\b", t) or re.search(r"\(review (?:by|of|article)\b", x):
        return "Review"
    if re.search(r"\b(ph\.? ?d\.?|dissertation|doctoral|master'?s) ?(thesis|dissertation)?\b|\bthesis\b", t + x):
        return "Thesis"
    if re.search(r"\b(dictionary|dictionaries|lexicon|concordance|encyclop\w+|glossary|wörterbuch|worterbuch|handwörterbuch|sign list)\b", t) and pages > 40:
        return "Dictionary"
    if re.search(r"\b(grammar|grammatik|grammaire|textbook|primer|intensive course|introduction to (biblical )?(hebrew|akkadian|aramaic|sahidic|ugaritic|syriac|coptic|classical))\b", t) and pages > 90:
        return "Grammar"
    if not (author or "").strip() and re.search(r"\b(volume|issue|vol\.?|number)\b", t) and re.search(r"\b(journal|testamentum|discoveries|quarterly|review|bulletin|zeitschrift|studies|jbl|annual|archiv)\b", t) and pages > 60:
        return "Journal issue"
    if re.search(r"\b(commentary|kommentar|anchor (yale )?bible|hermeneia|translation with introduction)\b", (t + x).replace("bible reference library", "")) and pages > 90:
        return "Commentary"
    return "Book" if pages >= 100 and not re.search(r"\bpp?\. ?\d+[-–]\d", x) else "Article or chapter"


# ---------------------------------------------------------------- deciding
_AMBIGUOUS = {"Samuel", "John", "Mark", "James", "Job", "Acts", "Numbers", "Judges", "Luke", "Titus", "Jude", "Daniel", "Joel", "Amos", "Micah", "Matthew", "Revelation", "Wisdom", "Ruth", "Joshua", "Esther", "Judith", "Baruch", "Jonah", "Ezra", "Nehemiah", "Jeremiah", "Hosea"}
_PAIRS = {"1 Samuel": "Samuel", "2 Samuel": "Samuel", "1 Kings": "Kings", "2 Kings": "Kings", "1 Chronicles": "Chronicles", "2 Chronicles": "Chronicles", "1 Corinthians": "Corinthians", "2 Corinthians": "Corinthians",
          "1 Thessalonians": "Thessalonians", "2 Thessalonians": "Thessalonians", "1 Peter": "Peter", "2 Peter": "Peter", "1 John": "Letters of John", "2 John": "Letters of John", "3 John": "Letters of John",
          "1 Maccabees": "Maccabees", "2 Maccabees": "Maccabees", "4 Maccabees": "Maccabees", "1 Timothy": "Timothy", "2 Timothy": "Timothy", "Wisdom": "Wisdom of Solomon"}
BIBLE = {i: _PAIRS.get(n, n) for i, n in verses.NAMES.items()}
_IN_TITLE = {}
for _i, _n in BIBLE.items():
    for _w in {_n, verses.NAMES[_i]}:                    # the short forms only count with a number: "Isa 27", not "Sir Thomas"
        if len(_w) > 2 and _w not in ("Wisdom", "Wis", "Song", "Mark", "Bar"):
            _IN_TITLE[_w] = _n
_IN_TITLE.update({"Psalm": "Psalms", "Psalter": "Psalms", "Qoheleth": "Ecclesiastes", "Qohelet": "Ecclesiastes", "Canticles": "Song of Songs", "Ben Sira": "Sirach", "Minor Prophets": "Book of the Twelve", "Book of the Twelve": "Book of the Twelve"})
_TITLE = re.compile(r"(?<!\w)(%s)(?!\w)" % "|".join(sorted(map(re.escape, _IN_TITLE), key=len, reverse=True)))


def spread(values, everyone):
    """Average and spread over all PDFs; those that never mention it count as 0."""
    n = max(1, everyone)
    mean = sum(values) / n
    return mean, max(0.04, (sum((v - mean) ** 2 for v in values) + (n - len(values)) * mean * mean) / n) ** 0.5 if values else 0.2


def decide(docs, counts, books):
    """docs: {id: (title, author, extra, name, pages, text pages)}; counts: {subject: {id: pages}}; books: {Bible book: {id: pages}}
    Returns {id: [(tag, group, how strongly)]}"""
    found = defaultdict(list)
    size = {d: max(1, v[5]) for d, v in docs.items()}
    many = sum(1 for v in docs.values() if v[5])
    titles = {d: on_page(v[0] or "", title=True) for d, v in docs.items()}
    for name, (group, _) in CONCEPTS.items():
        got = {d: n / size[d] for d, n in counts.get(name, {}).items() if d in docs}
        mean, wide = spread(list(got.values()), many)
        floor = max(0.2 if group != "Languages" else 0.3, mean + 1.3 * wide)
        for d, v in docs.items():
            share, pages, said = got.get(d, 0), counts.get(name, {}).get(d, 0), name in titles[d]
            if said and (share >= 0.02 or not v[5]) or share >= floor and pages >= (3 if size[d] > 4 else 2):
                found[d].append((name, group, (share - mean) / wide + (3 if said else 0)))
    for name in sorted(set(BIBLE.values()) | {"Book of the Twelve"}):
        got = {d: n / size[d] for d, n in books.get(name, {}).items() if d in docs}
        mean, wide = spread(list(got.values()), many)
        for d, share in got.items():
            if share >= max(0.25, mean + 1.4 * wide) and books[name][d] >= 3:
                found[d].append((name, "Bible books", (share - mean) / wide))
    out = {}
    for d, v in docs.items():
        title, named = v[0] or "", set()
        said = {_IN_TITLE[w] for w in _TITLE.findall(title)}
        for r in verses.find(title):
            if r[0] in BIBLE:
                said.add(BIBLE[r[0]])
                named.add(BIBLE[r[0]])
        for m in _TITLE.finditer(title):
            if re.search(r"\b(?:Book|Gospel|Additions?(?: [A-F])?) (?:of|to) (?:the )?$", title[:m.start()]):
                named.add(_IN_TITLE[m[0]])
        for name in sorted(said):
            share = books.get(name, {}).get(d, 0) / size[d]
            if name in _AMBIGUOUS and share < 0.15 and name not in named:
                continue
            old = next((t for t in found[d] if t[0] == name), None)
            if old:
                found[d].remove(old)
            found[d].append((name, "Bible books", (old[2] if old else 0) + 4))
        bible = sorted((t for t in found[d] if t[1] == "Bible books"), key=lambda t: -t[2])
        if len(bible) > 7 and not said:                                                  # a dictionary or handbook quotes them all
            bible = []
        keep, room = [(n, g, round(s, 2)) for n, g, s in bible[:3]], {g: n for g, _, n in GROUPS}
        for name, group, score in sorted((t for t in found[d] if t[1] != "Bible books"), key=lambda t: -t[2]):
            if room[group] and len(keep) < MOST:
                room[group] -= 1
                keep.append((name, group, round(score, 2)))
        keep.append((kind(*v[:5]), "Type", 1.0))
        out[d] = keep
    return out
