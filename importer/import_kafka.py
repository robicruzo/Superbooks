"""Franz Kafka, from an EPUB that joins four editions: The Trial (Oxford), The Castle (Schocken), Amerika (Penguin) and
The Complete Stories (Schocken), each a book in a folder of their own.

Every story is a chapter. Notes open from their numbers, and The Trial's explanatory notes from their asterisks. The
file has no cover for The Castle and another book's for the stories, so those two are drawn.
"""
import html, re, zipfile
from pathlib import Path, PurePosixPath
import pymupdf
import import_econbooks as shared
from import_econbooks import Book, plain, title_case
from import_dostoyevsky import text_of, trim
from openings import Openings
from orwell_covers import font

OFFSET = 60         # so that pages in roman numerals come before page 1


def number(page, offset=OFFSET):
    if page.isdigit(): return int(page) + offset
    v = [{"i": 1, "v": 5, "x": 10, "l": 50}[c] for c in page]
    return sum(-a if a < b else a for a, b in zip(v, v[1:] + [0]))


class Reader(shared.Reader):
    """Line breaks stay breaks, and small capitals stay capitals: the openings are lowered later."""
    PAGE = r"page_?(\d+|[ivxl]+)$"; number = staticmethod(number)
    def mark(self, tag, k): return "i" if tag in ("em", "i") or k == "italic" else "b" if tag in ("strong", "th", "b") or k == "bold" else tag if tag in ("sup", "sub") else None
    def handle_starttag(self, tag, attrs):
        super().handle_starttag(tag, attrs)
        if tag == "br" and self.on: self.on["c"][-1] = ("\n", ())


class Edition(Book):
    """What the editions here share."""
    reader, chapterlinks, offset = Reader, False, OFFSET; open = staticmethod(lambda c: c)

    def flat(self, p, sep=" "): return re.sub(r"\s*\n\s*", sep, text_of(trim(p["c"])))

    def table(self, p):
        self.put(p, "table", rows=[[[(" " if ch == "\n" else ch, ms) for ch, ms in trim(c["c"])] for c in row] for row in p["rows"]])

    def first(self, p):
        """The start of a chapter or part, without its big or small capitals."""
        c = p["c"]
        if len(c) > 1 and "i" in c[0][1] and "i" not in c[1][1] and c[1][0].isalpha(): c = [(c[0][0], ()), *c[1:]]
        return self.open(trim(c))

    def signed(self, p, sep=", "):
        """A name in small capitals under a preface, and what follows it."""
        t = [x if not x.isupper() else re.sub(r"\w+", lambda m: m[0].capitalize(), x) for x in self.flat(p, "\n").split("\n") if x.strip()]
        self.put(p, "attrib", plain(re.sub(r",, ", ", ", sep.join(t))))

    def pages(self):
        """Pages mentioned in the notes lead there."""
        starts = {}
        for i, to in self.at.items():
            if m := re.search(r"#page_?(\d+)$", i): starts.setdefault(m[1], to)
        def lead(c):
            for m in re.finditer(r"(?<=\bp\. )\d+|(?<=\bpp\. )\d+", text_of(c)):
                if m[0] in starts: self.at[f"page#{m[0]}"] = starts[m[0]]; c[m.start():m.end()] = [(ch, (*ms, f"@page#{m[0]}")) for ch, ms in c[m.start():m.end()]]
        return lead

    def links(self, *which):
        lead = self.pages()
        for t in self.terms.values(): lead(t["def"])
        for c in self.chapters:
            if c["title"] in which:
                for s in c["sections"]:
                    for b in s["blocks"]:
                        if "c" in b: lead(b["c"])


