"""Four books on words: Lane Greene's You Are What You Speak and Talk on the Wild Side, James Turner's Philology, and
Roget's Thesaurus of Words for Writers, each from its publisher's EPUB.

A note opens where its number stands, and is listed at the end of its section.
"""
import html, json, re, zipfile
from pathlib import Path
from import_dostoyevsky import text_of, trim
from import_ideas import bare, strip, swap
from import_novels import plain
from import_worlds import World
from openings import Openings
from orwell_capitals import titled


class Marked(World):
    """Places are known by file and id together, since ids repeat from file to file. Notes may be called by daggers too."""
    MARK = r"\s*(?:\d+|[*†‡§¶#]{1,3})\.?\s*"

    def source(self, name):
        stem = Path(name).stem; t = super().source(name)
        t = re.sub(r'(<[^>]*?\s)id="([^"]*)"', rf'\1id="{stem}/\2"', t)
        t = re.sub(r'href="([^"#]*)#([^"]*)"', lambda m: f'href="#{Path(m[1]).stem or stem}/{m[2]}"', t)
        return re.sub(r"(</?)h6\b", r"\1h3", t)

    def body(self, ps):
        for p in ps:
            if p["tag"] == "tr":
                row = [self.squash(c) for c in p["cells"]]; bs = self.here()["blocks"]
                if bs and bs[-1]["t"] == "table": bs[-1]["rows"].append(row)
                else: self.put("table", rows=[row])
            else: self.block(p)

    def squash(self, chars):
        from common import squash
        return squash(self.marks(trim(chars)))

    def opened(self, c):
        """The capitals a chapter begins with, in ordinary letters and weight."""
        n = len(self.openings.log); c = self.openings(strip(c, "b")); return c

    def note_text(self, p, ids=None):
        """A note begins with its mark. What has none goes on with the last."""
        t = text_of(p["c"]); m = re.match(rf"{self.MARK}(?=\S)", t) or re.match(r"\s*(?:\d+\.|[*†‡§¶#]{1,3})\s*", t)
        if m and (ids or p["ids"]): self.last = ids or p["ids"]; self.note(self.last, m[0].strip(" ."), [bare(p["c"])[m.end():]])
        else: self.notes[self.last[0]]["ps"].append(bare(p["c"]))


class Speak(Marked):
    id, title, author, cover = "greene-speak", "You Are What You Speak: Grammar Grouches, Language Laws, and the Politics of Identity", "Robert Lane Greene", "OEBPS/images/Gree_9780440339762_epub_cvi_r1.jpg"
    edition = "Random House, 2011"; opens = "Preface"
    SIGNS = {2: "我", 6: "一", 7: "中", 8: "女", 9: "子", 10: "好", 11: "壞", 12: "口", 13: "言", 14: "語", 15: "木", 16: "柏", 17: "沐", 18: "影", 19: "生"}      # characters printed as pictures

    def source(self, name):
        """The notes at the end of the book are to phrases, and nothing in the text shows it: a number is put after the sentence."""
        t = re.sub(r'<img[^>]*_epub_L(\d\d)_r1\.jpg"[^>]*>', lambda m: self.SIGNS.get(int(m[1]), m[0]), super().source(name))
        return t if "_nts_" in name else re.sub(r'<a id="[^"]*/(c\d\d|prf)-ftn(\d+)a"\s*/>', "\ue000\\2\ue001", t)

    def tidy(self, chars):
        chars = super().tidy(chars); t = text_of(chars)
        while m := re.search("\ue000(\\d+)\ue001", text_of(chars)):
            chars = chars[:m.start()] + chars[m.end():]; t = text_of(chars); e = re.compile(r"[.?!](?:[’”)]*)(?=\s+[“‘(]*[A-Z]|\s*$|[\ue000])|:$").search(t, m.start())
            at = e.end() if e else len(t); chars = chars[:at] + [(c, (f"@Gree_9780440339762_epub_nts_r1/{self.now}-ftn{m[1]}",)) for c in m[1]] + chars[at:]
        return chars

    def file(self, k): self.now = k; return self.read(f"OEBPS/Gree_9780440339762_epub_{k}_r1.htm")

    def build(self):
        for p in self.file("nts"):
            if p["k"] == "footnote": self.note_text(p)
        self.openings = Openings([])
        for k, title in (("frw", "Foreword"), ("prf", "Preface"), *((f"c{i:02}", None) for i in range(1, 9)), ("ack", "Acknowledgments"), ("ata", "About the Author")):
            if k == "frw": continue
            ps = self.file(k)
            for p in ps:
                if p["k"] == "footnote" and p["tag"] == "p": self.note_text(p)
            if not title:
                a, b = (next(text_of(p["c"]) for p in ps if p["k"] == f"chapter{n}" and p.get("c")) for n in (3, 2)); title = f"{int(k[1:])}. {a}: {b}".replace("Now speak", "Now Speak")
            self.chapter(title, "Back matter" if k in ("ack", "ata") else None if k == "prf" else "The book"); self.section(title, **({"extra": 1} if k in ("ack", "ata") else {})); self.gap = False
            self.body(p for p in ps if p["tag"] != "h5" and p["k"] != "footnote")

    def block(self, p):
        k = p["k"]; c = p.get("c")
        if p["tag"] == "img":
            name = Path(p["src"]).stem.replace("Gree_9780440339762_epub_", "")
            if "line" in name: self.gap = True
            elif not re.match(r"c\d\d_", name):
                self.picture("OEBPS/" + p["src"], name)
                if name[0] == "L": self.here()["blocks"][-1].update(w=38, h=42)
            return
        more = {"gap": 1} if self.gap else {}; self.gap = False
        if p["tag"] == "h2": self.section(text_of(c)); return
        if p["tag"] == "li": self.put("p", c, mk="•")
        elif k == "figure" or k == "bl_indent" and self.here()["blocks"] and self.here()["blocks"][-1]["t"] == "fig": self.here()["blocks"][-1]["alt"] = text_of(c)[:160]; self.put("cap", c)
        elif k == "bl_right":
            t = text_of(c); self.put("attrib", [(ch, ms) for ch, (_, ms) in zip(re.sub(r"[A-Z]{2,}", lambda m: m[0].title(), t).replace("Of", "of"), c)])
        elif k.startswith("bl_"): self.words(p, **{"in": 1})
        elif k == "hanging": self.put("p", c, hang=1, **{"in": 1})
        else: self.words(p, **more)


