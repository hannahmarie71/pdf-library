"""Tags inside the text: gods, people, places, texts and subjects that answer when the pointer rests on them.

Each row below is  "Name: other ways it is written".  Letters are plain (š = s and sh, ʿ and ʾ are left
out); a space also stands for a hyphen. A star marks names that people still have today: "David" is
only taken for the king when it isn't "David Noel Freedman" or "Milgrom, Jacob".
To add a name, add a row and raise VERSION in learn.py, so the library is read again.
"""
import re
import unicodedata

BEINGS = """
Yahweh: yhwh, jahwe, jhwh, yhwhs, jahwes, jhwhs, jahweh, yahwe, yahve, jahve, yhvh, jhvh, iahweh, jehovah
Yahweh of Teman: yhwh of teman, yahweh of the teman, yahweh teman, yhwh teman, yhwh of the teman
Yahweh of Samaria: yhwh of samaria, yahweh of shomron
El:
El Elyon: elyon, el elyon, elyon, god most high
El Shaddai: shaddai, shadday, schaddai, el shadday, saddai, sadday
Shaddayin: shaddayyin, shaddayin, shadayin, saddayin, saddayyin
El Olam:
El Roi:
El Berith: el berit, baal berith, baal berit
Elohim: ha elohim
Baal: baalu, balu
Hadad: adad, haddu, hadda, addu, baal hadad, baal haddu
Baal Zaphon: baal saphon, baal sapan, baal zephon, baal sapanu, baal sapon, baal tsaphon
Baal Shamem: baal shamayim, baalshamin, baal shamin, baalshamem, baal samem, baalshamayn, baal shamaim
Baal Peor: baal of peor
Asherah: athirat, aschera, atirat, asherahs, asherim, athiratu, atiratu, ashratu, asirat, asherata, aserah, asera
*Anat: anath, anatu
Astarte: ashtart, athtart, attart, ashtoreth, ashtoret, athtartu, aschtarte, ashtarte, astart, ashtarot
Athtar: ashtar, attar, astar
Ishtar: ischtar, istar
Inanna: inana
Mot: motu
Yam: yamm, yammu
Nahar: naharu
Leviathan: litan, lotan, livyatan, litanu, leviatan, liwyatan
Rahab:
Tannin: tunnan, tunnanu, tannim, tanninim
Behemoth:
Kothar-wa-Hasis: kothar, kothar wa khasis, kothar wa hasis, kotaru, kothar wa hassis, kothar and hasis
Resheph: reshef, rashap, resep, rasap, reschef, rashpu, raspu
Dagan: dagon
Shapshu: shapash, shapsh, sapsu, sapas, shapshu
Yarikh: yarih, yarihu, yarikhu
Nikkal: nikkal ib
Horon: hauron, horanu, hawron, haurun
Shahar and Shalim: shachar and shalim, sahar and salim, shahar, shachar
Eshmun: esmun
Melqart: melkart, milqart
Molech: moloch, molek
Milcom: milkom
Chemosh: kemosh, kamosh, kemosch, chemosch, kemos, kamos
Qos: qaus, qaws
Sîn: suen, nanna suen, nanna sin, sin
Nanna: nannar
Shamash: samas, schamasch
Marduk: merodach
Tiamat: tiamtu
Apsu: abzu
Kingu: qingu
Enki:
Ea:
Enlil: ellil
Anu:
Ninurta:
Nergal:
Ereshkigal: ereskigal
Dumuzi: tammuz
Nabu:
Ninhursag: ninhursaga, belet ili, ninmah
Nisaba: nidaba
Gula:
Ningishzida: ningiszida
Lamashtu: lamastu
Pazuzu:
Teshub: teshup, tessub, tesub, teshshub, tessup
Tarhunt: tarhunna, tarhunza, tarhunzas, tarhuntas, tarhunta
Hepat: hebat
Kumarbi:
Illuyanka: illuyankas
Ullikummi:
Telipinu: telepinu
Osiris:
Isis:
Horus:
Thoth:
Hathor:
Amun: amun re, amun ra, amon re, amon ra
Ptah:
Anubis:
Atum: re atum
Aten: aton
Sekhmet:
Bastet:
Maat:
Khnum:
Khonsu: chons
Bes:
Apophis: apep
Neith:
Sobek:
Nephthys:
Allah:
Allat: al lat, al ilat, alilat
Al-ʿUzza: al uzza, uzza
Manat: manah
Hubal:
Dushara: dhu shara, dusares, dhu l shara, dusara
Ruḍaw: ruda, rudaw, ruday
Almaqah: ilmuqah, ilumquh, almaqa
Mithra: mithras
Ahura Mazda: ohrmazd, auramazda
Zeus:
Kronos: cronus, cronos
Typhon: typhoeus
Poseidon:
Apollo:
Athena: athene
Aphrodite:
Hermes:
Dionysus: dionysos
Heracles: herakles, hercules
Adonis:
Hecate: hekate
Hades:
Ouranos: uranus
Prometheus:
Satan: ha satan, hassatan
Belial: beliar
Mastema:
Azazel: asael
Shemihazah: semihazah, shemyaza, semyaza, shemihaza, semihaza, shemhazai
Lilith:
Asmodeus: ashmedai
Beelzebul: beelzebub, baal zebub, baal zebul
*Michael the archangel: archangel michael, angel michael
*Gabriel the archangel: archangel gabriel, angel gabriel, jibril
Metatron:
Nephilim: nefilim
Rephaim: rapiuma, rapiu, refaim, rpum
Anakim: anaqim, anakites, enakim, sons of anak, anak
Zamzummim: zamzummin
Og of Bashan: og, king og, og king of bashan
Watchers: fallen watchers
Seirim: se irim, goat demons, goat demon
Gog: gog and magog, gog of magog
Magog:
Titans: titanomachy
Namtar:
Cherubim: kerubim, cherub, cherubs, keruvim, keruv, kerub
Seraphim: seraph, seraphs, serafim
Teraphim: terafim
Shedim: sedim
Iblis:
Jinn: djinn, jinni
Memra:
Holy Spirit: ruah ha qodesh, ruach ha kodesh, ruah haqodesh
Lady Wisdom: woman wisdom, personified wisdom, dame wisdom
Shekhinah: shekinah, shechinah, schechina, shekhina
Angel of Yahweh: angel of the lord, angel of yhwh, malak yhwh, malak yahweh, messenger of yahweh, messenger of yhwh
"""

