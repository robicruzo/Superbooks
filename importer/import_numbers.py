"""Charles Wheelan's Naked Economics and Naked Money, and David Spiegelhalter's The Art of Statistics, each from its publisher's EPUB.

A note opens where its number stands, and is listed at the end of its section.
"""
import re, zipfile
from pathlib import Path
from import_dostoyevsky import text_of
from import_ideas import bare, swap
from import_novels import plain
from import_words import Marked
from openings import Openings
from orwell_capitals import titled


class Money(Marked):
    id, title, author, cover, folder = "wheelan-money", "Naked Money: A Revealing Look at What It Is and Why It Matters", "Charles Wheelan", "OEBPS/Images/cover00282.jpeg", "Economics"
    edition = "W. W. Norton & Company, 2016"; opens = "Introduction"
    IN = {"ext", "ext1", "epi", "epi2", "UL", "UL1", "ULL", "NL-indent"}

    def file(self, i): return self.read(f"OEBPS/Text/part{i:04}.xhtml")

    def build(self):
        for p in self.file(22):
            if p["k"] == "nts" or p["k"].startswith("nts") and p["k"] != "ntsH": self.note_text(p)
        files = {i: self.file(i) for i in range(4, 22)}; self.openings = Openings([text_of(p["c"]) for ps in files.values() for p in ps if p.get("c")]); part = None
        for i, ps in files.items():
            for p in ps:
                if p["k"] == "fn": self.note_text(p)
                elif p["k"] == "fnSrc": self.notes[self.last[0]]["ps"].append(bare(p["c"]))
            get = lambda k: next((re.sub(r"\s+", " ", text_of(p["c"])) for p in ps if p["k"] == k), "")
            if t := get("pn"): part = f"{titled(t).replace('Ii', 'II')}: {get('pt')[0].upper() + get('pt')[1:]}"; continue
            title = f"{get('cn').split()[-1]}. {get('ct1')}" if get("cn") else get("ct")
            self.chapter(title, None if i == 4 else "Back matter" if i == 21 else part); self.section(title, **({"extra": 1} if i == 21 else {}))
            self.body(p for p in ps if p["k"] not in ("cn", "ct", "ct1", "fn", "fnSrc", "footnote"))

    def block(self, p):
        k = p["k"]; c = p.get("c")
        if p["tag"] == "img": self.picture("OEBPS/" + p["src"].replace("../", ""), Path(p["src"]).stem); return
        n = re.match(r"\s*(\d+)\.\s*", text_of(c))
        if k in ("H1", "H2") and len(c) < 110 and not re.search(r"[.?!)]\s*\S*$", text_of(c)) or k == "H1": self.section(text_of(c))
        elif k == "H2": self.put("p", c, gap=1)
        elif k == "epiSrc": self.put("attrib", c)
        elif k == "caption": self.put("cap", c)
        elif n and k in ("NL", "NL1", "NLL", "ext1", "ext"): self.put("p", c[n.end():], mk=f"{n[1]}.")
        elif k.startswith("dia"): self.put("p", c, hang=1, **{"in": 1})
        elif k in self.IN: self.words(p, **{"in": 1})
        else: self.words(p, **({"gap": 1} if k == "noindentt" else {}))


