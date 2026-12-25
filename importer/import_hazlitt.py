"""Henry Hazlitt, Economics in One Lesson, from Crown's EPUB. It joins the other introductions to economics in their folder.

Footnotes open from their numbers and stand at the end of the chapter that calls them. The one table, a picture in the
EPUB, is typed out below.
"""
import re, zipfile
from pathlib import Path
from import_dostoyevsky import text_of, trim
from import_econbooks import FOLDER, plain, title_case
from import_kafka import Edition
from openings import Openings

NAME = "Hazl_9780307760623_epub_{}_r1"
PARTS = {1: "Part One: The Lesson", 2: "Part Two: The Lesson Applied", 26: "Part Three: The Lesson After Thirty Years"}
YEARS = "First Second Third Fourth Fifth Sixth Seventh Eighth Ninth Tenth Eleventh".split()


class Hazlitt(Edition):
    id, title, author = "econ-hazlitt", "Economics in One Lesson", "Henry Hazlitt"
    edition, shelf, front, root = "Revised edition of 1979, Three Rivers Press", FOLDER, f"OEBPS/images/{NAME.format('cvi')}.jpg", "OEBPS/"
    mend = {"industires": "industries", "optimisim": "optimism", "ex-propriatory": "expropriatory", "p.x</": "p. x</", "Holland, 111.:": "Holland, Ill.:"}

    def clean(self, t, f): return re.sub(r'(<h1 class="chapter"[^>]*>(?:<a [^>]*/>)*)<strong>Chapter [IVXL]+</strong><br/>', r"\1", t)

    def build(self):
        files = [NAME.format(x) + ".htm" for x in ("prf1", "prf2", *(f"c{n:02}" for n in range(1, 27)), "bm1")]
        self.open = Openings([re.sub(r"<[^>]+>", "", self.z.read(self.root + f).decode()) for f in files]); part = None
        self.one("prf1"); self.one("prf2")
        for n in range(1, 27): part = PARTS.get(n, part); self.one(f"c{n:02}", part, f"Chapter {n}")
        self.one("bm1", "Back matter", extra=1)

    def one(self, f, part=None, label="", **extra):
        head, *ps = self.read(NAME.format(f) + ".htm"); fresh = True
        self.chapter(title_case(self.flat(head, " ").upper()).replace("-The-", "-the-"), part, label, head, **extra)
        for p in ps:
            c = trim(p["c"])
            if "￼" in text_of(c):
                self.put(p, "table", rows=[[plain(x, "b") for x in ("Year", "Total production", "Consumers’ goods produced", "Capital goods produced")],
                         *([plain(x) for x in (y, f"{100 + 2.5 * i:g}", f"{80 + 2 * i}", f"{20 + i / 2:g}" + "*" * (not i))] for i, y in enumerate(YEARS))])
                self.put(p, "p", plain("* This of course assumes the process of saving and investment to have been already under way at the same rate."), fn=1)
            elif p["tag"] == "h2": self.put(p, "h2", c)
            elif "footnote" in p["within"]:
                m = re.match(r"(\d+)\s*", text_of(c))
                if m: self.note(p, m[1], c[m.end():], foot=True)
                else: self.terms[f"n{len(self.terms)}"]["def"] += plain(" ") + c
            elif p["k"] == "right": self.put(p, "attrib", c)
            else: self.put(p, "p", self.open(c) if fresh else c, **({"in": 1} if "block" in p["within"] else {})); fresh = False


def find(path):
    if Path(path).suffix.lower() != ".epub": return False
    try: return "Hazl_9780307760623_epub_opf_r1.opf" in zipfile.ZipFile(path).namelist()
    except Exception: return False