class Kafka(Edition):
    shelf = author = "Franz Kafka"; begins = "Before the Law"

    def openings(self, files, names):
        self.open = Openings((html.unescape(re.sub("<[^>]+>", "", self.z.read(f).decode())) for f in files), names)

    def years(self, title, f, part, head):
        ps = self.read(f); self.chapter(title, part, p=ps[0], extra=1)
        for p in ps:
            if p["tag"] == "table": self.table(p)

    def books(self, title, f, part, note=None):
        """A bibliography."""
        ps = self.read(f); self.chapter(title, part, p=ps[0], extra=1)
        for p in ps[1:]:
            t = self.flat(p)
            if p["tag"] in ("h2", "h3"): self.put(p, "h2" if p["tag"] == "h2" or not any(q["tag"] == "h2" for q in ps[1:]) else "h3", plain(re.sub(r"^[IV]+ / ", "", title_case(t)) if t.isupper() or " / " in t else t))
            elif p["tag"] == "p": self.put(p, "p", p["c"], **({} if p["k"] in ("indent", "nonindent", "center") else {"hang": 1}))


class Trial(Kafka):
    id, title, edition = "kafka-trial", "The Trial", "Translated by Mike Mitchell, with an introduction by Ritchie Robertson. Oxford World’s Classics, 2009"
    root = "1/ops/xhtml/"; front = "1/ops/images/9780199238293.jpg"

    def build(self):
        self.openings([f"{self.root}ch{n:02}.html" for n in range(1, 17)] + [self.root + "intro.html"], "K")
        ps = self.read("front.html"); self.chapter("The translator and the editor", "Introductory", p=ps[0], extra=1); self.page = 1
        for p in ps[1:]: self.put(p, "p", self.named(p))
        self.essay("Biographical Preface", "preface.html"); self.essay("Introduction", "intro.html", "introfn", 15); self.essay("Note on the Text", "note.html", "notefn", 3)
        self.books("Select Bibliography", "bib.html", "Introductory"); self.years("A Chronology of Franz Kafka", "other.html", "Introductory", 1)
        for n in range(1, 17):
            ps = self.read(f"ch{n:02}.html"); part = "The Trial" if n < 11 else "Fragments"
            self.chapter(self.flat(ps[0], " · "), part, f"Chapter {n}" if n < 11 else "", ps[0])
            for i, p in enumerate(ps[1:]): self.put(p, "p", p["c"] if i else self.first(p))
        ps = self.read("explan.html"); self.chapter("Explanatory Notes", "Back matter", p=ps[0], extra=1); chapter = None
        for p in ps[1:]:
            if p["k"] == "centerk": continue
            c = trim(p["c"]); k = next(i for i, (_, ms) in enumerate(c) if not any(m[0] == "@" for m in ms)); back = next(m for m in c[0][1] if m[0] == "@"); f = back[1:].partition("#")[0]
            if f != chapter: chapter = f; self.section(next(s["title"] for s in self.chapters if self.at.get(f"{f}#") == s["sections"][0]["id"]), p, extra=1)
            key = f"n{len(self.terms) + 1}"; said = "".join(ch for ch, _ in c[:k]); self.terms[key] = {"term": said, "def": trim(c[k + 1:])}
            for i in p["ids"]: self.byid[i] = key
            self.put(p, "p", [(ch, ("b", back)) for ch, _ in c[:k]] + c[k:])
        self.links("Explanatory Notes", "Introduction", "Note on the Text")

    def named(self, p):
        t = text_of(p["c"]); m = re.match(r"[A-Z ]+(?= )", t); return plain(m[0].title()) + p["c"][m.end():]

    def essay(self, title, f, notes=None, many=0):
        ps = self.read(f); self.chapter(title, "Introductory", p=ps[0]); page = self.page
        for n in range(1, many + 1):
            for p in self.read(f"{notes}{n}.html"): self.note(p, str(n), trim(p["c"])[len(str(n)):], foot=True)
        self.page = page; fresh = True
        for p in ps[1:]:
            if p["tag"] == "h3": self.section(self.flat(p), p); fresh = True
            elif p["k"].startswith("indenta"): self.put(p, "p", p["c"], **{"in": 1})
            elif p["k"].startswith("right"): self.signed(p)
            else: self.put(p, "p", self.first(p) if fresh else p["c"]); fresh = False


class Schocken(Kafka):
    root, images, stem = "", "", ""
    def pieces(self, f): return [p for p in self.read(f"{self.stem}{f}_r1.htm") if p.get("src", "")[-10:-7] != "L02" and not (p["tag"] == "h1" and "￼" in text_of(p["c"]))]


