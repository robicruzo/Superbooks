"""The Brothers Karamazov (tr. Katz), from Liveright's EPUB as calibre converted it.

The styles are only numbered, but each chapter is a file of its own with its notes at the end. A note opens
where its number stands, and is listed at the end of its chapter; a title's note comes first.
"""
import json, re, zipfile
from html.parser import HTMLParser
from pathlib import Path
import pymupdf
from common import squash
from import_dostoyevsky import text_of, titled, trim

VERSE, QUOTE, HEAD = {"22", "36"}, {"25", "38"}, {"28", "42", "44", "47"}
MARK = re.compile(r"\s*(\d+)\s*")
MEND = {"twoor three-day": "two- or three-day"}
# The titles in the table of contents run on into the first heading of these two chapters.
RUN_ON = {75: ": The First Torment", 111: " The Prosecutor’s Finale."}
# The notes say "See above, p. 105", but the EPUB has no pages: (file, its words) for the place each one means.
PLACES = {"104": (23, "do you know who von Sohn was?"), "19": (12, "who are called “shriekers”"), "105": (23, "one might even join the Flagellants"), "34": (14, "especially in Sinai and Athos"),
          "328": (52, "his real name is Lyagavy"), "126": (27, "Glory to God in me!"), "163": (32, "Il y a du Piron"), "319": (51, "to be his servant Licharda"), "117": (25, "our God-fearing father Isaac the Syrian"),
          "101": (23, "Pierrot"), "742": (100, "Le diable n’existe point"), "806": (108, "birdlike troika"), "809": (108, "lovers of culture and of Schiller")}


class Reader(HTMLParser):
    """One file of the EPUB as paragraphs, with every link inside the file kept as a mark: "@id"."""
    def __init__(self): super().__init__(); self.out, self.on, self.stack = [], None, []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs); k = a.get("class", "")
        if tag in ("p", "blockquote"): self.on = {"k": k.rpartition("_")[2], "c": [], "ids": []}; self.out.append(self.on)
        if a.get("id") and self.on: self.on["ids"].append(a["id"])
        if tag == "br" and self.on: self.on["c"].append(("\n", ()))
        if tag in ("br", "img", "link", "meta"): return
        mark = "sup" if tag == "sup" else "i" if k == "italic" else "@" + a["href"][1:] if a.get("href", "").startswith("#") else None
        self.stack.append((tag, mark))

    def handle_endtag(self, tag):
        while self.stack and self.stack.pop()[0] != tag: pass
        if tag in ("p", "blockquote"): self.on = None

    def handle_data(self, data):
        if self.on is None: return
        marks = tuple(dict.fromkeys(m for _, m in self.stack if m))
        self.on["c"] += [(ch, marks) for ch in re.sub(r"[ \t\r\n]+", " ", data)]


