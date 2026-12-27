"""Three long novels, each from its own kind of EPUB: East of Eden (a proofed scan of Penguin's paperback), The Count of
Monte Cristo (Penguin Classics, tr. Robin Buss) and Les Misérables (Project Gutenberg, tr. Isabel F. Hapgood).

A note opens where its number stands, and is listed at the end of its section.
"""
import json, re, zipfile
from html.parser import HTMLParser
from pathlib import Path
import pymupdf
from common import squash
from import_dostoyevsky import text_of, trim
from orwell_capitals import titled

VOID = {"br", "img", "image", "link", "meta", "hr", "col"}
HEADS = {"h1", "h2", "h3", "h4", "h5"}
plain = lambda s, *marks: [(ch, marks) for ch in s]
# Greek that Penguin's Monte Cristo shows as pictures of words.
GREEK = {"008": "τηλε γραφειν", "009": "Πατρος μεν ἀτην", "010": "μηδε ὀνομα ", "011": "προδοτου και προδασιαν", "012": "εἰπε ἡμιν", "013": "Ειπε!"}


class Reader(HTMLParser):
    """One file as paragraphs, table rows and pictures. A link to a note is kept as a mark: "@id"."""
    MARKS = {"em": "i", "i": "i", "b": "b", "sup": "sup", "small": "sc"}
    def __init__(self): super().__init__(); self.out, self.on, self.stack, self.ids = [], None, [], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs); k = a.get("class", "")
        if tag in HEADS | {"p", "td"}:
            self.on = {"tag": tag, "k": k, "c": [], "ids": self.ids, "quoted": any(t == "blockquote" for t, _ in self.stack)}; self.ids = []
            if tag == "td": self.out[-1]["cells"].append(self.on["c"])
            else: self.out.append(self.on)
        if tag == "tr": self.out.append({"tag": "tr", "k": "", "cells": [], "ids": []})
        if a.get("id"): (self.on["ids"] if self.on else self.ids).append(a["id"])
        if tag == "br" and self.on: self.on["c"].append(("\n", ()))
        if tag == "img" and self.on and (word := GREEK.get(a["src"][-7:-4])): self.on["c"] += plain(word, "i")
        elif tag == "img": self.out.append({"tag": "img", "k": k, "src": a["src"], "alt": a.get("alt", ""), "ids": []})
        if tag not in VOID:
            self.stack.append((tag, "@" + a["href"].partition("#")[2] if tag == "a" and re.search(r"notes\.xhtml#|-fn\.xhtml#|#linknote-", a.get("href", "")) else "i" if tag == "span" and k == "italic" else self.MARKS.get(tag)))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID: self.handle_endtag(tag)

    def handle_endtag(self, tag):
        while self.stack and self.stack.pop()[0] != tag: pass
        if self.on and tag == self.on["tag"]: self.on = None

    def handle_data(self, data):
        if self.on is None: return
        marks = tuple(dict.fromkeys(m for _, m in self.stack if m)); data = re.sub(r"[ \t\r\n]+", " ", data)
        if "sc" in marks: data = data.lower()
        self.on["c"] += [(ch, marks) for ch in data]


