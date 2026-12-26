"""Jane Austen, from Delphi Classics' EPUB of the complete works: fourteen books in a folder of their own.

The six novels, Lady Susan, the two novels she left unfinished, the juvenilia and the letters, then what others wrote:
ten essays on her, her nephew's memoir, and the Life and Letters. Covers are the first editions' title pages, where the
EPUB pictures one flat. The others are drawn, as boards with a paper label.
"""
import json, re, zipfile
from pathlib import Path
import pymupdf
from import_hemingway import Importer as Base, Reader as Plain, trimmed
from import_orwell import plain, swap, text_of, trim
from orwell_capitals import titled
from orwell_covers import font

FOLDER = "Jane Austen"
EDITION = "Delphi Classics, 2014"

# files: all of the book's, from the publisher's introduction to its last page. cover: its picture, or the boards' color and the words of the label.
BOOKS = [
    dict(id="austen-sense", title="Sense and Sensibility", said="First published in 1811", files=(10, 67), cover="img12"),
    dict(id="austen-pride", title="Pride and Prejudice", said="First published in 1813", files=(68, 139), cover="img17"),
    dict(id="austen-mansfield", title="Mansfield Park", said="First published in 1814", files=(140, 192), cover="img22"),
    dict(id="austen-emma", title="Emma", said="First published in December 1815", files=(193, 255), cover="img25"),
    dict(id="austen-northanger", title="Northanger Abbey", said="First published in December 1817", files=(256, 292), cover="img28"),
    dict(id="austen-persuasion", title="Persuasion", said="First published in December 1817", files=(293, 324), cover=((.33, .42, .47), ["PERSUASION"], "a novel", "1817")),
    dict(id="austen-susan", title="Lady Susan", said="First published in 1871", files=(325, 368), cover=((.52, .24, .26), ["LADY", "SUSAN"], "a novel in letters", "1871")),
    dict(id="austen-watsons", title="The Watsons", said="Unfinished. First published in 1871", files=(369, 377), cover=((.36, .43, .32), ["THE", "WATSONS"], "a fragment", "1871")),
    dict(id="austen-sanditon", title="Sanditon", said="Unfinished, 1817. First published in 1925", files=(378, 391), cover=((.27, .44, .50), ["SANDITON"], "a fragment", "1817")),
    dict(id="austen-juvenilia", title="Juvenilia", said="Written between 1787 and 1793", files=(392, 474), cover=((.62, .48, .24), ["JUVENILIA"], "early works", "1787–1793")),
    dict(id="austen-letters", title="Letters", said="Selected by Sarah Chauncey Woolsey, 1892", files=(475, 555), cover=((.24, .29, .43), ["LETTERS"], "1796–1817", "")),
    dict(id="austen-essays", title="On Jane Austen", author="Walter Scott, Virginia Woolf and others", said="Ten essays, 1815 to 1925", files=(556, 566), cover=((.38, .30, .40), ["ON", "JANE AUSTEN"], "ten essays", "")),
    dict(id="austen-memoir", title="A Memoir of Jane Austen", author="James Edward Austen-Leigh", said="Second edition, 1871", files=(567, 588), cover=((.29, .25, .22), ["A MEMOIR OF", "JANE AUSTEN"], "by her nephew", "1871")),
    dict(id="austen-life", title="Jane Austen, Her Life and Letters", author="William and Richard Arthur Austen-Leigh", said="First published in 1913", files=(589, 616), cover=((.20, .36, .33), ["JANE AUSTEN", "HER LIFE", "AND LETTERS"], "a family record", "1913")),
]