class Importer:
    def __init__(self, src, shelf, plan):
        self.z, self.plan, self.out = zipfile.ZipFile(src), plan, Path(shelf) / plan["id"]
        (self.out / "fig").mkdir(parents=True, exist_ok=True)
        self.chapters, self.terms, self.where, self.problems = [], {}, {}, []

    def read(self, n):
        t = self.z.read(f"index_split_{n:03}.html").decode()
        for a, b in MEND.items(): t = t.replace(a, b)
        r = Reader(); r.feed(t); r.close()
        return [p for p in r.out if text_of(p["c"]).strip()]

    def run(self):
        toc = self.z.read("toc.ncx").decode()
        part = None
        for title, n in re.findall(r"<text>([^<]*)</text>\s*</navLabel>\s*<content src=\"index_split_(\d+)\.html", toc):
            n = int(n); title = title.removesuffix(RUN_ON.get(n, "\n"))
            if n < 2 or n in (4, 122, 123): continue
            if title.startswith("Part "): part = title; continue
            name, _, by = title.partition(" by ") if n in (2, 121) else (title, "", "")
            if n in (2, 3, 121): self.chapter(name, None if n < 4 else "Epilogue and afterword", by and f"by {by}"); self.section(n, name, extra=1)
            elif n == 7:
                self.chapter(title, "The novel"); self.section(n, title); (gift,), (verse, source) = self.read(5), self.read(6)
                self.chapters[-1]["epigraph"] = [{"q": squash(trim(gift["c"])), "by": []}, {"q": squash(trim(verse["c"])), "by": [[titled(text_of(source["c"]).strip("— \n")), ""]]}]
            elif title.startswith("Book ") or title == "Epilogue":
                self.chapter(title, part if title != "Epilogue" else "Epilogue and afterword"); held = [p for p in self.read(n) if self.is_note(p)]
            else: self.section(n, title, held); held = []
        self.link()
        cover = pymupdf.Pixmap(self.z.read("cover.jpeg")); cover.save(self.out / "fig/cover.png")
        start = next(c for c in self.chapters if c["part"] == "The novel")["sections"][0]["id"]
        book = {"id": self.plan["id"], "title": self.plan["title"], "author": "Fyodor Dostoyevsky", "edition": self.plan["edition"], "folder": self.plan["folder"], "linked": True,
                "answers": {}, "answersIntro": [], "terms": self.terms, "chapters": self.chapters, "pageOffset": 0, "start": start}
        (self.out / "book.json").write_text(json.dumps(book, ensure_ascii=False, separators=(",", ":")))
        return {**book, "problems": self.problems}

    def is_note(self, p): return p["k"] == "" and any(m[0] == "@" for m in p["c"][0][1])

    def chapter(self, title, part, by=""):
        self.chapters.append({"id": f"c{len(self.chapters) + 1}", "label": "", "title": title, "part": part, "epigraph": None, "sections": [], **({"by": by} if by else {})})

    def section(self, n, title, held=(), **extra):
        c = self.chapters[-1]; s = {"id": f"{c['id']}.{len(c['sections']) + 1}", "title": title, "page": 1, "blocks": [], **extra}; c["sections"].append(s)
        def put(t, chars, **more): s["blocks"].append({"t": t, "id": f"{s['id']}.{len(s['blocks']) + 1}", "page": 1, "r": chars, **more})
        ps = self.read(n); heads = [p for p in ps if p["k"] in ("6", "34")]; body = [p for p in ps if p not in heads and not self.is_note(p)]
        calls = {m[1:] for p in heads for _, ms in p["c"] for m in ms if m[0] == "@"}
        notes = [p for p in ps if self.is_note(p)]; keys = {}
        for p in [*held, *notes]:
            for i in p["ids"]: keys[i] = f"n{len(self.terms) + 1}"
            chars = trim(p["c"]); m = MARK.match(text_of(chars)); p["mark"], p["text"] = m[1], chars[m.end():]
            self.terms[f"n{len(self.terms) + 1}"] = {"term": m[1], "def": p["text"]}
        used = set(calls)
        def marks(chars):
            out = []
            for ch, ms in chars:
                for m in ms:
                    if m[0] == "@" and m[1:] not in keys: self.problems.append(("nowhere", n, m))
                    elif m[0] == "@": used.add(m[1:])
                out.append((ch, tuple(f"term:{keys[m[1:]]}" if m[0] == "@" else m for m in ms if m[0] != "@" or m[1:] in keys)))
            return out
        def feet(ps):
            for p in ps: put("p", [(ch, ("sup",)) for ch in p["mark"]] + [(" ", ())] + p["text"], fn=1)
        feet([*held, *(p for p in notes if calls & set(p["ids"]))])
        last = None
        for p in body:
            k, chars = p["k"], marks(trim(p["c"])); text = text_of(chars)
            if len(text) > 40 and not text.strip(".\xa0 "): put("p", [(ch, ()) for ch in ". . . . . . . . ."], mid=1)      # the row of dots where the narrator breaks off
            elif k in HEAD or k == "22" and text.isupper(): put("h2", [(ch, ()) for ch in titled(text)])
            elif k == "36" and last in VERSE: s["blocks"][-1]["r"] += [("\n", ()), *chars]
            elif k in VERSE: put("p", chars, verse=1, **{"in": 1})
            elif k in QUOTE: put("p", chars, **{"in": 1})
            elif k == "46": put("attrib", chars)
            else: put("p", chars, **({"gap": 1} if k in ("21", "41") and last == "20" else {}))     # the space between two scenes
            last = k
        self.where[n] = [b for b in s["blocks"] if not b.get("fn")]
        feet(p for p in notes if not calls & set(p["ids"]))
        self.problems += [("uncalled note", n, p["mark"]) for p in notes if not used & set(p["ids"])]

    def link(self):
        """Turn "p. 105" in a note into a link to the place it means, and the characters into runs."""
        at = {}
        for page, (n, words) in PLACES.items():
            b = next((b for b in self.where[n] if words in text_of(b["r"])), None)
            if b: at[page] = f"to:{b['id'].rpartition('.')[0]}/{b['id']}"
            else: self.problems.append(("no such place", page, words))
        def runs(chars):
            for m in re.finditer(r"See (?:above|below), (p\. (\d+))", text_of(chars)):
                if m[2] in at: chars[m.start(1):m.end(1)] = [(ch, (at[m[2]],)) for ch, _ in chars[m.start(1):m.end(1)]]
                else: self.problems.append(("no place for", m[0]))
            return squash(chars)
        for c in self.chapters:
            for s in c["sections"]:
                for b in s["blocks"]: b["r"] = runs(b["r"])
        for t in self.terms.values(): t["def"] = runs(t["def"])
