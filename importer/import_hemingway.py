"""Ernest Hemingway, from Delphi Classics' EPUB of the complete works: seventeen books in a folder of their own.

The three early story collections keep their own books and covers. The stories that came after them share one, and
so do the newspaper pieces. Covers are the first editions the EPUB pictures; three stand at an angle there and are
turned to face the front, and three are drawn.
"""
import json, re, zipfile
from html.parser import HTMLParser
from pathlib import Path
import numpy as np
import pymupdf
from import_orwell import Importer as Base, plain, swap, text_of, trim
from orwell_capitals import titled
from orwell_covers import font

FOLDER = "Ernest Hemingway"
EDITION = "Delphi Classics, 2016"

# files: (first, last) of the chapters. about: the publisher's introduction and pictures. cover: its picture, and for one at an angle the corners of its front.
BOOKS = [
    dict(id="hemingway-torrents", title="The Torrents of Spring", year=1926, files=(17, 36), about=[11, 12, 13, 15, 16], cover="img12.jpg"),
    dict(id="hemingway-sun", title="The Sun Also Rises", year=1926, files=(43, 64), about=[37, 38, 40, 41], cover="img17.jpg", quotes=42),
    dict(id="hemingway-farewell", title="A Farewell to Arms", year=1929, files=(71, 116), about=[65, 66, 68, 69, 70], cover="img21.png", corners=[(71, 18), (343, 21), (330, 441), (73, 490)]),
    dict(id="hemingway-have", title="To Have and Have Not", year=1937, files=(121, 149), about=[117, 118, 120], cover="img26.jpg"),
    dict(id="hemingway-bell", title="For Whom the Bell Tolls", year=1940, files=(156, 198), about=[150, 151, 153], cover="img29.jpg", quotes=155, dedication=154),
    dict(id="hemingway-river", title="Across the River and into the Trees", year=1950, files=(204, 248), about=[199, 200, 202, 203], cover="img32.jpg"),
    dict(id="hemingway-sea", title="The Old Man and the Sea", year=1952, files=(255, 255), about=[249, 250, 251, 252, 253], cover="img37.jpg", dedication=254),
    dict(id="hemingway-time", title="In Our Time", year=1925, files=(266, 296), about=[257, 258], cover="img42.jpg"),
    dict(id="hemingway-women", title="Men Without Women", year=1927, files=(299, 312), about=[257, 298], cover="img47.png"),
    dict(id="hemingway-winner", title="Winner Take Nothing", year=1933, files=(315, 330), about=[257, 314], cover="img49.jpg"),
    dict(id="hemingway-stories", title="Other Stories", year=None, files=(262, 359), about=[257, 261, 259, 256], cover=None,
         parts={262: "Three Stories and Ten Poems, 1923", 332: "The First Forty-Nine Stories, 1938", 338: "Stories of the Spanish Civil War", 343: "From magazines and papers"}),
    dict(id="hemingway-column", title="The Fifth Column", year=1938, files=(368, 378), about=[364, 365, 367, 363], cover="img55.jpg"),
    dict(id="hemingway-poems", title="Poems", year=None, files=(381, 419), about=[379], cover=None),
    dict(id="hemingway-afternoon", title="Death in the Afternoon", year=1932, files=(426, 451), about=[421, 422, 424], cover="img61.jpg", dedication=425,
         parts={426: "Chapters", 446: "Pictures and back matter"}),
    dict(id="hemingway-hills", title="Green Hills of Africa", year=1935, files=(454, 470), about=[453], cover="img147.jpg", corners=[(26, 9), (197, 6), (194, 275), (26, 299)]),
    dict(id="hemingway-journalism", title="Journalism", year=None, files=(473, 582), about=[420], cover=None,
         parts={473: "The Kansas City Star, 1917–18", 486: "The Toronto Star, 1922", 493: "The Wild Years"}),
    dict(id="hemingway-feast", title="A Moveable Feast", year=1964, files=(588, 610), about=[583, 587, 584, 585, 8, 9, 10, 360, 491, 612, 613], cover="img153.jpg", corners=[(50, 42), (307, 13), (307, 448), (53, 508)]),
]
SKIP = {472, 485, 491, 492, *range(263, 332), 337, 342}            # titles and lists; Other Stories takes only what the collections before it don't have
PARTED = {17, 23, 29, 32, 43, 51, 63, 71, 84, 97, 106, 112, 121, 127, 131, 455, 457, 465, 468, 494, 509, 517, 526, 537, 542, 550, 554, 558, 566, 569, 572}       # a part begins here
INSIDE = {324, 325, *range(503, 508)}                    # pieces of the chapter before
OPENINGS = [*range(72, 117), *range(262, 310), *range(311, 353), *range(426, 446)]       # first words in capitals
NAMES = {w.upper(): w for w in "I Milan Catherine Jim Gilmore Canada Peduzzi Dick Boulton Indian Hortons Bay Nick Padua Krebs Methodist Mr. Mrs. Elliot Americans Manuel Garcia Ebro Henry’s Jack July William Campbell Madrid Paco Chicote’s Nickie Wyoming September January Barkley Civilian".split() if w != "Civilian"}