class Castle(Schocken):
    id, title, edition = "kafka-castle", "The Castle", "Translated by Mark Harman. Schocken Books, 1998"
    stem, images = "2/OEBPS/Kafk_9780307829481_epub_", "2/OEBPS/images/"

    mend = {"to each each other": "to each other", "creamcolored": "cream-colored", "earlymorning": "early-morning", "highranking": "high-ranking", "emptyhanded": "empty-handed", "pseudoofficialese": "pseudo-officialese"}

    def build(self):
        self.openings([f"{self.stem}{f}_r1.htm" for f in ("fm2", "fm3", "c01", "c02")], "K")
        ps = self.pieces("fm2"); self.chapter("Publisher’s Note", "Introductory", p=ps[0]); self.prose(ps[1:])
        ps = self.pieces("fm3"); self.chapter("Translator’s Preface", "Introductory", p=ps[0]); self.prose(ps[1:])
        for n in range(1, 26):
            ps = self.pieces(f"c{n:02}"); name = self.flat(ps[0]).partition(". ")[2]
            self.chapter(title_case(name) if name else f"Chapter {n}", "The Castle", f"Chapter {n}" if name else "", ps[0]); self.prose(ps[1:])
        ps = self.pieces("aft"); self.chapter("Afterword to the German Critical Edition", "Appendix", p=ps[0], by="Malcolm Pasley"); self.star = next(m for _, ms in ps[0]["c"] for m in ms if m[0] == "@")
        self.put(None, "p", [*plain("By Malcolm Pasley"), ("*", ("sup", self.star))], mid=1); self.prose(ps[1:])
        self.years("The Life of Franz Kafka", f"{self.stem}bm1_r1.htm", "Appendix", 1); self.books("Bibliography", f"{self.stem}bib_r1.htm", "Appendix")
        ps = self.read(f"{self.stem}fm1_r1.htm"); at = self.chapters; keep = at[-1]; self.chapters = at[:1]             # the page of the manuscript, with the publisher's note
        for p in ps:
            if p["tag"] == "img" or "pic" in p: self.picture({**p, "src": p.get("src") or p["pic"]}, "A page from Kafka’s manuscript of The Castle", photo=1)
            elif "￼" not in text_of(p["c"]): self.put(p, "cap", p["c"])
        self.chapters = at

    def prose(self, ps):
        fresh, notes = True, False
        for p in ps:
            k, t = p["k"], self.flat(p) if p["tag"] != "img" else ""
            if k == "center" and t == "Notes": self.section("Notes", p, extra=1); notes = True
            elif notes:
                c = trim(p["c"]); m = re.match(r"(\d+|\*)\.?\s*", text_of(c))
                if m: self.note(p, m[1], [(ch, tuple(x for x in ms if x != "sup")) for ch, ms in c[m.end():]], next(x for x in c[0][1] if x[0] == "@"))
                else: self.put(p, "p", c)
            elif k == "footnote": c = trim(p["c"]); self.note(p, "*", [x for x in c if not any(m[0] == "@" for m in x[1])], self.star)
            elif k.startswith("right"): self.signed(p)
            elif k.startswith("bl_"): self.put(p, "p", p["c"], **{"in": 1})
            elif re.fullmatch(r"[*\s•]+", t): self.put(p, "p", plain("* * *"), mid=1); fresh = True
            else: self.put(p, "p", self.first(p) if fresh else p["c"]); fresh = False

    def cover(self): draw_castle(self.out / "fig/cover.png")


