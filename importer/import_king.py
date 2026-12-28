"""Stephen King, On Writing, from Scribner's EPUB.

The numbers of its sections are pictures, so they're counted here instead. Its examples are in bold: they become
indented quotations. The marked-up pages of "1408" stay pictures, because King's corrections are the point of them.
"""
import re, zipfile
from pathlib import Path
import pymupdf
from import_dostoyevsky import text_of, trim
from import_econbooks import plain
from import_kafka import Edition, Reader

RAG = "Two typed pages: the front of Dave’s Rag, December 29, 1959, and the start of Jumper, a story in three parts by Steve King"
GOULD = ("John Gould’s corrections to King’s story about Bob Ransom. He cut “well-loved”, “known as ‘Bullet’ Bob for both his size and accuracy” and “Plus”",
         "The end of the story. Gould cut “knight-like”, and changed “thinclads” to “players” and “the years of Korea” to “1953”")


class Pages(Reader):
    """The EPUB marks where each printed page ends, not where it begins."""
    PAGE = r"page_(\d+)$"; number = staticmethod(lambda page: int(page) + 1)


class King(Edition):
    id, title, author = "king-writing", "On Writing: A Memoir of the Craft", "Stephen King"
    edition, shelf, reader, offset, begins = "Scribner, 2000", None, Pages, 0, "First Foreword"
    root, images, front = "ops/xhtml/", "ops/images/", "ops/images/9780743211536.png"
    mend = {"sawOstermeyer": "saw Ostermeyer", "sitting inone": "sitting in one", "sank alittle": "sank a little", "lawyer alongagain": "lawyer along again", "And evenif": "And even if",
            "off-theshoulder": "off-the-shoulder", "contemp tuously": "contemptuously", "twelve-hundredword": "twelve-hundred-word", "seniorclass": "senior-class",
            "June 19, 1999 Dear :": "June 19, 1999", "day in and day out.</strong>": "day in and day out.&#8221;</strong>", "<strong>&#8221; Big Tony": "<strong>Big Tony",
            "too, man!&#8221;This last": 'too, man!&#8221;</p><p class="attribution">&#8212;Tom Wolfe, <em>Bonfire of the Vanities</em></p><p class="noindent">This last',
            "Check out the following:</p>\n<p class=\"attribution\">&#8212;Tom Wolfe, <em>Bonfire of the Vanities</em></p>": "Check out the following:</p>"}

    def clean(self, t, f): return re.sub(r"&#8212; (?=[\w&])", "&#8212;", t)       # a space left where a line ended

    def build(self):
        rag = self.read("halftitle.html"); ps = self.read("copyright.html")
        self.page = 2; self.chapter("Author’s Note", "Introductory", extra=1)
        self.picture(next(p for p in self.pics(rag) if p["src"] == "img01_1-3.png"), RAG)
        at = next(i for i, p in enumerate(ps) if p["tag"] == "h2")
        for p in ps[at + 1:]:
            if p["tag"] == "h2": self.section(self.flat(p), p, extra=1)
            else: self.put(p, "p", p["c"])
        said = self.read("fm01.html"); parts = [[]]
        for p in self.read("foreword1.html"):
            if self.flat(p) in ("First Foreword", "Second Foreword", "Third Foreword", "C.V."): parts.append([p])
            else: parts[-1].append(p)
        for n, (head, *ps) in enumerate(parts[1:4]):
            self.chapter(self.flat(head), "Introductory", p=head)
            if not n: self.chapters[-1]["epigraph"] = [{"q": q["c"], "by": by["c"]} for q, by in zip(said[::2], said[1::2])]
            self.prose(ps)
        self.one("ch01", "C.V.", "The book", 38); self.one("ch02", "What Writing Is", "The book"); self.one("ch03", "Toolbox", "The book", 5)
        self.one("ch04", "On Writing", "The book", 16); self.one("ch05", "On Living: A Postscript", "The book", 7)
        self.one("furthermoreptI", "Door Shut, Door Open", "And Furthermore"); self.one("furthermoreptII", "A Booklist", "And Furthermore")

    def picture(self, p, alt):
        """The pictures are small, so they're shown larger than they are: the writing on them has to be readable."""
        super().picture(p, alt); b = self.chapters[-1]["sections"][-1]["blocks"][-1]; pix = pymupdf.Pixmap(self.out / "fig" / b["src"])
        b["w"], b["h"] = round(pix.width * 1.5), round(pix.height * 1.5)

    def pics(self, ps):
        """Pictures that stand in a paragraph of their own."""
        return [{**p, "src": p["pic"]} for p in ps if p.get("pic") and text_of(p["c"]).strip() == "￼"]

    def one(self, f, title, part, count=0):
        ps = self.read(f"{f}.html"); head = ps.pop(0) if ps[0]["tag"] == "h2" else None
        self.chapter(title, part, p=ps[0]); self.n = 0; self.prose(ps)
        if count and self.n != count: self.problems.append(("sections", title, self.n))

    def prose(self, ps):
        fresh, letter = True, False
        for i, p in enumerate(ps):
            c, k, t = trim(p["c"]), p["k"], self.flat(p); after = ps[i + 1] if i + 1 < len(ps) else None
            if p["tag"] == "h3": self.n += 1; self.section(str(self.n), p); fresh = True; continue
            if p.get("pic"):
                n = p["pic"][6:9]; pic = self.pics([p])[0]
                self.picture(pic, GOULD[n == "057"] if n in ("056", "057") else f"Page {int(n) - 275} of 7 of the first draft of “1408”, with King’s corrections by hand"); fresh = False; continue
            if m := re.match(r"\*(?!\*)", t) if any(x.partition("#")[2].startswith("ch04fn") for x in p["ids"]) and t.startswith("*") else None:
                self.note(p, "*", c[1:], foot=True); continue
            if t.startswith("Common tools go on top."): self.n += 1; self.section("1", p); fresh = True      # the EPUB leaves its number out
            if t == "June 19, 1999": letter = True
            bold = all("b" in ms for ch, ms in c if ch.strip())
            if bold: c = [(ch, tuple(m for m in ms if m != "b")) for ch, ms in c]
            verse = "\n" in text_of(c) and k != "noindent" or "\n" in text_of(c) and "i" in c[0][1]
            if bold and t == "The Hotel Story": self.put(p, "h2", c)
            elif k == "attribution": self.put(p, "attrib", c)
            elif m := re.match(r"(\d)\. ", t): self.put(p, "p", c[m.end():], mk=m[1] + ".")
            elif self.chapters[-1]["title"] == "A Booklist" and re.match(r"[^:“]{3,40}: ", t) and any("i" in ms for _, ms in c): self.put(p, "p", c, hang=1)
            elif re.match("A G(?i:radual Canticle)", t): self.put(p, "p", plain("A Gradual Canticle for Augustine"), **{"in": 1})
            elif bold or letter or verse or k in ("blockquote", "indenthanging1") or after and after["k"] == "attribution" and k == "noindent1" or re.match(r"(Stan|1st Beatnik): ", t):
                self.put(p, "p", c, **{"in": 1}, **({"verse": 1} if verse else {}))
            else: self.put(p, "p", c, **({"gap": 1} if k == "noindent1" and not fresh and self.gap(ps[i - 1]) else {}))
            fresh = False
            if t == "Sincerely yours,": letter = False

    def gap(self, before):
        """Space above a paragraph means a pause, unless a quotation or picture comes before it."""
        return not before.get("pic") and before["k"] not in ("blockquote", "indenthanging1", "attribution") and not all("b" in ms for ch, ms in before["c"] if ch.strip())


def find(path):
    if Path(path).suffix.lower() != ".epub": return False
    try: return "ops/9780743211536.opf" in zipfile.ZipFile(path).namelist()
    except Exception: return False
