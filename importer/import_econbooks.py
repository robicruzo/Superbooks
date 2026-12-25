"""Five books about economics, kept together in a folder: Heath, Chang, Heilbroner, and Banerjee and Duflo from their
EPUBs, and Lindblom from the PDF.

A note opens where its number stands, and the notes are also a chapter at the back. Heilbroner's and Lindblom's have no
numbers in the text: Heilbroner's lead to the passage each one is about. Tables that the EPUBs show as pictures are
typed out below.
"""
import json, re, zipfile
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
import pymupdf
from common import LIGATURES, Joiner, squash
from import_dostoyevsky import text_of, titled, trim

FOLDER = "Economics"
OFFSET = 20         # so that pages in roman numerals come before page 1
TAGS = ("p", "h1", "h2", "h3", "h4", "h5")
VOID = ("img", "link", "meta", "br", "hr", "image")


def plain(s, *marks): return [(ch, marks) for ch in s]


def number(page):
    if page.isdigit(): return int(page) + OFFSET
    v = [{"i": 1, "v": 5, "x": 10}[c] for c in page]
    return sum(-a if a < b else a for a, b in zip(v, v[1:] + [0]))


def title_case(s):
    """A heading in capitals, as a title: also "Well-Being", and "3. The" or "Trade: A" after a number or colon."""
    return re.sub(r"(?<=[^\W\d_]{3}-)[a-z]|(?<=: )[a-z]|(?<=^\d\. )[a-z]", lambda m: m[0].upper(), titled(s))


def names(s):
    """A name in small capitals, as "J. K. Galbraith and R. von Something (eds.)"."""
    s = re.sub(r"[^\W\d_]+(?:’[^\W\d_]+)*", lambda m: m[0][0].upper() + m[0][1:].lower(), s)
    for a, b in {" And ": " and ", "(Ed": "(ed", "Et Al.": "et al.", "Mccann": "McCann", "F. Von ": "F. von "}.items(): s = s.replace(a, b)
    return s


class Reader(HTMLParser):
    """One file of an EPUB as paragraphs, headings, pictures and tables, with every link kept as a mark: "@file#id"."""
    PAGE = r"(?:page-|p)(\d+|[ivx]+)$"

    def __init__(self, file, page):
        super().__init__(); self.file, self.page, self.out, self.on, self.stack, self.ids, self.table = file, page, [], None, [], [], None

    number = staticmethod(number)

    def mark(self, tag, k): return "i" if tag == "em" else "b" if tag in ("strong", "th") or k == "strong" else "sup" if tag == "sup" else "sc" if k in ("small-caps", "smallcaps", "calibre10") else None

    def add(self, tag, k, **more):
        p = {"tag": tag, "k": k, "c": [], "ids": self.ids, "page": self.page, "file": self.file, "within": [x[2] for x in self.stack if x[0] in ("div", "blockquote")], **more}
        self.ids = []; self.out.append(p); return p

    def handle_starttag(self, tag, attrs):
        a = dict(attrs); k = a.get("class", "")
        if tag == "img":
            if self.on is not None and "in" not in self.on: self.on["pic"] = PurePosixPath(a["src"]).name; self.on["c"].append(("￼", (f"img:{self.on['pic']}",)))
            else: self.add("img", k, src=PurePosixPath(a["src"]).name)
        if tag == "table": self.table = self.add("table", k, rows=[])
        if tag == "tr": self.table["rows"].append([])
        if tag in ("td", "th"): self.on = {"c": [], "ids": [], "in": 1}; self.table["rows"][-1].append(self.on)
        elif tag in TAGS and self.table is None: self.on = self.add(tag, k)
        if a.get("id"):
            if m := re.match(self.PAGE, a["id"]):
                self.page = self.number(m[1])
                if self.on and "page" in self.on and not text_of(self.on["c"]).strip(): self.on["page"] = self.page
            (self.on if self.on else {"ids": self.ids})["ids"].append(f"{self.file}#{a['id']}")
        mark = self.mark(tag, k)
        if tag == "a" and a.get("href") and not a["href"].startswith("http"):
            to, _, at = a["href"].partition("#"); mark = f"@{PurePosixPath(to).stem or self.file}#{at}"
        if tag == "br" and self.on: self.on["c"].append((" ", ()))
        if tag not in VOID: self.stack.append((tag, mark, k))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID: self.handle_endtag(tag)

    def handle_endtag(self, tag):
        while self.stack and self.stack.pop()[0] != tag: pass
        if tag == "table": self.table = None
        if tag in ("td", "th") or tag in TAGS and self.table is None: self.on = None

    def handle_data(self, data):
        if self.on is None: return
        marks = tuple(dict.fromkeys(m for _, m, _ in self.stack if m)); c = self.on["c"]
        if "sc" in marks:
            marks = tuple(m for m in marks if m != "sc")
            if data.strip(): data = self.small(data, text_of(c))
        c += [(ch, marks) for ch in re.sub(r"[ \t\r\n\xa0]+", " ", data)]

    def small(self, s, before): return s.lower() if before.strip() else s


