"""Two histories of the ancient Mediterranean, each from its publisher's EPUB: Eric H. Cline's 1177 B.C. and Roderick Beaton's
The Greeks.

A note opens where its number stands, and is listed at the end of its section.
"""
import re, zipfile
from pathlib import Path
from common import squash
from import_dostoyevsky import text_of, trim
from import_ideas import bare
from import_novels import plain
from import_worlds import World
from orwell_capitals import titled


class Cline(World):
    id, title, author, cover = "cline-1177", "1177 B.C.: The Year Civilization Collapsed", "Eric H. Cline", "cover.jpeg"
    edition = "Turning Points in Ancient History. Princeton University Press, 2014"; opens = "Prologue. The Collapse of Civilizations: 1177 BC"
    TITLES = (("Bc", "BC"), ("Iii", "III"), ("El-Beida", "el-Beida"), ("Syria/canaan", "Syria/Canaan"))
    # The two tables are pictures in the book, the first on its side. A line has a century's cells, and "+" parts the names in one.
    KINGS = """Century|Egyptian|Hittite|Assyrian|Babylonian|Mitanni|Ugarit|Other
18th||||Hammurabi|||Zimri-Lim (Mari)
17th||Hattusili I+Mursili I|||||
16th|Seknenre+Kahmose+Ahmose I+Thutmose I+Thutmose II||||||Khyan (Hyksos)+Apophis (Hyksos)
15th|Hatshepsut+Thutmose III|Tudhaliya I/II|||Saushtatar||Kukkuli (Assuwa)
14th|Amenhotep III+Akhenaten+Tutankhamen+Ay|Suppiluliuma I+Mursili II|Adad-nirari I+Assur-uballit|Kurigalzu I+Kadashman-Enlil I+Burna-Buriash II+Kurigalzu II|Shuttarna II+Tushratta+Shattiwaza|Ammistamru I+Niqmaddu II+Niqmepa|Tarkhundaradu (Arzawa)
13th|Ramses II+Merneptah|Mursili II (cont’d)+Muwattalli II+Hattusili III+Tudhaliya IV+Suppiluliuma II|Tukulti-Ninurta I|Kashtiliashu||Niqmepa (cont’d)+Ammistamru II+Niqmaddu III+Ammurapi|Shaushgamuwa (Amurru)
12th|Ramses III|Suppiluliuma II (cont’d)||||Ammurapi (cont’d)|Shutruk-Nahhunte (Elam)"""
    AREAS = """Area|Ancient name #1|Ancient name #2|Ancient name #3
Cyprus|Alashiya||
Mainland Greece|Tanaja|Ahhiyawa|Hiyawa
Crete|Keftiu|Caphtor (Kaptaru)|
Troy/Troad|Assuwa (?)|Isy (?)|Wilusa
Canaan|Pa-ka-na-na|Retenu|
Egypt|Misraim||"""

    def file(self, i): return [p for p in self.read(f"index_split_{i:03}.html") if not (p["tag"] == "img" and re.search("00002|00019|00011", p["src"]))]

    def name(self, chars):
        t = titled(re.sub(r"\s+", " ", text_of(chars)).strip())
        for a, b in self.TITLES: t = re.sub(rf"\b{a}\b", b, t)
        return t

    def build(self):
        for p in self.file(24):
            m = re.match(r"(\d+)\s*\.\s*", text_of(p.get("c", [])))
            if m: self.note(p["ids"], m[1], [bare(p["c"])[m.end():]])
        self.alone("Dedication"); self.put("p", self.file(4)[0]["c"], mid=1)
        self.alone("Map"); self.body(self.file(5))
        self.alone("Series Editor’s Foreword", "Barry Strauss"); self.body(self.file(8)[1:-1])
        self.alone("Preface"); self.body(self.file(9)[1:]); self.alone("Acknowledgments"); self.body(self.file(10)[1:])
        ps = self.file(12); t = "The Collapse of Civilizations: 1177 BC"; self.chapter(f"Prologue. {t}", "1177 B.C."); self.section(t); self.body(ps[3:])
        for i, act in ((14, "Act I"), (16, "Act II"), (18, "Act III"), (20, "Act IV")):
            ps = self.file(i); assert text_of(ps[0]["c"]).upper() == act.upper(), ps[0]
            t = self.name([(" " if c == "\n" else c, m) for c, m in ps[1]["c"]]); self.chapter(f"{act}. {t}", "1177 B.C."); self.section(t); self.body(ps[2:])
        ps = self.file(21); t = self.name(ps[1]["c"]); self.chapter(f"Chapter Five. {t}", "1177 B.C."); self.section(t); self.body(ps[2:])
        ps = self.file(22); t = self.name(ps[1]["c"]); self.chapter(f"Epilogue. {t}", "1177 B.C."); self.section(t); self.body(ps[2:])
        self.alone("Dramatis Personae", part="Back matter"); self.body(self.file(23)[1:])
        self.alone("Bibliography", part="Back matter"); self.body(self.file(25)[1:])

    def body(self, ps):
        rest = False
        for i, p in enumerate(ps):
            k = p["k"]; c = p.get("c"); more = {"gap": 1} if rest else {}
            if p["tag"] == "img":
                if "00009" in p["src"]: rest = True; continue          # a small ornament
                n = Path(p["src"]).stem
                if table := {"00018": self.KINGS, "00010": self.AREAS}.get(n): self.put("table", rows=[[[[x.replace("+", ", "), "b" if not i else "i" if j and n == "00010" else ""]] if x else [] for j, x in enumerate(r.split("|"))] for i, r in enumerate(table.split("\n"))]); continue
                self.picture(p["src"], f"i{int(n)}", None, 1100 if n in ("00008", "00020", "00006") else 800); b = self.here()["blocks"][-1]
                b["alt"] = next((text_of(q["c"]) for q in ps[i + 1:] if q["k"] == "calibre_12"), ""); continue
            rest = False
            if k == "calibre_4": self.section(self.name(c))
            elif k in ("calibre_12",): self.put("cap", c)
            elif k == "calibre_1": self.put("cap", [(" " if ch == "\n" else ch, m) for ch, m in c])
            elif k in ("calibre_54", "calibre_55"): self.put("p", [(" " if ch == "\n" else ch, m) for ch, m in c], hang=1)
            elif k in ("calibre_50", "calibre_51"): self.put("p", c, hang=1)
            elif k in ("calibre_47", "calibre_48"): m = re.match(r"([1-9A-Z]\.)\s*", text_of(c)); self.put("p", c[m.end():], mk=m[1])
            elif text_of(c) in ("Major Observations", "Discussion of Possibilities"): self.put("h2", plain(text_of(c)))
            elif p["quoted"]: self.words(p, **{"in": 1})
            elif k == "calibre_49": self.put("p", c, mid=1)
            else: self.words(p, **more)