class Novel:
    """What the three share: chapters, sections, blocks, and notes."""
    folder = None; mend = (); first = 0; opens = None

    def __init__(self, src, shelf):
        self.z = zipfile.ZipFile(src); self.out = Path(shelf) / self.id; (self.out / "fig").mkdir(parents=True, exist_ok=True)
        self.chapters, self.terms, self.notes, self.used, self.feet, self.problems, self.mended = [], {}, {}, set(), [], [], set()

    def read(self, name):
        t = self.z.read(name).decode(); t = t[t.find("<body"):]
        for a, b in self.mend:
            if a in t: self.mended.add(a); t = t.replace(a, b)
        r = Reader(); r.feed(t); r.close()
        for p in r.out:
            if "c" in p: p["c"] = trim(p["c"])
        return [p for p in r.out if p.get("c") or p["tag"] in ("tr", "img")]

    def chapter(self, title, part=None, by=""):
        self.close(); self.chapters.append({"id": f"c{len(self.chapters) + 1}", "label": "", "title": title, "part": part, "epigraph": None, "sections": [], **({"by": by} if by else {})})

    def section(self, title, **extra):
        self.close(); c = self.chapters[-1]
        c["sections"].append({"id": f"{c['id']}.{len(c['sections']) + 1}", "title": title, "page": 1, "blocks": [], **extra})

    def close(self):
        for n in self.feet:
            for i, chars in enumerate(n["ps"]): self.put("p", plain(n["mark"], "sup") + plain(" ") + chars if i == 0 else chars, fn=1)
        self.feet = []

    def put(self, t, chars=None, **more):
        s = self.chapters[-1]["sections"][-1]
        b = {"t": t, "id": f"{s['id']}.{len(s['blocks']) + 1}", "page": 1, **({"r": squash(self.marks(chars))} if chars is not None else {}), **more}
        s["blocks"].append(b); return b

    def note(self, ids, mark, ps):
        n = {"key": f"n{len(self.notes) + 1}", "mark": mark, "ps": ps}
        for i in ids: self.notes[i] = n
        self.notes.setdefault(f"#{n['key']}", n)

    def marks(self, chars):
        """Links to notes open them. The rest go."""
        out = []
        chars = [c for i, c in enumerate(chars) if not (c[0] == " " and i + 1 < len(chars) and chars[i + 1][0].isdigit() and "@" in "".join(chars[i + 1][1]))]
        for ch, ms in chars:
            new = []
            for m in ms:
                if m[0] != "@": new.append(m); continue
                if not (n := self.notes.get(m[1:])): self.problems.append(("nowhere", m)); continue
                if n["key"] not in self.used:
                    self.used.add(n["key"]); self.feet.append(n)
                    self.terms[n["key"]] = {"term": n["mark"], "def": squash([c for i, p in enumerate(n["ps"]) for c in (plain(" ") if i else []) + p])}
                new += [m for m in ("sup", f"term:{n['key']}") if m not in new]
            out.append((ch, tuple(dict.fromkeys(new))))
        return out

    def lines(self, chars, t="p", **more):
        """Each line of an ending or a heading as a paragraph of its own."""
        line = []
        for c in [*chars, ("\n", ())]:
            if c[0] != "\n": line.append(c)
            elif line: self.put(t, line, **more); line = []

    def words(self, p, **more):
        """A paragraph, which keeps its lines if it has any."""
        self.put("p", p["c"], **({"verse": 1} if "\n" in text_of(p["c"]) else {}), **more)

    def picture(self, src, name, caption=""):
        pix = pymupdf.Pixmap(self.z.read(src)); pix = pymupdf.Pixmap(pix, 0) if pix.alpha else pix
        pix.save(self.out / "fig" / f"{name}.png"); w = min(pix.width, 560)
        self.put("fig", src=f"{name}.png", w=round(w / 1.62), h=round(w * pix.height / pix.width / 1.62), alt=caption, ex=False, photo=1)
        if caption: self.put("cap", plain(caption))

    def run(self):
        self.build(); self.close()
        pix = pymupdf.Pixmap(self.z.read(self.cover)); pix = pymupdf.Pixmap(pix, 0) if pix.alpha else pix
        while pix.width > 1400: pix.shrink(1)
        pix.save(self.out / "fig/cover.png")
        self.problems += [("uncalled note", n["key"], n["mark"]) for n in {n["key"]: n for n in self.notes.values()}.values() if n["key"] not in self.used]
        self.problems += [("nothing to mend", a) for a, _ in self.mend if a not in self.mended]
        start = next((c for c in self.chapters if c["title"] == self.opens or not self.opens and c["part"]), self.chapters[self.first])["sections"][0]["id"]
        book = {"id": self.id, "title": self.title, "author": self.author, "edition": self.edition, "folder": self.folder, "linked": True,
                "answers": {}, "answersIntro": [], "terms": self.terms, "chapters": self.chapters, "pageOffset": 0, "start": start}
        (self.out / "book.json").write_text(json.dumps(book, ensure_ascii=False, separators=(",", ":")))
        return {**book, "problems": self.problems}


class Eden(Novel):
    id, title, author, cover = "steinbeck-eden", "East of Eden", "John Steinbeck", "cover.jpeg"
    edition = "First published in 1952. Penguin Books, 1979"
    # The scan's misreadings.
    mend = (("morpnine", "morphine"), ("the vension", "the venison"), ("Let nie taste", "Let me taste"), ("now he was moje comfortable", "now he was more comfortable"), ("monotonously beratine", "monotonously berating"),
            ("sister Möllie", "sister Mollie"), ("Right now- he", "Right now he"), ("must- have been", "must have been"), ("he like me ?", "he like me?"), ("Joe Valery , but", "Joe Valery, but"), ("could have done « that", "could have done that"),
            ("to be lieht", "to be light"), ("a gallant gentlemen.", "a gallant gentleman."), ("“Of course,” said Lee,</p>", "“Of course,” said Lee.</p>"), ("tell them about it,” said Abra,</p>", "tell them about it,” said Abra.</p>"))

    def build(self):
        part = None
        for i in (4, *range(6, 66)):
            ps = self.read(f"East_of_Eden_split_{i:03}.html")
            if i == 4:
                self.chapter("Dedication"); self.section("Dedication", extra=1)
                for p in ps[:-1]: self.put("p", plain(titled(text_of(p["c"]))) if p is ps[0] else p["c"])
                self.put("attrib", plain(titled(text_of(ps[-1]["c"])))); continue
            head = text_of(ps[0]["c"])
            if head.startswith("PART"):
                if head != "PART FIVE": part = titled(head)      # the novel has four parts; the scan starts a fifth at chapter 46
                continue
            self.chapter(head, part); fresh = True
            for p in ps[1:]:
                t = text_of(p["c"])
                if p["k"] == "calibre7" and re.fullmatch(r"\d+", t): self.section(t); fresh = False; continue
                if fresh: self.section(head); fresh = False
                self.put("p", p["c"])