class Book:
    """What the five share: chapters, sections, blocks, notes and links."""
    root = images = ""; mend = {}; shelf, offset, begins = FOLDER, OFFSET, "Introduction"

    def __init__(self, src, shelf):
        self.src, self.out = src, Path(shelf) / self.id
        (self.out / "fig").mkdir(parents=True, exist_ok=True)
        self.chapters, self.at, self.terms, self.byid, self.problems, self.page, self.mended, self.feet = [], {}, {}, {}, [], 1, set(), {}

    def read(self, *files):
        out = []
        for f in files:
            t = self.z.read(f"{self.root}{f}").decode()
            for a, b in self.mend.items():
                if a in t: self.mended.add(a); t = t.replace(a, b)
            t = self.clean(t, f)
            r = self.reader(PurePosixPath(self.root + f).stem, self.page); r.feed(t[t.find("<body"):]); r.close(); self.page = r.page; out += r.out
        return [p for p in out if p["tag"] in ("img", "table") or text_of(p["c"]).strip()]

    def clean(self, t, f): return t         # what a book changes in a file's markup before it's read

    def run(self):
        self.z = zipfile.ZipFile(self.src) if str(self.src).lower().endswith(".epub") else None
        self.build(); self.link(); self.cover()
        self.problems += [("not found", a) for a in self.mend if a not in self.mended]
        start = next(c for c in self.chapters if c["label"] or c["title"] == self.begins)["sections"][0]["id"]
        book = {"id": self.id, "title": self.title, "author": self.author, "edition": self.edition, "folder": self.shelf, "linked": True, "answers": {}, "answersIntro": [],
                "terms": self.terms, "chapters": self.chapters, "pageOffset": self.offset, "start": start}
        (self.out / "book.json").write_text(json.dumps(book, ensure_ascii=False, separators=(",", ":")))
        return {**book, "problems": self.problems}

    def cover(self): pymupdf.Pixmap(self.z.read(self.front)).save(self.out / "fig/cover.png")

    def chapter(self, title, part=None, label="", p=None, **extra):
        self.chapters.append({"id": f"c{len(self.chapters) + 1}" if title != "Index" else "index", "label": label, "title": title, "part": part, "epigraph": None, "sections": []})
        self.section(title, p, **extra)
        if p: self.at[f"{p['file']}#"] = self.chapters[-1]["sections"][0]["id"]

    def section(self, title, p=None, **extra):
        """A new section, or a name for the one just opened if nothing is in it yet."""
        c = self.chapters[-1]
        if c["sections"] and not c["sections"][-1]["blocks"]: c["sections"][-1]["title"] = title
        else: c["sections"].append({"id": f"{c['id']}.{len(c['sections']) + 1}", "title": title, "page": p["page"] if p else self.page, "blocks": [], **extra})
        if p: self.mark(p, c["sections"][-1]["id"])

    def mark(self, p, to):
        for i in p["ids"]: self.at[i] = to

    def put(self, p, t, chars=None, into=None, **more):
        s = self.chapters[-1]["sections"][-1]; blocks = into["blocks"] if into else s["blocks"]
        b = {"t": t, "id": f"{into['id'] if into else s['id']}.{len(blocks) + 1}", "page": p["page"] if p else self.page, **({"c": trim(chars)} if chars is not None else {}), **more}
        blocks.append(b)
        if p: self.mark(p, f"{s['id']}/{b['id']}")
        return b

    def verse(self, ps, by=None):
        """Lines kept as lines, and who wrote them."""
        c = []
        for p in ps: c += [*(plain("\n") if c else []), *trim(p["c"])]
        b = self.put(ps[0], "p", c, verse=1, **{"in": 1})
        for p in ps: self.mark(p, f"{self.chapters[-1]['sections'][-1]['id']}/{b['id']}")
        if by: self.put(by, "attrib", by["c"])

    def picture(self, p, alt, wide=420, **more):
        pix = pymupdf.Pixmap(self.z.read(self.images + p["src"])); name = PurePosixPath(p["src"]).stem + ".png"
        if pix.colorspace.n == 3 and not more.get("photo"): pix = pymupdf.Pixmap(pymupdf.csGRAY, pix)
        pix.save(self.out / "fig" / name); by = min(wide / pix.width, 400 / pix.height, 1 if pix.width < 700 else 9)
        self.put(p, "fig", src=name, w=round(pix.width * by), h=round(pix.height * by), ex=False, alt=alt, **more)

    def table(self, p, rows, bold=1):
        """Rows typed as text: "a | b | c", with the first ones bold."""
        self.put(p, "table", rows=[[plain(c.strip(), *(("b",) if r < bold or not i else ())) for i, c in enumerate(row.split("|"))] for r, row in enumerate(rows)])

    def note(self, p, sign, body, back=None, foot=False):
        """A note as a paragraph at the back, and as what opens from its number."""
        key = f"n{len(self.terms) + 1}"; self.terms[key] = {"term": sign, "def": trim(body)}
        for i in p["ids"]: self.byid[i] = key
        if foot: self.feet[key] = p; return
        self.put(p, "p", plain(sign, *((back,) if back else ())) + plain(". ") + trim(body), hang=1)

    def more(self, p):
        """A further paragraph of the note above."""
        self.terms[f"n{len(self.terms)}"]["def"] += plain(" ") + trim(p["c"]); self.put(p, "p", p["c"], **{"in": 1})

    def link(self):
        """A note's number in the text opens the note. Every other link leads to its place in the book."""
        called = {}; labels = {c["label"].lower(): c["sections"][0]["id"] for c in self.chapters if c["label"]}
        def marks(ms, where=None):
            out = []
            for m in ms:
                if m[0] != "@": out.append(m)
                elif m[1:] in self.byid:
                    key = self.byid[m[1:]]; called.setdefault(key, where); out += ["sup", f"term:{key}"]
                elif m[1:] in self.at: out.append(f"to:{self.at[m[1:]]}")
                elif not m.startswith("@toc"): self.problems.append(("nowhere", m))
            return tuple(dict.fromkeys(out))
        def runs(chars, where=None, body=False):
            if body:
                for m in re.finditer(r"(?i)\bchapter \d+\b", text_of(chars)):
                    if m[0].lower() in labels and not any(x[0] == "@" for x in chars[m.start()][1]): chars[m.start():m.end()] = [(ch, (*ms, f"to:{labels[m[0].lower()]}")) for ch, ms in chars[m.start():m.end()]]
            return squash([(ch, marks(ms, where)) for ch, ms in chars])
        def blocks(bs, s, body):
            for b in bs:
                if "c" in b: b["r"] = runs(b.pop("c"), s, body)
                if "rows" in b: b["rows"] = [[runs(cell, s) for cell in row] for row in b["rows"]]
                if "blocks" in b: blocks(b["blocks"], s, body)
        for c in self.chapters:
            for e in c["epigraph"] or []: e["q"], e["by"] = runs(e["q"], c["sections"][0]), runs(e["by"])
            for s in c["sections"]: blocks(s["blocks"], s, bool(c["label"]) and self.chapterlinks)
        for t in self.terms.values(): t["def"] = runs(t["def"])
        for key, p in self.feet.items():                                # footnotes, under the section that calls them
            s = called.get(key)
            if s: s["blocks"].append({"t": "p", "id": f"{s['id']}.{len(s['blocks']) + 1}", "page": p["page"], "r": [[self.terms[key]["term"], "sup"], [" ", ""], *self.terms[key]["def"]], "fn": 1})
        self.problems += [("uncalled note", k, t["term"], t["def"][0][0][:40]) for k, t in self.terms.items() if k not in called]
    chapterlinks = True; reader = Reader