MEND = [        # misreadings of the scans behind the text: (file or None, what it says, what it should say)
    (None, r"\bmodem\b", "modern"), (None, r"\bhorms\b", "horns"), (171, "professoi”", "professor,”"), (173, "grandfathei\\b", "grandfather"), (174, r"\bfeai\b", "fear"), (176, r"\bothet\b", "other"),
    (168, "littie", "little"), (192, r"\bothei\b", "other"), (166, "mixacle", "miracle"), (178, "sunand wind", "sun- and wind"), (165, "the plaze", "the plaza"), (173, "portecochere", "porte-cochere"),
    (327, "batttle", "battle"), (346, "feeet", "feet"), (351, "commeal", "cornmeal"), (351, "leanto", "lean-to"), (373, r"zwolf\b", "zwölf."), (375, "ceufs", "oeufs"), (376, "protectiles", "projectiles"),
    (484, r"\b191$", "1918"), (486, "pnrice", "price"), (487, "origiating", "originating"), (487, r"The are General", "They are General"), (474, "ques tioned", "questioned"), (474, "w ent", "went"), (474, "acro ss", "across"), (474, "`dope", "‘dope"),
    (475, "ag ain", "again"), (475, "Geo rge", "George"), (475, "dru g", "drug"), (475, "oug htta", "oughtta"), (475, "retu rned", "returned"), (475, "b rought", "brought"), (475, "borin g", "boring"),
    (477, "sp ecial", "special"), (479, "fas t", "fast"), (481, "woul dn", "wouldn"), (483, "t ank", "tank"), (484, "you ng", "young"), (484, "interurb an", "interurban"), (484, "sle et", "sleet"), (484, "gi rls", "girls"),
    (486, "ahalf", "a half"), (437, "crescient", "crescent"), (443, "hemorrage", "hemorrhage"), (447, "hemmorhage", "hemorrhage"), (214, "mètier", "métier"), (447, "envesture", "investiture"), (534, "utentils", "utensils"),
    (580, "com meal", "corn meal"), (582, "windslab", "wind-slab"), (182, "bulletspatting", "bullets-patting"), (165, "builfighters", "bullfighters"), (166, r"\bifl Spain", "in Spain"), (166, r"\bfroni\b", "from"),
    (159, "suilenly", "sullenly"), (159, "anxsthesia", "anæsthesia"), (340, "helment", "helmet"), (147, "framehouses", "frame houses"), (158, "pineneedle", "pine-needle"), (158, "aburmiento", "aburrimiento"), (158, "timbet", "timber"),
    (345, "weedfield", "weed field"), (447, "longostinos", "langostinos"), (447, "ecrivisse", "ecrevisse"), (166, "yellowbrown", "yellow-brown"), (168, "thirtyseven", "thirty-seven"), (168, "fortyeight", "forty-eight"),
    (169, "tightfitting", "tight-fitting"), (171, "threeday", "three-day"), (173, "selfdiscipline", "self-discipline"), (190, "muckfaced", "muck-faced"), (193, "graypainted", "gray-painted"), (193, "redrimmed", "red-rimmed"),
    (197, "scarheaded", "scar-headed"), (197, "graywhite", "gray-white"), (198, "lefthand", "left-hand"), (197, "ThirtyFifth", "Thirty-Fifth"), (333, "bigbored", "big-bored"), (333, "bigfooted", "big-footed"),
    (334, "hardworking", "hard-working"), (334, "hawkfaced", "hawk-faced"), (334, "halfpast", "half-past"), (334, "razorsharp", "razor-sharp"), (334, "tonload", "ton-load"), (343, "doublecross", "double-cross"), (373, "brokenfaced", "broken-faced"),
    (376, "ordinarysized", "ordinary-sized"), (431, "hawknosed", "hawk-nosed"), (498, "dulleyed", "dull-eyed"), (518, "lighthaired", "light-haired"), (523, "treelined", "tree-lined"), (528, "cattleloading", "cattle-loading"),
    (159, "anyWay", "anyway"), (164, "“ Vamos", "“Vamos"), (164, r"\btO stay", "to stay"), (166, "toPilar", "to Pilar"), (169, "ring.”You, “ she", "ring.” “You,” she"), (171, "intent~on", "intention"), (173, "MantequerIas", "Mantequerías"),
    (None, "AndalucIa", "Andalucía"), (173, r"Carabanchel\.They", "Carabanchel. They"), (174, "JardIn", "Jardín"), (186, "GracIa", "García"), (91, "DelCredo", "Del Credo"), (53, "LaNegresse", "La Negresse"),
    (214, r"thought1 It", "thought. It"), (498, r"worth\.0014 1/4cents", "worth .0014¼ cents"), (327, r"Humanist\*", "Humanist"), (None, r"\bthe the\b", "the"), (None, r"\|", "]"),
]


