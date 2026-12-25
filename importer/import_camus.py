"""Albert Camus, from Delphi Classics' EPUB of the collected works: eleven books in a folder of their own.

The essays Delphi prints one by one stand with The Myth of Sisyphus, as they did when they were first translated, and
the four plays of 1948–58 share a book, since Camus's preface is about all of them. The notes to The Rebel open from
their numbers. Five covers are drawn, after the plain ones his French publisher gave the others.
"""
import json, re, zipfile
from html.parser import HTMLParser
from pathlib import Path
import pymupdf
from import_hemingway import straighten, trimmed
from import_orwell import Importer as Base, plain, swap, text_of, trim
from openings import Openings
from orwell_capitals import titled
from orwell_covers import font

FOLDER = "Albert Camus"
EDITION = "Delphi Classics, 2025"

# files: (first, last) of the chapters. about: the publisher's introduction and pictures. parts: the file a part begins at, where the text itself doesn't say so.
BOOKS = [
    dict(id="camus-stranger", title="The Stranger", year=1942, by="Stuart Gilbert, 1946", files=(17, 29), about=[10, 12, 14, 15, 16, 8, 9], cover="img20.png"),
    dict(id="camus-plague", title="The Plague", year=1947, by="Stuart Gilbert, 1948", files=(34, 69), about=[30, 33], cover="img27.png"),
    dict(id="camus-fall", title="The Fall", year=1956, by="Justin O’Brien, 1956", files=(75, 81), about=[70, 73, 74], cover="img30.png"),
    dict(id="camus-exile", title="Exile and the Kingdom", year=1957, by="Justin O’Brien, 1957", files=(87, 92), about=[83, 82], cover="img36.jpg", corners=[(39, 55), (327, 34), (319, 462), (32, 486)], dedication=86),
    dict(id="camus-plays", title="Caligula and Three Other Plays", year=1958, by="Stuart Gilbert", files=(97, 123), about=[94, 95, 93], cover=None, parts={98: "Caligula", 103: "The Misunderstanding", 109: "The State of Siege", 116: "The Just Assassins"}),
    dict(id="camus-possessed", title="The Possessed", year=1959, by="Justin O’Brien", files=(126, 151), about=[124, 125], cover=None),
    dict(id="camus-betwixt", title="Betwixt and Between", year=1937, by="Justin O’Brien, 1958", files=(158, 163), about=[155, 156, 152, 153, 154], cover=None, dedication=157),
    dict(id="camus-nuptials", title="Nuptials", year=1938, by="Justin O’Brien, 1955", files=(165, 167), about=[164], cover=None),
    dict(id="camus-sisyphus", title="The Myth of Sisyphus and Other Essays", year=1942, by="Justin O’Brien, 1955", files=(171, 197), about=[168], cover="img50.png", dedication=172,
         parts={173: "An Absurd Reasoning", 178: "The Absurd Man", 182: "Absurd Creation", 185: "The Myth of Sisyphus", 187: "Other essays"}),
    dict(id="camus-rebel", title="The Rebel", year=1951, by="Anthony Bower, 1953", files=(203, 249), about=[198, 201], cover="img52.png", dedication=202),
    dict(id="camus-resistance", title="Resistance, Rebellion and Death", year=1961, by="Justin O’Brien, 1961", files=(251, 282), about=[250, 284, 285, 286, 287], cover=None, parts={265: None, 279: None}),
]
SKIP = {64, 172}                    # a chapter of The Plague that has only its number: the edition counted one too many
TITLES = {113: "First Part", 112: "First Part: Prologue", 182: "Philosophy and Fiction", 186: "Appendix: Hope and the Absurd in the Work of Franz Kafka", 188: "The Minotaur, or the Stop in Oran", 126: "Cast and sets"}
PLAYS = range(97, 152)
NUMBERS = "I II III IV V VI".split()
CAST = ["THE PLAGUE", "THE SECRETARY", "NADA", "VICTORIA", "THE JUDGE", "THE JUDGE’S WIFE", "THE JUDGE’S DAUGHTER", "DIEGO", "THE GOVERNOR", "THE ALCALDE", "WOMEN OF CADIZ", "MEN OF CADIZ", "AN OFFICER", "A HERALD", "A FISHERMAN", "AN ASTROLOGER",
        "AN ACTOR", "A MERCHANT", "A PRIEST", "A BOATMAN", "BEGGARS, GUARDS, TOWN CRIERS"]       # its two columns ran together
