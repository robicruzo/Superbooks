"""Donella H. Meadows, Thinking in Systems, from Chelsea Green's EPUB of 2008.

The EPUB says what a paragraph is only by its height, width and font size, so those become its class. Notes open where
their numbers stand, though the EPUB leads them no further than the page of notes, and terms in bold open the glossary.
Traps and ways out are boxes. The principles that the book sets in bold keep their bold.
"""
import re, zipfile
from pathlib import Path
import import_kafka
from import_dostoyevsky import text_of, trim
from import_econbooks import names, plain
from import_kafka import Edition

CHAPTERS = [(11, "One", "The Basics", 1), (12, "Two", "A Brief Visit to the Systems Zoo", 1), (14, "Three", "Why Systems Work So Well", 2), (15, "Four", "Why Systems Surprise Us", 2), (16, "Five", "System Traps … and Opportunities", 2),
            (18, "Six", "Leverage Points—Places to Intervene in a System", 3), (19, "Seven", "Living in a World of Systems", 3)]
PARTS = {1: "Part One: System Structure and Behavior", 2: "Part Two: Systems and Us", 3: "Part Three: Creating Change—in Systems and in Our Philosophy"}
WORDS = ["Introduction"] + [f"Chapter {w}" for _, w, _, _ in CHAPTERS]
# Lines of the model equations that the EPUB runs together, and those it cuts in two.
SPLIT = r" (?=Initial stock values?:|(?:In|Out)flow: |Stock: resource|room temperature = 18|dt = 1|discrepancy between inside and outside temperature = |discrepancy between desired and actual room temperature = |24-hour outside temp ranges|growth goal = capital × 10% \.|capital lifetime = 10)"
JOINED = ("Figure 32;", "18°C for warm", "for Figures 30–40", "when yield per unit", "price and yield as", "yield per unit capital falls. This", "completely depleted.")


class Reader(import_kafka.Reader):
    def mark(self, tag, k): return None if tag == "sup" else super().mark(tag, k)