class Reader(HTMLParser):
    """One file as paragraphs: {"k": class, "tag": tag, "c": [(character, marks)], "img": picture}."""
    STYLE = {"t3": ("b", "i"), "t4": ("b",), "t7": ("b",), "t8": ("i",), "t9": ("i",)}
    def __init__(self): super().__init__(); self.out, self.on, self.stack = [], None, []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("p", "h1", "h2", "li"): self.on = {"k": a.get("class", ""), "tag": tag, "c": []}; self.out.append(self.on)
        elif tag == "span": self.stack.append(self.STYLE.get(a.get("class"), ()))
        elif tag == "br" and self.on: self.on["c"].append(("\n", ()))
        elif tag == "img" and self.on: self.on["img"] = a["src"]
    def handle_endtag(self, tag):
        if tag == "span" and self.stack: self.stack.pop()
        if tag in ("p", "h1", "h2", "li"): self.on = None
    def handle_data(self, data):
        if self.on is not None: self.on["c"] += [(ch, tuple(dict.fromkeys(m for s in self.stack for m in s))) for ch in re.sub(r"[ \t\r\n\xa0]+", " ", data)]


def heading(s):
    """A heading in capitals as a title, and its number in words as they stand."""
    s = s.strip(); known, s = s.isupper(), re.sub(r"^((?:PART|Part|BOOK) \w+)\. ", r"\1: ", s)
    if known:
        s = titled(s.rstrip(".").replace("..", "…"))
        for a, b in ((" And ", " and "), ("Tucked in", "Tucked In"), ("L’envoi", "L’Envoi"), (" Into ", " into "), ("Part i", "Part I")): s = s.replace(a, b)
    s = re.sub(r"\b([IVX]+)\b", lambda m: m[1], s).replace("U. S", "U.S.").replace("U.S..", "U.S.")
    return s


