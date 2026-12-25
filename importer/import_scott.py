"""James C. Scott, Seeing Like a State, from the EPUB of Yale's Veritas edition of 2020.

A note opens where its number stands, and the notes are also a chapter at the back. An index entry such as "380n45"
leads to the note itself. The table's cells that span several rows are written once, in the first of them.
"""
import re, zipfile
from collections import Counter
from pathlib import Path
import pymupdf
from import_dostoyevsky import text_of, trim
from import_econbooks import plain
from import_kafka import Edition

INDENT = "\u2003"
# The pictures that are line drawings, which follow the page's colours. The rest are photographs and paintings.
DRAWN = {"f0040-01", "f0041-01", "f0042-01", "f0043-01", "f0060-01", "f0074-01", "f0075-01", "f0105-01", "f0106-01", "f0119-01", "f0215-01", "f0243-01", "f0250-01", "f0276-01", "f0277-01"}


class Scott(Edition):
    id, title, author = "scott", "Seeing Like a State: How Certain Schemes to Improve the Human Condition Have Failed", "James C. Scott"
    edition, shelf = "Veritas paperback edition, Yale University Press, 2020", None
    root, images, front = "ops/xhtml/", "ops/images/", "ops/images/9780300252989.jpg"
    mend = {"<br/>\xa0\xa0\xa0": f"<br/>{INDENT}", "Authontarian": "Authoritarian", "Expenmental": "Experimental", "Corbusie’s": "Corbusier’s", " they they ": " they ", " and and ": " and ", "the the inner": "the inner", "sabotage!": "sabotage",
            "crossuse": "cross-use", "fungusroot": "fungus-root", "razorsharp": "razor-sharp", "smallscale": "small-scale", "aidemémoire": "aide-mémoire", "realestate": "real-estate", "bird’seye": "bird’s-eye", "redseeded": "red-seeded",
            "fieldtrial": "field-trial", "theoretial": "theoretical", "autonmous": "autonomous", "assymmetrie": "asymmetrie", "stablizing": "stabilizing", "aboriculture": "arboriculture", "Britian": "Britain", "Comunities": "Communities",
            "Biagent": "Baigent", "Vemeilh": "Verneilh", "Ceauşmescu": "Ceauşescu", "p. Cl": "p. C1", "Plantation</em>”": "Plantation”</em>",
            '<a href="ch01.html#page_41">41</a> <a href="intro.html#page_1">1</a>': '<a href="notes.html#page_411">411</a>', '<a href="intro.html#page_4">4</a> <a href="ch01.html#page_16">16</a><em>n</em>19': '<a href="notes.html#page_416">416</a><em>n</em>19'}
    PARTS = {1: "Part 1: State Projects of Legibility and Simplification", 3: "Part 2: Transforming Visions", 6: "Part 3: The Social Engineering of Rural Settlement and Production", 9: "Part 4: The Missing Link"}

    def build(self):
        self.page = 1
        love = self.read("ded.html"); said = self.read("fm01.html"); self.chapter("Opening pages", p=love[0], extra=1)
        self.put(love[0], "p", love[0]["c"], mid=1)
        for p in said[:-1]: self.put(p, "p", p["c"], hang=1, **{"in": 1})
        self.put(said[-1], "attrib", said[-1]["c"])
        self.one("ack", "Acknowledgments", extra=1); self.one("intro", "Introduction"); part = None
        for n in range(1, 11):
            if n in self.PARTS: part = self.PARTS[n]
            if n == 6: self.one("part03", "Introduction to Part 3", part)
            self.one(f"ch{n:02}", None, part, f"Chapter {n}")
        self.notes(); self.one("sources", "Sources for Illustrations", "Back matter", extra=1); self.index()

    def one(self, f, title, part=None, label="", **extra):
        head, *ps = self.read(f"{f}.html"); self.chapter(title or re.sub(r"^\d+\s+", "", self.flat(head)), part, label, head, **extra)
        if f == "part03": ps = ps[1:]                               # the part's name
        top = [p for p in ps if "chbq" in p["within"]]; ps = ps[len(top):]; self.epigraph(top)
        for p in ps:
            k, c = p["k"], trim(p["c"]); t = text_of(c); quoted = {"bq", "bq1"} & set(p["within"])
            if p["tag"] == "h3": self.section(self.flat(p), p)
            elif p["tag"] == "h4": self.put(p, "h2", self.upright(c))
            elif p["tag"] == "table": self.grid(p)
            elif k == "image": self.picture({**p, "src": p["pic"]}, self.alts(ps, p), **({} if p["pic"][:-4] in DRAWN else {"photo": 1}))
            elif k in ("figcap", "figcap1", "tabcap"): self.put(p, "cap", c)
            elif quoted and t.startswith("—"): self.put(p, "attrib", self.dash(c))
            elif "bq1" in quoted: self.put(p, "p", c, verse=1, **{"in": 1}, **({"gap": 1} if k == "noindentt" else {}))
            elif quoted: self.put(p, "p", c, **{"in": 1})
            else: self.put(p, "p", c, **({"hang": 1} if f == "sources" else {}))

    def picture(self, p, alt, **more):
        """A drawing's grey paper turns white, so that only its ink shows on the page."""
        super().picture(p, alt, **more)
        if more: return
        to = str(self.out / "fig" / p["src"].replace(".jpg", ".png")); pix = pymupdf.Pixmap(to); tones = Counter(pix.samples); paper = max(range(150, 250), key=lambda v: tones[v])
        light, dark = paper - 14, 40
        pymupdf.Pixmap(pymupdf.csGRAY, pix.width, pix.height, pix.samples.translate(bytes(min(255, max(0, (v - dark) * 255 // (light - dark))) for v in range(256))), False).save(to)

    @staticmethod
    def dash(c):
        """Who said it, with no space after the dash."""
        return c[:1] + trim(c[1:])

    @staticmethod
    def upright(c):
        """A heading in italics is upright here, and what stood upright in it, such as a title, is in italics."""
        return [(ch, tuple(m for m in ms if m != "i") if "i" in ms else (*ms, "i")) for ch, ms in c]

    @staticmethod
    def alts(ps, p):
        after = next(q for q in ps[next(i for i, q in enumerate(ps) if q is p):] if q["k"] == "figcap"); return re.sub(r"^\d+\. ", "", text_of(trim(after["c"])))

    def epigraph(self, ps):
        """Sayings, each with who said it. The one in verse keeps its lines."""
        if ps and ps[0]["k"] == "hang": self.verse(ps[:-1], ps[-1]); return
        c, q = self.chapters[-1], []
        for p in ps:
            self.mark(p, c["sections"][0]["id"])
            if text_of(p["c"]).strip().startswith("—"): c["epigraph"] = [*(c["epigraph"] or []), {"q": q, "by": trim(trim(p["c"])[1:])}]; q = []
            else: q += [*(plain(" ") if q else []), *trim(p["c"])]
        if q: self.problems.append(("epigraph", text_of(q)))

    def grid(self, p):
        """Every row gets its three cells, also where the first one is shared with the row above."""
        rows = [[trim(x["c"]) for x in row] for row in p["rows"]]; rows[0] = [[(ch, ("b",)) for ch, _ in c] for c in rows[0]]
        self.put(p, "table", rows=[([[]] if len(r) == 2 else []) + r for r in rows])

    def notes(self):
        head, *ps = self.read("notes.html", "notes01.html"); self.chapter("Notes", "Back matter", p=head, extra=1); self.where = {}
        for p in ps:
            if p["tag"] == "h3": self.section(self.flat(p), p, extra=1); continue
            c = trim(p["c"]); m = re.match(r"(\d+)\.\s*", text_of(c)); back = next((x for x in c[0][1] if x[0] == "@"), None)
            if not (m and back): self.more(p); continue
            self.note(p, m[1], c[m.end():], back); s = self.chapters[-1]["sections"][-1]; self.where.setdefault((p["page"], m[1]), f"{s['id']}/{s['blocks'][-1]['id']}")

    def index(self):
        head, *ps = self.read("index.html"); self.chapter("Index", "Back matter", p=head, extra=1)
        for p in ps:
            c = trim(p["c"])
            for m in re.finditer(r"(\d+)n(\d+)", text_of(c)):
                at = int(m[1]) + self.offset; to = next((self.where[q, m[2]] for q in (at, at - 1, at + 1) if (q, m[2]) in self.where), None)       # a few are a page out
                if to: self.at[f"note#{m[0]}"] = to; c[m.start():m.end()] = [(ch, (*(x for x in ms if x[0] != "@"), f"@note#{m[0]}")) for ch, ms in c[m.start():m.end()]]
                else: self.problems.append(("index note", m[0], text_of(c)[:40]))
            self.put(p, "p", c, hang=1, **({"in": 1} if p["k"] == "index1" else {}), **({"gap": 1} if p["k"] == "indext" else {}))


def find(path):
    if Path(path).suffix.lower() != ".epub": return False
    try: return "ops/9780300252989.opf" in zipfile.ZipFile(path).namelist()
    except Exception: return False