# The edition's misprints. A file's number, or None for all of them.
MEND = [
    (None, r"—”(?=\w)", "—“"), (None, r"—’(?=[A-Z](?!is\b|was\b|ill\b))", "—‘"), (None, r"‘(?=(?:[Tt]is|[Tt]was|[Tt]will|[Tt]were|[Tt]wou)\b)", "’"), (None, r"‘T will", "’Twill"),
    (None, r"’“(?=\s|$)", "’”"), (None, r"”‘(?=\s|$)", "”’"), (474, "Cnceal’d", "Conceal’d"),
    (430, "and and", "and"), (430, "answerit", "answer it"), (473, "THEADVANTAGES", "THE ADVANTAGES"), (476, "Bradbourne", "Brabourne"), (557, r"From\. The", "From The"), (467, "Humle", "Humble"),
    (577, r"^\.$", "4."), (579, r"^\.$", "4."), (515, r"(?<=Garden)\nLetters, 172", ""),
    (595, r"Mrs\. Hum\. \}\n\} And so will I\. \[Exeunt\.\nDaphne\. \}", "Mrs. Hum. and Daphne. And so will I. [Exeunt."),
    (411, r"Miss CHARLOTTE$", "Miss CHARLOTTE LUTTERELL"), (411, r"^LUTTERELL\. ", ""), (413, " Lesley$", ""), (413, "^Castle", "Lesley Castle"), (414, " Bristol$", ""), (414, "^Feb", "Bristol, Feb"), (416, " Lesley-Castle$", ""), (416, "^March", "Lesley-Castle, March"),
    (417, " Bristol the$", ""), (417, "^27th", "Bristol, the 27th"), (419, " Grosvenor Street, April$", ""), (419, "^10th", "Grosvenor Street, April 10th"), (425, "to her$", "to her freind"), (425, "^freind$", ""),
    (418, r" Bristol April 4th$", ""), (432, r" —$", ""),
    (431, "strong for$", "strong for her Judgement"), (431, "^her Judgement led", "led"),
]
# Verse: line by line in paragraphs, by the first and last of them, and in paragraphs that hold their own lines.
SONGS = {161: [(16, 17), (19, 20)], 207: [(8, 11), (22, 29), (30, 31), (33, 33), (94, 98), (102, 102)], 262: [(7, 8), (10, 11), (13, 15), (17, 19), (21, 22)], 437: [(14, 17)], 440: [(4, 7), (19, 22)], 454: [(8, 11)], 474: [(5, 11), (13, 99)]}
VERSE = {386: [11], 509: [19], 514: [12, 15], 557: [6, 9], 558: [31], 560: [14, 22, 27], 576: [3, 8, 19, 23, 28, 35, 38], 577: range(66, 88), 578: [24], 579: [13, 15, *range(19, 33), 45, 46], 581: [13, 27], 583: [10], 602: [41]}
CAST = {577: (10, 16), 595: (21, 32)}                          # the two columns of a play's cast, run together
PRINTER = {168: range(24, 28)}                                 # "End volume one of this edition. Printed by..."
SIGNED = r"(THE AUTHOR|The Author)\.?|[‘“]?Yours,? .{0,60}J\. ?A(\.|usten\.)|(Your|Yours) aff[^.]*\.? J\. Austen\."


class Reader(Plain):
    STYLE = {"t8": ("i",), "t20": ("i",), "t17": ("sup",), "t23": ("sup",)}


def heading(s):
    """A heading as a title: words in capitals in ordinary print, and the names of letters' writers with them."""
    s = re.sub(r"\s+", " ", s).strip().rstrip(". "); number = r"[IVXL]+(?=\.|$)"
    if s.isupper(): out = titled(s)
    else: out = re.sub(r"\b[A-Z][A-Z’]+\b", lambda m: m[0] if re.fullmatch("[IVX]+", m[0]) else m[0][0] + m[0][1:].lower(), s)
    if m := re.match(rf"((?:CHAPTER|VOLUME) )?({number})", s): out = (m[1] or "").title() + m[2] + out[m.end():]
    for a, b in ((" The First", " the First"), ("1St", "1st"), ("2Nd", "2nd"), ("3Rd", "3rd"), (" de Courcy", " De Courcy"), ("Austen’S", "Austen’s")): out = out.replace(a, b)
    return out