class Importer(Base):
    def __init__(self, src, shelf, plan):
        self.z, self.plan = zipfile.ZipFile(src), plan
        self.out = Path(shelf) / plan["id"]; (self.out / "fig").mkdir(parents=True, exist_ok=True)
        self.chapters, self.terms, self.problems, self.mended = [], {}, [], set()

    def read(self, n):
        r = Reader(); r.feed(self.z.read(f"Ops/{n:03}.html").decode().partition("<body")[2].partition(">")[2]); r.close()
        for p in r.out:
            p["c"] = trim(p["c"])
            for i, (at, wrong, right) in enumerate(MEND):
                if at in (None, n):
                    for m in reversed(list(re.finditer(wrong, text_of(p["c"])))): p["c"] = swap(p["c"], m.start(), m.end(), right); self.mended.add(i)
        return [p for p in r.out if p["c"] or "img" in p]

    def picture(self, src, chars, photo=1):
        pix = pymupdf.Pixmap(self.z.read(f"Ops/{src}"))
        if pix.height < 20: return                          # an ornament
        name = Path(src).stem + ".png"; pix.save(self.out / "fig" / name)
        self.put("fig", src=name, w=round(pix.width / 1.62), h=round(pix.height / 1.62), alt=text_of(chars)[:160] or "A picture", ex=False, **({"photo": 1} if photo else {}))
        if chars: self.put("cap", chars)

    def about(self):
        p = self.plan; self.chapter("About this book" if p["year"] else f"About these {p['title'].lower()}" if p["title"] in ("Poems",) else "About this collection", by="The publisher’s introduction", extra=1)
        pages = [self.read(n) for n in p["about"]]
        for ps in pages:
            for q in ps:
                if q["k"] in ("p19", "p20", "p32"): self.put("p", q["c"])
        for ps in pages:
            for q in ps:
                if "img" in q: self.picture(q["img"], plain(text_of(next((c["c"] for c in ps if c["k"] == "p7" and c["c"]), []))))
        if d := p.get("dedication"):
            self.put("h2", plain("Dedication")); self.put("p", plain("\n".join(titled(text_of(q["c"])).replace("And", "and") if text_of(q["c"]).isupper() else text_of(q["c"]) for q in self.read(d))), mid=1)

    def quotes(self, ps):
        """Quotations at the head of a book or a part, each with the name under it."""
        out, said = [], []
        for q in ps:
            if q["k"] in ("p21", "p25", "p28"):
                by = [(c, m) for c, m in q["c"] if c != "\n"]; t = text_of(by); m = re.match(r"[A-Z ]{6,}", t)
                if m: by = plain(titled(m[0])) + by[m.end():]
                out.append({"q": self.runs(said), "by": self.runs(by)}); said = []
            else: said += (plain("\n") if said else []) + [(c, m) for c, m in q["c"]]
        return out

    @staticmethod
    def runs(chars):
        from common import squash
        return squash(chars)

    def lower(self, n, chars):
        """The first words of a chapter, printed in capitals, as ordinary words."""
        t = text_of(chars); m = re.match(r"(?:[“”‘]?(?:[A-Z][A-Z’\-.]*|1919)[,.?;!]?”? )+(?=.*[a-z])", t + " ")
        if n not in OPENINGS or not m or not re.search(r"[A-Z]{2}", m[0]): return chars
        new, start = [], True
        for w in m[0][:-1].split(" "):
            core = w.strip("“”,?;!"); core = core if core in NAMES else core.rstrip(".")
            low = NAMES.get(core, core.lower())
            if start: low = low[0].upper() + low[1:]
            start = bool(re.search(r"[.?!]”?$", w)) and core not in ("MR.", "MRS.") and not w.endswith("?”"); new.append(w.replace(core, low))
        s = " ".join(new); self.opened.append(s + t[len(s):len(s) + 25])
        s = s.replace("one fourth", "one Fourth"); out = plain(s) + chars[len(s):]
        return swap(out, len(s), len(s) + 8, " carried") if n == 278 else out

    def body(self, n, ps):
        first = True; play = n in range(368, 379); poem = n in range(381, 420) or n == 508; held = title = None
        if n == 508: ps = [{"k": "p27", "tag": "p", "c": [x for i, q in enumerate(ps) for x in ([("\n", ())] if i else []) + q["c"]]}]
        for i, q in enumerate(ps):
            t, k, c = text_of(q["c"]), q["k"], q["c"]
            if "img" in q:
                if n == 446:
                    if held: self.picture(held, title or []); title = None
                    held = q["img"]
                else: self.picture(q["img"], c, 0)
                continue
            if n == 446:                                   # each photograph comes before its caption
                if k == "p23": title = plain(t, "b"); continue
                if held: self.picture(held, (title + plain(". ") if title else []) + c); held = title = None
                else: self.put("p", c)
                continue
            if first and k in ("p19", "p20"): c = self.lower(n, c); first = False
            if re.fullmatch(r"[*\s]+", t): self.put("p", plain("* * *"), mid=1)
            elif n == 303 and t.startswith("A MEAL IN") or n in (324, 325) and i == 0: self.section(heading(t)); first = True
            elif k == "p27" and poem: self.put("p", c, verse=1)
            elif k == "p27": self.put("p", c, verse=1, **{"in": 1})
            elif poem and i == len(ps) - 1 and re.search(r"\d{4}\)?$", t): self.put("attrib", c)
            elif k in ("p4", "p7", "p22", "p23", "p24", "p33") and re.search("AUTHOR’S|^P. S. —|THE AUTHOR TO", t) or n == 33 and k == "p23": self.put("h2", plain(heading(t.rstrip(":"))))
            elif n == 447 and k == "p4": self.put("h2", plain(t))
            elif n == 450 and t.isupper(): self.put("h2", plain(titled(t)))
            elif n == 447: self.put("p", c, hang=1)
            elif k in ("p4", "p22", "p23"): self.put("p", c, mid=1)
            elif k in ("p21", "p25") or len(t) < 32 and i >= len(ps) - 2 and re.fullmatch(r"(ERNEST HEMINGWAY 1938|Ernest Hemingway|San Francisco de Paula, Cuba|E\. H\.|M\. H\.|ERNEST)", t): self.put("attrib", c)
            elif t == "A NATURAL HISTORY OF THE DEAD" and n == 437: self.put("p", plain(heading(t), "b"), mid=1)
            elif play and i == 0: self.put("p", c)
            else: self.put("p", c)

        if held: self.picture(held, title or [])

    def run(self):
        p = self.plan; a, z = p["files"]; part = sub = None; quotes = self.quotes(self.read(p["quotes"])) if "quotes" in p else None; season = ""
        self.opened = []; self.about()
        for n in range(a, z + 1):
            part = p.get("parts", {}).get(n, part)
            if n in SKIP and p["id"] in ("hemingway-stories", "hemingway-journalism"): continue
            ps = self.read(n); heads = [i for i, q in enumerate(ps) if q["tag"] == "h2"]
            if n in INSIDE:
                if heads: self.section(heading(text_of(ps[0]["c"]))); ps = ps[1:]
                self.body(n, ps); continue
            if n in (454, 588):
                if n == 454: self.chapter("Foreword", None); self.body(n, ps)
                else:
                    said = " ".join(text_of(q["c"]) for q in ps if q["k"] == "p19" and "ERNEST" not in text_of(q["c"]) and "friend" not in text_of(q["c"]))
                    quotes = [{"q": [[said, ""]], "by": [["Ernest Hemingway, to a friend, 1950", ""]]}]
                continue
            name = heading(text_of(ps[heads[0]]["c"])); rest = ps[heads[0] + 1:]
            if n in PARTED:
                if n < 460 or n in (465, 468):
                    part = name + (f" ({text_of(rest[0]['c'])})" if rest and p["id"] == "hemingway-have" else "")
                    if n in (17, 23, 29, 32): quotes = self.quotes(rest)
                    continue
                part = titled(name.partition(": ")[2].upper()); self.chapter("Introduction", part, "The editor"); self.body(n, rest); continue
            if p["id"] == "hemingway-column": part, name = re.match(r"(Act \w+) (Scene \w+)", name).groups()
            if m := re.fullmatch(r"Chapter (\w+)", name):
                words = ["One", "Two", "Three", "Four", "Five", "Six", "Seven"]; name = f"Chapter {words.index(m[1]) + 1}" if m[1] in words else name
            if n == 493: part = "The Wild Years"
            self.chapter(name, part, "The editor" if n == 493 else "")
            if quotes: self.chapters[-1]["epigraph"], quotes = quotes, None
            cuts = [i - heads[0] - 1 for i in heads[1:]] + [len(rest)]; self.body(n, rest[:cuts[0]])
            for i, j in zip(cuts, cuts[1:]):
                more = heading(text_of(rest[i]["c"]))
                (self.chapter(more, part) if n == 296 else self.name(more)); self.body(n, rest[i + 1:j])
        self.close(); self.cover()
        book = {"id": p["id"], "title": p["title"], "author": FOLDER, "edition": f"First published in {p['year']}. {EDITION}" if p["year"] else EDITION, "folder": FOLDER, "linked": True,
                "answers": {}, "answersIntro": [], "terms": {}, "chapters": self.chapters, "pageOffset": 0, "start": self.chapters[1]["sections"][0]["id"]}
        (self.out / "book.json").write_text(json.dumps(book, ensure_ascii=False, separators=(",", ":")))
        return {**book, "problems": self.problems}

    def cover(self):
        p = self.plan; path = self.out / "fig/cover.png"
        if not p["cover"]: return draw(p, path)
        pix = pymupdf.Pixmap(self.z.read(f"Ops/images/{p['cover']}"))
        if pix.alpha: pix = pymupdf.Pixmap(pix, 0)
        pix = pymupdf.Pixmap(pymupdf.csRGB, pix); pix = straighten(pix, p["corners"]) if "corners" in p else trimmed(pix)
        pix.save(path)