PEOPLE = """
*Adam:
*Eve: adam and eve
Cain: kain
*Abel:
*Seth:
Enoch: henoch
*Noah:
Methuselah:
Lamech:
Shem:
Ham:
Japheth:
Nimrod:
*Abraham: abram
*Sarah: sarai
Hagar:
Ishmael: ismael
*Isaac:
*Rebekah: rebecca
*Jacob: jakob
Esau:
Laban:
*Rachel:
*Leah:
*Dinah:
*Reuben:
*Simeon:
*Levi:
*Joseph:
*Benjamin:
*Tamar:
Potiphar:
Melchizedek: melchisedek, melkizedek, melchisedec, malki sedeq, malki zedek
Lot:
*Moses: mose, moshe
*Aaron:
*Miriam:
Zipporah: tsipporah
Jethro: reuel, hobab
*Joshua: josua
*Caleb:
Balaam: bileam
Balak:
Phinehas: phineas, pinehas
Korah: qorah
Nadab and Abihu: nadab, abihu
*Eleazar:
*Ithamar:
*Deborah:
*Barak:
Jael:
Sisera:
*Gideon: jerubbaal
Abimelech: abimelek
Jephthah: jephtha
*Samson:
Delilah:
*Ruth:
*Naomi:
*Boaz:
*Hannah:
*Samuel:
*Eli:
*Saul:
*Jonathan:
*David: king david
Goliath:
*Michal:
*Abigail:
Bathsheba:
Uriah:
*Nathan:
Absalom:
*Amnon:
Joab:
*Abner:
*Solomon: king solomon
Hiram:
Zadok: sadoq, tsadok, zadoq
Abiathar:
Jeroboam:
Rehoboam:
Ahab:
Jezebel:
*Elijah: elia
*Elisha:
Naaman:
Jehu:
Athaliah:
Joash: jehoash
Amaziah:
Uzziah: azariah
Jotham:
Ahaz:
Hezekiah: hiskia
Manasseh: manasse
Josiah: josia
Huldah:
Jehoiakim:
Jehoiachin: jeconiah, coniah
Zedekiah:
Gedaliah:
*Isaiah: jesaja, deutero isaiah, second isaiah, trito isaiah, third isaiah
*Jeremiah: jeremia
*Baruch:
*Ezekiel: hesekiel, ezechiel
*Hosea:
Gomer:
*Joel:
*Amos:
Obadiah:
*Jonah: jona
*Micah:
*Nahum:
Habakkuk: habakuk
Zephaniah:
Haggai:
Zechariah: sacharja
Malachi:
*Daniel:
Belshazzar:
*Esther:
*Mordecai:
Haman:
*Ezra:
Nehemiah:
Sanballat:
Zerubbabel:
Sheshbazzar:
*Job: hiob
Elihu:
Eliphaz:
Bildad:
Zophar:
*Tobit:
*Judith:
Holofernes:
Ben Sira: jesus ben sira
Antiochus: antiochos, antiochus epiphanes
Judas Maccabeus: judas maccabaeus, judah maccabee
*Jesus: jesus christ, christ, jesus of nazareth
*Paul: apostle paul, saint paul, st paul
*Peter: apostle peter, saint peter, st peter, simon peter
Mary Magdalene:
John the Baptist:
*Judas: judas iscariot
Pontius Pilate: pilate
Herod: herod the great, herod antipas
Caiaphas:
Josephus: flavius josephus
Philo of Byblos: philon of byblos, herennius philo
Philo of Alexandria: philo, philo judaeus
Sanchuniathon: sanchouniathon, sanchuniaton
Origen: origenes
Eusebius:
*Jerome: hieronymus
Augustine:
Athanasius:
Tertullian:
Irenaeus:
Justin Martyr:
Clement of Alexandria:
Marcion:
Zarathustra: zoroaster
Herodotus:
Homer:
Hesiod:
Plato:
Aristotle:
Berossus: berossos
Manetho:
Lucian: lucian of samosata
Rashi: raschi
Ibn Ezra: abraham ibn ezra
Nahmanides: ramban
Maimonides: rambam
Kimhi: radak, kimchi, qimhi
Saadia Gaon: saadia, saadya, saadiah, saadya gaon, saadiah gaon
Rabbi Akiva: r akiva, r akiba, r aqiba, rabbi akiba, rabbi aqiba, akiva, aqiba
*Muhammad: prophet muhammad, mohammed, muhammed, mohammad, prophet mohammed
Abu Bakr:
Al-Tabari: tabari
Ibn al-Kalbi: hisham ibn al kalbi
Ibn Ishaq:
Ibn Hisham:
Hammurabi: hammurapi, king hammurabi
Sargon: sargon ii, sargon of akkad
Naram-Sin: naram suen
Shulgi: sulgi
Gudea:
Enheduanna:
Gilgamesh: gilgamesch, bilgames, gilgames
Enkidu:
Humbaba: huwawa
Utnapishtim: uta napishtim, utnapistim, uta napisti, ut napishtim
Ziusudra:
Adapa:
Etana:
Tiglath-pileser: tiglath pileser iii, tiglathpileser, tiglatpileser
Shalmaneser: salmaneser, salmanassar
Ashurnasirpal: assurnasirpal, asurnasirpal
Sennacherib: sanherib
Esarhaddon: asarhaddon
Ashurbanipal: assurbanipal, asurbanipal
Nabonidus: nabonid
Nebuchadnezzar: nebuchadrezzar, nebukadnezar
Nabopolassar:
Merodach-baladan: marduk apla iddina
*Cyrus: cyrus the great, cyrus ii
*Darius: darius i
Xerxes:
Artaxerxes:
Cambyses:
Alexander the Great:
Ptolemy: ptolemaios, ptolemy ii
Ramesses: ramses, rameses, ramesses ii, ramses ii, rameses ii
Merneptah: merenptah
Akhenaten: echnaton, akhenaton
Tutankhamun:
Thutmose: thutmosis, tuthmosis, thutmose iii, thutmosis iii
Amenhotep: amenophis, amenhotep iii, amenophis iii
Hatshepsut:
Shoshenq: shishak, sheshonq, shoshenq i
Taharqa: tirhakah, taharka
Necho: neco, necho ii
Mesha:
Omri:
Hazael:
Ben-Hadad: bar hadad
Rib-Hadda: rib addi, rib adda, rib haddi
Abdi-Heba: abdi hepa, abdi hiba
Labayu: labaya
Zimri-Lim:
Shamshi-Adad: samsi adad
Yarim-Lim:
Zakkur: zakur, zakir
Panamuwa: panammu
Kilamuwa: kulamuwa
Azatiwada: azitawadda, azitawada
Idrimi:
Suppiluliuma: shuppiluliuma, suppiluliumas
Mursili: murshili, mursilis
Hattusili: hattushili, hattusilis
Niqmaddu:
Niqmepa: niqmepuh
Ammistamru:
Ilimilku: ilimalku, elimelek, ilimilku the scribe
Kirta: keret, kirtu
Aqhat: aqhatu, aqht
Danel: daniilu, danilu, danil
Pughat: pugat, pughatu
Yatpan: yatupan, yatpanu
Hittites: hittite empire
Philistines:
Phoenicians:
Arameans: aramaeans
Canaanites:
Amorites: amurru
Edomites:
Moabites:
Ammonites:
Midianites:
Kenites: kenite, midianite kenite hypothesis, kenite hypothesis
Shasu: schasu, shosu
Habiru: hapiru, apiru, habiru apiru
Sea Peoples:
Hyksos:
Hurrians:
Levites: levite
Zadokites: zadokite
Aaronides: aaronide
Rechabites: rekabites
Nazirites: nazirite, nazarite
Essenes: essene
Pharisees: pharisee
Sadducees: sadducee
Samaritans:
Nabataeans: nabateans
Quraysh: quraish
"""

