"""Henry James, from Delphi Classics' EPUB of the complete works: fifty books in a folder of their own.

The novels, with the two he left unfinished, the tales in five volumes, the plays, the travel writing, the criticism, the
letters and the three books of memoirs, then what others wrote about him. Covers are drawn, as boards with a paper label.
"""
import html, json, re, zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import pymupdf
from common import squash
from import_austen import draw
from import_dostoyevsky import text_of, trim
from import_ideas import swap
from import_novels import Novel, plain
from openings import Openings
from orwell_capitals import titled

FOLDER, EDITION = "Henry James", "Delphi Classics, 2013"
GREEN, BLUE, RED, BROWN, SLATE, PLUM, OCHRE = (.30, .40, .32), (.24, .33, .46), (.50, .23, .22), (.42, .32, .24), (.33, .38, .42), (.40, .27, .37), (.60, .47, .25)


def book(id, title, said, first, last, color, lines, year, kind="novel", label="a novel"):
    return dict(id=f"james-{id}", title=title, said=said, files=(first, last), kind=kind, cover=(color, lines.split("|"), label, year))

# The files of each book, from the publisher's introduction to the last page; the kind of book; and the words of its label.
BOOKS = [
    book("watch", "Watch and Ward", "First published in 1871; as a book, 1878", 6, 21, GREEN, "WATCH|AND WARD", "1878"),
    book("roderick", "Roderick Hudson", "First published in 1875", 22, 39, BLUE, "RODERICK|HUDSON", "1875"),
    book("american", "The American", "First published in 1877", 40, 68, RED, "THE|AMERICAN", "1877"),
    book("europeans", "The Europeans", "First published in 1878", 69, 84, OCHRE, "THE|EUROPEANS", "1878"),
    book("confidence", "Confidence", "First published in 1879", 85, 118, PLUM, "CONFIDENCE", "1879"),
    book("washington", "Washington Square", "First published in 1880", 119, 157, SLATE, "WASHINGTON|SQUARE", "1880"),
    book("portrait", "The Portrait of a Lady", "First published in 1881; the revised New York Edition, 1908", 158, 220, GREEN, "THE PORTRAIT|OF A LADY", "1881"),
    book("bostonians", "The Bostonians", "First published in 1886", 221, 267, BROWN, "THE|BOSTONIANS", "1886"),
    book("casamassima", "The Princess Casamassima", "First published in 1886", 268, 314, RED, "THE PRINCESS|CASAMASSIMA", "1886"),
    book("reverberator", "The Reverberator", "First published in 1888", 315, 331, OCHRE, "THE|REVERBERATOR", "1888"),
    book("muse", "The Tragic Muse", "First published in 1890", 332, 394, PLUM, "THE|TRAGIC MUSE", "1890"),
    book("other-house", "The Other House", "First published in 1896", 395, 434, SLATE, "THE|OTHER HOUSE", "1896"),
    book("poynton", "The Spoils of Poynton", "First published in 1897", 435, 460, BLUE, "THE SPOILS|OF POYNTON", "1897"),
    book("maisie", "What Maisie Knew", "First published in 1897", 461, 496, GREEN, "WHAT|MAISIE KNEW", "1897"),
    book("awkward", "The Awkward Age", "First published in 1899", 497, 537, OCHRE, "THE|AWKWARD AGE", "1899"),
    book("fount", "The Sacred Fount", "First published in 1901", 538, 555, BROWN, "THE|SACRED FOUNT", "1901"),
    book("dove", "The Wings of the Dove", "First published in 1902", 556, 599, SLATE, "THE WINGS|OF THE DOVE", "1902"),
    book("ambassadors", "The Ambassadors", "First published in 1903", 600, 640, BLUE, "THE|AMBASSADORS", "1903"),
    book("bowl", "The Golden Bowl", "First published in 1904", 641, 688, OCHRE, "THE|GOLDEN BOWL", "1904"),
    book("outcry", "The Outcry", "First published in 1911", 689, 714, RED, "THE|OUTCRY", "1911"),
    book("family", "The Whole Family", "First published in 1908", 715, 731, GREEN, "THE|WHOLE FAMILY", "1908", label="by twelve authors"),
    book("tower", "The Ivory Tower", "First published, unfinished, in 1917", 733, 749, BROWN, "THE|IVORY TOWER", "1917", label="unfinished"),
    book("past", "The Sense of the Past", "First published, unfinished, in 1917", 750, 759, PLUM, "THE SENSE|OF THE PAST", "1917", label="unfinished"),
    book("tales-1", "The Tales, 1864–1874", "The first of five volumes, in the order he published them", 763, 837, BLUE, "THE TALES", "1864–1874", "tales", "volume one"),
    book("tales-2", "The Tales, 1874–1884", "The second of five volumes, in the order he published them", 838, 933, GREEN, "THE TALES", "1874–1884", "tales", "volume two"),
    book("tales-3", "The Tales, 1884–1891", "The third of five volumes, in the order he published them", 906, 1009, RED, "THE TALES", "1884–1891", "tales", "volume three"),
    book("tales-4", "The Tales, 1892–1898", "The fourth of five volumes, in the order he published them", 1010, 1184, BROWN, "THE TALES", "1892–1898", "tales", "volume four"),
    book("tales-5", "The Tales, 1898–1910", "The last of five volumes, in the order he published them", 1185, 1325, SLATE, "THE TALES", "1898–1910", "tales", "volume five"),
    book("plays", "The Plays", "Twelve plays, 1869–1909", 1327, 1386, PLUM, "THE PLAYS", "1869–1909", "plays", "twelve of them"),
    book("sketches", "Transatlantic Sketches", "First published in 1875", 1388, 1415, OCHRE, "TRANSATLANTIC|SKETCHES", "1875", "essays", "travels"),
    book("france", "A Little Tour in France", "First published in 1884", 1416, 1459, BLUE, "A LITTLE TOUR|IN FRANCE", "1884", "novel", "travels"),
    book("english", "English Hours", "First published in 1905", 1460, 1477, GREEN, "ENGLISH|HOURS", "1905", "essays", "travels"),
    book("scene", "The American Scene", "First published in 1907", 1478, 1521, RED, "THE|AMERICAN SCENE", "1907", "essays", "travels"),
    book("italian", "Italian Hours", "First published in 1909", 1522, 1551, BROWN, "ITALIAN|HOURS", "1909", "essays", "travels"),
    book("french", "French Poets and Novelists", "First published in 1878", 1554, 1569, PLUM, "FRENCH POETS|AND NOVELISTS", "1878", "essays", "essays"),
    book("hawthorne", "Hawthorne", "First published in 1879", 1570, 1579, SLATE, "HAWTHORNE", "1879", "novel", "a study"),
    book("places", "Portraits of Places", "First published in 1883", 1580, 1601, OCHRE, "PORTRAITS|OF PLACES", "1883", "essays", "travels"),
    book("partial", "Partial Portraits", "First published in 1888", 1602, 1615, GREEN, "PARTIAL|PORTRAITS", "1888", "essays", "essays"),
    book("london", "Essays in London and Elsewhere", "First published in 1893", 1616, 1629, BLUE, "ESSAYS|IN LONDON", "1893", "essays", "and elsewhere"),
    book("picture", "Picture and Text", "First published in 1893", 1630, 1635, RED, "PICTURE|AND TEXT", "1893", "essays", "essays"),
    book("story", "William Wetmore Story and His Friends", "First published in 1903", 1636, 1657, BROWN, "WILLIAM|WETMORE STORY", "1903", "essays", "and his friends"),
    book("views", "Views and Reviews", "First published in 1908", 1658, 1679, SLATE, "VIEWS|AND REVIEWS", "1908", "essays", "essays"),
    book("novelists", "Notes on Novelists", "First published in 1914", 1680, 1700, PLUM, "NOTES ON|NOVELISTS", "1914", "essays", "essays"),
    book("rim", "Within the Rim and Other Essays", "First published in 1918", 1701, 1706, OCHRE, "WITHIN|THE RIM", "1918", "essays", "and other essays"),
    book("reviews", "Notes and Reviews", "First published in 1921", 1707, 1732, GREEN, "NOTES|AND REVIEWS", "1921", "essays", "essays"),
    book("art", "The Art of the Novel", "Prefaces to the New York Edition, 1907–9; first collected in 1934", 1733, 1751, BLUE, "THE ART OF|THE NOVEL", "1934", "essays", "prefaces"),
    book("letters", "The Letters of Henry James", "Selected and edited by Percy Lubbock, 1920", 1753, 2164, RED, "LETTERS", "1920", "letters", "of Henry James"),
    book("boy", "A Small Boy and Others", "First published in 1913", 2167, 2198, BROWN, "A SMALL BOY|AND OTHERS", "1913", "novel", "a memoir"),
    book("son", "Notes of a Son and Brother", "First published in 1914", 2199, 2214, SLATE, "NOTES OF A SON|AND BROTHER", "1914", "novel", "a memoir"),
    book("middle", "The Middle Years", "First published, unfinished, in 1917", 2215, 2225, GREEN, "THE|MIDDLE YEARS", "1917", "novel", "a memoir"),
    book("on", "On Henry James", "What other writers said of him", 2227, 2234, PLUM, "ON|HENRY JAMES", "", "others", "by his readers"),
]
for p, (a, z) in ((BOOKS[24], (838, 905)), (BOOKS[25], (906, 1009))): p["files"] = (a, z)
VOLUME_TWO_TOO = range(920, 934)               # A New England Winter and The Path of Duty, which came out in 1884