class Meadows(Edition):
    id, title, author, edition = "meadows", "Thinking in Systems: A Primer", "Donella H. Meadows", "Edited by Diana Wright. Chelsea Green Publishing, 2008"
    shelf, root, images, front, reader = None, "OEBPS/", "OEBPS/", "OEBPS/Image00000.jpg", Reader
    mend = {" Jay W. Forrester,</p>": "</p>", " Jay W. Forrester, 1989.</p>": "</p>", " Paraphrased from Herbert Simon,</p>": "</p>", " Jonathan Swift, 18th": " 18th", " Clyde Haberman, You keep": " You keep", " Ralph Waldo Emerson,</blockquote>": "</blockquote>",
            " Jan Tinbergen, quoted in ibid, 44.economist": " economist", " Erik Ipsen,</blockquote>": "</blockquote>", " to makes that point": " to make that point", "without much affect on": "without much effect on", "still to bite ‘em": "still to bite ’em", "”. . .": "” . . .", "population.Its": "population. Its", "loop.Both": "loop. Both"}

    def clean(self, t, f):
        def kind(m):
            a = dict(re.findall(r'(\w+)="([^"]*)"', m[2])); size = re.search(r'<font size="(\d)"', m[3]); k = "|".join((m[1][0], a.get("height", ""), a.get("width", ""), a.get("align", ""), size[1] if size else ""))
            return f'<p class="{k}">{m[3]}</p>'
        t = re.sub(r"<(p|blockquote)\b([^>]*)>(.*?)</\1>", kind, t, flags=re.S)
        t = re.sub(r"<sup\b[^>]*>(.*?)</sup>", lambda m: f"⁅{re.sub('<[^>]+>|\\s', '', m[1])}⁆", t, flags=re.S); return re.sub(r'<a href="[^"]*">(.*?)</a>', r"\1", t, flags=re.S)

    def tidy(self, c):
        """Text without the spaces that the EPUB leaves before commas and after opening brackets, and its note numbers as calls."""
        c = trim([(" " if ch == "\n" else ch, ms) for ch, ms in c]); t = text_of(c)
        gone = {m.start() for m in re.finditer(r"(?<!\.) (?=[,;:)\]?!’”—](?!\w))| (?=—)|(?<=[(\[—]) | (?=-\w)|(?<=\w-) (?!and |or )|(?<![ .=]) (?=\.(?! \.))|(?<=\.) (?=[”’])| (?=⁅)|(?<= ) ", t)}
        c = [x for i, x in enumerate(c) if i not in gone]; t = text_of(c); out = []; at = 0
        for m in re.finditer(r"⁅(\d+)⁆", t): out += c[at:m.start()] + [(ch, (f"@note#{self.n}-{m[1]}",)) for ch in m[1]]; at = m.end(); self.calls.append((self.n, m[1]))
        return trim(out + c[at:])

    def pieces(self, n):
        out = []
        for p in self.read(f"text000{n:02}.html"):
            p["kind"], p["h"], p["w"], p["to"], p["size"] = (p["k"].split("|") + [""] * 5)[:5]; p["c"] = self.tidy(p["c"]); p["t"] = text_of(p["c"])
            if p["tag"] in ("img", "table") or p["t"] and not re.fullmatch("_+", p["t"]): out.append(p)
        while out and out[0]["to"] == "center" and "￼" not in out[0]["t"]: head = out.pop(0)
        return out

    def build(self):
        self.page, self.n, self.calls, self.keys = 1, 0, [], {}; self.glossary()
        self.one(6, "A Note from the Author"); self.one(7, "A Note from the Editor"); self.one(8, "Opening Quotation", extra=1); self.one(9, "Introduction: The System Lens")
        for n, (f, word, title, part) in enumerate(CHAPTERS, 1): self.n = n; self.one(f, title, PARTS[part], f"Chapter {n}")
        self.n = 9; self.one(20, "Appendix", "Back matter", extra=1); self.notes(); self.one(22, "Bibliography of Systems Resources", "Back matter", extra=1)
        self.one(23, "Editor’s Acknowledgments", "Back matter", extra=1); self.one(24, "About the Author", "Back matter", extra=1)

    begins = "Introduction: The System Lens"

    def one(self, f, title, part=None, label="", **extra):
        ps = self.pieces(f); self.chapter(title, part, label, {"ids": [], "page": 1, "file": f"text000{f:02}"}, **extra); box = None; i = 0; model = False
        while i < len(ps):
            p = ps[i]; c, t, i = p["c"], p["t"], i + 1; bold = c and all("b" in ms or not ch.strip() for ch, ms in c); quoted = p["kind"] == "b"
            if p["tag"] == "table": self.thoughts(p); continue
            if p["to"] == "center" and "￼" in t:
                src = p["pic"]; box = None; after = next((q["t"] for q in ps[i:] if re.match(r"Figure \d+\.", q["t"])), "") if f != 20 else "Figure: a curve used in the model above"
                self.picture({**p, "src": src}, re.sub(r"^Figure \d+\. ", "", after)[:200]); continue
            if quoted and p["h"] == "11pt" and p["to"] == "center" and bold: box = self.put(p, "box", kind="tip" if "TRAP" in t or "OUT" in t else "point", title=self.cased(t.rstrip(":")), blocks=[]); continue
            if box and quoted and not (bold and p["h"] == "8pt"): self.put(p, "p", c, into=box, **({"in": 1} if re.match(r"\w\)|\d\.", t) else {})); continue
            box = None
            if quoted and not t.startswith("•") and (by := self.said(ps, i - 1)):
                group = ps[i - 1:by]; i = by + 1; who = self.who(ps[by]["c"])
                if not self.chapters[-1]["sections"][0]["blocks"] and len(self.chapters[-1]["sections"]) == 1 and (label or f == 9):
                    self.chapters[-1]["epigraph"] = [{"q": [x for k, q in enumerate(group) for x in (plain(" ") if k else []) + q["c"]], "by": who[1:]}]; continue
                if len(group) > 3 and max(len(q["t"]) for q in group) < 130 and "HOBBES" not in group[0]["t"] or "naturalists" in t: self.verse(group)
                else:
                    for q in group: self.put(q, "p", q["c"], **{"in": 1})
                self.put(ps[by], "attrib", who)
            elif p["to"] == "center": self.section(t, p); model = t == "Model Equations"
            elif p["size"] == "4" and bold: self.section(t, p)
            elif t.startswith("INTERLUDE"): self.put(p, "h2", plain("Interlude: " + t.partition("• ")[2]))
            elif p["h"] == "10pt" and re.match(r"Figure \d+\.", t): self.put(p, "cap", c)
            elif p["to"] == "left": self.put(p, "p", c)
            elif p["to"] == "right": self.put(p, "attrib", self.who(c))
            elif t.startswith("* Definitions"): self.note({**p, "ids": ["star"]}, "*", c[2:], foot=True)
            elif bold and p["kind"] == "p" and p["w"] == "0pt" or p["kind"] == "p" and (p["w"] == "0pt" and p["size"] == "" or t.startswith("Shifting Dominance,")) and len(t) < 80 and not re.search(r"[.?!:,;=)]$|= ", t): self.put(p, "h2", plain(t))
            elif model and t in ("Cooling", "Warming"): self.put(p, "h3", plain(t))
            elif model: self.equation(p, c, t)
            elif p["w"] == "-16pt": self.entry(p, c, t)
            else: self.put(p, "p", self.terms_in(c, bold), **({"in": 1} if quoted or t.startswith("•") else {}))

    @staticmethod
    def cased(t):
        """A box's name, with "THE TRAP: ESCALATION" in upper and lower case."""
        from import_econbooks import title_case
        return title_case(t).replace("Of a", "of a") if t.isupper() else t

    @staticmethod
    def said(ps, i):
        """Where the name under a quotation stands, if this is one."""
        for k in range(i, min(i + 13, len(ps))):
            if ps[k]["to"] == "right": return k if k > i else None
            if ps[k]["kind"] != "b" or ps[k]["to"] or ps[k]["t"].startswith("•"): return None

    @staticmethod
    def who(c):
        t = text_of(c); m = re.match(r"—[A-Z][A-Z .]+(?=,|$|\d)", t)
        return (plain(names(m[0])) + c[m.end():]) if m and len(m[0]) > 6 else c

    def terms_in(self, c, bold):
        """A term in bold opens its definition."""
        if bold or self.n > 7: return c
        t, i, out = text_of(c), 0, list(c)
        while i < len(c):
            j = i
            while j < len(c) and ("b" in c[j][1]) == ("b" in c[i][1]): j += 1
            if "b" in c[i][1]:
                said = t[i:j].strip(); key = self.keys.get(said.lower().rstrip("*").strip()) or self.keys.get(said.lower().rstrip("s*"))
                if said == "*": out[i:j] = [(ch, ("@star",) if ch == "*" else ()) for ch, _ in c[i:j]]
                elif key and said.lower() != "resilience" or key: out[i:j] = [(ch, (("@star",) if ch == "*" else (*ms, f"term:{key}")) if ch.strip() or i < j - 1 else ms) for ch, ms in c[i:j]]
            i = j
        return [x for x, y in zip(out, [*out[1:], None]) if not (x[0] == " " and y and y[1] == ("@star",))]

    def glossary(self):
        for p in self.pieces(20):
            m = re.match(r"([A-Z][\w -]+): ", p["t"])
            if p["t"].startswith("Summary"): break
            if m and p["w"] == "-16pt": key = f"g{len(self.keys) + 1}"; self.keys[m[1].lower()] = key; self.terms[key] = {"term": m[1], "def": p["c"][m.end():]}

    def entry(self, p, c, t):
        m = re.search(r" (?=4\. Self-Organization)", t); parts = [c[:m.start()], c[m.end():]] if m else [c]
        for c in parts: self.put(p, "p", c, hang=1)

    def equation(self, p, c, t):
        if t.startswith(JOINED): b = self.chapters[-1]["sections"][-1]["blocks"][-1]; b["c"] += plain(" ") + c; return
        at = 0
        for m in [*re.finditer(SPLIT, t), None]: self.put(p, "p", c[at:m.start() if m else None], hang=1, **({"gap": 1} if not at and "b" in c[0][1] and p["h"] == "8pt" else {})); at = m.end() if m else 0

    def thoughts(self, p):
        """Two columns of what systems thinkers say, one after another."""
        box = self.put(p, "box", kind="point", title="", blocks=[])
        for row in p["rows"]:
            for cell in row:
                c = self.tidy(cell["c"])
                if c: self.put(p, "p", c, into=box)

    def notes(self):
        ps = self.pieces(21); self.chapter("Notes", "Back matter", p={"ids": [], "page": 1, "file": "notes"}, extra=1); n = 0
        for p in ps:
            if p["t"] in WORDS: n = WORDS.index(p["t"]); self.section(p["t"] if not n else f"Chapter {n}: {CHAPTERS[n - 1][2]}", p, extra=1); continue
            m = re.match(r"(\d+)\. ?", p["t"])
            if (n, m[1]) not in self.calls: self.problems.append(("no call", n, m[1]))
            self.note({**p, "ids": [f"note#{n}-{m[1]}"]}, m[1], p["c"][m.end():], f"@call#{n}-{m[1]}")

    def link(self):
        """The number of a note in the notes leads back to the paragraph that calls it."""
        for c in self.chapters:
            for e in c["epigraph"] or []:
                for _, ms in e["by"] + e["q"]:
                    for m in ms:
                        if m.startswith("@note#"): self.at["call" + m[5:]] = c["sections"][0]["id"]
            for s in c["sections"]:
                for b in s["blocks"]:
                    for _, ms in b.get("c", []):
                        for m in ms:
                            if m.startswith("@note#"): self.at.setdefault("call" + m[5:], f"{s['id']}/{b['id']}")
        super().link(); self.problems = [x for x in self.problems if not (x[0] == "uncalled note" and x[1][0] == "g")]


def find(path):
    if Path(path).suffix.lower() != ".epub": return False
    try: z = zipfile.ZipFile(path); return b"Meadows" in z.read("OEBPS/text00006.html") + z.read("OEBPS/text00007.html") and "OEBPS/Image00082.jpg" in z.namelist()
    except Exception: return False