PLACES = """
Ugarit: ras shamra, ougarit
Ras Ibn Hani:
Kuntillet ʿAjrud: kuntillat ajrud, kuntilet ajrud, kuntilat ajrud, ajrud, horvat teman, kuntillet
Khirbet el-Qom: khirbet el kom, el qom
Deir ʿAlla: tell deir alla, deir allah
Elephantine: yeb, syene
Jerusalem: yerushalayim
Zion: mount zion, sion
Temple Mount:
City of David: silwan
Babylon:
Babylonia: babylonian empire
Babel: tower of babel
Nippur:
Uruk: erech, warka
Ur: ur of the chaldeans, ur of the chaldees, ur iii
Eridu:
Lagash: lagas
Kish:
Sippar:
Borsippa:
Larsa:
Isin:
Eshnunna:
Akkad: agade
Sumer:
Mesopotamia:
Anatolia: asia minor
Persia: persian empire, achaemenid empire
Dura-Europos: dura europus
Elam:
Susa:
Persepolis:
Assur: ashur, asshur
Nineveh:
Nimrud: calah, kalhu
Khorsabad: dur sharrukin
Assyria: assyrian empire, neo assyrian empire
Nuzi:
*Mari:
Ebla: tell mardikh
Emar: meskene
Alalakh: tell atchana
Carchemish: karkemish, karkamish
Aleppo: halab
Harran: haran
Hattusa: hattusha, bogazkoy, boghazkoy, hattusas
Zincirli: samal, zinjirli, zenjirli
Tell Fekheriye: tell fakhariyah, tell fekherye, tell fakhariya, tell fekheriyeh, tell fakhariyeh
Arslan Tash:
Karatepe:
Pyrgi:
Arpad:
Hamath:
Damascus:
Palmyra:
Byblos: gebal, jbeil
Tyre:
Sidon:
Carthage:
Phoenicia:
Cyprus: alashiya, alasiya
Crete:
Kition:
Egypt: ancient egypt
Memphis:
Thebes:
Amarna: el amarna, tell el amarna
Karnak:
Nubia:
Kush: cush
Avaris:
Sinai: mount sinai, mt sinai, sinai peninsula
Horeb: mount horeb, mt horeb
Serabit el-Khadim: serabit el khadem, serabit
Kadesh: kadesh barnea, qadesh, qadesh barnea
Goshen:
Canaan: land of canaan
*Judah: kingdom of judah
Judea: judaea
Yehud:
Samaria:
Galilee:
Negev: negeb
Transjordan:
Gilead:
Bashan:
Moab:
Ammon:
Edom:
Seir: mount seir, mt seir
Teman:
Paran: mount paran, mt paran
Midian: madian
Philistia:
Aram: aram damascus
Arabia:
Hazor:
Megiddo:
Shechem: sichem
Bethel: beth el
*Dan: tel dan, tell dan
Shiloh:
Gilgal:
Hebron: mamre
Beersheba: beer sheba
Lachish:
Arad: tel arad
Gezer:
Gibeon:
Gibeah:
Jericho:
Beth Shean: beth shan, bet shean, beisan
Beth Shemesh: beth shemes, bet shemesh
Beth Horon:
Ekron: tel miqne
Ashdod:
Ashkelon: ascalon, askelon
Gath: tell es safi
Gaza:
Mizpah:
Bethlehem:
Nazareth:
Capernaum:
Mount Carmel: mt carmel
Mount Hermon: hermon, mt hermon, sirion
Mount Nebo: mt nebo
Mount Zaphon: zaphon, sapan, saphon, sapanu, sapon, mount saphon, mount sapan, mt zaphon, mt saphon, jebel aqra, jebel el aqra, mount casius, mount cassius
Mount Ebal: ebal, mt ebal
Mount Gerizim: gerizim, mt gerizim, garizim
Lebanon:
Jordan River: river jordan
Dead Sea:
Red Sea: yam suf, sea of reeds, reed sea, yam suph
Euphrates:
Tigris:
Nile:
Qumran: khirbet qumran
Masada:
Ketef Hinnom:
Ein Gedi: en gedi
Timna:
*Petra:
Tayma: teima, taima, tema
Hegra: madain salih, madain saleh, al hijr
Dedan: al ula, dadan
Mecca: makka, makkah, mekka
Medina: yathrib
Hijaz: hejaz, hedjaz
Himyar:
Saba: sheba
Marib: mareb
Najran:
*Eden: garden of eden
Sodom: sodom and gomorrah
Ararat: urartu, mount ararat
Ophir:
Tarshish: tartessos, tarsis
Sheol: scheol, seol
Gehenna: gehinnom, hinnom valley, valley of hinnom, ben hinnom
Tartarus: tartaros
Dilmun: tilmun
"""