class Wild(Marked):
    id, title, author, cover = "greene-wild", "Talk on the Wild Side: The Untameable Nature of Language", "Lane Greene", "images/9781782833383.jpg"
    edition = "The Economist and Profile Books, 2018"; opens = "Introduction: The Case of the Missing Whom"
    SIGNS = {"ocap": "ǒ", "en1": "汽", "en2": "车"}

    def source(self, name): return re.sub(r'<img[^>]*/(ocap|en1|en2)\.jpg"[^>]*>', lambda m: self.SIGNS[m[1]], super().source(name))

    def file(self, k): return self.read(next(n for n in self.z.namelist() if n.endswith(f"xhtml/{k}.html")))

    def build(self):
        self.cover = next(n for n in self.z.namelist() if n.endswith(self.cover)); self.root = self.cover.rpartition("images/")[0]
        for p in self.file("notes"):
            if p["tag"] == "p" and (p["k"].startswith("note") or p["ids"]) and p.get("c"): self.note_text(p)
        names = ["intro", *(f"ch{i:02}" for i in range(1, 8)), "conclusion", "ack"]; files = {k: self.file(k) for k in names}
        self.openings = Openings([text_of(p["c"]) for ps in files.values() for p in ps if p.get("c")])
        for k, ps in files.items():
            heads = [text_of(p["c"]) for p in ps if p["tag"] == "h2"]; title = ". ".join(heads); self.gap = False
            self.chapter(title, "Back matter" if k == "ack" else "The book" if k.startswith("ch") else None); self.section(title, **({"extra": 1} if k == "ack" else {}))
            self.body(p for p in ps if p["tag"] != "h2")

    def block(self, p):
        k = p["k"]; c = p.get("c"); more = {"gap": 1} if self.gap else {}; self.gap = False
        if p["tag"] == "img":
            if "common" not in p["src"]: self.picture(self.root + p["src"].replace("../", ""), Path(p["src"]).stem)
        elif k == "secbreak": self.gap = True
        elif k == "indentt": self.put("p", self.opened(c))
        elif k in ("bq", "bqb") or k.startswith("speech"): self.words(p, **{"in": 1})
        elif k == "right": self.put("attrib", c)
        elif k.startswith("bull"): self.put("p", c, mk="•")
        elif k.startswith("nlist"): m = re.match(r"\d+\.\s*", text_of(c)); self.put("p", c[m.end():], mk=m[0].strip())
        elif k in ("caption", "source"): self.put("cap", c)
        else: self.words(p, **more)