class Amerika(Kafka):
    id, title, edition = "kafka-amerika", "Amerika (The Man Who Disappeared)", "Translated by Michael Hofmann. Penguin Books, 1996"
    root, front = "3/text/", "3/cover.jpeg"; mend = {"<blockquote": "<p", "</blockquote>": "</p>", "‘I’ m the": "‘I’m the", "nighe’s": "night’s", "idiosyn-cratically": "idiosyncratically", "intrus-iveness": "intrusiveness"}; offset = 0
    NAMES = ["The Stoker", "The Uncle", "A Country House near New York", "The March to Ramses", "In the Hotel Occidental", "The Robinson Episode", "(1) Brunelda’s Departure", "(2)"]

    def build(self):
        self.page = 1; ps = self.read("part0001.html"); self.chapter("The author and the translator", "Introductory", extra=1)
        for p in ps:
            m = re.match(r"(FRANZ KAFKA|MICHAEL HOFMANN)(?= )", text_of(p["c"]))
            if m: self.put(p, "p", plain(m[0].title()) + p["c"][m.end():])
        ps = self.read("part0005.html"); self.chapter("Introduction", "Introductory", p=ps[0]); self.prose(ps[1:])
        ps = self.read("part0006.html"); self.chapter("Bibliography", "Introductory", p=ps[0], extra=1)
        for p in ps[1:]: self.put(p, "p", p["c"], hang=1)
        for n, name in enumerate(self.NAMES):
            ps = [p for p in self.read(f"part00{n + 7:02}.html") if p["k"] not in ("calibre_4", "calibre_7", "calibre_29", "calibre_")]
            self.chapter(name, "The Man Who Disappeared" if n < 6 else "Fragments", f"Chapter {n + 1}" if n < 6 else "", ps[0]); self.prose(ps)

    def prose(self, ps):
        verse = []
        for p in [*ps, None]:
            k = p and p["k"]
            if k == "calibre_14": verse.append(p); continue
            if verse:                                       # a couplet in two pieces, and one in one
                one = [q for q in verse if "\n" not in text_of(q["c"])]
                for piece in (one, *([q] for q in verse if q not in one)): self.verse(piece)
                verse = []
            if p is None: break
            if k in ("calibre_23", "calibre_24"): self.signed(p)
            else: self.put(p, "p", p["c"], **({"gap": 1} if k == "calibre_28" else {"in": 1} if k == "calibre_27" else {}))