TEXTS = """
Enuma Elish: enuma elis, enuma elisch, enuma elish
Atrahasis: atra hasis, atramhasis, atra khasis, athrahasis
Epic of Gilgamesh: gilgamesh epic, gilgamesh epos
Descent of Ishtar: ishtars descent, descent of inanna, inannas descent
Ludlul bēl nēmeqi: ludlul
Babylonian Theodicy:
Erra Epic: epic of erra, erra and ishum, erra and isum, poem of erra
Laws of Hammurabi: code of hammurabi, hammurabis code, codex hammurapi, laws of hammurapi, code of hammurapi, codex hammurabi
Maqlu:
Šurpu: shurpu, surpu
Cyrus Cylinder:
Amarna Letters: el amarna letters, amarna tablets, amarna correspondence
Baal Cycle: baal epic, baal myth, baal myths, baalu cycle, baalu myth
Epic of Aqhat: aqhat epic, tale of aqhat, legend of aqhat, aqhat legend
Epic of Kirta: legend of keret, epic of keret, kirta epic, keret epic, legend of kirta, keret legend, kirta legend
Rephaim Texts: rapiuma texts, rpum texts
Mesha Stele: mesha stela, mesha inscription, moabite stone, mesa stele
Merneptah Stele: israel stele, merneptah stela, israel stela
Tel Dan Inscription: tel dan stele, tel dan stela, tell dan inscription, dan inscription
Siloam Inscription: siloam tunnel inscription
Gezer Calendar:
Lachish Letters: lachish ostraca
Arad Ostraca: arad letters
Sefire Treaties: sefire, sefire inscriptions, sefire treaty, sfire
Book of the Dead:
Pyramid Texts:
Coffin Texts:
Instruction of Amenemope: amenemope
Tale of Sinuhe: sinuhe
Report of Wenamun: wenamun, wen amun
Astarte Papyrus:
Song of the Sea:
Song of Deborah:
Song of Moses:
Blessing of Jacob:
Blessing of Moses:
Priestly Blessing: aaronic blessing, aaronide blessing
Decalogue: ten commandments
Covenant Code: book of the covenant, covenant collection
Holiness Code: holiness legislation, holiness school
Priestly Source: priestly document, priestly writing, priestly writings, priesterschrift, p source, priestly strand
Yahwist: jahwist, j source, yahwistic source
Elohist: e source, elohistic source
Deuteronomist: deuteronomists
Deuteronomistic History: dtrh, deuteronomistic historian, deuteronomic history
Documentary Hypothesis: neo documentary hypothesis, new documentary hypothesis
Primeval History: urgeschichte, primaeval history
Shema:
Masoretic Text: masoretic
Septuagint: lxx, septuaginta, old greek
Samaritan Pentateuch:
Peshitta: peshitto, peschitta
Vulgate:
Targum: targums, targumim, targum onqelos, targum neofiti, targum pseudo jonathan, targum jonathan, targum onkelos
Aleppo Codex:
Leningrad Codex: codex leningradensis
Hexapla:
Dead Sea Scrolls: qumran scrolls
Community Rule: rule of the community, manual of discipline, 1qs
War Scroll: 1qm, war rule
Temple Scroll: 11q19, 11qt, 11qta
Damascus Document: damascus covenant
Hodayot: thanksgiving hymns, 1qh, 1qha, hodayoth
Songs of the Sabbath Sacrifice: shirot olat hashabbat, sabbath songs, song of the sabbath sacrifice
Genesis Apocryphon: 1qapgen, 1q20
Melchizedek Scroll: 11qmelchizedek, 11qmelch, 11q13
Pesher Habakkuk: habakkuk pesher, 1qphab
4QMMT: miqsat maase ha torah, halakhic letter
Great Isaiah Scroll: 1qisaa, 1qisa
1 Enoch: book of enoch, first enoch, ethiopic enoch
Book of Giants:
Book of the Watchers: book of watchers
Parables of Enoch: similitudes of enoch, book of parables
Astronomical Book:
Animal Apocalypse:
Jubilees: book of jubilees
Aramaic Levi Document: aramaic levi
Letter of Aristeas:
Joseph and Aseneth:
Life of Adam and Eve:
Mishnah: mishna
Tosefta:
Babylonian Talmud: talmud, bavli, talmud bavli
Jerusalem Talmud: yerushalmi, palestinian talmud, talmud yerushalmi
Genesis Rabbah: bereshit rabbah, bereshit rabba, genesis rabba
Leviticus Rabbah: leviticus rabba, vayikra rabbah
Mekhilta: mekilta
Sifra:
Sifre: sifrei
Midrash: midrashim
Zohar:
Bahir: sefer ha bahir
Sefer Yetzirah: sefer yezirah, sefer yetsirah, sefer yesirah
Hekhalot: heikhalot, hekhalot literature
Pirqe Avot: pirkei avot, pirke aboth, pirqei avot
Qurʾan: quran, koran
Hadith: hadiths
Theogony: hesiods theogony
Iliad:
Odyssey:
De Dea Syria:
"""