MONTH = r"(?:Jan|Feb|March|Mar|April|Apr|May|June|July|Aug|Sept|Sep|Oct|Nov|Dec)[a-z]*\.?"
HEADS = {"calibre33", "calibre39", "calibre79", "calibre196", "calibre2", "calibre117"}
NUMBER = r"(?:(?:CHAPTER|Chapter) )?(?:[IVXL]+|\d\d?|ONE|TWO|THREE|FOUR|FIVE|SIX)\b\.?"
YEAR = r"1[89]\d\d\."
SLIPS = ((r"(?<=[A-Za-z])6(?=[a-z])|(?<=\bAndr)6\b|(?<=\bD.put)6\b", "é"), (r"(?<=[a-z]{2})[1-9](?=[ ,.;:—]|$)", ""), (r" (?=\.(?:\s*[”’)]|\s+[A-Z“‘(]|$))(?<!\. )", ""),
         (r"(?<=[.”’]) >$", ""), (r" - [a-z][a-z ]{4,40} \d+$", ""), (r"(?<=\w )[.<>](?=[a-z])", ""), (r"in James\* So", "in James. So"), (r"(?<=cent fa)<;", "ç"), (r"\b1865(?=“)", "1865 "))
WRONG = (("SEIGE", "SIEGE"), ("EIGTH", "EIGHTH"), ("TWELFH", "TWELFTH"), ("QOTTA", "COTTA"), ("SCHONHERG", "SCHÖNBERG"), ("CASAMASSIMA (", "CASAMASSIMA” ("), ("AGE’ (", "AGE” ("), ("Edmumd", "Edmund"), ("CHAMBERY", "CHAMBÉRY"), ("HONORE DE", "HONORÉ DE"), ("THEOPHILE", "THÉOPHILE"),
         ("MERIMEE", "MÉRIMÉE"), ("THEATRE FRANCAIS", "THÉÂTRE FRANÇAIS"), ("TWO AMPERES", "TWO AMPÈRES"), ("EMILE ZOLA", "ÉMILE ZOLA"), ("EUGENIE DE GUERIN", "EUGÉNIE DE GUÉRIN"), ("THE LAST FRENCH", "THE LAST FRENCH NOVELS"),
         ("SAINT-GOTHARD LEAVES", "SAINT-GOTHARD: LEAVES"), ("BOOK SECOND. THE", "BOOK SECOND: THE"), ("ART-SCHOLAR: CHARLES ELIOT NORTON", "ART-SCHOLAR: CHARLES ELIOT NORTON –"), ("YOUNGER 1895", "YOUNGER – 1895"))


