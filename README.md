# PDF Library

**For everyone with too many PDFs to keep in their head.** A calm, private reading room for your research library: search inside every article and book at once, see what a citation refers to without losing your page, highlight, take notes, and find out which of your PDFs cite each other.

Everything stays on your computer. No account, no cloud, no subscription, and your PDFs are never changed.

<a href="https://github.com/hannahmarie71/pdf-library/releases/latest/download/PDF-Library.zip"><img src="docs/download.svg" alt="Download for Mac" height="52"></a>
<a href="https://github.com/hannahmarie71/pdf-library/releases/latest/download/PDF-Library-Windows.exe"><img src="docs/download-windows.svg" alt="Download for Windows" height="52"></a>

**Mac:** Apple silicon or Intel, macOS 13.3 or later. **Windows:** 10 or 11, 64-bit. Nothing else to install.

<sub>Tested on an Apple silicon Mac with macOS 26 and on Windows Server 2025, which is Windows 11 underneath. Real Intel Macs, older versions of macOS and Windows 10 should work, but haven't been tried yet: if something doesn't, please [say so](https://github.com/hannahmarie71/pdf-library/issues).</sub>

## Opening it the first time

### On a Mac

1. Double-click the downloaded `PDF-Library.zip`, then drag **PDF Library** into your Applications folder.
2. Open it. macOS will say it can't check the app, because it isn't registered with Apple. Click **Done**.
3. Open **System Settings › Privacy & Security**, scroll down, and click **Open Anyway** next to PDF Library. You only do this once.
4. Choose the folder that holds your PDFs. Folders inside it are included. The first reading takes a few minutes, or longer for thousands of PDFs; you can already use it meanwhile.

### On Windows

1. Open the downloaded `PDF-Library-Windows.exe`. If Windows says it "protected your PC", that is because the app isn't registered with Microsoft: click **More info**, then **Run anyway**. You only do this once.
2. Click through the installer. It installs for you only and doesn't need an administrator.
3. Choose the folder that holds your PDFs.

If scans aren't recognised, Windows may lack text recognition for your language: add the language under **Settings › Time & language › Language & region**.

You can choose another folder later under **File › Choose PDF Folder…** The keys below are for a Mac; on Windows, use `Ctrl` instead of `⌘` and `Alt` instead of `⌥`.

## What it does

- **Search everything:** any word or phrase, in every PDF at once, with the sentence it stands in. Scanned pages are read by your own computer and become searchable too.
- **Citations at a glance:** rest the pointer on (Smith 2008) or a note number, and the full reference appears. If you own the cited work, one click opens it.
- **Who cites whom:** see which of your own PDFs cite the one you are reading.
- **Collections:** group PDFs by dragging, or by a rule such as “title contains *memory*, after 2010”, and search only those.
- **Highlights and notes:** five colors, notes, undo, daily backups, all kept outside your PDFs.
- **Find it online:** jump to the DOI page, your own library's catalog, or Google Scholar.
- **Quiet to look at:** black and white, with paper and night modes for the pages.

There are extras for some fields too: in [biblical studies and the ancient Near East](#extras-for-biblical-and-ancient-texts) it knows verses, tablets and Hebrew roots. They stay out of the way if you don't need them.

It was made for one scholar's library of about 1,700 PDFs, and written by Claude (Anthropic) at their direction.

## Using it

**Searching**

- **A word or phrase:** under “Inside every PDF”, type words, or a phrase in “quotation marks”.
- **With or without accents:** `Zizek` also finds Žižek.
- **Scans:** the computer reads the words on scanned pages itself, so they can be searched too.

**Collections**

- A collection is a group of PDFs to search in, such as the books for one course. The line **Collection** under the search box says which one is in use. Click it to choose another, or “All PDFs”. Every search then stays inside it: titles, words, roots, verses and highlights.
- **By rule:** choose “New collection…”, give it a name, and say what belongs in it: title, author, journal or publisher, year, length, type (book, article, review…), subject, or words inside. A comma means “or”. Words inside are whole words (`art` is not “article”); `ritual*` also finds rituals. The list shows at once what the rule finds. PDFs you add later join by themselves.
- **By dragging:** drag a PDF from the list, and your collections appear; let go on one, or on “New collection…”. ⌘-click takes several, ⇧-click a whole stretch. Files from Finder can be dropped too, if they are already in the library. Esc stops a drag.
- To take a PDF out, rest the pointer on it in the collection and click ×. What you put in or take out by hand always wins over the rule. The **About** card of an open PDF also has a tick box for each collection.
- “Edit” beside a name changes the name or the rule, or deletes the collection. Deleted ones can be brought back under “Recently deleted” in the same menu. The PDFs themselves are never touched. `⌘Z` undoes all of this.

**Names in the text**

- Names it knows (so far mostly from the ancient world: people, places, gods, texts), and Bible verses, are recognised on every page. Rest the pointer on one, or click it, to see which of your other PDFs discuss it. Only the first mention of a name on a page is underlined, but all of them respond.
- To see fewer, click “About” under the title and switch off a kind under “Clickable in the text”.

**Who cites whom**

- “Cited in 12” under a PDF's title lists your PDFs that cite it, with the pages. “Most cited here” is one of the ways to sort the list.

**Highlights and citations**

- **Highlight:** select text, then click a color or press `H` (last color) or `1`–`5`. Press `N` to highlight and write a note. Click a highlight to change its color, add a note, copy it with its source, or delete it. `⌘Z` undoes, `⇧⌘Z` redoes; that goes for notes and collections too. “Earlier versions” in the note box brings back text you replaced.
- **Highlighter pen:** the pen button, or `H` with nothing selected. Every selection is marked at once. `Esc` stops.
- **Scans and pictures:** hold `⌥` and drag a box. On scanned pages, just drag.
- **Highlights tab:** every highlight and note in all your PDFs. You can search them, filter by color or collection, and copy all of them for one PDF. Deleted ones can be restored under “Recently deleted”.
- **Citations:** rest the pointer on an underlined citation such as (Smith 2008), or on a note number. Click to keep the card open. “Show in bibliography” and “Go to note” jump there, and **Back** (`⌘[`) returns you. “Open this PDF” appears when you own the cited work.
- **Find it online:** a citation card has buttons for the work's **DOI** page, your **Library**'s catalog and Google **Scholar**. The first time you press Library, the app asks which library you use: search its catalog for the word `pdflibrary` and paste the address of the results page, or choose WorldCat, which shows libraries near you. “Change” is in the card behind the **Online** button. The **Online** button in the toolbar does the same for the PDF you are reading. They open in your browser.

**Looks**

- **Covers:** the **Covers** button above the list shows or hides them. The round logo takes you back to your shelf. In the list, covers are grey until you point at them.
- **Sidebar:** the button beside the moon, or `⌘\`, hides the list so only the page is left. `/` brings it back ready to search.
- **Page look:** the half-circle button switches between white pages, **Paper** (soft black and white, like e-ink) and night. The moon switches the whole app between light and dark.
- **Links** inside a PDF work. Web links open in your browser.

## Extras for biblical and ancient texts

- **A verse or tablet:** under “Inside every PDF”, type `Isa 27:1`, `Ps 82`, `Gen 6:1-4` or `KTU 1.5 I`. You get every PDF that discusses it, however it is written there (Isaiah 27:1, Is. 27,1, Jes 27,1). Add a word to narrow it: `Isa 27:1 Leviathan`.
- **A unit of chapters:** `Gen 1-11` or `Isa 24-27` finds the PDFs that discuss it as a whole first.
- **A Hebrew or Ugaritic word:** type `מלך`, `mlk`, `ḥesed`, `bʿl` or `ỉlm`. You get the word in all its forms, in Hebrew letters (with or without vowel points) and in transliteration. “Only exactly as I typed it” narrows it. Everyday spellings like `melek` or `hesed` are searched as usual, with the Hebrew word offered above the list. Several Hebrew words, like `בני אלהים`, are looked for side by side.
- **A root:** type `√qdš`, `√קדש`, `q-d-š`, `/y-ṯ-b/` or `root mlk`. You get every word from that root, and a dictionary entry for it comes first. If DULAT gives a related root in the other language, that is offered too (√yšb and y-ṯ-b).
- **Every spelling:** `Baal` also finds Baʿal and Baʻal, `sheol` also finds Šeʾôl. The list says what else was found, and “Exact spelling only” turns it off.
- **Someone, not just the word:** search `Mot` and choose “Only Mot, by name” to get the god and not the French word.
- **Ugaritic isn't in the download.** Ugaritic words and roots need word lists made from a dictionary under copyright; [Building it yourself](#building-it-yourself) says how to add them from your own copy.

Hints about these only appear when your library has such books.

## Where things are kept

On a Mac in `~/Library/Application Support/PDF Library/`, on Windows in `%LOCALAPPDATA%\PDF Library\` (removing the program leaves them there):

| File | What it is | Safe to delete? |
|---|---|---|
| `notes.db` | **Your highlights, notes and collections** | **No** |
| `backups/notes-YYYY-MM-DD.db` | A copy of `notes.db` from before each day's first change; the last 30 are kept | Old ones, yes |
| `backups/notes-latest.db` | A copy from shortly after your last change | No need |
| `sorted.db` | Which new PDFs were already brought in | Better not: copies you threw away would come back |
| `scans.db` | The words read from scanned pages | Yes, but reading them again takes about 20 minutes |
| `passages.db` | Verses, names, citations, words and subjects | Yes, it is rebuilt in a few minutes |
| `library.db` | Search index | Yes, it is rebuilt |
| `covers/` | Small pictures of first pages (roughly 25 MB) | Yes, they are remade |
| `refs.db` | Remembered citations for PDFs you've opened | Yes, it is rebuilt |
| `config.json` | Your settings: the folder with your PDFs (`library`), the folder new PDFs are copied from (`inbox`), and your library's catalog | Better not: the app would look for PDFs in `~/Documents/PDF Library` |

Highlights and collections follow a PDF by its contents, so renaming or moving the file keeps them. If `notes.db` is ever damaged or missing, the app restores the newest good backup when it opens and tells you. To go back to an older day yourself, quit the app and copy that backup over `notes.db`.

**What goes online:** nothing, except when you press a button. The DOI button sends that one work's title, author and year to Crossref, the public DOI registry, unless the DOI is already printed in the PDF. Library, Scholar and web links open in your browser.

- **New PDFs:** with an `inbox` folder in `config.json`, put new PDFs there. While the app is open (or when you next open it) each one is copied into the `library` folder as “Title - Author - Year - Journal 69, pp. 1-18”, and joins the collections whose rule it fits. Originals are never changed. Books, chapters and theses are named too (“Title - Author - Year - Publisher”), when at least two clues agree: the file's own name, its built-in details, the library data on the copyright page, or the printed first pages. If title and author can't be read for certain, the copy keeps its old name; about half of a mixed batch does, mostly scans and chapters without a title page. Exact duplicates are skipped, and a copy you rename or delete doesn't come back. Without an `inbox`, put PDFs straight into the `library` folder.
- **Needs:** the download has everything inside. If you build it yourself: `/usr/bin/python3` (Apple Command Line Tools) and `pdftotext`, `pdftohtml`, `pdftoppm` and `pdfinfo` (Homebrew `poppler`).

## Limits

- Names, types and subjects are recognised by rules, so now and then one is wrong. A PDF that doesn't belong in a collection can be taken out with ×.
- Names in the text come from a fixed list of about 800. Names in Hebrew or Greek letters, or split over two lines, aren't marked.
- A citation is only underlined when its author and year or title words are found in the same PDF; anything uncertain stays plain. “Cited in” misses works that are cited under another title.
- Text on scans can't be selected, but box highlights work. Reading scans works best for clearly printed Latin letters.

For biblical and ancient texts:

- Many Ugaritic grammars hide the special letters: in the file, bʿl is `b}l`, `bºl` or `b'l`. The app works out each book's own code by comparing it with DULAT. In poorly recognised books some words are still missed or misread.
- Hebrew words and roots follow the Hebrew Bible. A form that isn't in it (Qumran, inscriptions, later Hebrew) is matched by taking off prefixes and endings, which can go wrong. Forms spelled alike can't be told apart (מלך is also “he was king”). Hebrew on scans, and Hebrew in old fonts that are really Latin letters underneath, isn't found.
- In transliteration only words that match a known Hebrew or Ugaritic form are kept; some Akkadian and Arabic look-alikes slip in.
- A verse is found under the number printed in the PDF. Hebrew and English Bibles sometimes number differently (Mal 3:19 is Mal 4:1).
- Hebrew, Greek and Ugaritic letters on scans aren't read reliably.

## Building it yourself

1. Install Apple's Command Line Tools: `xcode-select --install`
2. Install [Homebrew](https://brew.sh), then `brew install poppler`
3. Download this repository, open Terminal in its folder, and run:

```bash
bash mac/build.sh
mkdir -p ~/Applications && cp -R "build/PDF Library.app" ~/Applications/
```

The settings are in `~/Library/Application Support/PDF Library/config.json`. `library` is the folder with your PDFs. `inbox` is optional: new PDFs you put there are **copied** into the library under a readable name.

```json
{
  "library": "~/Desktop/My PDFs",
  "inbox": "~/Desktop/New PDFs"
}
```

It also runs in a web browser, without building anything: `python3 server.py "~/Desktop/My PDFs"`. Scans are then only readable if you first run `swiftc -O mac/readscan.swift -o readscan`.

**Ugaritic:** searching Ugaritic words and roots needs word lists made from DULAT. The dictionary is under copyright, so they aren't included. If you own it, `words/make_ugaritic.py` makes them from your copy; do that before building. Hebrew works without it.

`mac/release.py` makes the version for download, with Python and the PDF tools inside.

**Windows:** with the .NET SDK and Inno Setup installed, run `win/build.ps1`. Every change on the `windows` branch is built and tried on a real Windows computer by GitHub; see `win/test/`.

## Source

| File | Purpose |
|---|---|
| `indexer.py` | Reads PDF text, builds and searches the index |
| `learn.py` | Goes through new PDFs in the background and fills `passages.db` |
| `verses.py` | Recognises Bible verses and tablet numbers |
| `names.py` | The list of gods, people, places, texts and subjects, and the rules for telling them from modern names |
| `topics.py` | Decides the type and subjects of each PDF |
| `groups.py` | Collections: their rules, and what is in them |
| `passages.py` | Answers searches for verses, names, other spellings and “cited in” |
| `scans.py` | Makes scans searchable, with `mac/readscan.swift` |
| `refs.py` | Finds citations, bibliographies and footnotes |
| `notes.py` | Stores highlights, notes and what was put into collections, with daily backups |
| `covers.py` | Makes the cover pictures |
| `online.py` | Looks up a DOI when you ask |
| `sorter.py` | Names new PDFs and copies them into the library |
| `server.py` | Local server, reachable only from this computer |
| `static/` | Interface (`app.js` reader, `marks.js` highlights, `peek.js` hover cards, `collections.js` collections, `about.js` the About card, `covers.js` covers) and the pdf.js viewer |
| `system.py` | What differs between a Mac and Windows |
| `win/` | Windows window and reader for scans, the installer, and its test |
| `mac/` | Mac app window, icon, reader for scans, `build.sh`, `install.sh` and `release.py` |

To add a name, add a row to the list in `names.py` and raise `VERSION` in `learn.py`; the library is then read again. Rebuild with `./mac/build.sh`, then run `./mac/install.sh`, which waits until the app has been quit.

**Word lists**

- `words/hebrew.tsv`: original work of the Open Scriptures Hebrew Bible, available at https://github.com/openscriptures/morphhb and https://github.com/openscriptures/HebrewLexicon (CC BY 4.0), rearranged.
- `words/ugaritic.tsv` and `words/often.tsv`: not included. `words/make_ugaritic.py` makes them from your own copy of DULAT. Keep them on your own computer; DULAT is under copyright.

**Other people's work in this repository**

- `static/vendor/`: [pdf.js](https://github.com/mozilla/pdf.js) by Mozilla (Apache License 2.0, in `PDFJS_LICENSE.txt`), with the character maps and fonts that come with it; their licenses are in the same folders.
- **In the download only:** Python, and the PDF tools from [Poppler](https://poppler.freedesktop.org) (GNU GPL), which run as separate programs. `PDF Library.app/Contents/Resources/tools-arm64/LICENSES` (and `tools-x86_64`) lists everything, with its license and source.

## License

MIT, see `LICENSE`. Two parts belong to others and keep their own licenses: `words/hebrew.tsv` (CC BY 4.0) and everything in `static/vendor/` (see the license files there).