SUBJECTS = """
Divine Council: divine assembly, heavenly council, council of el, assembly of the gods, heavenly court, council of yahweh, divine councils, council of the gods, assembly of el, council of yhwh, gotterrat
Sons of God: bene elohim, bene ha elohim, benei elohim, bene elim, sons of the gods, sons of el, bene haelohim, benei ha elohim
Host of Heaven: heavenly host, hosts of heaven, heavenly hosts
Combat Myth: chaoskampf, conflict myth, combat myths, chaos kampf, theomachy, theomachies
Two Powers in Heaven: two powers heresy, two powers theology
Gibborim:
Cosmic Mountain: mountain of god, mountain of the gods, holy mountain, mount of assembly, mountain of assembly, divine mountain, world mountain, cosmic mountains, holy mountains
Tree of Life: sacred tree, sacred trees, trees of life, cosmic tree, world tree
Storm God: storm gods, storm deity, storm deities, weather god, weather gods, wettergott
Cosmogony: cosmogonies, cosmogonic
Divine Kingship: sacral kingship, sacred kingship
Deification: divinization, divinisation, apotheosis, theosis
Divine Warrior: divine warriors
Theophany: theophanies, theophanic
Kabod: kavod, glory of yahweh, glory of yhwh
Image of God: imago dei, divine image
Anthropomorphism: anthropomorphic, anthropomorphisms
Tetragrammaton:
Name Theology: shem theology
Creation from Nothing: creatio ex nihilo, creation ex nihilo, creation out of nothing
Tohu wa-Bohu: tohu wabohu, tohu va vohu, tohu and bohu, tohu wa vohu, tohu vavohu
Tehom: tehomot
Firmament: raqia
Ruaḥ: ruah, ruach
Nefesh: nephesh, nepes, nepesh
Monotheism: monotheistic, monotheismus
Monolatry: monolatrous
Henotheism: henotheistic
Polytheism: polytheistic
Aniconism: aniconic
Ark of the Covenant: ark of yahweh, ark of god, ark narrative, ark of yhwh
Temple of Solomon: solomons temple, solomonic temple, first temple
Tabernacle: mishkan, tent of meeting
Holy of Holies: debir
High Places: bamot, bamoth
Standing Stones: massebah, massebot, masseboth, masseba, standing stone, massebeh
Ziggurat: ziggurats
Ephod:
Urim and Thummim: urim and tummim, thummim
Burnt Offering: burnt offerings
Purification Offering: hattat, hatta t, sin offering, sin offerings, purification offerings
Reparation Offering: guilt offering, guilt offerings, reparation offerings
Peace Offering: shelamim, peace offerings, well being offering, well being offerings, selamim
Scapegoat:
Day of Atonement: yom kippur, yom ha kippurim, yom hakippurim
Atonement: kipper, expiation
Child Sacrifice: child sacrifices, tophet, topheth
Passover: pesach, pesah
Sukkot: feast of booths, feast of tabernacles, sukkoth
Shavuot: feast of weeks, pentecost
Sabbath: shabbat, sabbaths, sabbat
New Moon: new moons
Akitu: new year festival, akitu festival
Marzeaḥ: marzeah, marzihu, marzih
Kispum: kispu
Mouth-Washing Ritual: mis pi, mouth washing, mouth opening, opening of the mouth
Sacred Marriage: hieros gamos
Ḥerem: herem, cherem
Circumcision: circumcised
Covenant: berit, covenants, covenantal
Ḥesed: hesed, chesed
Extispicy: extispicies, hepatoscopy
Apotropaic Magic: apotropaic
Incantation Bowls: magic bowls, incantation bowl, aramaic incantation bowls
Necromancy: necromancer, necromancers
Ancestor Cult: ancestor worship, cult of the dead, ancestor veneration, ancestor cults
Underworld: netherworld, nether world
Resurrection:
Babylonian Exile: babylonian captivity
Josiah’s Reform: josianic reform, josianic reforms, josiahs reforms, josiahs reform, deuteronomic reform
Cult Centralization: centralization of worship, centralization of the cult, cultic centralization, centralisation of the cult
Son of Man:
Ancient of Days:
Day of Yahweh: day of the lord, day of yhwh
Messiah: messianic, messianism, messiahs
Merkavah: merkabah, merkava
Conceptual Metaphor: conceptual metaphors, conceptual metaphor theory
Conceptual Blending: conceptual integration, blending theory
Image Schema: image schemas, image schemata
Speech Acts: speech act, speech act theory
Agency Detection: hyperactive agency detection
Theory of Mind:
Totemism: totem, totems, totemic
Animism: animistic
Shamanism: shaman, shamans, shamanic
Liminality: liminal
Rites of Passage: rite of passage
Proto-Semitic: proto west semitic, proto northwest semitic, proto central semitic
Northwest Semitic: north west semitic
Wayyiqtol: wayyiqtols
Ketiv and Qere: ketiv, kethib, qere, ketib, kethiv, ketiv qere
Begadkefat: begadkephat, bgdkpt
Canaanite Shift:
Matres Lectionis: mater lectionis
Hapax Legomenon: hapax legomena, hapax
Abecedary: abecedaries, abecedaria, abecedarium
Boustrophedon:
Proto-Sinaitic:
Cuneiform:
Safaitic:
Hismaic:
Dadanitic: lihyanite
Thamudic:
Taymanitic:
Sabaic:
Minaic:
Geʿez: geez
Eblaite:
Emesal:
"""