class Heath(Book):
    id, title, author, edition = "econ-heath", "Economics Without Illusions: Debunking the Myths of Modern Capitalism", "Joseph Heath", "Broadway Books, 2010"
    root, images, front = "OEBPS/Text/", "OEBPS/Images/", "OEBPS/Images/cover.jpg"
    mend = {"INCENTIVES HATTER": "INCENTIVES MATTER"}
    PARTS = {1: "Part I: Right-Wing Fallacies", 7: "Part II: Left-Wing Fallacies"}
    PAY = "| 1 | 2 | 3 | 4 | 5 | 6 | 7 |"
    TABLES = {
        "fig09.jpg": ["Job | Skill score | Effort score | Responsibility score | Working conditions score | Total score | Wage", "Receptionist | 120 | 30 | 150 | 20 | 320 | $28,000", "Warehouse worker | 90 | 60 | 130 | 40 | 320 | $33,000"],
        "fig10.jpg": ["| Series of payments", PAY + " Total", "Payment stream 1 (middle class) | $100 | $5 | $5 | $5 | $5 | $5 | $5 | $130", "Payment stream 2 (poor) | $20 | $20 | $20 | $20 | $20 | $20 | $20 | $140"],
        "fig11.jpg": ["| Series of payments", PAY + " Discounted total", "Payment stream 1 | $100 | $4 | $3.20 | $2.56 | $2.05 | $1.64 | $1.31 | $114.76", "Payment stream 2 | $20 | $16 | $12.80 | $10.24 | $8.19 | $6.55 | $5.24 | $79.02"],
        "fig12.jpg": ["| Series of payments", PAY + " Discounted total", "Interest rate model | $20 | $16 | $12.80 | $10.24 | $8.19 | $6.55 | $5.24 | $79.02", "Hyperbolic discounting | $20 | $10 | $6.66 | $5 | $4 | $3.33 | $2.85 | $51.85"]}

    def build(self):
        self.page = 1
        self.one("intro", "Introduction"); part = None
        for n in range(1, 13):
            if n in self.PARTS:
                part = self.PARTS[n]; ps = self.read(f"Part0{1 if n == 1 else 2}.xhtml"); self.chapter("In This Part", part, p=ps[0])
                for p in ps[2:]: self.put(p, "p", p["c"])
            self.one(f"chapter{n:02}", None, part, f"Chapter {n}")
        for f, title in (("epilogue", "Epilogue"), ("postscript", "Postscript to the U.S. Edition"), ("acknow", "Acknowledgments")): self.one(f, title, "Closing", **({"extra": 1} if f == "acknow" else {}))
        self.chapter("Notes", "Back matter", extra=1)
        for p in self.read("notas.xhtml")[1:]:
            t = text_of(p["c"]); m = re.match(r"\s*\[(\d+)\]\s*", t); end = t.rindex("<<"); back = next(x for x in p["c"][end][1] if x[0] == "@"); f = back[1:].split("#")[0]
            title = next(c["title"] if not c["label"].startswith("Ch") else f"{c['label']}. {c['title']}" for c in self.chapters if self.at.get(f"{f}#") == c["sections"][0]["id"])
            if self.chapters[-1]["sections"][-1]["title"] != title: self.section(title, extra=1)
            self.note(p, m[1], p["c"][m.end():end], back)
        self.chapter("About the Author and the Book", "Back matter", extra=1)
        for p in self.read("autor.xhtml", "sinopsis.xhtml"):
            if p["tag"] == "p" and "￼" not in text_of(p["c"]): self.put(p, "p", p["c"])

    def one(self, f, title, part=None, label="", **extra):
        ps = [p for p in self.read(f"{f}.xhtml") if p.get("src") != "logo.jpg"]
        self.chapter(title or title_case(text_of(ps[1]["c"]).strip()).replace("“psychopathic”", "“Psychopathic”"), part, label, ps[0], **extra); held = None
        for p in ps[2:] if ps[1]["k"] == "subtitulo" else ps[1:]:
            t = text_of(p["c"]).strip()
            if p["k"] == "banner": self.put(p, "p", [(ch, ("i",)) for ch, _ in p["c"]])
            elif p["k"] == "separador": self.put(p, "p", plain("$\xa0\xa0\xa0$\xa0\xa0\xa0$"), mid=1)
            elif p["tag"] == "h2": self.put(p, "h2", plain(title_case(t)))
            elif p["tag"] == "img": held = p
            elif p["tag"] == "table": self.put(p, "table", rows=[[trim(c["c"]) if r else [(ch, ("b",)) for ch, _ in trim(c["c"])] for c in row] for r, row in enumerate(p["rows"])])
            elif p["k"].startswith("figfoot"):
                if held:
                    alt = re.sub(r"^\w+ [\d.]+ ", "", t).strip(".")
                    if held["src"] in self.TABLES: self.table(held, self.TABLES[held["src"]], 2 if held["src"] != "fig09.jpg" else 1)
                    else: self.picture(held, alt, 340)
                held = None; self.put(p, "cap", p["c"])
            else: self.put(p, "p", p["c"], **({"in": 1} if "block" in p["within"] else {}))

    def cover(self):
        """Without the badge that the file's maker added in the corner."""
        doc = pymupdf.open(); page = doc.new_page(width=600, height=900); page.insert_image(page.rect, stream=self.z.read(self.front))
        page.draw_rect((500, 815, 582, 884), fill=(1, 1, 1), color=None); page.get_pixmap().save(self.out / "fig/cover.png")