class Economics(Marked):
    id, title, author, cover, folder = "wheelan-economics", "Naked Economics: Undressing the Dismal Science", "Charles Wheelan", "cover.jpeg", "Economics"
    edition = "Revised and updated edition. W. W. Norton & Company, 2010"; opens = "Introduction"

    def source(self, name):
        return re.sub(r'<p class="calibre45">\s*</p>(?:\s*<div[^>]*>\s*</div>)*\s*<p class="[^"]*"', '<p class="gapped"', super().source(name))

    def file(self, i): return self.read(f"Naked_Economics_split_{i:03}.html")

    def build(self):
        self.last = None
        for i in range(40, 52):
            for p in self.file(i):
                if p["tag"] == "p" and p["k"] in ("calibre62", "calibre63", "calibre64") or i > 40 and p["tag"] == "p": self.note_text(p)
        files = {i: self.file(i) for i in (9, 10, *range(14, 39, 2), 39, 11)}; self.openings = Openings([text_of(p["c"]) for ps in files.values() for p in ps if p.get("c")])
        for i, ps in files.items():
            if i in (9, 10, 11): title = {9: "Foreword", 10: "Introduction", 11: "Acknowledgments"}[i]
            else:
                at = next(j for j, p in enumerate(ps) if p["tag"] == "h2"); after = ps[at + 1]          # the second half of a title is a paragraph in italics
                if all("i" in ms for ch, ms in after["c"] if ch.strip()): ps.remove(after); after = " " + text_of(after["c"])
                else: after = ""
                title = re.sub(r"\s+", " ", text_of(ps[at]["c"]) + after)
                title = f"{(i - 12) // 2}. {title}" if i < 39 else ("Epilogue. " + title.removeprefix("Epilogue ").strip() if title != "Epilogue" else title)
            self.chapter(title, "Back matter" if i == 11 else None if i < 14 else "The book", by="Burton G. Malkiel" if i == 9 else ""); self.section(title, **({"extra": 1} if i in (9, 11) else {}))
            self.body(p for p in ps if p["tag"] != "h2")

    def block(self, p):
        k = p["k"]; c = p.get("c")
        if p["tag"] == "img": return
        if p["tag"] == "li": self.put("p", c, mk="•")
        elif k == "calibre43": self.lines(c, "attrib")
        elif k == "calibre59": self.words(p, **{"in": 1})
        else: self.words(p, **({"gap": 1} if k == "gapped" else {}))