class Cristo(Novel):
    id, title, author, cover = "dumas-monte-cristo", "The Count of Monte Cristo", "Alexandre Dumas", "OEBPS/images/cover.jpg"
    edition = "First published in 1844–5. Translated by Robin Buss, Penguin Classics, 1996; reissued 2003"
    mend = (("supercilliary", "superciliary"), ("loyalities", "loyalties"))

    def build(self):
        names = self.z.namelist(); find = lambda n: next(x for x in names if x.endswith("/" + n) or x == n)
        self.cover = find("cover.jpg")
        for p in self.read(find("notes.xhtml")) + self.read(find("chapter037-fn.xhtml")):
            if p["tag"] != "p": continue
            if p["k"] == "extranoteindent": last["ps"].append(p["c"]); continue
            m = re.match(r"\s*(\d+|\*|†)\s*\.?\s*", text_of(p["c"]))
            self.note(p["ids"], m[1], [p["c"][m.end():]]); last = self.notes[p["ids"][0]]
        for n, title, by in (("introduction", "Introduction", "Robin Buss"), ("appendix001", "Chronology", ""), ("appendix002", "Further Reading", ""), ("appendix003", "A Note on the Text", "")):
            self.chapter(title, by=by); self.section(title, extra=1); self.body(self.read(find(n + ".xhtml")))
        for i in range(1, 118):
            ps = self.read(find(f"chapter{i:03}.xhtml")); a, b = [text_of(p["c"]) for p in ps if p["tag"] == "h2"]
            b = re.sub(r"\bD’If\b", "d’If", b); b = re.sub(r"(?<= )(De|Du|Le)\b", lambda m: m[1].lower(), b)
            self.chapter(f"{a}. {b}", "The novel"); self.section(self.chapters[-1]["title"]); self.body(ps)
        self.chapter("About the Translator", "Back matter"); self.section("About the Translator", extra=1); self.body(self.read(find("aboutauthor.xhtml")))

    def body(self, ps):
        first = True
        for p in ps:
            k = p["k"]
            if p["tag"] == "img" or p["tag"] == "h2" and (first or k in ("brandingheadclosedtitle", "eb04mainhead1")): first = p["tag"] == "img" and first; continue
            first = False
            if p["tag"] in HEADS: self.put("h2", plain(text_of(p["c"]).replace("\n", " ")))
            elif k == "bodytextright": self.lines(p["c"], "attrib")
            elif k == "bodytextcenterlinespace": self.lines(p["c"], mid=1)
            else: self.words(p, **({"in": 1} if p["quoted"] else {}), **({"gap": 1} if "linespace" in k else {}), **({"hang": 1} if "hanging" in k else {}))