class ChangReader(Reader):
    def small(self, s, before): return names(s)

class Chang(Book):
    id, title, author, edition = "econ-chang", "Economics – The User’s Guide", "Ha-Joon Chang", "Pelican, 2014"
    root, images, front, reader, chapterlinks = "OPS/xhtml/", "OPS/images/", "OPS/images/cover.jpg", ChangReader, False
    mend = {"fgures": "figures", "counter- productive": "counter-productive", "twenty- four": "twenty-four", "£301 – $400": "$301 – $400"}
    ONE, TWO = "Part One: Getting Used to It", "Part Two: Using It"
    PLAN = [("prologue", None, "Prologue", "Why Bother? Why Do You Need to Learn Economics?"), ("preface", None, "Interlude I", "How to Read This Book"),
            ("chapter001", ONE, "Chapter 1", "Life, the Universe and Everything: What Is Economics?"), ("chapter002", ONE, "Chapter 2", "From Pin to PIN: Capitalism 1776 and 2014"),
            ("chapter003", ONE, "Chapter 3", "How Have We Got Here? A Brief History of Capitalism"), ("chapter004", ONE, "Chapter 4", "Let a Hundred Flowers Bloom: How to ‘Do’ Economics"),
            ("chapter005", ONE, "Chapter 5", "Dramatis Personae: Who Are the Economic Actors?"), ("chapter013", ONE, "Interlude II", "Moving On …"),
            ("chapter006", TWO, "Chapter 6", "How Many Do You Want It to Be? Output, Income and Happiness"), ("chapter007", TWO, "Chapter 7", "How Does Your Garden Grow? The World of Production"),
            ("chapter008", TWO, "Chapter 8", "Trouble at the Fidelity Fiduciary Bank: Finance"), ("chapter009", TWO, "Chapter 9", "Boris’s Goat Should Drop Dead: Inequality and Poverty"),
            ("chapter010", TWO, "Chapter 10", "I’ve Known a Few People Who’ve Worked: Work and Unemployment"), ("chapter011", TWO, "Chapter 11", "Leviathan or the Philosopher King? The Role of the State"),
            ("chapter012", TWO, "Chapter 12", "‘All Things in Prolific Abundance’: The International Dimension"), ("epilogue", "Closing", "Epilogue", "What Now? How Can We Use Economics to Make Our Economy Better?")]
    SCHOOLS = [
        ["| Classical | Neoclassical | Marxist | Developmentalist | Austrian",
         "The economy is made up of … | classes | individuals | classes | no strong view, but more focused on classes | individuals",
         "Individuals are … | selfish and rational (but rationality is defined in class terms) | selfish and rational | selfish and rational, except for workers fighting for socialism | no strong view | selfish but layered (rational only because of an unquestioning acceptance of tradition)",
         "The world is … | certain (‘iron laws’) | certain with calculable risk | certain (‘laws of motion’) | uncertain, but no strong view | complex and uncertain",
         "The most important domain of the economy is … | production | exchange and consumption | production | production | exchange",
         "Economies change through … | capital accumulation (investment) | individual choices | class struggle, capital accumulation and technological progress | developments in productive capabilities | individual choices, but rooted in tradition",
         "Policy recommendations | free market | free market or interventionism, depending on the economist’s view on market failures and government failures | socialist revolution and central planning | temporary government protection and intervention | free market"],
        ["| Schumpeterian | Keynesian",
         "The economy is made up of … | no particular view | classes",
         "Individuals are … | no strong view, but emphasis on non-rational entrepreneurship | not very rational (driven by habits and animal spirits); ambiguous on selfishness",
         "The world is … | no strong view but complex | uncertain",
         "The most important domain of the economy is … | production | ambiguous, with a minority paying attention to production",
         "Economies change through … | technological innovation | ambiguous, depends on the economist",
         "Policy recommendations | ambiguous – capitalism is doomed to atrophy anyway | active fiscal policy, income redistribution towards the poor"]]
    LOST = "[The EPUB prints these two columns twice, where the Institutionalist and Behaviouralist schools should be.]"
    ALT = {"026": "The Kuznets curve: inequality rises and then falls as income per capita grows", "027": "The Lorenz curve, from which the Gini coefficient is worked out"}
    BY = {"Alan Bennett, ": "Alan Bennett, The History Boys", "D. LANDES": "D. Landes, The Wealth and Poverty of Nations", "JEEVES": "Jeeves and Wooster, BBC series, season 1, episode 1, ‘Jeeves’ Arrival’"}

    def build(self):
        for f, part, label, title in self.PLAN: self.page += 0; self.one(f, part, label, title)
        self.page = number("463"); head, *ps = self.read("notes.xhtml"); self.chapter("Notes", "Back matter", p=head, extra=1)
        for p in ps:
            t = text_of(p["c"])
            if p["tag"] == "h5":
                n = len({s["title"] for s in self.chapters[-1]["sections"]}); label = re.match(r"\w+(?: \d+)?", t)[0].capitalize()
                c = next(c for c in self.chapters if c["label"] == label); self.section(f"{c['label']}: {c['title']}", p, extra=1); continue
            m = re.match(r"\s*(\d+)\.?\s*\.?\s*", t); self.note(p, m[1], p["c"][m.end():], next(x for x in p["c"][m.start(1)][1] if x[0] == "@"))
        self.page = number("xi"); head, *ps = self.read("acknowledgements.xhtml"); self.chapter("Acknowledgements", "Back matter", p=head, extra=1)
        for p in ps: self.put(p, "p", p["c"])

    def one(self, f, part, label, title):
        ps = self.read(f + ".xhtml"); page = self.page; self.chapter(title, part, label, ps[0]); quote, box, tab, schools, held = [], None, None, 0, None
        try: feet = self.read(f + "_fn.xhtml")
        except KeyError: feet = []
        self.page = page
        for p in feet:
            t = text_of(p["c"]).strip(); p["c"] = trim(p["c"]); m = re.match(r"([*†‡§]+)\s*", t)
            self.note(p, m[1], p["c"][m.end():], foot=True)
        for i, p in enumerate(ps[1:]):
            c, k = p["c"], p["k"]; t = text_of(c).strip(); quoted = "block6" in p["within"]; side = "sidebar" in p["within"]
            if quote and not quoted: self.epigraph(quote); quote = []
            if box and not side: box = None
            if quoted: quote.append(p); continue
            if p["tag"] == "img":
                n = p["src"][-12:-9]
                if n in ("029", "030"): self.table(p, self.SCHOOLS[schools]); schools += 1; n == "030" and self.put(p, "cap", plain(self.LOST))
                else: self.picture(p, self.ALT[n], 323 if n == "026" else 340)
            elif side: box = self.side(p, box, t)
            elif p["tag"] == "h4": self.section(t, p)
            elif p["tag"] == "table":
                self.put(p, "table", rows=[[trim(x["c"]) if r else plain(text_of(trim(x["c"])).capitalize().replace("(from", "(from"), "b") for x in row] for r, row in enumerate(p["rows"])])
            elif k == "BodyTextFullOut1": self.put(p, "cap", c)
            elif re.fullmatch(r"Table 6\.\d", t): self.put(p, "cap", [(ch, ("b",)) for ch in t])
            elif k == "EB01BodyTextLineSpace" and (t == "Real-Life Numbers" or all("i" in m for ch, m in trim(c) if ch.strip() and not any(x[0] == "@" for x in m))): self.put(p, "h2", [(ch, tuple(x for x in m if x != "i")) for ch, m in c])
            elif "block7" in p["within"]: self.put(p, "p", c, **{"in": 1})
            elif self.chapters[-1]["sections"][-1]["title"] == "Further Reading": self.put(p, "p", c, **({"in": 1} if k == "EB02BodyTextFullOut" and i and held else {}))
            else: self.put(p, "p", c, **({"gap": 1} if k == "EB01BodyTextLineSpace" and self.chapters[-1]["sections"][-1]["blocks"] else {}))
            held = p if re.match(r"([A-Z]\.[ -]?)+", t) and len(t) < 60 else None

    def side(self, p, box, t):
        if p["tag"] == "table":
            for row in p["rows"]:
                for x in row:
                    if text_of(x["c"]).strip(): self.put(None, "p", x["c"], box, **({"mid": 1} if text_of(x["c"]).strip() == "or" else {}))
            return box
        if p["k"] in ("sidetitle", "center"):
            title = "‘Liberal’: The Most Confusing Term in the World?" if "LIBERAL" in t else title_case(t)
            if box and not box["blocks"]: box["title"] += " " + title.lower(); return box
            box = self.put(p, "box", kind="point", title=title, blocks=[]); return box
        deep = len(re.match(r"\s*", self.raw.get(p["ids"][-1] if p["ids"] else "", ""))[0]) if p["k"] == "EB20ExtraFeatureLast" else 0
        self.put(p, "p", [(ch, ("b",)) for ch in t] if p["k"] == "EB20ExtraFeatureLast" and not deep else p["c"], box, **({"in": {2: 1, 7: 2, 11: 3}[deep], "hang": 1} if deep else {}))
        return box

    @property
    def raw(self):
        """How far each line of the balance of payments is set in, which is told only by the spaces before it."""
        t = self.z.read(self.root + "chapter012.xhtml").decode()
        return {f"chapter012#{m[1]}" if not m[2] else f"chapter012#{m[2]}": m[3] for m in re.finditer(r'<p class="EB20ExtraFeatureLast" id="(\w+)">(?:<a id="([\w.]+)"/>)?(\xa0*)', t)}

    def epigraph(self, ps):
        """Sayings, each with who said it. One that is a dialogue keeps its lines."""
        said = []
        for p in ps:
            t = text_of(p["c"]).strip(); by = not re.match(r"‘(?!All)|[A-Z][\w ]+: ", t)
            if by:
                for a, b in self.BY.items():
                    if t.upper().startswith(a.upper().strip()): p["c"] = plain(b.split(", ")[0] + ", ") + plain(b.partition(", ")[2], *(() if "Jeeves" in b else ("i",)))
                if len(said) == 1: self.chapters[-1]["epigraph"] = [*(self.chapters[-1]["epigraph"] or []), {"q": trim(said[0]["c"]), "by": trim(p["c"])}]; [self.mark(x, self.chapters[-1]["sections"][-1]["id"]) for x in (said[0], p)]
                else: self.verse(said, p)
                said = []
            else: said.append(p)
        if said: self.problems.append(("epigraph", text_of(said[0]["c"])))


