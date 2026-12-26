"""Dostoyevsky, from Penguin's EPUBs: Crime and Punishment (tr. Ready) and The Gambler and Other Stories (tr. Meyer).
Katz's translations come from other publishers: import_karamazov.py reads The Brothers Karamazov, and
import_katz.py The Idiot and Notes from Underground.

Penguin's two keep their notes at the back. Here a note opens where its number stands, and the notes
are still a chapter of their own, with each number leading back to the text.
"""
import json, re, zipfile
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
import pymupdf
from common import squash

FOLDER = "Fiction/Russian Literature"
C, G = "9780698194151_EPUB", "xhtml/"
NUMERAL = re.compile(r"[IVX]+$")

# (file or files, part, what the chapter holds). Only the fiction itself counts towards finishing the book.
BOOKS = {
    "9780698194151": dict(id="dostoyevsky-crime", title="Crime and Punishment", edition="Translated by Oliver Ready, Penguin Classics, 2014", root="OEBPS/", cover="image/cover.jpg", files=[
        *[([f"{C}-{n}.xhtml"], None, "front") for n in (5, 6, 7, 8, 9)],
        ([f"{C}-4.xhtml", f"{C}-4_fn1.xhtml"], None, "front"),
        *[([f"{C}-{n}.xhtml" for n in range(a, b)], "The novel", "text") for a, b in ((11, 19), (19, 27), (27, 33), (33, 40), (40, 46), (46, 55), (55, 58))],
        ([f"{C}-58.xhtml"], "Back matter", "back"), ([f"{C}-59.xhtml"], "Back matter", "notes")]),
    "9780141943572": dict(id="dostoyevsky-gambler", title="The Gambler and Other Stories", edition="Translated by Ronald Meyer, Penguin Classics, 2010", root="TheGamblerandOtherStories/", cover="images/cover.jpg", files=[
        ([G + "introduction.html"], None, "front"), ([G + "bibliography.html"], None, "front"), ([G + "preface.html"], None, "front"),
        ([G + "chronology.html", G + "chronology_fn.html"], None, "front"),
        *[([G + f"chapter{n}.html" for n in ns], "The stories", "text") for ns in (["001"], ["002"], ["003"], ["004-01", "004-02"], ["005"], ["006"], ["007"])],
        ([G + "notes.html"], "Back matter", "notes"), *[([G + f"appendix00{n}.html"], "Back matter", "back") for n in (1, 2, 3)]]),
    "9781631498190": dict(id="dostoyevsky-karamazov", title="The Brothers Karamazov", edition="Translated by Michael R. Katz, Liveright, 2023", folder=FOLDER),
    "9781324096382": dict(id="dostoyevsky-idiot", title="The Idiot", edition="Translated by Michael R. Katz, Liveright, 2026", cover="OEBPS/images/cover.jpg", read="idiot"),
    "B091669F8V": dict(id="dostoyevsky-underground", title="Notes from Underground", edition="Translated by Michael R. Katz, The Norton Library, 2022", cover="cover.jpeg", read="notes"),
}
CHAPTER = {"x01-FM-Head", "x02-Part-Number", "x13-BM-Head", "chapter-title", "chapter-title1", "preface-title"}
SUBTITLE = {"chapter-subtitle", "chapter-subtitle1", "chapter-subtitle-1", "chapter-subtitle2"}
NOTE = {"x13-BM-End-Notes", "x14-Footnote-Text", "endnote", "endnote-1", "endnote1"}
SPANS = {"Underline": "u", "Underline-copy": "u", "x15-Bold-Oldstyle-Figure": "b", "x15-Italic-Oldstyle-Figure": "i"}
SMALL = {"a", "an", "and", "as", "at", "but", "by", "for", "from", "in", "of", "on", "or", "the", "to", "with"}


def text_of(chars): return "".join(c for c, _ in chars)