class Stories(Schocken):
    id, title, edition = "kafka-stories", "The Complete Stories", "Edited by Nahum N. Glatzer, with a foreword by John Updike. Schocken Books, 1971"
    stem = "4/OEBPS/Kafk_9780307829450_epub_"
    AGAIN = {"The Hunter Gracchus: A Fragment": "The Hunter Gracchus (A Fragment)", "The News of the Building of the Wall: A Fragment": "The News of the Building of the Wall (A Fragment)", "A Report to an Academy: Two Fragments": "A Report to an Academy (Two Fragments)"}
    mend = {"Martin Seeker": "Martin Secker", "wheareas": "whereas", "indifterently": "indifferently", "fufill": "fulfill", "dilletantish": "dilettantish", "crěpe": "crêpe"}

    def build(self):
        self.openings([f"{self.stem}{f}_r1.htm" for f in ("frd", "c01", "c02", "c02a", "c02b", "c02c", "c02d", "c02e", "c03")], "K Law Great Wall Josef Raban Eduard Gregor Samsa Rotpeter Academy China Joseph")
        ps = self.pieces("frd"); self.chapter("Foreword", "Introductory", p=ps[0], by="John Updike"); self.put(None, "p", plain("By John Updike"), mid=1); self.prose(ps[2:])
        part = None; story = []
        for p in self.stories():
            if p["tag"] == "h1":
                self.told(story, part); story = []; part = self.flat(p)
            elif p["tag"] == "h2" and not self.flat(p).startswith("["): self.told(story, part); story = [p]
            else: story.append(p)
        self.told(story, part)
        ps = self.pieces("bm1"); self.chapter("Postscript", "Back matter", p=ps[0]); self.prose(ps[1:])
        self.books("Bibliography", f"{self.stem}bib_r1.htm", "Back matter"); self.books("Editors and Translators", f"{self.stem}bm2_r1.htm", "Back matter"); self.material()
        self.years("Chronology", f"{self.stem}bm4_r1.htm", "Back matter", 1); self.books("Selected Writings on Kafka", f"{self.stem}bm5_r1.htm", "Back matter")

    def stories(self): return [p for f in ("c01", "c02", "c02a", "c02b", "c02c", "c02d", "c02e", "c03") for p in self.pieces(f)]

    def told(self, ps, part):
        """One story, with its parts as sections."""
        if not ps: return
        name = self.flat(ps[0]); rest = ps[1:]
        if rest and rest[0]["tag"] == "h2": name += " " + self.flat(rest[0]); rest = rest[1:]
        self.chapter(self.AGAIN.get(name, name), part, p=ps[0]); self.prose(rest, name == "The Warden of the Tomb")

    def prose(self, ps, play=False):
        fresh = not play; quote = []
        for p in [*ps, None]:
            k = p and p["k"]
            if k and k.startswith(("bl_nonindent", "bl_indent", "bl_right")): quote.append(p); continue
            if quote:
                by = quote.pop() if quote[-1]["k"] == "bl_right" else None
                if max(len(q["c"]) for q in quote) < 70 and len(quote) > 1: self.verse(quote, by)
                else:
                    for q in quote: self.put(q, "p", q["c"], **{"in": 1})
                    if by: self.put(by, "attrib", by["c"])
                quote = []
            if p is None: break
            t = self.flat(p)
            if p["tag"] == "h3": m = re.match(r"([IV]+) ?(.*)", t); self.section(m[1] + (f": {self.shown(m[2])}" if m[2] else ""), p); fresh = True
            elif p["tag"] in ("h4", "h5"): m = re.match(r"(\w+) (.*)", t); self.put(p, "h2" if p["tag"] == "h4" or m[1] == "iv" else "h3", plain(f"{m[1]}. {self.shown(m[2])}")); fresh = True
            elif k == "center": self.put(p, "h2", plain(t.strip("[]"))); fresh = True
            elif k == "footnote": self.note(p, "*", trim(p["c"])[2:], foot=True)
            elif k.startswith("right"): self.put(p, "attrib", p["c"]) if not re.search(r"[A-Z]{4}", t) else self.signed(p)
            else:
                self.put(p, "p", self.first(p) if fresh and k == "nonindent" else p["c"], **({"gap": 1} if k == "extract1" and not play else {})); fresh = False

    @staticmethod
    def shown(s): return title_case(s.replace(" or ", " OR ")).replace(" or ", ", or ").replace("Proof That", "Proof that").replace("Proof that It’s", "Proof That It’s") if s.isupper() or "PROOF" in s else s

    def material(self):
        """On each story, under its name, which leads to it."""
        ps = self.pieces("bm3"); self.chapter("On the Material Included in This Volume", "Back matter", p=ps[0], extra=1)
        for p in ps[1:]:
            t = self.flat(p)
            if p["tag"] == "h2": self.section(t, p, extra=1)
            elif p["tag"] == "h3":
                to = next((c["sections"][0]["id"] for c in self.chapters if c["title"] == t), None); self.at[f"story#{t}"] = to
                if not to: self.problems.append(("no story", t))
                self.put(p, "h2", plain(t, *((f"@story#{t}",) if to else ())))
            else: self.put(p, "p", p["c"])

    def cover(self): draw_stories(self.out / "fig/cover.png")


def page(ground):
    d = pymupdf.open(); p = d.new_page(width=400, height=600); p.draw_rect(p.rect, fill=ground, color=None); return d, p

def words(p, t, x, y, size, f, color, centre=False):
    w = pymupdf.TextWriter(p.rect); w.append((x - f.text_length(t, size) / 2 if centre else x, y), t, font=f, fontsize=size); w.write_text(p, color=color)