class Banerjee(Book):
    id, title, author, edition = "econ-banerjee", "Good Economics for Hard Times", "Abhijit V. Banerjee and Esther Duflo", "PublicAffairs, 2019"
    root, images, front, chapterlinks = "OEBPS/", "OEBPS/images/", "OEBPS/images/9781541762879.jpg", False
    mend = {a: a.replace(".", ". ") for a in ("health.We", "not.One", "period.The", "public.The")}
    TITLES = {"Mega: Make Economics Great Again": "MEGA: Make Economics Great Again", "Legit.gov": "Legit.gov", "Uubi (universal Ultra Basic Income)": "UUBI (Universal Ultra Basic Income)", "Ubi for the Usa?": "UBI for the USA?",
              "Students for Fair Admission Vs. Harvard": "Students for Fair Admission vs. Harvard", "What’s in a Name?": "What’s in a Name?"}
    ALT = {"Art_P12.jpg": "supply and demand for labor, with and without migrants", "Art_P23.jpg": "supply and demand for labor, when migrants also add to demand"}

    def head(self, p):
        """A heading's words, and the numbers of any notes it calls."""
        c = [x for x in p["c"] if not any(m.startswith("@endnotes") for m in x[1])]; t = title_case(text_of(trim(c)))
        return self.TITLES.get(t, t), [x for x in p["c"] if any(m.startswith("@endnotes") for m in x[1])]

    def build(self):
        self.page = number("ix"); ps = self.read("preface002.xhtml"); self.chapter("Preface", p=ps[0])
        for p in ps[1:]: self.put(p, "p", p["c"])
        for n in range(1, 11): self.one(f"chapter{n:03}.xhtml", n)
        self.page = number("327"); head, *ps = self.read("endnotes.xhtml"); self.chapter("Notes", "Back matter", p=head, extra=1)
        for p in ps:
            t = text_of(p["c"])
            if p["tag"] == "h2":
                n = re.match(r"CHAPTER (\d+)", t); c = next(c for c in self.chapters if c["label"] == (f"Chapter {n[1]}" if n else "Conclusion")); self.section(f"{c['label']}: {c['title']}", p, extra=1); continue
            m = re.match(r"\s*(\d+)\.?\s*", t)
            if not m or p["c"][m.start(1)][1][:1] == (): self.more(p); continue
            self.note(p, m[1], p["c"][m.end():], next(x for x in p["c"][m.start(1)][1] if x[0] == "@"))
        for f, title in (("acknowledgements", "Acknowledgments"), ("personblurb", "About the Authors")):
            head, *ps = self.read(f + ".xhtml"); self.chapter(title, "Back matter", p=head, extra=1)
            for p in ps:
                if p["tag"] == "img": self.picture(p, "Abhijit V. Banerjee" if "403a" in p["src"] else "Esther Duflo", 170, photo=1)
                else: self.put(p, "cap" if p["k"] == "caption" else "p", p["c"])

    def one(self, f, n):
        num, head, *ps = self.read(f); title, _ = self.head(head)
        self.chapter(title, "Chapters", f"Chapter {n}" if n < 10 else "Conclusion", num); self.mark(head, self.chapters[-1]["sections"][0]["id"]); held, lines = None, []
        for p in ps:
            k = p["k"]; top = "epigraph" in p["within"]
            if lines and not (top or k == "line"):
                by = lines.pop() if lines[-1]["k"] == "attribution" else None
                self.verse(lines, by); lines = []
            if top or k == "line": lines.append(p); continue
            if p["tag"] == "h1":
                title, calls = self.head(p); self.section(title, p)
                if calls: self.put(p, "p", plain("A note to this heading: ") + calls, fn=1)
            elif p["tag"] == "img": self.picture(p, self.ALT[p["src"]])
            elif k == "caption": self.put(p, "cap", [(ch, m) for ch, m in plain(text_of(trim(p["c"])).replace("FIGURE", "Figure"))])
            elif k == "attribution": self.put(p, "attrib", p["c"])
            else: self.put(p, "p", p["c"], **({"in": 1} if k.startswith("blockquote") else {}))