class Beaton(World):
    id, title, author, cover = "beaton-greeks", "The Greeks: A Global History", "Roderick Beaton", "OPS/images/9780571353583_cover_epub.jpg"
    edition = "Faber & Faber, 2021"; opens = "Preface"; LINK = r"Chapter \d+\b"

    def source(self, name):
        """The page numbers go. The lines of a stanza become one paragraph, and a quotation says that it is one."""
        t = re.sub(r'<span class="pagebreak-rw"[^>]*>[^<]*</span>', "", super().source(name))
        def stanza(m):
            lines = re.findall(r"<p([^>]*)>(.*?)</p>", m[1], re.S); by = [x for a, x in lines if "attribution" in a]
            return '<p class="verse">' + "<br/>".join(x for a, x in lines if "attribution" not in a) + "</p>" + "".join(f'<p class="attribution-rw">{x}</p>' for x in by)
        t = re.sub(r'<div class="poem-rw stanza-rw"[^>]*>(.*?)</div>', stanza, t, flags=re.S)
        t = re.sub(r'<div class="block-rw extract-rw[^>]*>(.*?)</div>', lambda m: re.sub(r"<p\b[^>]*>", '<p class="extract">', m[1]), t, flags=re.S)
        t = re.sub(r'<div class="paras-rw decoration-rw.*?</div>', '<p class="star">*</p>', t, flags=re.S)
        return re.sub(r"<(/?)ul\b[^>]*>", "", t)

    def file(self, i): return self.read(next(n for n in self.z.namelist() if n.startswith(f"OPS/s{i:03}")))
    def name(self, t): return re.sub(r"(?<=‘)[a-z]", lambda m: m[0].upper(), titled(re.sub(r"\s+", " ", t).strip()))

    def build(self):
        ps = self.file(29); cut = next(i for i, p in enumerate(ps) if text_of(p.get("c", [])).startswith("Chapter 1:"))
        for p in ps[cut:]:
            m = re.match(r"(\d+)\.\s*", text_of(p["c"]))
            if p["tag"] == "p": self.note([i for i in p["ids"] if "num-note" in i], m[1], [bare(p["c"])[m.end():]])
        self.alone("Dedication"); self.body(self.file(4)); self.alone("Epigraphs"); self.body(self.file(5), quoted=True)
        self.alone("Author’s Note"); self.body(self.file(8)[1:])
        self.alone("Preface", extra=0); self.body(self.file(9)[1:])
        for n in range(1, 16):
            num, head, dates, *rest = self.file(n + 9); assert text_of(num["c"]) == str(n); t = self.name(text_of(head["c"]))
            self.chapter(f"{n}. {t}", "The Greeks"); self.section(text_of(dates["c"])); self.targets[f"Chapter {n}"] = self.here()["id"]; self.body(rest)
        self.alone("Epilogue", extra=0, part="The Greeks"); self.body(self.file(25)[1:])
        self.alone("Plates", part="Back matter"); self.body(self.file(32))
        self.alone("Further Reading", part="Back matter"); self.body(self.file(30)[1:], hang=True)
        self.alone("Acknowledgements", part="Back matter"); self.body(self.file(26)[1:])
        self.alone("Maps, Illustrations and Credits", part="Back matter"); self.put("h2", plain("Maps")); self.body(self.file(7)[1:]); self.put("h2", plain("Illustrations")); self.body(self.file(27)[1:]); self.put("h2", plain("Permissions")); self.body(self.file(28)[1:])
        self.alone("About the Notes", part="Back matter"); self.body(ps[1:cut])
        self.alone("About the Author", part="Back matter"); self.body(self.file(33)[1:])

    def body(self, ps, quoted=False, hang=False):
        rest = False
        for i, p in enumerate(ps):
            k = p["k"]; c = p.get("c"); more = {"gap": 1} if rest else {}
            if p["tag"] == "tr":
                row = [self.runs(x) for x in p["cells"]]; bs = self.here()["blocks"]
                if bs[-1]["t"] == "table": bs[-1]["rows"].append(row)
                else: self.put("table", rows=[row])
                continue
            if p["tag"] == "img":
                self.picture("OPS/" + p["src"], Path(p["src"]).stem.replace("_online", ""), None, 900); self.here()["blocks"][-1]["alt"] = text_of(ps[i + 1]["c"]); continue
            if k == "star": rest = True; continue
            rest = False
            if not text_of(c).strip(): continue
            if re.match(r"h\d", p["tag"]): self.put("h2", plain(self.name(text_of(c))))
            elif k == "caption-rw": self.put("cap", c)
            elif k == "attribution-rw": self.put("attrib", c)
            elif k == "verse": self.put("p", c, verse=1, **{"in": 1})
            elif k == "extract" or quoted: self.words(p, **{"in": 1})
            elif p["tag"] == "li": self.put("p", c, mk="•")
            elif hang: self.put("p", c, hang=1)
            else: self.words(p, **more)

    def runs(self, chars): return squash(self.marks(trim(chars)))


def find(path):
    if Path(path).suffix.lower() != ".epub": return None
    try: z = zipfile.ZipFile(path); opf = " ".join(z.read(n).decode() for n in z.namelist() if n.endswith(".opf"))
    except Exception: return None
    return next((b for key, b in (("0691208018", Cline), ("9780571353583", Beaton)) if key in opf), None)
