"""Thomas Sowell's Basic Economics (4th edition) and The Thomas Sowell Reader, each from Basic Books' EPUB.

A note opens where its number stands, and is listed at the end of its section.
"""
import re, zipfile
from pathlib import Path
from common import squash
from import_dostoyevsky import text_of, trim
from import_ideas import bare, strip, swap
from import_novels import plain
from import_stories import Stories
from orwell_capitals import titled

number = lambda name: int(re.search(r"split_(\d+)", name)[1])


class Sowell(Stories):
    """Files of nested divs. A chapter's heading stands in the first of its files, and each of its sections has one of its own."""
    author, cover = "Thomas Sowell", "cover.jpeg"

    def __init__(self, src, shelf):
        super().__init__(src, shelf); self.names = {number(n): n for n in self.z.namelist() if re.search(r"split_\d+\.html$", n)}

    def tidy(self, chars):
        """The bold is that of headings, first letters and italics. Lines are kept when they are verse or an address."""
        chars = [(c, tuple(m for m in ms if m != "b")) for c, ms in chars]
        lines = text_of(chars).split("\n")
        if max(map(len, lines)) > 70 or any(s.strip()[:1].islower() for s in lines[1:]): chars = swap(chars, r" *\n *", " ")
        chars = swap(chars, r"(?<=[“‘(]) +", ""); chars = swap(chars, r"(?<!\. )(?<!\.) +(?=[,;:!?”’](?:\s|$|s\b)|\.(?! ?\.)(?:\s|$))", "")
        return swap(chars, r"\n$", "")

    def file(self, i): return self.read(self.names[i])

    def name(self, text):
        t = titled(text) if text.isupper() else text
        return t.replace(" — ", "—").replace("-In-The-", "-in-the-").replace("“non-", "“Non-")

    def notes_of(self, i):
        """Each begins with a number or letter that links back."""
        got = []
        for p in self.file(i):
            if p["tag"] in ("gap", "h1", "img"): continue
            n = next((k for k, (_, ms) in enumerate(p["c"]) if not any(m[0] == "@" for m in ms)), len(p["c"]))
            if n and p["ids"]: got.append((p["ids"], text_of(p["c"][:n]).strip(), [])); p["c"] = p["c"][n:]
            if (c := trim(bare(p["c"]))): got[-1][2].append(c)
        for ids, mark, ps in got: self.note(ids, mark, ps)

    def body(self, ps):
        gap = False
        for p in ps:
            if p["tag"] in ("gap", "img"): gap = True; continue
            if p["tag"] == "h1": self.section(self.name(text_of(p["c"]))); gap = False; continue
            if p["tag"] == "h2": self.put("h3", bare(plain(self.name(text_of(p["c"])))))
            elif p["k"] in self.BY: self.put("attrib", swap(p["c"], r"^—", ""))
            else: self.para(p, gap)
            gap = False


class Economics(Sowell):
    id, title, folder = "sowell-economics", "Basic Economics", "Economics"
    edition = "A Common Sense Guide to the Economy. Fourth edition. Basic Books, 2011"; opens = "1. What Is Economics?"; BY = ("calibre21",)
    mend = (("waterguzzling", "water-guzzling"), ("Profits maybe the", "Profits may be the"), ("ladder maybe made", "ladder may be made"), ("bribes maybe taken", "bribes may be taken"), ("laws maybe easier", "laws may be easier"),
            ("the reason maybe in", "the reason may be in"), ("the Unites States", "the United States"), ("after the fact.While", "after the fact. While"), ("their time.The", "their time. The"))
    ROWS = {"00003": (("Chairs", "200", "100,000", "200", "90,000"), ("TV sets", "300", "60,000", "300", "30,000")), "00004": (("Chairs", "0", "0", "500", "225,000"), ("TV sets", "500", "100,000", "0", "0"))}

    def tidy(self, chars):
        chars = super().tidy(chars); chars = swap(chars, r"\b(the|of|and|that|ran the)A ?& ?P", r"\1 A&P"); chars = swap(chars, r"A ?& ?P(?=[a-z])", "A&P "); return swap(chars, r"A ?& ?P\b", "A&P")

    def build(self):
        self.notes_of(304)
        self.alone("Epigraph"); ps = [p for p in self.file(3) if p["tag"] != "gap"]; self.para({**ps[0], "in": 1}); self.put("attrib", ps[1]["c"])
        part = None
        for i in range(4, 244):
            ps = self.file(i)
            while ps[0]["tag"] == "gap": ps = ps[1:]
            head = text_of(ps[0]["c"])
            if head.startswith("PART ") and i < 244:
                heads = " ".join(text_of(p["c"]) for p in ps if p["tag"] != "gap"); n, _, name = heads.partition(": "); part = f"Part {n[5:]}: {self.name(name)}"; continue
            if head in ("PREFACE", "ACKNOWLEDGMENTS"): self.alone(self.name(head)); ps = ps[1:]
            elif re.fullmatch(r"Chapter \d+", head): name = self.name(text_of(ps[1]["c"])); self.chapter(f"{head[8:]}. {name}", part); self.section(name); ps = ps[2:]
            if i == 188: self.trade(ps)
            else: self.body(ps)
        self.chapter("Questions")
        for i in range(244, 252): self.questions(self.file(i))
        self.chapter("Sources")
        for i in range(252, 279):
            for p in self.file(i):
                if p["tag"] == "h1": self.section(self.name(text_of(p["c"])), extra=1)
                elif p["tag"] != "gap":
                    if not self.chapters[-1]["sections"]: self.section("Sources", extra=1)
                    if text_of(p["c"]) != "SOURCES": self.para({**p, "in": 0} if p["k"] == "calibre28" else p)

    def questions(self, ps):
        for p in ps:
            t = text_of(p["c"])
            if p["tag"] == "h1": self.section(self.name(t), extra=1)
            elif p["tag"] == "gap" or t == "QUESTIONS": continue
            elif (m := re.match(r"(\d+\.) ", t)): self.put("p", p["c"][m.end():], mk=m[1])
            else:
                if not self.chapters[-1]["sections"]: self.section("Questions", extra=1)
                self.para({**p, "in": 0})

    def trade(self, ps):
        """The two tables are pictures in the file."""
        for p in ps:
            if p["tag"] == "img":
                cell = lambda s: squash(plain(s))
                self.put("table", hd=1, rows=[[cell(s) for s in row] for row in (("Products", "American workers", "American output", "Canadian workers", "Canadian output"), *self.ROWS[p["src"][-9:-4]])])
            else: self.body([p])