class HeilbronerReader(Reader):
    PAGE = r"(?!)"
    def small(self, s, before): return s.lower() if before[-1:].isalpha() else s

class Heilbroner(Book):
    id, title, author, edition = "econ-heilbroner", "The Worldly Philosophers: The Lives, Times, and Ideas of the Great Economic Thinkers", "Robert L. Heilbroner", "Revised seventh edition, Touchstone, 1999"
    root, images, front, reader, chapterlinks = "OEBPS/Text/dummy_split_", "OEBPS/Images/", "OEBPS/Images/heilbroner7th.jpg", HeilbronerReader, False
    mend = {"exPrussian": "ex-Prussian", "unMarxist": "un-Marxist", "laissezfaire": "laissez-faire", "diconcerting": "disconcerting", "unifiying": "unifying", "econmists": "economists", "capitalisim": "capitalism", "decribed": "described",
            "fullblown": "full-blown", "highspeed": "high-speed", "fulltime": "full-time", "skeletonlike": "skeleton-like", "Twenty -First": "Twenty-First", "ile mountains”) ;": "ile mountains”);"}
    TITLES = ["Introduction", "The Economic Revolution", "The Wonderful World of Adam Smith", "The Gloomy Presentiments of Parson Malthus and David Ricardo", "The Dreams of the Utopian Socialists", "The Inexorable System of Karl Marx",
              "The Victorian World and the Underworld of Economics", "The Savage Society of Thorstein Veblen", "The Heresies of John Maynard Keynes", "The Contradictions of Joseph Schumpeter", "The End of the Worldly Philosophy?"]

    def read(self, *files): return super().read(*(f"{f:03}.html" for f in files))

    def pages(self):
        """The EPUB marks where pages began but not their numbers. The notes and the index give them."""
        self.starts = {}
        for f in ("031", "033", "034"):
            for i, n in re.findall(r'href="\.\./Text/dummy_split_(\d+\.html#filepos\d+)">(?:P\. ?)?(\d+)</a>', self.z.read(f"{self.root}{f}.html").decode()):
                self.starts.setdefault("dummy_split_" + i.replace(".html", ""), int(n))
        last = 0
        for i, n in sorted(self.starts.items(), key=lambda x: int(x[0].split("filepos")[1])):
            if n < last: self.problems.append(("page out of order", i, n, last))
            last = n

    def number(self, ps):
        for p in ps:
            for i in p["ids"]:
                if i in self.starts: self.page = self.starts[i] + OFFSET
            p["page"] = self.page
        return ps

    def build(self):
        self.pages(); self.page = 7
        ps = self.read(5); self.chapter("Preface to the Seventh Edition", p=ps[0])
        for p in ps[1:]: self.put(p, "attrib" if p["k"] == "calibre24" else "p", p["c"])
        for n, title in enumerate(self.TITLES, 1):
            ps = self.read(6 + 2 * n); first = next((self.starts[i] for p in ps for i in p["ids"] if i in self.starts), None)
            if first: self.page = first - 1 + OFFSET
            self.number(ps); opens = f"dummy_split_{5 + 2 * n:03}"      # the page with the chapter's number, in a file of its own
            for i in ["", *re.findall(r'id="(\w+)"', self.z.read(f"OEBPS/Text/{opens}.html").decode())]: self.at[f"{opens}#{i}"] = f"c{len(self.chapters) + 1}.1"
            self.chapter(title, "Chapters", f"Chapter {n}", ps[0]); self.body(ps[1:])
        self.page += 1; star = self.read(30)[0]; ps = self.read(29); self.chapter("A Guide to Further Reading", "Back matter", p=ps[0], extra=1)
        self.note(star, "*", trim(star["c"])[2:], foot=True); self.body(ps[1:])
        self.notes(); self.index()
        ps = self.read(35); self.chapter("About the Author", "Back matter", p=ps[0], extra=1); self.body(ps[1:])

    def body(self, ps):
        for i, p in enumerate(ps):
            t = text_of(p["c"]).strip(); quoted = "calibre28" in p["within"]; more = {"in": 1} if quoted else {}; src = p.get("pic")
            if "src" in p: self.problems.append(("loose picture", p["src"])); continue
            if src == "00005.jpg": self.put(p, "p", plain("•\xa0\xa0\xa0•"), mid=1); continue
            if src == "00006.jpg": p["src"] = src; self.picture(p, "Edgeworth’s equation", 160, eq=1); continue
            if src == "00007.jpg": self.put(p, "p", plain("√(") + plain("a", "i") + plain(" · ") + plain("p", "i") + plain(")"), eq=1, mid=1); continue
            if src == "00008.jpg": p["c"] = [("*", ("sup",)) if ch == "￼" else (ch, m) for ch, m in p["c"]]
            elif src: self.problems.append(("picture", src, t[:40]))
            if m := re.match(r"(\w+)((?:\. ?){5,})(\w+)$", t):
                last = self.chapters[-1]["sections"][-1]["blocks"][-1]; row = [plain(m[1]), plain(m[3])]
                if last["t"] == "table": last["rows"].append(row)
                else: self.put(p, "table", rows=[row])
                continue
            if quoted and (m := re.match(r"(\d|I{1,3}|IV|V)\. ", t)): more["mk"] = m[1] + "."; p["c"] = trim(p["c"])[m.end():]
            if p["k"] == "calibre33" and not quoted and i: more["gap"] = 1
            if t.startswith("We’ve got the ships") : 
                b = self.chapters[-1]["sections"][-1]["blocks"][-1]; b["c"] += plain("\n") + trim(p["c"]); b["verse"] = 1; continue
            self.put(p, "attrib" if p["k"] == "calibre30" else "p", p["c"], **({} if p["k"] == "calibre30" else more))

    def notes(self):
        """Each note is about a passage: find its words, from the page the note names."""
        ps = self.read(31); star = self.read(32)[0]; self.chapter("Notes", "Back matter", p=ps[0], extra=1); self.put(star, "p", star["c"], fn=1); at = None
        plan = [c for c in self.chapters if c["label"]]; def_ = lambda t: re.sub(r"[\W_]+", " ", t).lower().strip(); n = -1
        for p in ps[1:]:
            t = text_of(p["c"]).strip()
            if "calibre28" in p["within"] and (m := re.match(r"([IVX]+)\b", t)):
                n = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI"].index(m[1]); self.section(f"{plan[n]['label']}: {plan[n]['title']}", p, extra=1); at = None; continue
            c = trim(p["c"]); links = [m[1:] for _, ms in c for m in ms if m[0] == "@"]; at = links[0] if links else at
            blocks = [b for s in plan[n]["sections"] for b in s["blocks"] if "c" in b]; base = plan[n]["sections"][0]["id"]
            start = next((i for i, b in enumerate(blocks) if at and self.at.get(at) == f"{base}/{b['id']}"), 0); hit = None
            if q := re.search(r"“([^”]+?)(?: ?\.\.\.|”)", t):
                words = def_(q[1]).split()
                for size in (6, 4, 3, 2):
                    w = " ".join(words[:size])
                    hit = next((b for b in blocks[start:start + 9] if w and w in def_(text_of(b["c"]))), None) or (size > 3 and next((b for b in blocks if w and w in def_(text_of(b["c"]))), None))
                    if hit: break
                if not hit: self.problems.append(("passage not found", t[:60]))
            if hit:
                to = f"to:{base}/{hit['id']}"; a, b = (0, max(i for i, (_, ms) in enumerate(c) if any(m[0] == "@" for m in ms)) + 1) if links else (q.start(), q.end())
                c = [(ch, (*(m for m in ms if m[0] != "@"), to) if a <= i < b else ms) for i, (ch, ms) in enumerate(c)]
            self.put(p, "p", c, hang=1)

    def index(self):
        ps = self.read(33, 34); self.chapter("Index", "Back matter", p=ps[0], extra=1)
        for p in ps[1:]: self.put(p, "p", p["c"], hang=1, **({"in": 1} if "calibre28" in p["within"] else {}), **({"gap": 1} if p["k"] == "calibre36" else {}))


