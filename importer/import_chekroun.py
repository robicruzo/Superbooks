"""Amélie Chekroun's The Conquest of Ethiopia, from the English EPUB made of our own translation of La conquête de l'Éthiopie (CNRS Éditions, 2023).

A note opens where its number stands, and is listed at the end of its section. The list of figures leads to each figure.
"""
import re, zipfile
from pathlib import Path
from import_dostoyevsky import text_of
from import_ideas import bare
from import_words import Marked


class Chekroun(Marked):
    id, title, author, cover = "chekroun-conquest", "The Conquest of Ethiopia: A Jihad in the Sixteenth Century", "Amélie Chekroun", "OEBPS/Images/cover.jpeg"
    edition = "CNRS Éditions, Paris, 2023. Translated from the French by Claude, 2026"; opens = "Introduction"; LINK = r"\bChapter [1-7]\b"
    FRONT, BACK = ("003", "005", "006"), ("016", "017", "018", "019", "020", "021", "023")

    def build(self):
        for p in self.file("notes"):
            if p["tag"] == "p": self.note_text(p)
        self.figures = {}
        for n in (*self.FRONT, *(f"{i:03}" for i in range(7, 16)), *self.BACK):
            ps = self.file(n); title = text_of(ps.pop(0)["c"]); m = re.match(r"Chapter (\d): (.*)", title); apart = n in self.FRONT + self.BACK
            self.chapter(f"{m[1]}. {m[2]}" if m else title, None if n in self.FRONT else "Back matter" if n in self.BACK else "The book")
            if m: self.targets[f"Chapter {m[1]}"] = f"{self.chapters[-1]['id']}.1"
            self.flat = apart
            if apart or ps[0]["tag"] != "h2": self.section(self.chapters[-1]["title"], **({"extra": 1} if apart else {}))
            self.sub = "h2" if apart or any(p["tag"] == "h2" for p in ps) else None         # the conclusion has only small headings
            self.body(ps)
        for s in (s for c in self.chapters for s in c["sections"]):
            for b in s["blocks"]:
                if b["t"] == "table": b.update(hd=1, lay=["l"] * len(b["rows"][0]))

    def file(self, k): return self.read(f"OEBPS/{k}.xhtml")

    def block(self, p):
        k = p["k"]; c = p.get("c"); here = self.here()
        if p["tag"] == "img": self.picture(p["src"], Path(p["src"]).stem, None, 1100); return
        t = text_of(bare(c))
        if p["tag"] in ("h2", "h3"):
            if (p["tag"] == "h2" and not self.flat) or not self.sub: self.section(t)
            else: self.put("h2", c)
        elif k in ("cap", "tabcap"):
            if here["blocks"] and here["blocks"][-1]["t"] == "fig": here["blocks"][-1]["alt"] = re.sub(r"\d{3,4}$", "", t)
            self.figures[self.key(t)] = here["id"]; self.put("cap", c)
        elif k == "fig":
            if to := self.figures.get(self.key(t)): c = [(ch, (*ms, f"to:{to}")) for ch, ms in c]
            else: self.problems.append(("figure not found", t))
            self.put("p", c)
        elif k == "key": self.put("cap", c)          # what the French words in the picture mean
        elif k == "by": self.put("attrib", c)
        elif k == "quote": self.put("p", c, **{"in": 1})
        else: self.put("p", c)

    def key(self, t): return re.sub(r"\W|(?<=\D)\d{3}$", "", t).lower()

    def picture(self, src, name, caption=None, most=1100): super().picture(f"OEBPS/{src}", name, caption, most)


def find(path):
    try: return Chekroun if Path(path).suffix.lower() == ".epub" and b"chekroun-conquest-en" in zipfile.ZipFile(path).read("OEBPS/content.opf") else None
    except (KeyError, OSError, zipfile.BadZipFile): return None