KINDS = ("Gods & people", "Places", "Texts & subjects")
_ROWS = ((0, BEINGS, True), (0, PEOPLE, True), (1, PLACES, True), (2, TEXTS, True), (2, SUBJECTS, False))
_SOFT = "ʾʿʼʻʽˀˁʹ"
_QUOTES = "’‘'`´῾᾽‛˓˒"


class _Even(dict):
    """One plain letter for every letter, so places in the text stay the same."""
    def __missing__(self, o):
        c = chr(o)
        if c in _SOFT or c in _QUOTES or unicodedata.combining(c):
            r = "'"
        elif c in "-‐‑‒–—−":
            r = "-"
        elif c in "əǝ":
            r = "e"
        else:
            r = (unicodedata.normalize("NFKD", c)[:1] or c).lower()[:1] or c
        self[o] = r
        return r


_EVEN = _Even()
INFO, _WHO = {}, {}                                    # name -> (kind, written with a capital, still used today);  plain way of writing -> name


def flat(s):
    """A name as it is looked up: plain letters, single spaces."""
    return " ".join(s.translate(_EVEN).replace("'", "").replace("-", " ").split())


for _kind, _rows, _proper in _ROWS:
    for _row in _rows.strip().splitlines():
        _name, _, _ways = _row.partition(":")
        _today = _name.startswith("*")
        _name = _name.lstrip("*")
        INFO[_name] = (_kind, _proper, _today)
        for _w in [_name] + _ways.split(","):
            if _w.strip():
                _WHO.setdefault(flat(_w), _name)
_BY_FIRST = {}
for _w in _WHO:
    _BY_FIRST.setdefault(_w.split(" ")[0], []).append(_w)
_FIRST = set(_BY_FIRST) | {w + "s" for w in _BY_FIRST}
_RX = {}


def _pattern(first):
    if first not in _RX:
        ways = sorted(_BY_FIRST[first], key=len, reverse=True)
        _RX[first] = re.compile(r"(?<![^\W_])(?<![^\W_]-)(?:%s)(?![^\W_])(?!'+[^\W_]{2})(?!-[^\W\d_])" % "|".join(r"[\s-]+'*".join("'*".join(map(re.escape, p)) for p in w.split(" ")) for w in ways))
    return _RX[first]