class Turner(Marked):
    id, title, author, cover = "turner-philology", "Philology: The Forgotten Origins of the Modern Humanities", "James Turner", "OEBPS/images/cover.jpg"
    edition = "Princeton University Press, 2014"; opens = "Prologue"; LINK = r"\bchapters? \d+\b"
    FILES = "06_pro 07_convention 08_ack 09_part01 10_chap1 11_chap2 12_chap3 13_chap4 14_part02 15_chap5 16_chap6 17_chap7 18_chap8 19_part03 20_chap9 21_chap10 22_chap11 23_chap12 24_chap13 25_epi 27_work".split()

    def file(self, k): return self.read(f"OEBPS/{k}.xhtml")

    def tidy(self, chars):
        """The small letters of small capitals are lowered, so that G + REEK is Greek."""
        return super().tidy([(c.lower() if "sc" in m and i and chars[i - 1][0].isalpha() and not c.islower() else c, m) for i, (c, m) in enumerate(chars)])

    def heading(self, t):
        t = re.sub(r"\s+", " ", t).strip(); t = titled(t.upper()) if not re.search(r"[a-z]{3,} [a-z]", t) else t
        for a, b in (("Philologia Trilingua", "Philologia trilingua"), ("Circa", "circa"), ("Toward", "toward"), ("Indo-european", "Indo-European"), ("Creeps in", "Creeps In")): t = t.replace(a, b)
        return re.sub(r"(?<=[“‘])[a-z]|(?<=: )[a-z]", lambda m: m[0].upper(), t)

    def build(self):
        for k in ("26_note", "26a_note"):
            for p in self.file(k):
                if p["k"] == "note" or p["k"].startswith("note") and p["ids"]: self.note_text(p)
        toc = [re.sub(r"\s+", " ", html.unescape(re.sub("<[^>]+>", "", t))).strip().replace("– ", "–") for t in re.findall(r'<p class="toc2">(.*?)</p>', self.z.read("OEBPS/05_cont.xhtml").decode(), re.S)]
        contents = {m[1]: m[2] for t in toc if (m := re.match(r"(\d+)\.\s*(.*)", t))}
        files = {k: self.file(k) for k in self.FILES}; self.openings = Openings([text_of(p["c"]) for ps in files.values() for p in ps if p.get("c")]); part = None
        for k, ps in files.items():
            for p in ps:
                if p["k"] == "fn": self.note_text(p)
            ps = [p for p in ps if p["k"] != "fn" and p["tag"] != "img"]; heads = []
            while ps[0]["k"] in ("chapterno", "chap", "chap1", "chap2", "part", "part1"): heads.append(text_of(ps.pop(0)["c"]))
            if "_part" in k: part = f"{heads[0].title().replace('Ii', 'II').replace('IIi', 'III')}. {self.heading(' '.join(heads[1:]))}"; title = part.split(". ")[0] + ": Introduction"
            elif "_chap" in k: title = f"{heads[0]}. {contents[heads[0]]}"
            else: title = titled(heads[0].upper()); part = None if k < "09" else "Back matter"
            self.chapter(title, part); self.section(title, **({"extra": 1} if k == "27_work" else {})); self.targets[f"chapter {heads[0]}"] = self.here()["id"] if "_chap" in k else None
            self.body(ps)

    def block(self, p):
        k = p["k"]; c = p["c"]
        if k == "sec1": self.section(self.heading(text_of(c)))
        elif k == "sec2": self.put("h2", plain(text_of(c)))
        elif k == "ref": self.put("p", c, hang=1)
        elif k.startswith("blockquote"): self.words(p, **{"in": 1})
        else: self.words(p)


class Roget(Marked):
    id, title, author, cover = "roget-writers", "Roget’s Thesaurus of Words for Writers", "David Olsen, Michelle Bevilacqua, Justin Cord Hayes and Robert W. Bly", "OEBPS/images/Cover.jpg"
    edition = "Adams Media, 2014"

    def build(self):
        self.cover = next(n for n in self.z.namelist() if n.lower().endswith("cover.jpg"))
        self.openings = Openings([]); names = sorted(n for n in self.z.namelist() if re.search(r"/c\d\d\.xhtml$", n)); intro = next(n for n in self.z.namelist() if n.endswith("int.xhtml"))
        self.alone("Introduction"); self.root = intro.rpartition("/")[0] + "/"
        for p in self.read(intro):
            if p["tag"] == "img": self.picture(self.root + p["src"], Path(p["src"]).stem)
            elif p["tag"] == "h2": self.put("h2", p["c"])
            elif p["tag"] == "p": self.words(p)
        for n in names:
            for p in self.read(n):
                k = p["k"]; c = p.get("c")
                if p["tag"] == "img": self.problems.append(("picture", n)); continue
                t = text_of(c)
                if p["tag"] == "h5": self.chapter(t, "The thesaurus"); continue
                if p["tag"] == "h2": self.section(re.sub(r"^\d+\.\s*", "", t)); said = headed = False; continue
                if p["tag"] == "h3": self.put("h2", plain(t.capitalize())); headed = True; continue
                if not headed: self.put("p", c, **({} if said else {"mid": 1})); said = True; continue
                if k == "extract":
                    m = re.match(r"[^(.]+(?=[(.])", t); e = m.end() if m else 0
                    self.put("p", [(ch, ("b", *(x for x in ms if x != "b")) if i < e and ch.strip() or i < e - 1 else ms) for i, (ch, ms) in enumerate(c)])
                else: self.words(p, **{"in": 1})

    def run(self):
        book = super().run(); f = self.out / "book.json"; b = json.loads(f.read_text()); b["reference"] = True; f.write_text(json.dumps(b, ensure_ascii=False, separators=(",", ":"))); return book


def find(path):
    if Path(path).suffix.lower() != ".epub": return None
    try: z = zipfile.ZipFile(path); opf = " ".join(z.read(n).decode() for n in z.namelist() if n.endswith(".opf"))
    except Exception: return None
    return next((b for keys, b in ((("You Are What You Speak",), Speak), (("Talk on the Wild Side",), Wild), (("Philology", "Turner"), Turner), (("Thesaurus of Words for Writers",), Roget)) if all(k in opf for k in keys)), None)