NAMES = "Saint-Just Oriental"
OPENED = {"For me the Myth": "For me The Myth", "Shortly after father": "Shortly after Father", "All souls’ day": "All Souls’ Day", "The misunderstanding was": "The Misunderstanding was", "The just assassins": "The Just Assassins", "The central sporting": "The Central Sporting",
          "The social Contract": "The Social Contract", "The letters to": "The Letters to"}
CHARACTERS = "Varvara Stavrogin|Stavrogin|Grigoriev|Alexey Yegorovich|Kirilov|Fedka|Peter Verkhovensky|Verkhovensky|Lisa|Maria Shatov"
MEND = [            # misreadings of the scans behind the text: (file or None, what it says, what it should say)
    (129, "ST AW o gin’s", "STAVROGIN’S"), (131, "STAVROGIFT’S", "STAVROGIN’S"), (133, "STAVROGIN,S", "STAVROGIN’S"), (139, "conies in", "comes in"), (128, "draining room", "drawing room"),
    *((None, a, b) for a, b in {"smallgame": "small-game", "seasteaming": "sea steaming", r"tableis\b": "tables", "cottonwool": "cotton wool", "deaththroes": "death throes", "brickred": "brick-red", r"\bony\b": "only", "sytem": "system", "conoisseurs": "connoisseurs",
        "infringment": "infringement", "existant": "existent", "forbodes": "forebodes", "summitabyss": "summit-abyss", "revolvershot": "revolver shot", "wlil": "will", "ulimately": "ultimately", "peices": "pieces", "psycopathic": "psychopathic", "announcess": "announces",
        "unparelleled": "unparalleled", "contradition": "contradiction", "transcience": "transience", "totalitariansim": "totalitarianism", "scréwed": "screwed", "closefitting": "close-fitting", "icefloe": "ice floe", "they they’ll": "they’ll", "keep in in": "keep it in"}.items()),
]


class Reader(HTMLParser):
    """One file as paragraphs: {"k": class, "tag": tag, "c": [(character, marks)], "img": picture}. A note's link is a mark: "@where it leads|anchors just before it"."""
    STYLE = {**dict.fromkeys(("t7", "t10", "t22", "t24", "t34", "t35", "t36", "t37", "t48"), "i"), **dict.fromkeys(("t30", "t39", "t40", "t58"), "b"), "t44": "sup", "t43": "sub"}
    def __init__(self): super().__init__(); self.out, self.on, self.stack, self.near = [], None, [], []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("p", "h1", "h2"): self.on = {"k": a.get("class", ""), "tag": tag, "c": []}; self.out.append(self.on); self.near = []
        elif tag in ("span", "a"): self.stack.append((tag, self.STYLE.get(a.get("class")) if tag == "span" else f"@{a['href'].partition('#')[2]}|{','.join(self.near)}" if "#a" in a.get("href", "") else None))
        elif tag == "br" and self.on: self.on["c"].append(("\n", ()))
        elif tag == "img" and self.on: self.on["img"] = a["src"]
        if tag == "a" and a.get("id"): self.near.append(a["id"])
    def handle_endtag(self, tag):
        if tag in ("span", "a") and self.stack: self.stack.pop()
        if tag in ("p", "h1", "h2"): self.on = None
    def handle_data(self, data):
        if data.strip(): self.near = []
        if self.on is not None: self.on["c"] += [(ch, tuple(dict.fromkeys(m for _, m in self.stack if m))) for ch in re.sub(r"[ \t\r\n\xa0]+", " ", data)]


def heading(s):
    s = s.strip()
    if s.isupper() and s not in NUMBERS: s = titled(s)
    return re.sub(r"^((?:Part|First|Second|Third|Appendix)(?: \w+)?)\. ", r"\1: ", s).replace("’S ", "’s ")

def lines(chars):
    out = [[]]
    for c in chars:
        if c[0] == "\n": out.append([])
        else: out[-1].append(c)
    return [trim(x) for x in out if trim(x)]

def proper(chars):
    """A name set in capitals under a quotation or a piece: "COMBAT, December 1948"."""
    t = re.sub(r"[^\W\d_]{3,}", lambda m: m[0] if not m[0].isupper() else m[0].lower() if m[0] == "AND" else m[0][0] + m[0][1:].lower(), text_of(chars))
    return [(c, ms) for c, (_, ms) in zip(t, chars)]


