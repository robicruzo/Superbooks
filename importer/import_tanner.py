"""Michael Tanner, Nietzsche: A Very Short Introduction, from Oxford's EPUB.

The book has no notes. The page numbers in its index have no links in the EPUB, so they get them here.
"""
import re, zipfile
from pathlib import Path
from import_dostoyevsky import text_of, trim
from import_econbooks import plain
from import_kafka import Edition


def paged(book, c):
    """Every page number in an index entry leads to its page: also the 8 of "85–8"."""
    t = text_of(c); starts = {}
    for i, to in book.at.items():
        if m := re.search(r"#page_?(\d+)$", i): starts.setdefault(int(m[1]), to)
    for m in re.finditer(r"(?<![\d(])(\d+)(?:–(\d+))?", t):
        first = m[1]; last = m[2] and first[:max(0, len(first) - len(m[2]))] + m[2]
        for k, n in ((1, first), (2, last)):
            if not n: continue
            if int(n) not in starts: book.problems.append(("index page", t[:40], n)); continue
            book.at[f"page#{n}"] = starts[int(n)]; c[m.start(k):m.end(k)] = [(ch, (*ms, f"@page#{n}")) for ch, ms in c[m.start(k):m.end(k)]]
    return c


class Tanner(Edition):
    id, title, author = "tanner-nietzsche", "Nietzsche: A Very Short Introduction", "Michael Tanner"
    edition, shelf = "Oxford University Press, 2000", "Friedrich Nietzsche"
    root, images, front = "ops/xhtml/", "ops/images/", "ops/images/9780192854148.jpg"
    mend = {"from the<br/>epigraph": "from the epigraph"}

    def build(self):
        self.page = 1; love = self.read("dedication.html"); self.chapter("Opening pages", p=love[0], extra=1); self.put(love[0], "p", love[0]["c"], mid=1)
        head, *ps = self.read("abbreviations.html"); self.section("Abbreviations", head, extra=1); self.prose(ps)
        for n in range(1, 10): self.one(f"chapter{n:03}", "Chapters", f"Chapter {n}")
        self.one("postlude", "Closing")
        for f in ("references", "further", "note"): self.one(f, "Back matter", extra=1)
        head, *ps = self.read("index.html"); self.chapter("Index", "Back matter", p=head, extra=1); letter = False
        for p in ps:
            if p["k"] == "indexmain1": letter = True; continue
            self.put(p, "p", paged(self, trim(p["c"])), hang=1, **({"in": 1} if p["k"].startswith("indexsub") else {}), **({"gap": 1} if letter else {})); letter = False

    def one(self, f, part, label="", **extra):
        head, *ps = self.read(f"{f}.html"); self.chapter(self.flat(head, ": ").replace(f"{label}: ", "") if label else self.flat(head, ": "), part, label, head, **extra); self.prose(ps)

    def prose(self, ps):
        for p in ps:
            k = p["k"]; blocks = self.chapters[-1]["sections"][-1]["blocks"]
            if p["tag"] == "table": self.table(p)
            elif p["tag"] == "h3": self.section(self.flat(p), p)
            elif k == "attribute": self.put(p, "attrib", p["c"])
            elif k == "blockquote":                                 # a further line of the verse above
                b = blocks[-1]; b["c"] += plain("\n") + trim(p["c"]); b["verse"] = 1; self.mark(p, f"{self.chapters[-1]['sections'][-1]['id']}/{b['id']}")
            elif k == "blockquotet": self.put(p, "p", p["c"], **{"in": 1})
            else: self.put(p, "p", p["c"], **({"hang": 1} if k == "refentry" else {}))


def find(path):
    if Path(path).suffix.lower() != ".epub": return False
    try: return "ops/images/9780192854148.jpg" in zipfile.ZipFile(path).namelist()
    except Exception: return False
