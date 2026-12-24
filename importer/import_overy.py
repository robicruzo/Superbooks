"""Blood and Ruins by Richard Overy, from Penguin's EPUB as calibre converted it.

A note opens where its number stands, and the notes are also a chapter at the back. The EPUB shows its six tables
as pictures but keeps the text of each one hidden, so they are read as tables. Each chapter opens with its
photograph, whose caption comes from the list of illustrations.
"""
import json, re, zipfile
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
import pymupdf
from common import squash
from import_dostoyevsky import text_of, titled, trim

ISBN = "9780141927831"
OFFSET = 40         # so that the preface, on pages in roman numerals, comes before page 1
MEND = {"Tbe Morbid Age": "The Morbid Age", "1930s.The Manchurian": "1930s. The Manchurian", "10, 000-ton": "10,000-ton", "1,743, 000": "1,743,000", "Bundesarchiv- ": "Bundesarchiv-"}
FRONT = [("0008", "Preface"), ("0009", "Acknowledgements"), ("0010", "A Note on Usage in the Text"), ("0011", "Abbreviations")]
# Each chapter's files, and the file with the picture that stands before it
PICTURES = dict(zip(range(13, 25), ["0012_split_010", "0013_split_002", "0014_split_003", "0015_split_004", "0016_split_005", "0017_split_002", "0018_split_003", "0019_split_002", "0020_split_002", "0021_split_002", "0022_split_002", "0023_split_002"]))


def number(page):
    if page.isdigit(): return int(page) + OFFSET
    v = [{"i": 1, "v": 5, "x": 10}[c] for c in page]
    return sum(-a if a < b else a for a, b in zip(v, v[1:] + [0]))


class Reader(HTMLParser):
    """One file of the EPUB as paragraphs, headings, pictures and tables, with every link kept as a mark: "@file#id"."""
    def __init__(self, file):
        super().__init__(); self.file, self.out, self.on, self.stack, self.page, self.ids, self.table, self.quote = file, [], None, [], None, [], None, 0

    def add(self, tag, k, **more):
        p = {"tag": tag, "k": k, "c": [], "ids": self.ids, "page": self.page, "quote": self.quote, **more}; self.ids = []; self.out.append(p)
        return p

    def handle_starttag(self, tag, attrs):
        a = dict(attrs); k = a.get("class", "")
        if tag == "blockquote": self.quote += 1
        if tag == "img" and "publogo" not in a.get("id", ""): self.add("img", k, src=PurePosixPath(a["src"]).name)
        if tag == "table": self.table = self.add("table", k, rows=[])
        if tag == "tr": self.table["rows"].append([])
        if tag == "td": self.on = {"c": [], "ids": [], "span": int(a.get("colspan", 1))}; self.table["rows"][-1].append(self.on)
        elif tag in ("p", "h2", "h3", "h4", "figcaption") and self.table is None: self.on = self.add(tag, k)
        if a.get("id"):
            if m := re.match(r"pg(\d+|[ivx]+)$", a["id"]):
                self.page = number(m[1])
                if self.on and "page" in self.on and not text_of(self.on["c"]).strip(): self.on["page"] = self.page
            (self.on if self.on else {"ids": self.ids})["ids"].append(f"{self.file}#{a['id']}")
        mark = "i" if tag == "em" or k == "underline" else "b" if tag in ("strong", "h4") and self.table else None
        if tag == "a" and "#" in a.get("href", ""): mark = "@" + a["href"].removeprefix("part").replace(".html", "")
        if tag == "br" and self.on: self.on["c"].append((" ", ()))
        if tag not in ("img", "link", "meta", "br", "hr"): self.stack.append((tag, mark))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in ("img", "link", "meta", "br", "hr"): self.handle_endtag(tag)

    def handle_endtag(self, tag):
        while self.stack and self.stack.pop()[0] != tag: pass
        if tag == "blockquote": self.quote -= 1; self.out and self.out[-1].update(last=1)
        if tag == "table": self.table = None
        if tag == "td" or tag in ("p", "h2", "h3", "h4", "figcaption") and self.table is None: self.on = None

    def handle_data(self, data):
        if self.on is None: return
        marks = tuple(dict.fromkeys(m for _, m in self.stack if m))
        self.on["c"] += [(ch, marks) for ch in re.sub(r"[ \t\r\n\xa0]+", " ", data)]