def pixels(pix): return np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.stride)[:, :pix.width * 3].reshape(pix.height, pix.width, 3)

def trimmed(pix):
    """A cover without the white it was photographed on."""
    im = pixels(pix); white = lambda line: (line.min(axis=1) > 225).mean() > .25
    while white(im[0]): im = im[1:]
    while white(im[-1]): im = im[:-1]
    while white(im[:, 0]): im = im[:, 1:]
    while white(im[:, -1]): im = im[:, :-1]
    return pymupdf.Pixmap(pymupdf.csRGB, im.shape[1], im.shape[0], im.tobytes(), False)


def straighten(pix, corners, h=900):
    """A book's front, seen at an angle, as if from straight ahead."""
    w = round(h * .68); a, b = [], []
    for (x, y), (u, v) in zip([(0, 0), (w, 0), (w, h), (0, h)], corners):
        a += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]; b += [u, v]
    k = np.linalg.solve(np.array(a, float), np.array(b, float)); ys, xs = np.mgrid[0:h, 0:w]
    d = k[6] * xs + k[7] * ys + 1; u = (k[0] * xs + k[1] * ys + k[2]) / d; v = (k[3] * xs + k[4] * ys + k[5]) / d
    im = pixels(pix).astype(float)
    u, v = u.clip(0, pix.width - 1.001), v.clip(0, pix.height - 1.001); i, j = u.astype(int), v.astype(int); f, g = (u - i)[..., None], (v - j)[..., None]
    out = (im[j, i] * (1 - f) + im[j, i + 1] * f) * (1 - g) + (im[j + 1, i] * (1 - f) + im[j + 1, i + 1] * f) * g
    return pymupdf.Pixmap(pymupdf.csRGB, w, h, out.round().astype(np.uint8).tobytes(), False)