def titled(s):
    """A heading in capitals, as a title."""
    if not s.isupper() or NUMERAL.match(s): return s
    words = s.lower().split(" "); out = []
    for i, w in enumerate(words):
        if NUMERAL.match(s.split(" ")[i]) and w != "i": out.append(w.upper())
        elif w == "d’or": out.append("d’Or")
        elif w in SMALL and i and words[i - 1] != "–": out.append(w)
        else: out.append(re.sub(r"[^\W\d_]", lambda m: m[0].upper(), w, count=1))
    return " ".join(out)

def number(page):
    if page.isdigit(): return int(page) + 60
    v = [{"i": 1, "v": 5, "x": 10, "l": 50}[c] for c in page]
    return sum(-a if a < b else a for a, b in zip(v, v[1:] + [0]))

def trim(chars):
    """Without space at the ends, or around a line break."""
    out = []
    for c in chars:
        if c[0] == " " and (not out or out[-1][0] in " \n"): continue
        if c[0] == "\n":
            while out and out[-1][0] == " ": out.pop()
        out.append(c)
    while out and out[-1][0] in " \n": out.pop()
    return out


class Reader(HTMLParser):
    """One file of the EPUB as paragraphs and tables, with every link kept as a mark: "@file#id"."""
    def __init__(self, file):
        super().__init__(); self.file, self.out, self.on, self.stack, self.page, self.ids, self.table = file, [], None, [], None, [], None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs); k = a.get("class", "")
        if a.get("id"):
            (self.on["ids"] if self.on else self.ids).append(a["id"])
            m = re.match(r"(?:pageMap_|p)(\d+|[ivxl]+)$", a["id"])
            if m and (self.page is None or number(m[1]) >= self.page):       # the notes repeat the pages they're about
                self.page = number(m[1])
                if self.on and not text_of(self.on["c"]).strip(): self.on["page"] = self.page
        if tag == "table": self.table = {"tag": "table", "k": "", "rows": [], "ids": self.ids, "page": self.page}; self.ids = []; self.out.append(self.table)
        if tag == "tr": self.table["rows"].append([])
        if tag in ("p", "h1", "h2", "td"):
            box = next((s[1] for s in reversed(self.stack) if s[0] == "div" and s[1] in ("epigraph", "blockquote")), "")
            self.on = {"tag": tag, "k": k, "box": box, "c": [], "ids": self.ids + ([a["id"]] if a.get("id") and a["id"] not in self.ids else []), "page": self.page}; self.ids = []
            if tag == "td": self.table["rows"][-1].append(self.on["c"])
            else: self.out.append(self.on)
        mark = {"em": "i", "strong": "b", "sup": "sup"}.get(tag) or (SPANS.get(k) if tag == "span" else None)
        if tag == "a" and a.get("href") and not a["href"].startswith("http"):
            to, _, at = a["href"].partition("#"); mark = f"@{PurePosixPath(self.file).parent / to if to else self.file}#{at}"
        if tag == "br": self.on and self.on["c"].append((" " if tag == "td" or self.on["tag"] in ("h1", "td") else "\n", ()))
        elif tag not in ("img", "link", "meta", "col"): self.stack.append((tag, k, mark))

    def handle_endtag(self, tag):
        while self.stack and self.stack.pop()[0] != tag: pass
        if tag in ("p", "h1", "h2", "td"): self.on = None

    def handle_data(self, data):
        if self.on is None: return
        marks = []
        for _, _, m in self.stack:
            if m and m not in marks: marks.append(m)
        self.on["c"] += [(ch, tuple(marks)) for ch in re.sub(r"[ \t\r\n]+", " ", data)]