def heading(s):
    s = re.sub(r"\s+", " ", s).strip().rstrip(".").replace(" - ", " – ")
    s = s.replace("DAISY MILLER A STUDY", "DAISY MILLER: A STUDY")
    if s == "EDWIN A. ABBE": s = "EDWIN A. ABBEY"
    if s.startswith("LONDON NOTES"): s = s.upper()
    if m := re.match(r"((?:BOOK|PART) \w+) – (.*)", s): s = f"{m[1]}: {m[2]}"
    if s.isupper() or re.match(r"(CHAPTER|BOOK|PART) ", s):
        m = re.match(r"((?:CHAPTER|PART|BOOK|ACT|VOLUME) )?([IVXL]+)(?=\W|$)", s); s = (m[1] or "").title() + m[2] + (titled("x" + s[m.end():])[1:] if s[m.end():].strip() else "") if m else titled(s)
    for a, b in ((" The First", " the First"), ("De Mauves", "de Mauves"), ("De Bergerac", "de Bergerac"), ("’S ", "’s "), ("Vs.", "vs."), ("Et ", "et "), (" Du ", " du "), ("Mrs ", "Mrs. "), (" Or ", " or "), ("By ", "by ")): s = s.replace(a, b)
    return re.sub(r"(?<=[.:] )[a-z]|(?<=[“‘])[a-z]|(?<= – )[a-z]|(?<=\bD’)[a-z]", lambda m: m[0].upper(), s)