class Row:
    def __init__(self, spans, x, y, page):
        self.x, self.y, self.page, self.font, self.size = x, y, page, spans[0]["font"], round(spans[0]["size"], 1); self.end = spans[-1]["bbox"][2]
        self.chars = trim([(ch, ("i",) if "Italic" in s["font"] else ("sc",) if s["font"].endswith("-SC") and g.isalpha() else ()) for s in spans for g in s["text"] for ch in LIGATURES.get(g, g)]); self.text = text_of(self.chars)
        self.caps = all(s["font"].endswith("-SC") for s in spans if s["text"].strip()) and any(ch.isalpha() for ch in self.text)


class Lindblom(Book, Joiner):
    id, title, author, edition = "econ-lindblom", "The Market System: What It Is, How It Works, and What To Make of It", "Charles E. Lindblom", "Yale University Press, 2001"

    def cover(self): doc = pymupdf.open(self.src); doc[0].get_pixmap(dpi=100).save(self.out / "fig/cover.png")

    def join(self, chars, row):
        out = super().join(chars, row)
        if m := re.search(r"\b(co-operat|down-siz|deal-ers|condition-ers)", text_of(out[-len(row.chars) - 12:])):
            i = len(out) - len(out[-len(row.chars) - 12:]) + m.start() + m[0].index("-"); del out[i]
        return out

    def rows(self, n):
        out = []; left = 54 if n % 2 else 72
        for b in self.doc[n].get_text("dict")["blocks"]:
            for l in b.get("lines", []):
                s = [s for s in l["spans"] if s["text"]]
                if s and text_of(Row(s, 0, 0, 0).chars) and not (s[0]["font"].startswith("Egypt") and round(s[0]["size"]) == 8): out.append(Row(s, l["bbox"][0] - left, s[0]["origin"][1], n + 12))
        return out

    def build(self):
        self.doc = pymupdf.open(self.src); self.starts = {}; pages = [self.rows(n) for n in range(len(self.doc))]; self.learn([r.text for rs in pages for r in rs])
        toc = self.doc.get_toc(); part = None; self.page = 7; self.chapter("Acknowledgments", extra=1); self.flow([r for r in pages[7] if r.size == 10])
        for (deep, title, at), (_, _, end) in zip(toc, toc[1:] + [[0, "", len(self.doc) + 1]]):
            if title == "Contents": continue
            if title.startswith("Part "): part = title.replace(": What To", ": What to"); continue
            if title in ("Notes", "Index"): continue
            m = re.match(r"(\d+)\. (.*)", title); self.page = at + 11
            self.chapter(m[2].replace("Inefficiences", "Inefficiencies"), part, f"Chapter {m[1]}")
            self.flow([r for n in range(at - 1, end - 1) for r in pages[n] if r.font[:5] not in ("Black", "Madro") and r.size not in (16, 20) and not r.font.endswith("-Bold")])
        self.page = 299; self.chapter("Notes", "Back matter", extra=1); self.flow([r for n in range(287, 299) for r in pages[n] if r.size != 16], True)
        self.page = 311; self.chapter("Index", "Back matter", extra=1); self.index([r for n in range(299, 305) for r in pages[n] if r.size == 8])

    def flow(self, rows, notes=False):
        chars, more, page, last = [], {}, 0, None; fresh = True
        def flush():
            nonlocal chars, more
            if chars: self.put({"page": page, "ids": []}, "p", chars, **more)
            chars, more = [], {}
        for r in rows:
            head = r.font.startswith("Egypt") and r.size == 11 or notes and r.size == 10
            new = last is None or r.page != last.page; gap = 0 if new else r.y - last.y
            if head:
                flush(); c = notes and next(c for c in self.chapters if r.text.startswith(c["label"] + ".")  and c["label"])
                self.section(f"{c['label']}: {c['title']}" if notes else r.text.replace("How To", "How to"), {"page": r.page, "ids": []}, **({"extra": 1} if notes else {})); fresh = True; new and self.starts.setdefault(r.page, self.chapters[-1]["sections"][-1]["id"]); last = r; continue
            if r.caps and not notes and gap > 20: flush(); self.put({"page": r.page, "ids": []}, "h2", plain(title_case(r.text.upper()))); fresh = True; last = r; continue
            short = last is not None and last.end < 325 - (last.page % 2) * 18 - 25 and last.text[-1] in ".?!”:"
            bullet = r.text[0] == "•" or re.match(r"\d\. [A-Z“]", r.text) and 8 < r.x < 20
            if fresh or bullet or 8 < r.x < 20 and not (more.get("mk") == "•" and gap < 15 and r.x > 19) or gap > 25 or gap > 19 and r.x < 5 and not notes or new and short and r.x < 5 and not notes:
                flush(); page = r.page
                if not fresh and not notes and r.x < 5: more["gap"] = 1
                if bullet: k = r.text.index(" "); more["mk"] = r.text[:k]; r.chars = r.chars[k + 1:]; r.text = r.text[k + 1:]
            chars = self.join(chars, r) if chars else list(r.chars)
            if new and r.page not in self.starts: s = self.chapters[-1]["sections"][-1]; self.starts[r.page] = f"{s['id']}/{s['id']}.{len(s['blocks']) + 1}"
            fresh = False; last = r
        flush()

    def index(self, rows):
        entries = []; col = None
        for r in rows:
            x = r.x if r.x < 100 else None
            side = (r.page, r.x > 100)
            if side != col: col = side; base = min(q.x for q in rows if (q.page, q.x > 100) == side)
            if r.x - base < 4 or not entries: entries.append([list(r.chars), r.page])
            else: entries[-1][0] = self.join(entries[-1][0], r)
        letter = ""
        for chars, page in entries:
            t = text_of(chars); first = t[0].upper()
            for m in re.finditer(r"(?<=[ –])\d+(?=[–,;. ]|$)", t):
                n = int(m[0])
                if t[m.start() - 1] == "–": k = re.search(r"(\d+)–$", t[:m.start()]); n = int(k[1][:-len(m[0])] + m[0]) if k and len(m[0]) < len(k[1]) else n
                to = self.starts.get(n + OFFSET)
                if to: chars[m.start():m.end()] = [(ch, (*ms, f"to:{to}")) for ch, ms in chars[m.start():m.end()]]
                else: self.problems.append(("index", t[:40], n))
            self.put({"page": page, "ids": []}, "p", chars, hang=1, **({"gap": 1} if letter and first != letter else {})); letter = first


ISBN = {"9780718197032": Chang, "9781541762879": Banerjee, "Economics Without Illusions": Heath, "The Worldly Philosophers": Heilbroner}


def find(path):
    path = Path(path)
    if path.suffix.lower() == ".pdf":
        try: doc = pymupdf.open(path); return Lindblom if len(doc) == 305 and doc.metadata.get("title") == "The Market System" else None
        except Exception: return None
    if path.suffix.lower() != ".epub": return None
    try: z = zipfile.ZipFile(path); opf = " ".join(z.read(n).decode() for n in z.namelist() if n.endswith(".opf")); return next((b for k, b in ISBN.items() if k in opf), None)
    except Exception: return None