class Miserables(Novel):
    id, title, author, cover = "hugo-miserables", "Les Misérables", "Victor Hugo", "1frontispiece.jpg"
    edition = "First published in 1862. Translated by Isabel F. Hapgood, 1887. Project Gutenberg, 2008"
    ALT = {"Cossette": "Cosette", "of the a B C": "of the A B C"}

    def heading(self, s):
        s = re.sub(r"\s+", " ", s).strip().rstrip("."); kind, _, name = s.partition("—"); name = titled(name.strip())
        name = re.sub(r"(?<![\w’])([DLO])’([a-zà-ÿ])", lambda m: f"{m[1]}’{m[2].upper()}", name)
        name = re.sub(r"(?<=[a-z,.;:] )(D|L)’(?=[A-Z])", lambda m: m[1].lower() + "’", name)
        for a, b in self.TITLES: name = name.replace(a, b)
        if not name: return titled(kind)
        return f"{kind.split()[-1]}. {name}" if kind.startswith("CHAPTER") else f"{titled(kind)}: {name}"
    TITLES = ((" of the a B C", " of the A B C"), (" no ", " No "), (" le Cabuc", " Le Cabuc"), ("Rue Des", "Rue des"), ("Vis-A-Vis", "Vis-à-Vis"), (" Cum Solo", " cum Solo"), (" Ac Fron", " ac Fron"))
    mend = (("harrassed", "harassed"), ("a quandry", "a quandary"), ("catastrophies", "catastrophes"), ("arondissement", "arrondissement"), ("would insue", "would ensue"), ("lt was broad", "It was broad"))

    def build(self):
        files = {int(m[1]): n for n in self.z.namelist() if (m := re.search(r"-h-(\d+)\.", n))}; images = {n.rpartition("/")[2]: n for n in self.z.namelist() if n.endswith(".jpg")}
        self.cover = next(n for x, n in images.items() if x.endswith(self.cover))
        letter = self.read(files[377]); cut = next(i for i, p in enumerate(letter) if "FOOTNOTES" in text_of(p.get("c", []))); self.notes_from(letter[cut + 1:]); letter = letter[:cut]
        self.chapter("Preface"); self.section("Preface", extra=1)
        *ps, last = [p for p in self.read(files[1]) if p["tag"] == "p"]
        for p in ps: self.put("p", p["c"])
        self.put("attrib", plain(titled(text_of(last["c"]))))
        part, held = None, []
        for i in range(2, 377):
            opened = False
            for p in self.read(files[i]):
                if p["tag"] == "img":
                    name = p["src"].rpartition("/")[2]
                    if "titlepage" in name or p["alt"].startswith("[Ill"): continue
                    alt = p["alt"]
                    for a, b in self.ALT.items(): alt = alt.replace(a, b)
                    pic = (images[name], re.sub(r"^\d+_", "", name).removesuffix(".jpg"), alt)
                    if opened and "frontispiece" not in name: self.picture(*pic)
                    else: held.append(pic)
                elif p["tag"] == "h2": a, b = text_of(p["c"]).split("\n"); part = f"{titled(a)}: {titled(b)}"
                elif p["tag"] == "h3":
                    t = self.heading(text_of([c for c in p["c"] if "@" not in "".join(c[1])])); called = {m[1:] for _, ms in p["c"] for m in ms if m[0] == "@"}
                    if t.startswith("Book"): self.chapter(t, part); continue
                    self.section(t); opened = True
                    for i in called:                                            # a note to the title opens the chapter
                        n = self.notes[i]; self.used.add(n["key"])
                        for c in n["ps"]: self.put("p", plain(n["mark"], "sup") + plain(" ") + c, fn=1)
                    for pic in held: self.picture(*pic)
                    held = []
                else: self.block(p)
        self.chapter("Letter to M. Daelli", "Back matter"); self.section("Letter to M. Daelli", extra=1)
        for p in letter:
            if p["tag"] == "p": self.block(p)

    def notes_from(self, ps):
        """Notes stand in brackets, after a number. One goes on for some paragraphs."""
        notes = []
        for p in ps:
            m = re.match(r"\s*(\d+)\s*\(\s*return\s*\)\s*", text_of(p["c"]))
            if m: notes.append(([i for i in p["ids"] if i.startswith("linknote-")], m[1], [p["c"][m.end():]]))
            else: notes[-1][2].append(p["c"])
        for ids, mark, ps in notes:
            if ps[0][0][0] == "[": ps[0] = trim(ps[0][1:])
            if ps[-1][-1][0] == "]": ps[-1] = ps[-1][:-1]
            self.note(ids, mark, [p for p in ps if p])

    def block(self, p):
        k = p["k"]
        if p["tag"] == "tr":
            row = [squash(self.marks(trim(c))) for c in p["cells"]]; bs = self.chapters[-1]["sections"][-1]["blocks"]
            if bs[-1]["t"] == "table": bs[-1]["rows"].append(row)
            else: self.put("table", rows=[row])
        elif k == "poem": self.put("p", p["c"], verse=1, **{"in": 1})
        elif k in ("letter", "caption"): self.words(p, **{"in": 1})
        elif k == "right": self.lines(p["c"], "attrib")
        elif k == "center": self.lines(p["c"], mid=1)
        else: self.words(p)


def find(path):
    if Path(path).suffix.lower() != ".epub": return None
    try: z = zipfile.ZipFile(path); opf = " ".join(z.read(n).decode() for n in z.namelist() if n.endswith(".opf"))
    except Exception: return None
    if "East of Eden" in opf and "East_of_Eden_split_065.html" in z.namelist(): return Eden
    if "9780141901251" in " ".join(z.namelist()) and "Monte Cristo" in opf: return Cristo
    if "gutenberg.org/135<" in opf: return Miserables