def draw(plan, path):
    """Covers for the books that never had one, after Scribner's jackets of the thirties."""
    d = pymupdf.open(); p = d.new_page(width=400, height=600); fat = font("Georgia Bold.ttf", spare="tibo"); book = font("Georgia.ttf", spare="tiro"); script = font("Georgia Italic.ttf", spare="tiit")
    paper, band, lines, small = {
        "hemingway-stories": ((.95, .92, .84), (.68, .14, .13), ["OTHER", "STORIES"], "1923–1972"),
        "hemingway-poems": ((.90, .88, .80), (.16, .33, .38), ["POEMS"], "1916–1965"),
        "hemingway-journalism": ((.94, .92, .87), (.13, .13, .14), ["JOURNALISM"], "Kansas City and Toronto")}[plan["id"]]
    gold, ink = (.76, .62, .33), (.1, .09, .09)
    def line(t, y, size, f, color, wide=330):
        size = min(size, size * wide / f.text_length(t, size)); w = pymupdf.TextWriter(p.rect); w.append((200 - f.text_length(t, size) / 2, y), t, font=f, fontsize=size); w.write_text(p, color=color)
    p.draw_rect(p.rect, fill=paper, color=None); p.draw_rect((0, 0, 400, 235), fill=band, color=None)
    line("ERNEST", 98, 62, fat, paper, 300); line("HEMINGWAY", 172, 62, fat, paper, 340)
    for i in range(4): p.draw_line((0, 252 + i * 9), (400, 252 + i * 9), color=gold, width=3)
    y = 385 if len(lines) > 1 else 412
    for t in lines: line(t, y, 58, fat, band); y += 66
    line(small, y + 6, 22, script, ink); p.draw_line((150, 560), (250, 560), color=gold, width=2)
    p.get_pixmap(matrix=pymupdf.Matrix(2, 2)).save(path)


def find(path):
    if Path(path).suffix.lower() != ".epub": return False
    try: z = zipfile.ZipFile(path); opf = z.read("Ops/content.opf").decode()
    except Exception: return False
    return "Complete Works of Ernest Hemingway" in opf and "Delphi Classics" in opf and "Ops/613.html" in z.namelist()

def run(path, shelf): return [Importer(path, shelf, plan).run() for plan in BOOKS]