class Essays(Sowell):
    id, title, edition = "sowell-reader", "The Thomas Sowell Reader", "Basic Books, 2011"
    opens = "Grasshopper and Ant"; BY = ("calibre25",)
    mend = (*((a, b) for a, b in (("DEADBALL", "DEAD BALL"), ("LIVELYBALL", "LIVELY BALL"), ("TRUSTFUND", "TRUST FUND"), ("INCOMEDISTRIBUTION", "INCOME DISTRIBUTION"), ("PUBLICSERVICE", "PUBLIC SERVICE"), ("RONALDREAGAN", "RONALD REAGAN"),
            ("ONLIBERTY", "ON LIBERTY"), ("BOOKERT. ", "BOOKER T. "), ("ANTI-”ELITISM", "ANTI-“ELITISM"), ("Perish:A", "Perish: A"), ("selfsufficient", "self-sufficient"), ("selfindulgen", "self-indulgen"), ("longforgotten", "long-forgotten"),
            ("twoday", "two-day"), ("nonghetto", "non-ghetto"), ("forwardlooking", "forward-looking"), ("leftleaning", "left-leaning"), ("selfdisciplinary", "self-disciplinary"), ("mediumsized", "medium-sized"), ("toplevel", "top-level"),
            ("classwarfare", "class-warfare"), ("illprepared", "ill-prepared"), ("selfidentified", "self-identified"), ("wellplaced", "well-placed"), ("whiteruled", "white-ruled"), ("whiteminority", "white-minority"), ("shortlived", "short-lived"),
            ("tailsyou", "tails-you"), ("A</span>recent", "A</span> recent"), ("STAGE 1:THE", "STAGE 1: THE"), ("Ph.D.granting", "Ph.D.-granting"))),)

    def body(self, ps):
        """The essays' parts stand in capitals in the list of sources."""
        if self.chapters[-1]["title"] == "Sources": ps = [{**p, "tag": "h2"} if text_of(p["c"]).isupper() else p for p in ps if p["tag"] != "gap"]
        super().body(ps)

    def build(self):
        for i in (*range(151, 164), 185): self.notes_of(i)
        part = None; fresh = False
        for i in range(2, 150):
            ps = self.file(i)
            while ps and ps[0]["tag"] == "gap": ps = ps[1:]
            heads = []
            while ps and ps[0]["k"] == "calibre13": heads.append(text_of(ps.pop(0)["c"]).replace("\n", " "))
            if heads:
                name = self.name(heads[0]) + (" " + heads[1] if heads[1:] and heads[1] != heads[0] else "")
                if not any(p["tag"] != "gap" for p in ps): part = name; continue
                if i in (2, 3, 149): self.alone(name)
                else: self.chapter(name, None if i == 148 else part); self.section(name)
            self.body(ps)


BOOKS = {"dummy_split_304.html": Economics, "The_Thomas_Sowell_Reader_split_185.html": Essays}

def find(path):
    if Path(path).suffix.lower() != ".epub": return None
    with zipfile.ZipFile(path) as z: names = {n.rsplit("/", 1)[-1] for n in z.namelist()}
    return next((b for n, b in BOOKS.items() if n in names), None)