class Importer:
    def __init__(self, src, shelf):
        self.z, self.out = zipfile.ZipFile(src), Path(shelf) / "overy"
        (self.out / "fig").mkdir(parents=True, exist_ok=True)
        self.chapters, self.at, self.byid, self.heads, self.terms, self.problems, self.mended, self.held, self.page = [], {}, {}, {}, {}, [], set(), None, 1

    def read(self, *files):
        out = []
        for f in files:
            t = self.z.read(f"text/part{f}.html").decode()
            for a, b in MEND.items():
                if a in t: self.mended.add(a); t = t.replace(a, b)
            r = Reader(f); r.page = self.page; r.feed(t); r.close(); self.page = r.page; out += r.out
        return [p for p in out if p["tag"] in ("img", "table") or text_of(p["c"]).strip()]

    def run(self):
        self.captions = {}
        for p in self.read("0005")[1:]:
            t = text_of(p["c"]); to = next(m[1:] for _, ms in p["c"] for m in ms if m[0] == "@"); m = re.match(r"\s*\d+\. [^:]+: ", t)
            self.captions[to.split("#")[0]] = p["c"][m.end():]
        self.maps = [p["c"] for p in self.read("0012_split_000")[2:]]
        self.page = 1
        self.chapter("Opening pages"); self.section("Opening pages", extra=1)
        self.photo("0027_split_000"); self.photo("0007")
        said, by = self.read("0004"); self.put(said, "p", said["c"], **{"in": 1}); self.put(by, "attrib", by["c"])
        self.put(None, "h2", [(c, ()) for c in "About the Author"])
        for p in self.read("0003")[1:]: self.put(p, "p", p["c"])
        for f, title in FRONT:
            head, *ps = self.read(f); self.chapter(title); self.section(title, head, **({} if f == "0008" else {"extra": 1}))
            for p in ps: self.block(p)
        self.page = number("xxvi"); self.chapter("Maps"); self.section("Maps", extra=1)
        for n, c in enumerate(self.maps, 1):
            p = self.read(f"0012_split_{n:03}")[0]; self.picture(p, c[re.match(r"\s*\d+ ", text_of(c)).end():], alt=f"Map {n}")
        names = sorted(n[9:-5] for n in self.z.namelist() if re.match(r"text/part\d+_split_\d+\.html", n))
        for n, photo in PICTURES.items(): self.main(photo, [f for f in names if f.startswith(f"{n:04}_") and not f.endswith("_000") and f not in PICTURES.values()])
        self.endnotes(); self.index()
        self.chapter("Back endpaper", "Back matter"); self.section("Back endpaper", extra=1); self.photo("0027_split_001")
        self.link()
        self.problems += [("not found", a) for a in MEND if a not in self.mended]
        cover = pymupdf.Pixmap(self.z.read("cover.jpeg")); cover.save(self.out / "fig/cover.png")
        start = next(c for c in self.chapters if c["part"] == "Chapters")["sections"][0]["id"]
        book = {"id": "overy", "title": "Blood and Ruins: The Great Imperial War, 1931–1945", "author": "Richard Overy", "edition": "Allen Lane, 2021", "linked": True, "answers": {}, "answersIntro": [],
                "terms": self.terms, "chapters": self.chapters, "pageOffset": OFFSET, "start": start}
        (self.out / "book.json").write_text(json.dumps(book, ensure_ascii=False, separators=(",", ":")))
        return {**book, "problems": self.problems}

    def chapter(self, title, part=None, label=""):
        self.chapters.append({"id": f"c{len(self.chapters) + 1}" if title != "Index" else "index", "label": label, "title": title, "part": part, "epigraph": None, "sections": []})

    def section(self, title, p=None, **extra):
        c = self.chapters[-1]; c["sections"].append({"id": f"{c['id']}.{len(c['sections']) + 1}", "title": title, "page": p["page"] if p else self.page, "blocks": [], **extra})
        if p: self.mark(p, c["sections"][-1]["id"])

    def mark(self, p, to):
        for i in p["ids"]: self.at[i] = to

    def put(self, p, t, chars=None, **more):
        s = self.chapters[-1]["sections"][-1]
        b = {"t": t, "id": f"{s['id']}.{len(s['blocks']) + 1}", "page": p["page"] if p else self.page, **({"c": trim(chars)} if chars is not None else {}), **more}
        s["blocks"].append(b)
        if p: self.mark(p, f"{s['id']}/{b['id']}")
        return b

    def picture(self, p, caption, **more):
        pix = pymupdf.Pixmap(self.z.read(f"images/{p['src']}")); name = p["src"].replace(".jpeg", ".png")
        if pix.colorspace.n == 3 and not more.get("photo"): pix = pymupdf.Pixmap(pymupdf.csGRAY, pix)
        pix.save(self.out / "fig" / name); by = min(420 / pix.width, 400 / pix.height)
        self.put(p, "fig", src=name, w=round(pix.width * by), h=round(pix.height * by), ex=False, **more); self.put(None, "cap", caption)

    def photo(self, f):
        p = self.read(f)[0]; c = self.captions[f]; self.picture(p, c, photo=1, alt=re.split(r"(?<=[a-z\d)])\. ", text_of(c))[0])

    def main(self, photo, files):
        ps = self.read(*files); after = self.page
        label, title = (text_of(p["c"]).strip() for p in ps[:2])
        if label.isdigit(): label = f"Chapter {label}"
        else: title, label = f"Prologue: {title}", ""
        self.chapter(title, "Chapters", label); c = self.chapters[-1]
        self.section(title, ps[0]); self.mark(ps[1], c["sections"][0]["id"])
        said = [p for p in ps[2:6] if p["quote"]]; by = next(i for i, p in enumerate(said) if p["k"].startswith("rightalign")); said = said[:by + 1]
        c["epigraph"] = [{"q": [x for p in said[:-1] for x in ((" ", ()), *plain(p["c"]))][1:], "by": trim(said[-1]["c"])}]
        for p in said: self.mark(p, c["sections"][0]["id"])
        self.page = ps[0]["page"]; self.photo(photo); self.page = after
        for p in ps[2 + len(said):]: self.block(p)

    def block(self, p):
        k, blocks = p["k"], self.chapters[-1]["sections"][-1]["blocks"]
        if p["tag"] == "img": self.held = p; return             # a table, as a picture: its text follows
        if p["tag"] == "table":
            rows = [[trim(c["c"]) for c in r] for r in p["rows"]]; foot = None
            if p["k"] == "hidden_content2":
                if len(rows[-1]) == 1: foot = rows.pop()[0]
                for r in rows[1:]:                                  # "United States" stays on one line
                    if len(r) > 1 and len(r[0]) < 17: r[0] = [("\xa0" if ch == " " else ch, ms) for ch, ms in r[0]]
                rows[0] = [[(ch, ("b",)) for ch, _ in c] for c in rows[0]]
            b = self.put(p, "table", rows=rows); self.mark(self.held or p, f"{self.chapters[-1]['sections'][-1]['id']}/{b['id']}")
            self.held = None
            if foot: self.put(None, "cap", foot)
            return
        if p["tag"] == "figcaption":                               # it reads better above its table
            b = self.put(p, "cap", p["c"]); blocks.pop(); i = max(i for i, x in enumerate(blocks) if x["t"] == "table"); blocks.insert(i, b); self.renumber(); return
        if p["tag"] == "h3": self.section(titled(text_of(p["c"]).strip()).replace(": the ", ": The "), p); return
        if k.startswith("rightalign"): self.put(p, "attrib", p["c"])
        elif k == "verse":
            if blocks and blocks[-1].get("verse"): blocks[-1]["c"] += [("\n", ()), *trim(p["c"])]
            else: self.put(p, "p", p["c"], verse=1, **{"in": 1})
        else: self.put(p, "p", p["c"], **({"in": 1} if p["quote"] else {}))

    def renumber(self):
        s = self.chapters[-1]["sections"][-1]; new = {}
        for i, b in enumerate(s["blocks"], 1): new[f"{s['id']}/{b['id']}"] = f"{s['id']}/{s['id']}.{i}"; b["id"] = f"{s['id']}.{i}"
        self.at = {k: new.get(v, v) for k, v in self.at.items()}

    def endnotes(self):
        self.chapter("Notes", "Back matter")
        for p in self.read("0025_split_000", "0025_split_001", "0025_split_002", "0025_split_003", "0026_split_000", "0026_split_001")[1:]:
            t = text_of(p["c"]).strip()
            if p["tag"] == "h3": self.section("Abbreviations" if t.isupper() else t, p, extra=1); continue
            if p["tag"] == "table": self.block(p); continue
            chars = trim(p["c"]); m = re.match(r"(\d+)\. ?", text_of(chars)); key = f"n{len(self.terms) + 1}"
            back = next(x for x in chars[0][1] if x[0] == "@"); rest = chars[m.end():]
            self.terms[key] = {"term": m[1], "def": rest}
            for i in p["ids"]: self.byid[i] = key
            self.put(p, "p", [(ch, (back,)) for ch in m[1]] + [(".", ()), (" ", ())] + rest, hang=1)

    def index(self):
        self.chapter("Index", "Back matter"); head, *ps = self.read("0028_split_000", "0028_split_001", "0028_split_002", "0028_split_003"); self.section("Index", head, extra=1)
        for p in ps:
            if not p["k"].startswith("index"): self.put(p, "p", p["c"]); continue
            self.put(p, "p", p["c"], hang=1, **({"in": 1} if p["k"] == "index1" else {}), **({"gap": 1} if p["k"] == "index_ts" else {}))

    def link(self):
        """A note's number in the text opens the note. Every other link leads to its place in the book."""
        for n, c in zip(PICTURES, (c for c in self.chapters if c["part"] == "Chapters")): self.heads[f"{n:04}"] = c["sections"][0]["id"]
        first = {c["label"]: c["sections"][0]["id"] for c in self.chapters if c["label"]}; called = {}
        def marks(ms):
            out = []
            for m in ms:
                if m[0] != "@": out.append(m)
                elif "_en_" in m:
                    key = self.byid.get(m[1:])
                    if key: called[key] = 1; out += ["sup", f"term:{key}"]
                    else: self.problems.append(("no note", m))
                elif m[1:] in self.at: out.append(f"to:{self.at[m[1:]]}")
                elif "_split_000#" in m and m[1:5] in self.heads: out.append(f"to:{self.heads[m[1:5]]}")        # a whole chapter
                else: self.problems.append(("nowhere", m))
            return tuple(out)
        def runs(chars, body=False):
            if body:
                for m in re.finditer(r"Chapter (\d+)", text_of(chars)): chars[m.start():m.end()] = [(ch, (*ms, f"to:{first[m[0]]}")) for ch, ms in chars[m.start():m.end()]]
            return squash([(ch, marks(ms)) for ch, ms in chars])
        for c in self.chapters:
            body = c["part"] == "Chapters"
            for e in c["epigraph"] or []: e["q"], e["by"] = runs(e["q"]), runs(e["by"])
            for s in c["sections"]:
                for b in s["blocks"]:
                    if "c" in b: b["r"] = runs(b.pop("c"), body)
                    if "rows" in b: b["rows"] = [[runs(cell) for cell in row] for row in b["rows"]]
        for t in self.terms.values(): t["def"] = runs(t["def"])
        self.problems += [("uncalled note", k, t["term"]) for k, t in self.terms.items() if k not in called]


def plain(chars):
    """An epigraph is all in italics in the EPUB, which the reader gives its own look."""
    return [(ch, tuple(m for m in ms if m != "i")) for ch, ms in trim(chars)]


def find(path):
    path = Path(path)
    if path.suffix.lower() != ".epub": return False
    try: z = zipfile.ZipFile(path); return ISBN in z.read("content.opf").decode()
    except Exception: return False
