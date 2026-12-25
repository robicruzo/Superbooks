"""Benedict Anderson, Imagined Communities, from the EPUB of Verso's revised edition of 2006.

The notes open from their numbers and stand again at the end of each chapter, and the pages they mention lead there.
"""
import html, re, zipfile
from pathlib import Path
from import_dostoyevsky import text_of, trim
from import_econbooks import plain, title_case
from import_kafka import OFFSET, Edition

class Imagined(Edition):
    id, title, author = "imagined", "Imagined Communities: Reflections on the Origin and Spread of Nationalism", "Benedict Anderson"
    edition, front, shelf = "Revised edition, Verso, 2006", "cover1.jpeg", None
    root = "OEBPS/"; mend = {"communistnationalist": "communist-nationalist", "GeoBody": "Geo-Body", "masterly<i": "masterly <i", "Komunitas-KomunitasTerbayang": "Komunitas-Komunitas Terbayang", "1868– 1910": "1868–1910"}

    def build(self):
        files = sorted(n[6:] for n in self.z.namelist() if re.match(r"OEBPS/\d\d_9781844674848_(preface|chapter)", n))
        for i, f in enumerate(files):
            self.first_note = len(self.terms); ps = self.read(f); head = ps[0]; c = trim(head["c"]); star = next((k for k, (_, ms) in enumerate(c) if any(m[0] == "@" for m in ms)), None)
            name = re.sub(r"\s*\*$", "", self.flat(head)); self.chapter(name, None, f"Chapter {i}" if 0 < i < 12 else "", head)
            if star is not None: self.put(None, "p", plain("About this chapter") + [(ch, ms) for ch, ms in c[star:]], mid=1)
            self.body(ps[1:])
        self.links()

    def body(self, ps):
        notes = None
        for p in ps:
            if p["tag"] == "table": self.verses(p); continue
            k = p["k"]; c = trim(p["c"]); t = text_of(c)
            if k == "fnote":
                at = next((x for x in c[0][1] if x[0] == "@"), None) if not notes or re.match(r"[\d*]", t) else None
                m = re.match(r"(\d+|\*+|†)\.?\s*", t)
                if not notes: self.section("Notes", p, extra=1); notes = True
                if at and m: self.note(p, m[1], c[m.end():], at)
                elif "\n" in t: self.stanza(p, c)
                else: self.more(p)
            elif k == "h1": self.section(title_case(t), p)
            elif k == "h3b": self.put(p, "p", c, mid=1, **{"in": 1})
            elif k == "calibre7": self.put(p, "p", c, verse=1, **{"in": 1})
            elif k == "right": self.signed(p)
            elif k == "center": self.put(p, "p", c, mid=1, **{"in": 1})
            elif {"block", "blockquote"} & set(p["within"]): self.put(p, "p", c, **{"in": 1})
            else: self.put(p, "p", c)

    def stanza(self, p, c):
        """Verse inside a note."""
        self.terms[f"n{len(self.terms)}"]["def"] += plain("\n") * 2 + c; self.put(p, "p", c, verse=1, **{"in": 1})

    def verses(self, p):
        """The note that's set as a table: a stanza, and what it means."""
        cells = [c for row in p["rows"] for c in row if text_of(c["c"]).strip()]; c = trim(cells[0]["c"]); at = next(x for x in c[0][1] if x[0] == "@")
        body = trim(cells[1]["c"]); key = f"n{len(self.terms) + 1}"; self.terms[key] = {"term": re.match(r"\d+", text_of(c))[0], "def": body}; self.put(p, "p", plain(self.terms[key]["term"], at) + plain(". ") + body, verse=1, hang=1)
        for i in cells[0]["ids"]: self.byid[i] = key
        for x in cells[2:]: self.stanza(p, trim(x["c"]))


def find(path):
    if Path(path).suffix.lower() != ".epub": return False
    try: return "OEBPS/09_9781844674848_chapter_01.html" in zipfile.ZipFile(path).namelist()
    except Exception: return False