class Importer:
    def __init__(self, src, shelf, plan):
        self.z, self.plan, self.out = zipfile.ZipFile(src), plan, Path(shelf) / plan["id"]
        (self.out / "fig").mkdir(parents=True, exist_ok=True)
        self.chapters, self.at, self.notes, self.problems = [], {}, {}, []

    def run(self):
        for files, part, kind in self.plan["files"]: self.chapter(files, part, kind)
        self.link()
        cover = pymupdf.Pixmap(self.z.read(self.plan["root"] + self.plan["cover"]))
        while cover.width > 1400: cover.shrink(1)
        cover.save(self.out / "fig/cover.png")
        start = next(c for c in self.chapters if not c["sections"][0].get("extra"))["sections"][0]["id"]
        book = {"id": self.plan["id"], "title": self.plan["title"], "author": "Fyodor Dostoyevsky", "edition": self.plan["edition"], "folder": FOLDER, "linked": True,
                "answers": {}, "answersIntro": [], "terms": self.terms, "chapters": self.chapters, "pageOffset": 60, "start": start}
        (self.out / "book.json").write_text(json.dumps(book, ensure_ascii=False, separators=(",", ":")))
        return {**book, "problems": self.problems}

    def open(self, title, page, kind):
        ss = self.chapters[-1]["sections"]
        if len(ss) == 1 and not ss[0]["blocks"]: ss[0]["title"] = title; return
        ss.append({"id": f"{self.chapters[-1]['id']}.{len(ss) + 1}", "title": title, "page": page, "blocks": [], **({"extra": 1} if kind != "text" else {})})

    def put(self, p, t, chars=None, **more):
        s = self.chapters[-1]["sections"][-1]
        b = {"t": t, "id": f"{s['id']}.{len(s['blocks']) + 1}", "page": p["page"], **({"c": chars} if chars is not None else {}), **more}
        s["blocks"].append(b)
        for i in p["ids"]: self.at[f"{p['file']}#{i}"] = f"{s['id']}/{b['id']}"
        return b

    def chapter(self, files, part, kind):
        ps = []; page = None
        for f in files:
            r = Reader(f); r.page = page; r.feed(self.z.read(self.plan["root"] + f).decode()); r.close(); page = r.page
            for p in r.out: p["file"] = f; p["page"] = p["page"] or 1
            ps += r.out
        cid = f"c{len(self.chapters) + 1}"; gap = False
        self.chapters.append({"id": cid, "label": "", "title": "", "part": part, "epigraph": None, "sections": []}); c = self.chapters[-1]
        for p in ps:
            k = p["k"]
            if p["tag"] == "table": self.put(p, "table", rows=[[trim([(" " if ch == "\xa0" else ch, m) for ch, m in cell]) for cell in row] for row in p["rows"]]); continue
            chars = trim(p["c"]); text = text_of(chars)
            if not text: continue
            if k in CHAPTER:
                c["title"] = re.sub(r"^(Appendix I+) ", r"\1: ", titled(text)); c["sections"].append({"id": f"{cid}.1", "title": c["title"], "page": p["page"], "blocks": [], **({"extra": 1} if kind != "text" else {})})
                for i in p["ids"]: self.at[f"{p['file']}#{i}"] = f"{cid}.1"
                continue
            section = (k in ("x03-Chapter-Number", "Basic-Paragraph", "h1", "chapter-title-in-notes", "chapter-title-in-notes1", "x13-EM-End-Notes-Head-A") or p["tag"] == "h1" and kind == "text"
                       or c["title"] == "Introduction" and (p["tag"] == "h1" or k in ("x05-Head-A", "p1a", "p1-a")) or k == "center1" and text == "From the Author")
            if section:
                self.open(titled(text), p["page"], kind)
                for i in p["ids"]: self.at[f"{p['file']}#{i}"] = c["sections"][-1]["id"]
            elif k in SUBTITLE and kind == "text": c["by"] = " ".join(filter(None, [c.get("by"), text.replace("\n", " ")]))
            elif p["tag"] in ("h1", "h2") or k in ("x05-Head-A", "center1", "chapter-title-in-notes2", "chapter-title-in-notes3"): self.put(p, "h2", [(ch, ()) for ch in titled(text)])
            elif p["box"] == "epigraph":
                e = c["epigraph"] = c["epigraph"] or [{"q": [], "by": []}]
                if k == "aut": e[0]["by"] = chars
                else: e[0]["q"] += [("\n", ())] * bool(e[0]["q"]) + chars
                for i in p["ids"]: self.at[f"{p['file']}#{i}"] = f"{cid}.1"
            elif k in NOTE and (m := re.match(r"\s*(\d+|\*)\.?\s*", text)):
                chars = [*chars[m.start(1):m.end(1)], *([(".", ())] if m[1] != "*" else []), (" ", ()), *chars[m.end():]]; m = re.match(r"(\d+|\*)\.? ", text_of(chars))
                b = self.put(p, "p", chars, hang=1)
                key = f"n{len(self.notes) + 1}"
                for i in p["ids"]: self.notes[f"{p['file']}#{i}"] = {"key": key, "mark": m[1], "c": chars[m.end():]}
            elif "Verse" in k:
                if "Extract" in k: chars = [(ch, tuple({"i": 0, **dict.fromkeys(m)})) for ch, m in chars]
                last = c["sections"][-1]["blocks"][-1:]
                if k.endswith("Last") and last and last[0].get("verse"):
                    last[0]["c"] += [("\n", ()), *chars]
                    for i in p["ids"]: self.at[f"{p['file']}#{i}"] = f"{c['sections'][-1]['id']}/{last[0]['id']}"
                else: self.put(p, "p", chars, verse=1, **{"in": 1})
            elif k in ("x04-Space-Break-Orn",): self.put(p, "p", chars, mid=1)
            elif k in ("right", "x06-Letter", "x06-Letter-Text-Last"): self.put(p, "attrib", chars)
            else:
                more = {}
                if p["box"] == "blockquote" or "Extract" in k or "Letter" in k: more["in"] = 1
                if k in ("spacebreak", "x04-Space-Break") and not (c["sections"][-1]["blocks"] or [{"mid": 1}])[-1].get("mid"): more["gap"] = 1
                if k in ("x04-Body-Hanging-Text", "bibliomixed", "chron"): more["hang"] = 1
                if k == "chron1": more["in"] = 1
                if k == "chapter-subtitle2": chars = [(ch, ("i",)) for ch in text]
                self.put(p, "p", chars, **more)

    def link(self):
        """A note's number in the text opens the note. Every other link leads to its place in the book."""
        used = set()
        def marks(ms):
            out = []
            for m in ms:
                if m[0] != "@": out.append(m); continue
                if m[1:] in self.notes: used.add(m[1:]); out += ["sup"] * ("sup" not in ms) + [f"term:{self.notes[m[1:]]['key']}"]
                elif m[1:] in self.at: out.append(f"to:{self.at[m[1:]]}")
                else: self.problems.append(("nowhere", m))
            return tuple(dict.fromkeys(out))
        def runs(chars): return squash([(c, marks(m)) for c, m in chars])
        for c in self.chapters:
            for e in c["epigraph"] or []: e["q"], e["by"] = runs(e["q"]), runs(e["by"])
            for s in c["sections"]:
                for b in s["blocks"]:
                    if "c" in b: b["r"] = runs(b.pop("c"))
                    if "rows" in b: b["rows"] = [[runs(cell) for cell in row] for row in b["rows"]]
        self.terms = {n["key"]: {"term": n["mark"], "def": runs(n["c"])} for n in self.notes.values()}
        keys = {self.notes[u]["key"] for u in used}
        self.problems += [("uncalled note", k, t["term"]) for k, t in self.terms.items() if k not in keys]


def find(path):
    """The EPUBs at this path that are books this importer knows."""
    path = Path(path); found = {}
    for f in sorted(path.rglob("*.epub")) if path.is_dir() else [path] if path.suffix.lower() == ".epub" else []:
        try: z = zipfile.ZipFile(f); opf = " ".join(z.read(n).decode() for n in z.namelist() if n.endswith(".opf"))
        except Exception: continue
        for isbn in BOOKS:
            if isbn in opf: found.setdefault(isbn, f)
    return found

def run(path, shelf):
    from import_karamazov import Importer as Karamazov
    from import_katz import Importer as Katz
    return [(Importer if "files" in BOOKS[isbn] else Katz if "read" in BOOKS[isbn] else Karamazov)(f, shelf, BOOKS[isbn]).run() for isbn, f in find(path).items()]