class Importer(Base):
    def __init__(self, src, shelf, plan, openings):
        self.z, self.plan, self.open = zipfile.ZipFile(src), plan, openings
        self.out = Path(shelf) / plan["id"]; (self.out / "fig").mkdir(parents=True, exist_ok=True)
        self.chapters, self.terms, self.problems, self.mended, self.count = [], {}, [], set(), 0

    def read(self, n):
        r = Reader(); r.feed(self.z.read(f"Ops/{n:03}.html").decode().partition("<body")[2].partition(">")[2]); r.close()
        for p in r.out:
            p["c"] = trim(p["c"])
            for i, (at, wrong, right) in enumerate(MEND):
                if at in (None, n):
                    for m in reversed(list(re.finditer(wrong, text_of(p["c"])))): p["c"] = swap(p["c"], m.start(), m.end(), m.expand(right)); self.mended.add(i)
        return [p for p in r.out if p["c"] or "img" in p]

    def picture(self, src, words):
        pix = pymupdf.Pixmap(self.z.read(f"Ops/{src}"))
        if pix.width == self.width and pix.height < 60 or pix.height < 60: return           # an ornament
        name = Path(src).stem + ".png"; pix.save(self.out / "fig" / name); by = min(560 / pix.width, 480 / pix.height, 1)
        self.put("fig", src=name, w=round(pix.width * by), h=round(pix.height * by), alt=words or "A picture", ex=False, photo=1)
        if words: self.put("cap", plain(words))
    width = 0

    def dedicated(self, ps): return plain(re.sub(r"^(For|To) (The )?", lambda m: m[0].capitalize() if not m[2] else m[1] + " the ", titled(" ".join(text_of(p["c"]) for p in ps if p["c"]).upper())).replace("My Friends of", "my friends of"))

    def about(self):
        p = self.plan; self.chapter("About this book", by="The publisher’s introduction", extra=1); pages = [self.read(n) for n in p["about"]]
        for ps in pages:
            for q in ps:
                if text_of(q["c"]) == "CONTENTS": break
                if q["k"] in ("p26", "p27", "p28", "p29", "p34", "p36", "p37", "p40", "p42", "p43") and q["c"]: self.put("p", q["c"], **({"in": 1} if q["k"] in ("p29", "p43") else {}))
        for ps in pages:
            for q in ps:
                if "img" in q: self.picture(q["img"], text_of(next((c["c"] for c in ps if c["k"] == "p24"), [])))
        if d := p.get("dedication"): self.put("h2", plain("Dedication")); self.put("p", self.dedicated(self.read(d)), mid=1)

    @staticmethod
    def end(ps): return next((i for i, q in enumerate(ps) if text_of(q["c"]) == "ENDNOTES." or q["c"] and any(m[0] == "@" for m in q["c"][0][1])), None)

    def endnotes(self, a, z):
        """The notes at the end of some chapters, each under the anchor it leads back to. Some belong to the chapters before."""
        notes = {}
        for n in range(max(a, 204), z + 1) if self.plan["id"] == "camus-rebel" else ():
            ps = self.read(n); at = self.end(ps)
            for q in ps[at:] if at is not None else []:
                if text_of(q["c"]) == "ENDNOTES.": continue
                back = [i for i, (_, ms) in enumerate(q["c"]) if any(m[0] == "@" for m in ms)]
                if back: key = next(m for m in q["c"][back[0]][1] if m[0] == "@")[1:].partition("|")[0]; notes[key] = trim(q["c"][back[-1] + 1:])
                else: notes[key] = notes[key] + plain("\n") + q["c"]
        return notes

    def called(self, chars):
        """The numbers of notes, each opening its note."""
        out = []; i = 0
        while i < len(chars):
            m = next((m for m in chars[i][1] if m[0] == "@"), None)
            if not m: out.append(chars[i]); i += 1; continue
            while i < len(chars) and m in chars[i][1]: i += 1
            while out and out[-1][0] == " ": out.pop()
            key = next((k for k in m.partition("|")[2].split(",") if k in self.notes), None)
            if key: out += self.note(self.notes.pop(key))
            else: self.problems.append(("no such note", m))
        return out

    def lower(self, chars, play=False):
        """An opening in ordinary letters, but for the titles in it, and in a play the characters."""
        was, out = text_of(chars), self.open(chars); t = text_of(out)
        if t == was: return out
        for a, b in OPENED.items():
            if t.startswith(a): t = b + t[len(a):]
        if play: t = re.sub(rf"\b({CHARACTERS})\b(?!’)", lambda m: m[0].upper() if was[m.start():m.end()].isupper() else m[0], t)
        return [(c, ms) for c, (_, ms) in zip(t, out)]

    def verse(self, ls): self.put("p", [x for i, l in enumerate(ls) for x in (plain("\n") if i else []) + l], verse=1, **{"in": 1})

    def body(self, n, ps):
        play = n in PLAYS and n != 97; ps = ps[:self.end(ps)]
        ps = [q for q in ps if "img" not in q or q["c"]]
        if n == 266: ps = [ps[0], {**ps[2], "c": ps[1]["c"] + plain(" ") + ps[2]["c"]}, *ps[3:]]          # "I shall reply", in two pieces
        by = next((i for i, q in enumerate(ps[:4]) if q["k"] in ("p35", "p39")), None)
        if by: self.quote(ps[:by], ps[by]); ps = ps[by + 1:]
        for i, q in enumerate(ps):
            k, c = q["k"], self.called(q["c"]); t = text_of(c)
            if (not play or not i) and k not in ("p26", "p33", "p44", "p45", "p35", "p25") and not (n == 126 or n in (98, 105, 111, 118)): c = self.lower(c, play)
            if re.fullmatch(r"[*\s]+", t): self.put("p", plain("* * *"), mid=1)
            elif re.fullmatch(r"I{1,3}", t): self.put("h2", c)
            elif n == 278 and k == "p28" and len(t) < 40 and t[-1] not in ".?!”" or n == 126 and t == "Sets": self.put("h2", c)
            elif k in ("p35", "p39", "p45") or i >= len(ps) - 3 and len(t) < 60 and re.search(r"^\(?Translated by|\b19\d\d$|^Paris$", t): self.put("attrib", proper(c))
            elif k in ("p25", "p26", "p33", "p44"): self.put("p", self.dedicated([q]) if re.match("TO |FOR ", t) else c, mid=1)
            elif len(ls := lines(c)) > 1 or k in ("p38", "p43"):
                if max(len(l) for l in ls) < 75: self.verse(ls)
                else:
                    for l in ls: self.put("p", l)
            elif k == "p29": self.put("p", c, **{"in": 1})
            elif m := n in (271, 272, 273, 274, 275, 279) and re.match(r"(\d\)) ", t): self.put("p", c[m.end():], mk=m[1], **{"in": 1})
            else: self.put("p", c)

    def quote(self, said, by): self.chapters[-1]["epigraph"] = [{"q": self.runs([x for i, q in enumerate(said) for x in (plain("\n") if i else []) + self.lower(q["c"])]), "by": self.runs(proper(by["c"]))}]

    @staticmethod
    def runs(chars):
        from common import squash
        return squash(chars)

    def run(self):
        p = self.plan; a, z = p["files"]; part = None; held = None; self.about(); play = 0; self.notes = self.endnotes(a, z)
        for n in range(a, z + 1):
            if n in SKIP: continue
            part = p.get("parts", {}).get(n, part); ps = self.read(n); head = next((q for q in ps if q["tag"] in ("h1", "h2")), None)
            rest = [q for q in ps if q["tag"] == "p"]; words = [q for q in rest if q["c"]]
            if n in (103, 109, 116): play = [q for q in words[:4] if q["k"] == "p26"]; continue            # a play's title page
            if n in (104, 110): play.append({"k": "p33", "c": self.dedicated(words)}); continue
            if n in (75, 117, 203): held = words; continue                     # a quotation before the first chapter
            if n == 251: part = heading(text_of(head["c"])); held = words[2:]; dedic = self.dedicated(words[:2]); continue
            if n == 188: self.chapter(TITLES[n], part); continue
            if n == 189: self.put("p", self.dedicated(words[:2]), mid=1); self.put("p", self.lower(words[2]["c"])); continue
            name = TITLES.get(n) or heading(text_of(head["c"]))
            if not words: part = name; continue
            if 190 <= n <= 195:
                if n > 190: self.section(name)
                self.body(n, rest); continue
            if name in NUMBERS: name = f"Chapter {NUMBERS.index(name) + 1}"
            if m := re.fullmatch(r"Chapter (\d+)", name): name = f"Chapter {int(m[1]) - (int(m[1]) > 26)}"
            if m := re.fullmatch(r"(Part \w+): (.*)", name): part, name = name, m[2]
            if n in (127,): part = name
            if n in (98, 105, 111, 118): name = "Characters in the play"
            self.chapter(name, part)
            if held and n != 118: self.quote(held[:-1], held[-1]); held = None
            if n == 252: self.put("p", dedic, mid=1)
            if n in (98, 105, 111, 118, 126): self.cast(n, words, play); play = 0
            else:
                if n in (187, 196, 197): rest = [q for q in rest if q["k"] != "p26"]
                self.body(n, rest)
        self.close(); self.cover(); self.problems += [("uncalled note", k, text_of(c)[:50]) for k, c in self.notes.items()]
        book = {"id": p["id"], "title": p["title"], "author": FOLDER, "edition": f"First published in {p['year']}. Translated by {p['by']}. {EDITION}", "folder": FOLDER, "linked": True,
                "answers": {}, "answersIntro": [], "terms": self.terms, "chapters": self.chapters, "pageOffset": 0, "start": self.chapters[1]["sections"][0]["id"]}
        (self.out / "book.json").write_text(json.dumps(book, ensure_ascii=False, separators=(",", ":")))
        return {**book, "problems": self.problems}

    def cast(self, n, words, front):
        """Who is in the play, one to a line, and what is said about it."""
        for q in front or []: self.put("p", q["c"] if q["k"] == "p33" else plain({"OR, THE CROSS-PURPOSE": "Or, The Cross-Purpose", "A PLAY IN FIVE ACTS": "A play in five acts"}.get(text_of(q["c"]), text_of(q["c"]))), mid=1)
        end = next((i for i, q in enumerate(words) if len(q["c"]) > 60 and re.search("presented|^NOTE", text_of(q["c"]))), len(words))
        self.put("p", [x for i, c in enumerate([plain(s) for s in CAST] if n == 111 else [q["c"] for q in words[:end]]) for x in (plain("\n") if i else []) + c], verse=1)
        self.body(n, words[end:])

    def cover(self):
        p = self.plan; path = self.out / "fig/cover.png"
        if not p["cover"]: return draw(p, path)
        pix = pymupdf.Pixmap(self.z.read(f"Ops/images/{p['cover']}"))
        if pix.alpha: pix = pymupdf.Pixmap(pix, 0)
        pix = pymupdf.Pixmap(pymupdf.csRGB, pix); (straighten(pix, p["corners"]) if "corners" in p else pix).save(path)