def draw_castle(path):
    """A village deep in snow, and above it a hill where there's nothing to be seen."""
    import random; r = random.Random(4); d, p = page((.80, .84, .86)); thin = font("Didot.ttc", "tiro"); dark = (.13, .17, .22)
    for i in range(90): v = min(i / 60, 1); p.draw_rect((0, i * 7, 400, i * 7 + 8), fill=(.55 + .32 * v, .62 + .27 * v, .68 + .22 * v), color=None)
    for i, (y, tone) in enumerate(((300, .80), (316, .83), (334, .865))):                 # the hill, going into the fog
        p.draw_bezier((-60, 470), (110, y - 60), (270, y - 90 + i * 14), (470, 470), fill=(tone - .03, tone, tone + .02), color=None, closePath=True)
    p.draw_rect((0, 469, 400, 600), fill=(.835, .865, .885), color=None)
    p.draw_bezier((-80, 640), (60, 395), (300, 420), (480, 640), fill=(.95, .96, .97), color=None, closePath=True); p.draw_rect((0, 540, 400, 600), fill=(.95, .96, .97), color=None)
    for x, y, w in ((58, 492, 44), (112, 476, 38), (158, 486, 50), (222, 474, 36), (268, 490, 48), (326, 502, 40)):
        p.draw_polyline([(x, y), (x, y + 24), (x + w, y + 24), (x + w, y)], fill=dark, color=None, closePath=True)
        p.draw_polyline([(x - 6, y + 2), (x + w / 2, y - 20), (x + w + 6, y + 2)], fill=(.99, .99, 1), color=(.72, .77, .81), width=.7, closePath=True)
        if x == 158: p.draw_rect((x + 20, y + 8, x + 28, y + 17), fill=(.98, .78, .33), color=None)
    for i in range(230): x, y, s = r.random() * 400, r.random() * 600, .5 + r.random() * 1.3; p.draw_circle((x, y), s, fill=(1, 1, 1), color=None, fill_opacity=.85)
    for x, y in ((205, 590), (199, 578), (204, 567), (198, 557), (202, 548)): p.draw_oval((x, y, x + 4, y + 2.4), fill=(.66, .72, .77), color=None)
    p.draw_oval((199, 528, 204, 533), fill=dark, color=None); p.draw_polyline([(198, 544), (199.5, 533), (203.5, 533), (205, 544)], fill=dark, color=None, closePath=True)
    words(p, "FRANZ KAFKA", 200, 76, 19, thin, dark, True); words(p, "The Castle", 200, 128, 50, thin, dark, True)
    p.get_pixmap(matrix=pymupdf.Matrix(2, 2)).save(path)

def draw_stories(path):
    """A door ajar in a dark wall, and someone small before it."""
    d, p = page((.12, .15, .19)); thin = font("Didot.ttc", "tiro"); light, dark = (.98, .80, .36), (.07, .09, .12)
    p.draw_rect((0, 500, 400, 600), fill=(.09, .11, .145), color=None)
    p.draw_polyline([(222, 500), (258, 500), (190, 600), (20, 600)], fill=(.74, .58, .25), color=None, closePath=True)              # the light on the floor
    p.draw_rect((168, 236, 262, 500), fill=(.06, .075, .10), color=None); p.draw_rect((222, 242, 258, 500), fill=light, color=None)
    p.draw_polyline([(174, 242), (222, 254), (222, 512), (174, 500)], fill=(.24, .30, .37), color=None, closePath=True)
    for y in (272, 392): p.draw_polyline([(182, y), (214, y + 7), (214, y + 97), (182, y + 90)], color=(.17, .215, .27), width=1.6, closePath=True)
    p.draw_circle((216, 386), 2.6, fill=light, color=None)
    p.draw_oval((141, 533, 149, 542), fill=dark, color=None); p.draw_polyline([(137, 576), (140, 543), (150, 543), (153, 576)], fill=dark, color=None, closePath=True)
    words(p, "FRANZ KAFKA", 200, 76, 19, thin, light, True); words(p, "The Complete", 200, 126, 41, thin, (.95, .95, .93), True); words(p, "Stories", 200, 172, 41, thin, (.95, .95, .93), True)
    p.get_pixmap(matrix=pymupdf.Matrix(2, 2)).save(path)


def find(path):
    if Path(path).suffix.lower() != ".epub": return False
    try: names = zipfile.ZipFile(path).namelist()
    except Exception: return False
    return all(n in names for n in (Trial.front, f"{Castle.stem}c25_r1.htm", f"{Stories.stem}c03_r1.htm", "3/text/part0014.html"))

def run(path, shelf): return [book(path, shelf).run() for book in (Trial, Castle, Amerika, Stories)]