class Statistics(Marked):
    id, title, author, cover = "spiegelhalter-art", "The Art of Statistics: How to Learn from Data", "David Spiegelhalter", "OEBPS/Images/9781541618527.jpg"
    edition = "Basic Books, 2019"; opens = "Introduction"
    LINK = r"(?:Figure|Table) \d+\.\d+|Chapter \d+"
    # Formulas that are printed as small pictures.
    MATH = {"xbar": "<i>x̄</i>", "ybar": "<i>ȳ</i>", "rootm": "√<i>m</i>", "eq1": "±100/√1,000 = 3%", "eq2": "√497", "eq3": "0.1028/√412 = 0.0050,", "in382": "<i>p</i>(<i>B</i> | <i>A</i>) = <i>p</i>(<i>A</i> | <i>B</i>) <i>p</i>(<i>B</i>) / <i>p</i>(<i>A</i>)",
            "in383": "P(<i>R</i> = <i>r</i>) = (<i>n</i> choose <i>r</i>) <i>p</i><sup>r</sup> (1 − <i>p</i>)<sup>n−r</sup>", "in383a": "√(<i>p</i>(1 − <i>p</i>)/<i>n</i>)", "in384": "(1/<i>n</i>) Σ<sub>i</sub> (<i>x</i><sub>i</sub> − <i>p</i><sub>i</sub>)²",
            "in385": "σ/√<i>n</i>", "in386": "√(SE₁² + SE₂²)", "in386a": "P(<i>X</i> ≤ <i>x</i>) = ∫<sub>−∞</sub><sup>x</sup> <i>f</i>(<i>t</i>) <i>dt</i>", "in386b": "E(<i>X</i>) = ∫<sub>−∞</sub><sup>∞</sup> <i>x f</i>(<i>x</i>) <i>dx</i>",
            "in386c": "∫<sub>A</sub><sup>B</sup> <i>f</i>(<i>x</i>) <i>dx</i>", "in388": "P(<i>X</i> = <i>x</i>) = 1/6", "in388a": "E(<i>X</i>) = 1/6 (1 + 2 + 3 + 4 + 5 + 6) = 3.5.",
            "in391": "Σ<sub>i</sub>(<i>y</i><sub>i</sub> − <i>ȳ</i>)(<i>x</i><sub>i</sub> − <i>x̄</i>) / Σ<sub>i</sub>(<i>x</i><sub>i</sub> − <i>x̄</i>)²", "in391b": "Σ<sub>i</sub>(<i>y</i><sub>i</sub> − <i>ŷ</i><sub>i</sub>)²", "in392": "<i>p̂</i><sub>i</sub>",
            "in393": "<i>m</i> = (1/<i>n</i>) Σ<i>x</i><sub>i</sub> = <i>x̄</i>.", "in393a": "(1/<i>n</i>) Σ(<i>x</i><sub>i</sub> − <i>t</i><sub>i</sub>)²", "in393b": "<i>x</i><sub>((n+1)/2)</sub>", "in394": "Σ(<i>y</i><sub>i</sub> − <i>ŷ</i><sub>i</sub>)²",
            "in395": "<i>Z</i> = (<i>X</i> − μ)/σ", "in395a": "<i>p</i>/(1 − <i>p</i>)", "in395b": "<i>p</i>/(1 − <i>p</i>)", "in395c": "<i>q</i>/(1 − <i>q</i>)", "in395d": "[<i>p</i>/(1 − <i>p</i>)] / [<i>q</i>/(1 − <i>q</i>)]", "in396": "Σ<i>u</i><sub>i</sub><i>v</i><sub>i</sub>",
            "in397": "P(<i>X</i> = <i>x</i> | μ) = <i>e</i><sup>−μ</sup> μ<sup>x</sup> / <i>x</i>!", "in404": "σ/√<i>n</i>", "in404a": "<i>s</i>/√<i>n</i>", "in405": "<i>s</i>² = (1/(<i>n</i> − 1)) Σ(<i>x</i><sub>i</sub> − <i>x̄</i>)²", "in405a": "SD(<i>X</i>) = √V(<i>X</i>)",
            "in412": "−1/√2 = −0.71", "in413": "1 − 1/6 = 5/6", "in413a": "(5/6)⁴ = 625/1296 = 0.48", "in413b": "1 − (35/36)²⁴ = 0.49", "in416": "((<i>n</i> + 1)! / (<i>r</i>! (<i>n</i> − <i>r</i>)!)) <i>p</i><sup>r</sup> (1 − <i>p</i>)<sup>n−r</sup>,"}

    def source(self, name):
        t = super().source(name); t = re.sub(r'<img[^>]*Images/Art_((?:in|eq)\d+[a-d]?|xbar|ybar|rootm)\.jpg"[^>]*>', lambda m: " " + self.MATH[m[1]] + " ", t)
        return re.sub(r'<p([^>]*)>\s*<a [^>]*href="#footnote/[^>]*>\s*\*\s*</a>\s*</p>', "", t)              # tables in words, for readers that cannot see

    def tidy(self, chars):
        chars = super().tidy(chars); chars = swap(chars, r"(?<=Neyman)—|(?<=Mother)—|(?<=Problem)—|(?<=Plan)—|(?<=Data)—(?=Analysis)|(?<=Analysis)—(?=C)", "–"); chars = swap(chars, r"(?<=\d)—(?=day|year)", "-"); t = text_of(chars)
        gone = {m.start() for m in re.finditer(r" (?= )| (?=[.,;)](?:\s|$))", t)} if re.search("[Σ∫√=]", t) else set(); return [c for i, c in enumerate(chars) if i not in gone]

    def file(self, k): return self.read(f"OEBPS/Text/{k}.xhtml")

    def build(self):
        for k in ("endnotes", "footnotes"):
            for p in self.file(k):
                if p["tag"] == "p" and p["k"].startswith(("endnote", "footnote", "list1")): self.note_text(p, [i for i in p["ids"] if re.search(r"/(en|fn)\d", i)] or None)
        # A footnote on the text of another note opens where that one is called.
        names = {Path(n).stem for n in self.z.namelist() if n.startswith("OEBPS/Text/")}; order = ["introduction", *(f"preface{i:03}" for i in range(5, 11)), *(f"chapter{i:03}" for i in range(1, 108)), "acknowledgements", "appendix001"]; order = [k for k in order if k in names]
        files = {k: self.file(k) for k in order}; self.openings = Openings([text_of(p["c"]) for ps in files.values() for p in ps if p.get("c")]); self.fig = None; self.gap = False; self.number = ""
        for k, ps in files.items():
            if k == "acknowledgements": self.chapter("Acknowledgements", "Back matter"); self.section("Acknowledgements", extra=1)
            self.body(ps)

    def block(self, p):
        k = p["k"]; c = p.get("c")
        if p["tag"] == "img":
            name = Path(p["src"]).stem; self.picture("OEBPS/" + p["src"].replace("../", ""), name, None, 900); self.fig = self.here()["blocks"][-1]; return
        t = re.sub(r"\s+", " ", text_of(c)); more = {"gap": 1} if self.gap or k.startswith("space-break") else {}; self.gap = False; n = re.match(r"\s*(\(?[\da-c]+[.)])\s*", t)
        if p["tag"] == "h5":
            if k == "chapter-number": self.number = t.split()[-1]
            elif k.startswith(("chapter-title", "preface-title")):
                title = f"{self.number}. {t}" if self.number else t; self.chapter(title, "The book" if self.number else None); self.section(title); self.targets[f"Chapter {self.number}"] = f"{self.chapters[-1]['id']}/{self.here()['id']}"
            elif k == "appendix-title": self.chapter(t, "Back matter"); self.section(t, extra=1)
            elif k == "sidebar-title": self.put("h2", plain(t))
            elif k == "sect1": self.section(t)
            elif k != "acknowledgements-title": self.problems.append(("heading", k, t))
        elif k == "pgbreak": self.gap = True
        elif k in ("caption1a", "br") or t == "*": return
        elif k == "tab-n": self.table = t
        elif k in ("caption", "tab-t"):
            c = plain(self.table + ". ", "b") + c if k == "tab-t" else c; name = re.match(r"(Figure|Table) \d+\.\d+", text_of(c))
            i = text_of(c).find("\n"); c = c[:i] + plain(". ", "b") + c[i + 1:] if 0 < i < 14 else c
            self.fig["alt"] = text_of(c)[:160]; self.put("cap", [(" " if ch == "\n" else ch, ms) for ch, ms in c])
            if name: self.targets[name[0]] = f"{self.here()['id']}/{self.fig['id']}"
        elif k.startswith("tab-note"): self.put("cap", c)
        elif t.startswith("• "): self.put("p", c[2:], mk="•")
        elif n and k.startswith(("nl-list", "ul-list")): self.put("p", c[n.end():], mk=n[1])
        elif k.startswith("attribution"): self.put("attrib", c)
        elif k in ("sec", "HB1"): self.put("h2", plain(titled(t)))
        elif k.startswith("eq"): self.put("p", c, mid=1)
        elif k.startswith(("blockquote", "gloss-sub", "gloss2", "hang")): self.words(p, **{"in": 1})
        elif k == "gloss": self.put("p", c, hang=1)
        else: self.words(p, **more)


def find(path):
    if Path(path).suffix.lower() != ".epub": return None
    try: z = zipfile.ZipFile(path); opf = " ".join(z.read(n).decode() for n in z.namelist() if n.endswith(".opf"))
    except Exception: return None
    return next((b for keys, b in ((("Naked Money",), Money), (("Naked Economics",), Economics), (("The Art of Statistics", "Spiegelhalter"), Statistics)) if all(k in opf for k in keys)), None)