class James(Novel):
    folder = FOLDER; author = FOLDER

    def __init__(self, src, shelf, plan):
        self.plan, self.id, self.title = plan, plan["id"], plan["title"]; super().__init__(src, shelf)
        self.names = {int(m[1]): n for n in self.z.namelist() if (m := re.search(r"_split_(\d+)\.html$", n))}

    def read(self, n):
        """One file as paragraphs. `link` is set where a paragraph only leads to another file."""
        t = self.z.read(self.names[n]).decode(); t = t[t.find("<body"):]; out, on, stack = [], None, []
        for m in re.finditer(r"<(/?)(\w+)([^>]*)>|[^<]+", t):
            close, tag, attrs = m[1], m[2], m[3]
            if not tag:
                if on is not None:
                    marks = tuple(dict.fromkeys(k for _, k in stack if k)); on["c"] += [(ch, marks) for ch in re.sub(r"[ \t\r\n\xa0]+", " ", html.unescape(m[0]))]
            elif close:
                if tag in ("p", "h1", "h2", "td"): on = None
                elif tag == "span" and stack: stack.pop()
                elif tag == "sup" and stack: stack.pop()
            elif tag in ("p", "h1", "h2", "td"):
                k = re.search(r'class="([^"]*)"', attrs); on = {"tag": tag, "k": k[1] if k else "", "c": [], "img": None, "link": False}; stack = []; out.append(on)
            elif tag == "br":
                if on is not None: on["c"].append(("\n", ()))
            elif tag == "img":
                (on if on is not None else out.append({"tag": "p", "k": "", "c": [], "img": None, "link": False}) or out[-1])["img"] = re.search(r'src="images/([^"]+)"', attrs)[1]
            elif tag == "a" and "_split_" in attrs and on is not None: on["link"] = True
            elif tag in ("span", "sup"): k = re.search(r'class="([^"]*)"', attrs); stack.append((tag, "sup" if tag == "sup" else {"italic": "i", "bold": "b"}.get(k[1] if k else "")))
        for p in out: p["c"] = self.clean(trim(p["c"]))
        return [p for p in out if p["c"] or p["img"]]

    def clean(self, chars):
        """The scanner's slips: d for tl ("gready"), 6 for é, note numbers stuck to words, spaces where print has none."""
        for a, b in SLIPS: chars = swap(chars, a, b)
        t, spoken = text_of(chars), False
        for i, ch in enumerate(t):                              # a closing quotation mark where a speech begins
            if ch == "”" and not spoken and re.match(r" \w", t[i + 1:i + 3]) and i and t[i - 1] != " ": chars[i:i + 2] = [(" ", chars[i][1]), ("“", chars[i][1])]; spoken = True
            elif ch in "“”": spoken = ch == "“"
        chars = swap(chars, r"([A-Za-z]+)- ([a-z]+)", lambda m: m[0] if m[2] in ("and", "or", "to", "but") else m[1] + m[2] if (m[1] + m[2]).lower() in WORDS or m[1].lower() not in WORDS else f"{m[1]}-{m[2]}")
        t = text_of(chars)
        for m in reversed(list(re.finditer(r"\b[A-Za-z]+\b", t))):
            w = m[0]; low = w.lower(); i = max(low.rfind("dy"), low.rfind("de"))
            if low == "modem": chars = chars[:m.end() - 1] + [("r", chars[m.start()][1]), ("n", chars[m.start()][1])] + chars[m.end():]
            elif i > 0 and i >= len(w) - 4 and low not in WORDS and w not in ("Tande", "tudy") and low[:i] + "tl" + low[i + 1:] in WORDS:
                at = m.start() + i; chars = chars[:at] + [(c, chars[at][1]) for c in "tl"] + chars[at + 1:]; self.scanned.append(w)
        t = text_of(chars)
        for m in reversed(list(re.finditer(r"(?<=[“‘]) (?=\w)| (?=[;:!?](?:\s|$|[”’]))| (?=[”’](?:\s|$))|(?<=\w-) (?=(?:four|five|six|seven|eight|nine|one|two|three)\b)", t))): chars = chars[:m.start()] + chars[m.end():]
        return chars

    garbled = False

    def begun(self):
        if not self.chapters[-1]["sections"]: self.section(self.chapters[-1]["title"])

    def text(self, p):
        k, c, t = p["k"], p["c"], text_of(p["c"]); self.begun()
        if self.chapters[-1]["title"].startswith("Underwoods"):  # each line of the two poems is a paragraph there
            if re.fullmatch("[IVX]+", t): self.section(t)
            elif t.isupper(): self.chapters[-1]["sections"][-1]["title"] += (". " if re.fullmatch("[IVX]+", self.chapters[-1]["sections"][-1]["title"]) else ", ") + titled(t)
            elif t.startswith("Vailima"): self.put("attrib", c)
            elif (bs := self.chapters[-1]["sections"][-1]["blocks"]) and bs[-1].get("verse"): bs[-1]["r"][-1][0] += "\n" + t
            else: self.put("p", c, verse=1, **{"in": 1})
            return
        if self.fresh and self.plan["kind"] != "plays": c = self.openings(c)
        fresh, self.fresh = self.fresh, False
        if p["tag"] == "td":                                    # one passage on Fanny Kemble, which the scanner took for a table
            if not self.garbled: self.garbled = True; self.put("p", plain("[A sentence or two is illegible here in this edition.]"))
            return
        if re.fullmatch(YEAR, t): self.put("attrib", c)
        elif re.fullmatch(r"[*\s.]+", t): self.put("p", plain("* * *"), mid=1)
        elif k in ("calibre4", "calibre175") or k == "calibre13" and "\n" in t and (t[0] in "“‘(" and t.count("\n") > 1 or self.plan["kind"] in ("essays", "others")): self.put("p", c, verse=1, **{"in": 1})
        elif k in ("calibre13", "calibre197"): self.lines(c, "attrib")
        elif k in ("calibre39", "calibre79"): self.lines(strip_bold(c), mid=1)
        elif "\n" in t and max(map(len, t.split("\n"))) < 80: self.put("p", c, verse=1)
        else:
            c = [(" ", ms) if ch == "\n" else (ch, ms) for ch, ms in c]; bs = self.chapters[-1]["sections"][-1]["blocks"]
            if bs and bs[-1]["t"] == "p" and t[0].islower() and bs[-1]["r"] and self.plan["kind"] == "essays": bs[-1]["r"][-1][0] = re.sub(r"(?<=[a-z,]) [A-HJ-Z]$", "", bs[-1]["r"][-1][0])
            if bs and bs[-1]["t"] == "p" and not set(bs[-1]) & {"verse", "mid"} and t[0].islower() and re.search(r"[a-z,;-]$", last := "".join(r[0] for r in bs[-1]["r"])) and self.plan["kind"] in ("essays", "novel", "tales"):
                if last.endswith("-") and not last.endswith(" -"): bs[-1]["r"][-1][0] = bs[-1]["r"][-1][0][:-1]
                else: bs[-1]["r"][-1][0] += " "
                bs[-1]["r"] += squash(self.marks(c))           # a paragraph the scanner cut at the foot of a page
            else: self.put("p", c)

    def picture_of(self, p, caption):
        name = Path(p["img"]).stem; pix = pymupdf.Pixmap(self.z.read(f"images/{p['img']}")); pix = pymupdf.Pixmap(pix, 0) if pix.alpha else pix
        if pix.height < 20: return
        pix.save(self.out / "fig" / f"{name}.png"); w = min(pix.width, 560); t = text_of(caption).replace("\n", " ")
        self.put("fig", src=f"{name}.png", w=round(w / 1.62), h=round(w * pix.height / pix.width / 1.62), alt=t[:160] or "A picture", ex=False, photo=1)
        if t: self.put("cap", plain(t))

    def build(self):
        a, z = self.plan["files"]; kind = self.plan["kind"]; self.scanned = []; nums = [n for n in range(a, z + 1)]
        if self.id == "james-tales-2": nums += list(VOLUME_TWO_TOO)
        if self.id == "james-tales-3": nums = [n for n in nums if n not in VOLUME_TWO_TOO]
        files = {n: self.read(n) for n in nums}; self.openings = Openings([text_of(p["c"]) for ps in files.values() for p in ps])
        self.starts = {int(m) for m in re.findall(r"_split_(\d+)\.html", self.z.read(self.names[761]).decode())} if kind == "tales" else set()
        words, pictures, self.part, self.fresh = [], [], None, False
        for n in list(files):
            ps = files[n]; opens = any(p["img"] in ("00008.jpg", "00138.jpg") for p in ps)
            if kind in ("plays", "others"):
                if kind == "plays" and not opens and len(ps) <= 2 and ps and ps[0]["img"]: del files[n]
                continue
            if opens: words += [p for p in ps if p["tag"] == "p" and not p["img"] and not p["link"] and text_of(p["c"]) not in ("CONTENTS", "CONTENTS.", "A Novel by Twelve Authors")]; del files[n]
            elif len(ps) <= 2 and any(p["img"] for p in ps) and sum(len(p["c"]) for p in ps) < 260: pictures.append((next(p for p in ps if p["img"]), next((p["c"] for p in ps if p["c"]), []))); del files[n]
        if words or pictures:
            self.chapter("About this book" if words else "Pictures", by="The publisher’s introduction" if words else ""); self.section(self.chapters[-1]["title"], extra=1)
            for p in words: self.put("p", p["c"])
            for p, c in pictures: self.picture_of(p, c)
        self.first = len(self.chapters)
        for n, ps in files.items():
            heads, top = [], True
            for p in ps:
                t = text_of(p["c"])
                if p["link"] or p["tag"] == "h1" or re.fullmatch(r"CONTENTS\.?", t): continue
                if p["img"]:
                    if p["img"] in ("00008.jpg", "00138.jpg"): continue
                    if heads: self.head(n, heads, top, True); heads, top = [], False
                    if self.chapters[self.first:]: self.begun(); self.picture_of(p, p["c"])
                    else: self.waiting = p
                    continue
                if p["tag"] == "h2" or re.fullmatch(NUMBER, t) or top and not heads and self.plan["kind"] == "essays" and t.isupper() and len(t) < 90 or p["k"] == "calibre33" and len(t) < 260 or p["k"] in HEADS and (re.fullmatch(NUMBER, t) or t.isupper() and len(t) < 90 or heads and (re.fullmatch(YEAR, t) or len(t) < 130 or t.startswith("(VOLUME")) or kind == "others" and re.match(r"\d\. ", t)):
                    if re.match(r"THE END\b", t): continue
                    if not self.shown(n, top, heads, p, t): heads.append(t)
                    continue
                if heads: self.head(n, heads, top, True); heads, top = [], False
                if not self.chapters[self.first:]: self.chapter(self.title)
                self.text(p)
            if heads: self.head(n, heads, top, False)
        self.mendings()

    def shown(self, n, top, heads, p, t):
        """Capitals inside a tale or a letter that are part of it, such as a poster or an inscription: they stay in the text."""
        kind = self.plan["kind"]; own = t.isupper() or re.fullmatch(r"[*\s]+", t)
        if re.fullmatch(r"[*\s]+", t) and not heads and not top: self.begun(); self.put("p", plain("* * *"), mid=1); return True
        if top or not own or re.fullmatch(NUMBER, t) or re.match(r"(PART|CHAPTER|ACT|BOOK) ", t) or not (kind in ("tales", "letters") or t == "L’ART."): return False
        if heads: self.head(n, list(heads), False, True); heads.clear()
        self.begun(); self.put("p", plain("* * *" if "*" in t else titled(t)), mid=1); return True

    def head(self, n, heads, top, text):
        """What a run of headings opens: a part, a chapter, or a section."""
        kind = self.plan["kind"]; hs = []
        for h in heads:
            h = re.sub(r"\s+", " ", re.sub(r"(?<=\w)\n\s*", ": " if kind == "essays" else " ", h))
            for a, b in WRONG: h = h.replace(a, b)
            hs.append(h)
        self.fresh = True
        if kind == "letters":
            for h in hs:
                if m := re.match(r"([IVX]+)\. (.*?)\.? ?\((\d{4})-(\d+)\)", h):
                    end = m[4] if len(m[4]) == 4 else m[3][:2] + m[4]; self.chapter(f"{m[1]}. {titled(m[2])}, {m[3]}–{end}", "The Letters")
                elif h.isupper(): self.chapter(heading(h), None if h in ("INTRODUCTION", "NOTE") else "The Letters")
                else: self.section(h.rstrip("."))
            return
        if kind == "tales" and top and n in self.starts and not re.fullmatch(NUMBER, hs[0]) and not re.match(r"(PART|CHAPTER) ", hs[0]) or kind in ("plays", "others") and top and self.opening(n):
            names = [h for h in hs if not re.fullmatch(NUMBER, h) and not re.match(r"(PART|CHAPTER|ACT|[IVX]+\.) ", h)]; k = next((i for i, h in enumerate(hs) if h not in names), len(hs))
            t = " ".join(hs[:k]) if k else hs[0]; t, _, by = t.partition(" by ") if kind == "others" else (t, "", "")
            if kind == "plays": t = hs[0]
            self.chapter(heading(t.replace(" OR ", ", OR ").replace("THÉODOLINDE,", "THÉODOLINDE,")), None if kind == "others" else self.title.split(",")[0], by=by)
            if kind == "plays": self.section("About the play", extra=1); return
            if rest := hs[max(k, 1):] or []: self.section(": ".join(heading(h) for h in rest))
            return
        if kind in ("tales", "plays"):
            rest = [h for h in hs if h.upper() != self.chapters[-1]["title"].upper()]
            if rest or not self.chapters[-1]["sections"]: self.section(": ".join(heading(h) for h in rest) or self.chapters[-1]["title"])
            elif kind == "plays": self.section("The play")
            return
        if kind == "others": return self.section(": ".join(map(heading, hs)))
        group = [h for h in hs if re.match(r"(BOOK|PART|VOLUME) [A-Z]+", h)]; number = [h for h in hs if re.fullmatch(NUMBER, h)]; names = [h for h in hs if h not in group and h not in number]; year = [h for h in names if re.fullmatch(YEAR, h)]
        names = [h for h in names if h not in year and h.rstrip(".").upper() != self.title.upper()]
        if group: self.part = heading(group[0])
        if kind == "novel":
            t = " ".join(filter(None, [heading(number[0]) + ("." if names else "") if number else "", ": ".join(map(heading, names))]))
            m = re.match(r"(Chapter [IVX]+ .*?) by ([A-Z][\w. ]+)$", " ".join(heads).replace("CHAPTER", "Chapter")) if self.id == "james-family" else None
            if m: a, b = re.match(r"(Chapter [IVX]+) (.*)", m[1]).groups(); return self.chapter(f"{a}. {titled(b)}", "The Whole Family", by=m[2])
            if t or text: self.chapter(t or self.part or self.title, self.part or (None if re.match("Preface|Introduction|Editor", t) else self.title))
        else:
            if names:
                volume = next((h for h in names if h.startswith("(VOLUME")), ""); names = [h for h in names if h != volume]; t = ": ".join(map(heading, names)); now = self.chapters[-1]["title"] if self.chapters else ""
                by = f"Volume {re.search('[IVXL]+(?= )', volume[7:])[0]} of the New York Edition" if volume else year[0].rstrip(".") if year else ""
                if self.id in ("james-views", "james-london") and (t == now or re.match(r"[IVX]+\. ", t)):
                    if ": I. " in now: self.chapters[-1]["title"], self.chapters[-1]["sections"][0]["title"] = now.split(": I. ", 1)[0], "I. " + now.split(": I. ", 1)[1]
                    elif self.chapters[-1]["sections"] and t == now: self.chapters[-1]["sections"][0]["title"] = "Note"
                    self.section(t)
                else: self.chapter(t, self.part or (None if re.match("Preface$|Introduction$|Note$|Notice$", t) else self.title), by=by)
            if self.id == "james-picture" and number and self.chapters[-1]["title"] == "Note": self.chapter("Black and White", self.title)
            for h in number:
                if self.chapters[self.first:]: self.section(heading(h))
                else: self.chapter(heading(h), self.title)

    def opening(self, n): return any(p["img"] in ("00008.jpg", "00138.jpg") for p in self.read(n))

    def mendings(self):
        for c in self.chapters[self.first:]:
            if self.plan["kind"] == "letters":
                for s in c["sections"]:                         # each letter by its date, which stands over it or under it
                    dates = [m[0].strip() for b in s["blocks"][:4] + s["blocks"][-3:] if b["t"] == "attrib" for m in [re.search(rf"(?:{MONTH} \d+(?:st|nd|rd|th)?|\d+(?:st|nd|rd|th)? {MONTH})(?:,? ?(?:\d{{4}}|[’‘]\d\d))?", text_of(b["r"]))] if m]
                    if dates and s["title"].startswith("To "): s["title"] += f", {dates[0].rstrip('.,')}"
            some = [s for s in c["sections"] if s["blocks"]]
            if len(some) > 1 and some[0]["title"] == c["title"] and re.fullmatch(r"(Chapter )?(2|II)", some[1]["title"]): some[0]["title"] = some[1]["title"].replace("2", "1").replace("II", "I")
            if len(some) == 1 and re.fullmatch(r"(Chapter )?(\d|[IVX]+)", some[0]["title"]): some[0]["title"] = c["title"]
            for s in list(c["sections"]):
                if not s["blocks"] and len(c["sections"]) > 1: c["sections"].remove(s)
            for i, s in enumerate(c["sections"]):
                old, s["id"] = s["id"], f"{c['id']}.{i + 1}"
                for b in s["blocks"]: b["id"] = s["id"] + b["id"][len(old):]
        for c in list(self.chapters):
            if not any(s["blocks"] for s in c["sections"]): self.problems.append(("empty chapter", c["title"])); self.chapters.remove(c)

    def run(self):
        self.build(); self.close(); draw(self.plan["cover"], self.out / "fig/cover.png"); p = self.plan
        starts = next((c for c in self.chapters[self.first:] if c["part"]), self.chapters[self.first] if self.first < len(self.chapters) else self.chapters[0])
        book = {"id": self.id, "title": self.title, "author": {"james-family": "Henry James and eleven others", "james-on": "Joseph Conrad, Virginia Woolf and others"}.get(self.id, FOLDER), "edition": f"{p['said']}. {EDITION}", "folder": FOLDER, "linked": True,
                "answers": {}, "answersIntro": [], "terms": {}, "chapters": self.chapters, "pageOffset": 0, "start": starts["sections"][0]["id"]}
        (self.out / "book.json").write_text(json.dumps(book, ensure_ascii=False, separators=(",", ":")))
        return {**book, "problems": self.problems, "scanned": self.scanned, "opened": self.openings.log}


strip_bold = lambda chars: [(c, tuple(m for m in ms if m != "b")) for c, ms in chars]
WORDS = set(Path("/usr/share/dict/words").read_text().lower().split()) if Path("/usr/share/dict/words").exists() else set()


def find(path):
    if Path(path).suffix.lower() != ".epub": return False
    try: z = zipfile.ZipFile(path); opf = " ".join(z.read(n).decode() for n in z.namelist() if n.endswith(".opf"))
    except Exception: return False
    return "Henry James" in opf and sum("_split_" in n for n in z.namelist()) == 2237

def one(job): path, shelf, plan = job; return James(path, shelf, plan).run()

def run(path, shelf):
    with ProcessPoolExecutor(4) as pool: return list(pool.map(one, [(path, shelf, plan) for plan in BOOKS]))