class Importer(Base):
    def read(self, n, blank=False):
        r = Reader(); r.feed(self.z.read(f"Ops/{n:03}.html").decode().partition("<body")[2].partition(">")[2]); r.close()
        for p in r.out:
            p["c"] = trim(p["c"])
            for i, (at, wrong, right) in enumerate(MEND):
                if at in (None, n):
                    for m in reversed(list(re.finditer(wrong, text_of(p["c"])))): p["c"] = swap(p["c"], m.start(), m.end(), right); self.mended.add(i)
        return r.out if blank else [p for p in r.out if p["c"] or "img" in p]

    def lines(self, chars, t="attrib", **more):
        line = []
        for c in [*chars, ("\n", ())]:
            if c[0] != "\n": line.append(c)
            elif trim(line): self.put(t, trim(line), **more); line = []

    def body(self, n, ps):
        """The paragraphs of a file, by the numbers they have in it."""
        skip = -1; first = True
        for i, q in ps:
            t, k, c = text_of(q["c"]), q["k"], q["c"]
            if i <= skip or i in PRINTER.get(n, []): continue
            if "img" in q:
                if "img10." not in q["img"]: self.picture(q["img"], c)
                continue
            if song := next((s for s in SONGS.get(n, []) if s[0] == i), None):
                skip = song[1]; c = [x for j, p in ps if i <= j <= skip for x in p["c"] + plain("\n")][:-1]; self.put("p", c, verse=1, **{"in": 1}); continue
            if n in CAST and i == CAST[n][0]: skip = CAST[n][1]; self.cast(["Col. Elliott", "Old Humbug", "Young Humbug", "Sir Edward Spangle", "and Corydon"], ["Fanny Elliott", "Mrs. Humbug", "and Daphne"]); continue
            if n == 612 and i == 72:                                             # what her novels had earned her
                skip = 85; cells = [p["c"] for j, p in ps if i <= j <= skip]; rows = [[[], *cells[:2]], *(cells[j:j + 3] for j in range(2, len(cells), 3))]
                self.put("table", rows=[[self.runs(c) for c in row] for row in rows]); continue
            if k == "p32" and len(t) > 90: self.put("p", c); continue
            if k == "p32":                                                       # verse with a line to a paragraph
                last = self.chapters[-1]["sections"][-1]["blocks"][-1]
                if last.get("in") and last.get("verse") and last.pop("open", 0): last["r"] += self.runs(plain("\n") + c); last["open"] = 1
                else: self.put("p", c, verse=1, **{"in": 1}, open=1)
                continue
            if i in VERSE.get(n, []) and k == "p22": self.put("p", c, verse=1, **{"in": 1})
            elif re.fullmatch(r"[*\s]+", t): self.put("p", plain("* * *"), mid=1)
            elif re.fullmatch(r"\d\.", t): self.put("p", c, mid=1)
            elif n in (433,) and t.startswith("TO BE LETT"): self.put("p", c, **{"in": 1})
            elif n in (421, 613) and re.fullmatch(r"[A-Z]{4,} the \w+|[A-Z]{4,}( I)?|‘[\w ]{4,24}’", t): self.put("h2", plain(heading(t.strip("‘’"))))
            elif n == 614 and k == "p22": self.put("p", [x if x[0] != "\n" else (" ", ()) for x in c], hang=1)
            elif k in ("p6", "p24") and re.match(r"(SONG|EPITAPH|Chapter the|Letter the|LETTER|THE MYSTERY|Note by|SCENE|DEDICATION$|The Text)", t): self.put("h2", plain(heading(t)))
            elif re.fullmatch(SIGNED, t) or k == "p22" or k == "p27" and n in range(476, 556) and not t.startswith(("Note by", "Letters from")): self.lines(c)
            elif n in range(476, 556) and k == "p27": self.put("h2", plain(t))
            elif k in ("p6", "p24", "p26", "p28", "p29", "p30", "p31"): self.put("p", plain(re.sub(r"(?<=\d{4})-(?=\d{4})", "–", t), *(("i",) if first and n in range(575, 590) else ())), mid=1)
            elif k == "p16": self.put("p", plain(t, "i"), mid=1)
            elif i == ps[-1][0] and n in (574, 590, 477): self.put("attrib", c)
            else: self.put("p", c)
            first = False
        for b in self.chapters[-1]["sections"][-1]["blocks"]: b.pop("open", 0)

    def about(self, words, pictures):
        """The publisher's introduction and pictures. A book that has only pictures gets them at its end."""
        self.chapter("About this book" if words else "Pictures", by="The publisher’s introduction" if words else "", extra=1)
        for q in words: self.put("p", q["c"])
        for q, caption in pictures: self.picture(q["img"], plain(text_of(caption)))

    def chronology(self, ps):
        groups, year = [[]], ""
        for p in ps:
            if p["k"] == "p1": groups.append([])
            else: groups[-1].append(p["c"])
        rows = []
        for g in groups:
            if len(g) < 3: continue
            y, d = text_of(g[0]).rstrip(","), text_of(g[1]); joined = re.match(r"-\d|or |\(", d)
            when = y + ("" if d.startswith("-") else " ") + d if joined else y
            rows.append([self.runs(plain(when.replace("-", "–"))), self.runs(plain("" if joined else d)), self.runs([x if x[0] != "\n" else (" ", ()) for i, c in enumerate(g[2:]) for x in (plain(" ") if i else []) + c])])
        self.put("table", rows=rows)

    def run(self):
        p = self.plan; a, z = p["files"]; files = {n: self.read(n) for n in range(a, z + 1)}; words, pictures, part = [], [], None
        for n, ps in list(files.items()):
            opens = any("img10." in q.get("img", "") for q in ps)
            if opens and n < 556 and n not in (393, 476) or n == 570: words = [q for q in ps if q["k"] in ("p18", "p19", "p23")]; del files[n]
            elif text_of(ps[0]["c"]) == "CONTENTS" or n in (393, 476, 556, 589) or not ps: del files[n]
            elif n in (369, 392, 475, 567): pictures.append((next(q for q in ps if "img" in q), ps[-1]["c"])); del files[n]
            elif len(ps) <= 2 and "img" in ps[0] and "img10." not in ps[0]["img"]: pictures.append((ps[0], ps[1]["c"] if len(ps) > 1 else ps[0]["c"])); del files[n]
        if words: self.about(words, pictures)
        self.start = None
        for n, ps in files.items():
            first = sum(q["tag"] == "h2" for q in ps); ps = [(i - first, q) for i, q in enumerate(ps)]; name = text_of(ps[0][1]["c"]) or next((text_of(q["c"]) for _, q in ps if q["tag"] == "h2"), "")
            if len(ps) == 1 and name.startswith("VOLUME"): part = heading(name); continue
            getattr(self, {"austen-juvenilia": "early", "austen-letters": "letter", "austen-essays": "essay"}.get(p["id"], "novel"))(n, name, ps[1:], part)
            if not self.start and n not in (17, 261, 477, 574, 590, 591): self.start = self.chapters[-1]["sections"][0]["id"]
        if not words and pictures: self.about([], pictures)
        self.close(); self.cover()
        book = {"id": p["id"], "title": p["title"], "author": p.get("author", FOLDER), "edition": f"{p['said']}. {EDITION}", "folder": FOLDER, "linked": True,
                "answers": {}, "answersIntro": [], "terms": {}, "chapters": self.chapters, "pageOffset": 0, "start": self.start}
        (self.out / "book.json").write_text(json.dumps(book, ensure_ascii=False, separators=(",", ":")))
        self.problems += [("empty", s["id"], s["title"]) for c in self.chapters for s in c["sections"] if not s["blocks"]]
        return {**book, "problems": self.problems}

    def novel(self, n, name, ps, part):
        if n == 577: name = "CHAPTER III."
        if n in range(592, 613): name = re.sub(r"^CHAPTER ", "", name)
        if n == 261: name = "Advertisement by the Authoress"
        self.chapter(heading(name), part)
        if n == 591: return self.chronology(self.read(n, blank=True)[1:])
        if n in range(325, 369) and ps[0][1]["k"] in ("p18", "") and re.fullmatch(r"[—A-Z][\w ,—–]{4,30}\.?", text_of(ps[0][1]["c"])): self.put("attrib", ps[0][1]["c"]); ps = ps[1:]
        self.body(n, ps)

    def letter(self, n, name, ps, _):
        """A letter's number, place and date are its title."""
        if n == 477: self.chapter("Preface", by="Sarah Chauncey Woolsey"); return self.body(n, ps)
        t = text_of(ps[0][1]["c"]).replace("\n", " "); title = name.rstrip(".")
        if n == 539: t = text_of(ps[1][1]["c"]); self.chapter(f"{title}. {t.rstrip('.,')}"); self.put("attrib", ps[0][1]["c"]); return self.body(n, ps[2:])
        if n in (535, 553): title += {535: ". To Anna Austen", 553: ". To Cassandra Esten Austen, spelled backwards"}[n]
        else: title += ". " + t.rstrip(".,"); ps = ps[1:]
        self.chapter(title); self.body(n, ps)

    def essay(self, n, name, ps, _):
        head = next((text_of(q["c"]) for _, q in ps if q["tag"] == "h2"), name); title, _, by = head.partition(" by ")
        if n >= 564: title, by = {564: "Jane Austen", 565: "Jane Austen and the Geese", 566: "Jane Austen Practising"}[n], "Virginia Woolf"
        self.chapter(heading(title), by=by)
        self.body(n, [(i, q) for i, q in ps if q["tag"] != "h2" and "img" not in q and text_of(q["c"]) not in (title, name)])

    def early(self, n, name, ps, _):
        """The early works: each a chapter, and its letters or chapters the sections."""
        part = re.match(r"LETTER (?!from)|CHAPTER|Chapter|SCENE|ACT|DRAMATIS|FROM THE SAME|MISS GEORGIANA", name)
        if n == 410: self.chapter("Lesley Castle: An Unfinished Novel in Letters"); return self.body(n, ps)
        if n == 411: name, ps = text_of(ps[0][1]["c"]), ps[1:]; part = True
        if n == 431: name += " " + text_of(ps[0][1]["c"]); ps = ps[1:]
        if n in (435, 458): part, name = True, {435: "Catharine", 458: "Memoirs of Mr. Clifford"}[n]
        if n == 460: part, name = True, "The Beautiful Cassandra"; ps = [(0, self.read(n)[0]), *ps]
        if n == 463: name += ". " + text_of(ps[0][1]["c"]); ps = ps[1:]
        if n == 469: name += ". " + text_of(ps[0][1]["c"]); ps = ps[1:]
        if part: self.section(heading(name))
        else: self.chapter(heading(name))
        if n == 468:
            who = [text_of(q["c"]) for _, q in ps]
            return self.cast(who[2:7], who[7:])
        if n in (437, 452): self.section(heading(text_of(ps[0][1]["c"]))); ps = ps[1:]
        if n == 418: self.put("attrib", plain("Bristol, April 4th"))
        elif n in range(411, 421): self.put("attrib", ps[0][1]["c"]); ps = ps[1:]
        self.body(n, ps)

    def cast(self, men, women):
        for k, names in (("Men", men), ("Women", women)): self.put("p", plain(k + ": ", "b") + plain(", ".join(names)))

    def section(self, title, **extra):
        """A work whose first section would stay empty takes its first letter or chapter there."""
        last = self.chapters[-1]["sections"][-1] if self.chapters[-1]["sections"] else None
        if last and not last["blocks"]: last["title"] = title
        else:
            if last and last["title"] == self.chapters[-1]["title"]: last["title"] = "Dedication"
            super().section(title, **extra)

    def cover(self):
        path, cover = self.out / "fig/cover.png", self.plan["cover"]
        if not isinstance(cover, str): return draw(cover, path)
        pix = pymupdf.Pixmap(self.z.read(next(n for n in self.z.namelist() if re.search(rf"/{cover}\.", n))))
        if pix.alpha: pix = pymupdf.Pixmap(pix, 0)
        pymupdf.Pixmap(pymupdf.csRGB, pix).save(path)