_SHORT_CAPS = {"LXX", "1QS", "1QM", "1QH"}
_SMALL_TOO = {"Seirim", "Cherubim", "Seraphim", "Teraphim", "Shedim", "Jinn", "Nephilim", "Rephaim", "Nazirites", "Levites", "Satan", "Elohim", "Asherah", "Tannin", "Sheol", "Targum", "Midrash", "Deuteronomist"}
_BOOKS = {"Isaiah", "Jeremiah", "Ezekiel", "Hosea", "Joel", "Amos", "Obadiah", "Jonah", "Micah", "Nahum", "Habakkuk", "Zephaniah", "Haggai", "Zechariah", "Malachi", "Daniel", "Dan", "Joshua", "Ruth",
          "Samuel", "Ezra", "Nehemiah", "Esther", "Job", "Tobit", "Judith", "Baruch", "Enoch", "1 Enoch", "Peter"}
_WITH = {"Zadok": re.compile(r"priest|David|Abiathar", re.I),          # Ran Zadok writes about Babylonian names
         "Og of Bashan": re.compile(r"Bashan|Sihon|Rephai|giant", re.I),          # "og" is "and" in Danish
         "Naaman": re.compile(r"Elisha|Gehazi|lepr|Rimmon|2 ?K(?:in)?gs 5|II Kings 5", re.I),          # and not Nadav Na'aman, the historian
         "Judas": re.compile(r"Iscariot|Jesus|disciple|betray|Maccab|apost|Gospel|Josephus|Hasmon|hanged|hung", re.I),          # in German also "of Judah"
         "Al-ʿUzza": re.compile(r"all[aā]t|man[aā]t|hubal|goddess|quraysh|al-.?uzz", re.I),          # and not the garden of Uzza
         "Gog": re.compile(r"Magog|\bEze?k?\b|Ezekiel|Hamon|apocaly|Revelation", re.I)}          # and Gog. a language
_THERE = {"haran", "samal"}                            # also a scholar's name and a language: only "in Haran", "from Haran"
_AT = re.compile(r"\b(?:in|from|at|near|towards?|left|leaves|leaving|reach(?:ed|es)?|via|king of|city of|kingdom of|god of|sin of|(?<!according )to)\s+[%s]*$" % (_SOFT + _QUOTES), re.I)
_ROMAN = re.compile(r"[IVX]+\b")
_NEXT = re.compile(r"\s+([^\W\d_][\w.’'-]*)")
_BEFORE = re.compile(r"([^\W\d_][\w’'-]*)([.,]?)\s+[%s]*$" % (_SOFT + _QUOTES))
_AFTER_LIST = re.compile(r"[\s\u200b]*(?:[,.;:)&(\d]|and\b|[A-Z]\.|$)")
_PRINTED = re.compile(r"\s?:\s+[^\W\d_]|,?\s+(?:1[5-9]|20)\d\d\b|,\s+(?:Israel|Palestine|Texas|Lebanon|Egypt)\b")
_MODERN = set("Alan Albert Alexander Amir André Andrew Ann Anna Anne Anthony Arthur Avi Ben Bernard Bruce Carol Charles Christopher Dale Dennis Donald Edward Elizabeth Eric Ernst Frank Friedrich Gary Geoffrey George Gerald Gregory Hans Harold Harry Helmut Henry Herbert Howard Hugh Ian James Jan Jean Jeffrey Jennifer John Jon Jose Julia Jürgen Karel Karen Karl Kegan Kenneth Klaus Laura Lawrence Lee Leonard Louis Marc Marcus Margaret Maria Mario Mark Martin Mary Mattias Menahem Michael Moshe Nicholas Oswald Otto Patrick Peter Philip Ralph Ray Raymond Richard Robert Roger Ronald Roy Rudolf Scott Shalom Simon Stephen Steven Susan Theodore Thomas Tim Tina Tom Victor Walter William Wolfgang Yair Yigael Yitzhak Ziony Zvi".split())
_EL_BEFORE = re.compile(r"\b(?:gods?|deity|deities|father|bull|high|of|and|to|by|with|for|from|that|as|between|is|was|name|called|or|than|both|whether|when|where|if|though|although|while|because|who|whom|like|against|before|under|after|since|but|"
                        r"dieu|gott|gottes|dios|und|von|vom|dem|des|als|mit|zu|et|que|par|avec)\s+[%s\"“(]*$" % (_SOFT + _QUOTES), re.I)
_EL_AFTER = re.compile(r"\s*(?:$|[,;)\]?!]|\.(?:\s|$)|[’']s?\b|\s[–—-]\s)|\s+(?:is|was|and|as|in|with|or|who|whose|has|had|himself|also|appears?|sits?|speaks|may|could|would|can|did|does|were|are|which|not|but|through|rather|then|became|remained|"
                       r"seems|gave|gives|made|took|takes|sent|sends|came|comes|said|says|sat|saw|worship|religion|epithets?|traditions?|imagery|figures?|deity|names?|the)\b")
_NOT_EL = re.compile(r"\b(?:de la|del|los|las|una|que|por|en el|con)\b")