def draw(plan, path):
    """A cover like the plain ones of the first French editions: cream paper, a frame of one black line and two red ones."""
    d = pymupdf.open(); p = d.new_page(width=400, height=620); fat = font("Bodoni 72.ttc", spare="tibo"); book = font("Georgia.ttf", spare="tiro"); fat = font("Didot.ttc", spare="tibo")
    red, ink = (.78, .16, .12), (.14, .12, .11); p.draw_rect(p.rect, fill=(.97, .94, .86), color=None)
    p.draw_rect((24, 24, 376, 596), color=ink, width=1.3); p.draw_rect((30, 30, 370, 590), color=red, width=.9); p.draw_rect((34, 34, 366, 586), color=red, width=.9)
    def line(t, y, size, f, color, wide=290):
        size = min(size, size * wide / f.text_length(t, size)); w = pymupdf.TextWriter(p.rect); w.append((200 - f.text_length(t, size) / 2, y), t, font=f, fontsize=size); w.write_text(p, color=color, render_mode=2 if f is fat else 0)
    big, small, kind, foot = {
        "camus-plays": (["CALIGULA"], "AND THREE OTHER PLAYS", "PLAYS", "1944–1949"), "camus-possessed": (["THE", "POSSESSED"], "AFTER DOSTOYEVSKY", "PLAY", "1959"),
        "camus-betwixt": (["BETWIXT", "AND BETWEEN"], "", "ESSAYS", "1937"), "camus-nuptials": (["NUPTIALS"], "", "ESSAYS", "1938"),
        "camus-resistance": (["RESISTANCE,", "REBELLION", "AND DEATH"], "", "ESSAYS", "1944–1958")}[plan["id"]]
    line("ALBERT CAMUS", 92, 19, book, ink); y = 168
    for t in big: line(t, y, 44, fat, red); y += 52
    if small: line(small, y - 10, 16, book, ink); y += 26
    line(kind, y + 6, 12, book, ink); line(foot, 552, 14, book, ink)
    p.get_pixmap(matrix=pymupdf.Matrix(2, 2)).save(path)


def find(path):
    if Path(path).suffix.lower() != ".epub": return False
    try: z = zipfile.ZipFile(path); opf = z.read("Ops/content.opf").decode()
    except Exception: return False
    return "Collected Works of Albert Camus" in opf and "Delphi Classics" in opf and "Ops/287.html" in z.namelist()

def openings(z):
    import html
    return Openings((html.unescape(re.sub("<[^>]+>", "", z.read(f"Ops/{n:03}.html").decode())) for n in range(8, 283)), NAMES)

def run(path, shelf):
    learned = openings(zipfile.ZipFile(path))
    return [Importer(path, shelf, plan, learned).run() for plan in BOOKS]