def draw(cover, path):
    """Paper boards with a cloth spine and a printed label, as books were sold in Austen's time."""
    board, lines, kind, foot = cover; d = pymupdf.open(); p = d.new_page(width=400, height=600); book, script = font("Baskerville.ttc", spare="tiro"), font("Georgia Italic.ttf", spare="tiit")
    ink, paper = (.13, .11, .10), (.96, .93, .85); dark = tuple(c * .62 for c in board)
    p.draw_rect(p.rect, fill=board, color=None); p.draw_rect((0, 0, 46, 600), fill=dark, color=None); p.draw_line((49, 0), (49, 600), color=tuple(c * .8 for c in board), width=2)
    p.draw_rect((86, 90, 364, 372), fill=paper, color=None); p.draw_rect((94, 98, 356, 364), color=ink, width=1.6); p.draw_rect((98, 102, 352, 360), color=ink, width=.6)
    def line(t, y, size, f, color=ink, wide=226):
        size = min(size, size * wide / f.text_length(t, size)); w = pymupdf.TextWriter(p.rect); w.append((225 - f.text_length(t, size) / 2, y), t, font=f, fontsize=size); w.write_text(p, color=color)
    size = min(44, *(44 * 226 / book.text_length(t, 44) for t in lines)); y = 206 - (len(lines) - 1) * size * .55
    for t in lines: line(t, y, size, book); y += size * 1.12
    y = max(y - size * .55, 226); p.draw_line((190, y), (260, y), color=ink, width=1.2); line(kind, y + 32, 20, script)
    if foot: line(foot, 342, 17, book)
    p.get_pixmap(matrix=pymupdf.Matrix(2, 2)).save(path)


def find(path):
    if Path(path).suffix.lower() != ".epub": return False
    try: z = zipfile.ZipFile(path); opf = z.read("Ops/content.opf").decode()
    except Exception: return False
    return "Jane Austen" in opf and "Delphi Classics" in opf and "Ops/616.html" in z.namelist()

def run(path, shelf): return [Importer(path, shelf, plan).run() for plan in BOOKS]