def _fits(text, a, b, name, title=False):
    kind, proper, today = INFO[name]
    s = text[a:b]
    if proper and name not in _SMALL_TOO:
        if not any(w[:1].isupper() or w[:1].isdigit() for w in (w.lstrip(_SOFT + _QUOTES) for w in re.split(r"[\s‐‑–-]+", s))):
            return False
        if s.isupper() and len(s) <= 3 and s not in _SHORT_CAPS:
            return False
    before, after, bare = text[max(0, a - 28):a], text[b:b + 28], flat(s)
    if after[:2] == ".-" or before[-2:] == ": " and re.match(r",\s+(?:1[5-9]|20)\d\d", after) or name in _WITH and not _WITH[name].search(text) or s == "NABU":      # Ham.-Sem.; Berlin: Philo, 1999; the journal NABU
        return False
    if name in ("Aram", "Dan") and s == name and re.match(r"\.(?![’”\"')\]\d]|\s+[\"“‘(]?[A-Z]|\s*$)|\s+[ivxl]+\b|\.\s*(?:Heb|Ug|Akk|Arab|Syr|Eg|Eth)\b", after):          # Aramaic; Daniel
        return False
    if name == "Naaman" and (re.search(r"(?:Nadav|N\.)\s*$", before) or re.match(r",\s+(?:N\.|Nadav)|[’']?s?,?\s+\(?(?:19|20)\d\d", after)):
        return False
    if name in _BOOKS and re.match(r"\.?\s*\d", after):                         # Isaiah 27 is a chapter
        return False
    if bare in _THERE and s.isalpha() and "ʾ" not in s and not _AT.search(before) or bare == "debir" and s[0].isupper() or s == "Motu":      # Debir is a town, Motu a language
        return False
    if name == "El":                                                            # the god, not the Spanish article
        goes_on = _EL_AFTER.match(after)
        if s.lstrip(_SOFT) != "El" or len(_NOT_EL.findall(text)) > 3:
            return False
        return bool(goes_on if title or not before.strip() or re.search(r"[.;:(,“\"]\s*$", before) else _EL_BEFORE.search(before) and (goes_on or re.match(r"\s+[a-z]", after)))
    if name == "Sîn" and bare == "sin":                                    # the moon god, not a sin
        return s in ("Sîn", "Sı̂n") or s == "Sin" and bool(re.search(r"\b(?:god|deity)\s$", before))
    if name in ("Eve", "Lot") and (re.match(r"\s+of\b", after) or re.search(r"\b[Aa]\s+$", before)):
        return False
    if kind == 1:                                                              # Jerusalem: Magnes, 1987
        if _PRINTED.match(after) or re.search(r"\b(?:University|Museum|School|Institute|Academy) (?:of|in) $", before):
            return False
    if today and not title:
        if after[:1].isspace():
            m = _NEXT.match(after)
            if m and m[1][0].isupper() and not _ROMAN.match(m[1]):
                return " " in s                                               # "King David" is certain, "David Noel" isn't him
        if re.match(r",\s+[A-Z]\.", after):                                       # Saul, N.
            return False
        if re.search(r"\d\s*$|\b(?:First|Second|I|II)\s+$", before):                 # 1 Samuel is a book
            return False
        m = _BEFORE.search(before)
        if m and m[1][0].isupper():
            if len(m[1]) == 1 or m[2] == "" and m[1] in _MODERN:             # J. David, Shalom Paul
                return False
            if m[2] == "," and flat(m[1]) not in _WHO and _AFTER_LIST.match(after):          # Milgrom, Jacob.
                return False
    return True


_FIRSTS = {}                                           # name -> the first words of all its ways of writing


def may_have(text, name):
    """A quick look whether it is worth searching this text for the name."""
    t = text.lower().replace("`", "'") if text.isascii() else text.translate(_EVEN)
    if name not in _FIRSTS:
        _FIRSTS[name] = {w.split(" ")[0] for w, n in _WHO.items() if n == name}
    bare = t.replace("'", "")
    return any(w in bare and _pattern(w).search(t) for w in _FIRSTS[name])


def find(text, words=None, title=False):
    """Every name in a text, in order: [(name, start, end)]. `words`: its plain words, if they are known already.
    `title`: every word has a capital there, so that says nothing about who is meant."""
    if words is None:
        words = set(re.findall(r"[^\W_]+", text.translate(_EVEN).replace("'", "").replace("-", " ")))
    first = _FIRST & words
    if not first:
        return []
    t, hits = text.translate(_EVEN), []
    for w in {w if w in _BY_FIRST else w[:-1] for w in first} | {w[:-1] for w in first if w[-1] == "s" and w[:-1] in _BY_FIRST}:
        for m in _pattern(w).finditer(t):
            a, b = m.span()
            while a and text[a - 1] in _SOFT:
                a -= 1
            name = _WHO[" ".join(m[0].replace("'", "").replace("-", " ").split())]
            if _fits(text, a, b, name, title):
                hits.append((a, -b, name))
    hits.sort()
    out, last = [], 0
    for a, b, name in hits:
        if a >= last:
            out.append((name, a, -b))
            last = -b
    return out


def on_page(text):
    """The same for showing them on the page: [{t: as printed, q: name, k: kind, at: which of the identical words, of: how many there are}]."""
    seen = {}
    for name, a, b in find(text):
        seen.setdefault((text[a:b], name), []).append(a)
    out = []
    for (t, name), starts in seen.items():
        every = [m.start() for m in re.finditer(r"(?<![^\W\d_])%s(?![^\W\d_])" % re.escape(t), text)]
        out.append({"t": t, "q": name, "k": INFO[name][0], "at": [every.index(a) for a in starts if a in every], "of": len(every)})
    return out


def called(q):
    """The name someone typed, if it is one: "ras shamra" -> "Ugarit"."""
    q = q.strip().strip('"“”')
    return _WHO.get(flat(q)) if 1 < len(q) < 60 else None
