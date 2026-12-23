"""Convert the PDF of "The Oxford Handbook of Ethiopian Languages" into book.json.

Run it through import_book.py.

A handbook to look things up in, so there are no exercises. Running text becomes
paragraphs. Tables and glossed examples depend on what stands under what, so they
become "plates": real text, placed where the page puts it. Maps, trees and photos
become pictures.
"""
import json, os, re, unicodedata
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
import pymupdf
from common import LIGATURES, near, squash

pymupdf.TOOLS.mupdf_display_errors(False)

PAGE_OFFSET = 103                # printed page = PDF page - 103
SKIP = {"Contents", "Detailed contents", "List of maps, figures, and tables"}
DRAWN = (197, 198, 199)          # pages with letters drawn as pictures
END = 1412                       # the publisher's list of other books starts here
WIDTH = 360                      # of the text on every page
GREY = (.90, .91, .91)           # behind tables
LIST = re.compile(r"^(\([ivx]+\)|\([a-z]\)|\(\d{1,2}\)|[•–]|\d{1,2}\.|[a-z]\.)\s+")
EXAMPLE = re.compile(r"^\(\d{1,3}[a-z]?[’']?\)")
CAPTION = re.compile(r"(?i)^(table|figure|map) \d")
BRACES = {"}": "}", "{": "{", "⎧": "{", "⎨": "{", "⎩": "{", "⎪": "{"}


# ---- reading one page ---------------------------------------------------
def letters(doc, pages):
    """Count glyph numbers per letter. Small capitals read as plain lowercase
    letters, and only their glyph numbers tell them apart."""
    seen = defaultdict(Counter)
    for n in pages:
        for s in doc[n - 1].get_texttrace():
            for c in s["chars"]:
                if 97 <= c[0] <= 122 and c[1] > 0: seen[s["font"]][(c[1] - c[0], c[0])] += 1
    return seen


def plain_offsets(seen):
    """Ordinary lowercase letters are numbered in alphabetical order; small capitals aren't."""
    out = {}
    for font, counts in seen.items():
        spread = defaultdict(set)
        for (off, c), k in counts.items(): spread[off].add(c)
        out[font] = {off for off, cs in spread.items() if len(cs) >= 5}
    return out


class Row:
    """One line of print: glyphs as (char, marks, x0, x1), left to right."""
    def __init__(self, glyphs, left):
        size = Counter()
        for g in glyphs:
            if g["c"].strip(): size[round(g["z"], 1)] += 1
        top = max(size)
        big = [z for z in size if z > top * .8]
        self.size = max(big, key=lambda z: size[z])
        self.y = Counter(round(g["y"], 1) for g in glyphs if g["z"] > top * .8 and g["c"].strip()).most_common(1)[0][0]
        self.font = Counter(g["f"] for g in glyphs if g["c"].strip()).most_common(1)[0][0]
        self.g = []
        for g in glyphs:
            m = []
            if "Semibold" in g["f"] or "Bold" in g["f"]: m.append("b")
            if "It" in g["f"].split("-")[-1]: m.append("i")
            if g["sc"]: m.append("sc")
            if g.get("pic"): m = [g["pic"]]
            elif g["z"] < self.size * .82:
                if g["y"] < self.y - 1: m.append("sup")
                elif g["y"] > self.y + .7: m.append("sub")
            self.g.append((g["c"], tuple(m), g["x0"] - left, g["x1"] - left))
        real = [g for g in self.g if g[0].strip()]
        self.x0, self.x1 = min(g[2] for g in real), max(g[3] for g in real)
        self.text = "".join(g[0] for g in self.g).replace("\xad", "").strip()

    def chars(self): return [(c, m) for c, m, _, _ in self.g]

    def widest(self):
        real = [g for g in self.g if g[0].strip()]
        return max((b[2] - a[3] for a, b in zip(real, real[1:])), default=0)

    def segs(self):
        """Split where the gap is wider than a space, or a tab stands between."""
        out, prev, space = [], None, None
        for g in self.g:
            if not g[0].strip(): space = g if prev else None; continue
            if prev is None or g[2] - prev[3] > .34 * self.size: out.append([g])
            else:
                if space or g[2] - prev[3] > .14 * self.size: out[-1].append((" ", tuple(k for k in prev[1] if k in g[1]), prev[3], g[2]))
                out[-1].append(g)
            prev, space = g, None
        return out


class Page:
    def __init__(self, doc, n, plain):
        self.n, pg = n, doc[n - 1]
        self.read_drawings(pg)
        small, marks = set(), []
        for s in pg.get_texttrace():
            marks += [(chr(c[0]), *c[2]) for c in s["chars"] if unicodedata.combining(chr(c[0]))]
            ok, cs = plain.get(s["font"], set()), s["chars"]
            for i, c in enumerate(cs):
                joined = i + 1 < len(cs) and cs[i + 1][1] == -1      # first letter of a ligature
                if 97 <= c[0] <= 122 and c[1] > 0 and not joined and ok and c[1] - c[0] not in ok:
                    small.add((round(c[2][0], 1), round(c[2][1], 1)))
        lines, self.turned = [], []
        blocks = pg.get_text("rawdict", flags=pymupdf.TEXT_PRESERVE_WHITESPACE)["blocks"]
        self.restore(blocks, marks)
        for b in blocks:
            for l in b.get("lines", []):
                gl = []
                for s in l["spans"]:
                    if s["size"] < 3: continue
                    for ch in s["chars"]:
                        c = LIGATURES.get(ch["c"], ch["c"])
                        if c == "\u200b" or (ord(c[0]) < 32 and c not in "\t\n"): continue
                        o = ch["origin"]
                        if any((round(o[0] + dx, 1), round(o[1], 1)) in small for dx in (0, .05, -.05)): sc = True
                        else: sc = False
                        gl.append({"c": " " if c in "\t\n\u2002\u2003\u2009" else c, "x0": ch["bbox"][0], "x1": ch["bbox"][2],
                                   "y0": ch["bbox"][1], "y1": ch["bbox"][3], "y": o[1], "z": s["size"], "f": s["font"], "sc": sc})
                if not any(g["c"].strip() for g in gl): continue
                if abs(l["dir"][1]) > .5: self.turned.append((l["bbox"], l["dir"][1] < 0, gl)); continue
                for g in [g for g in gl if g["c"] in BRACES and g["z"] > 14 or g["c"] in "⎧⎨⎩⎪"]:
                    self.braces.append([g["x0"], g["y0"], g["x1"], g["y1"], BRACES[g["c"]]]); gl.remove(g)
                if any(g["c"].strip() for g in gl): lines.append(gl)
        self.braces = self.join_braces(self.braces)
        self.drawn = self.letters_drawn()
        for i, box in enumerate(self.drawn):
            near_ = [gl for gl in lines if min(g["y"] for g in gl) - 9 < (box[1] + box[3]) / 2 < max(g["y"] for g in gl) + 2]
            if not near_: continue
            y = Counter(round(g["y"], 1) for gl in near_ for g in gl if g["z"] > 8).most_common(1)
            pic = {**near_[0][0], "c": "\ufffc", "x0": box[0], "x1": box[2], "y": y[0][0] if y else box[3], "z": near_[0][0]["z"], "f": "", "sc": False,
                   "pic": f"pic:p{n}-letter{i}:{box[2] - box[0]:.1f}x{box[3] - box[1]:.1f}"}
            blank = lambda x: {**pic, "c": " ", "x0": x, "x1": x, "pic": ""}
            line = next((gl for gl in near_ if gl[0]["x0"] < box[0] and gl[-1]["x1"] > box[2]), None)
            if line is None: lines.append([blank(box[0]), pic, blank(box[2])]); continue
            k = next(k for k, g in enumerate(line) if g["x0"] > box[0] and g["c"].strip())
            line[k:k] = [*([blank(box[0])] if box[0] - max(g["x1"] for g in line[:k] if g["c"].strip()) > 1.9 else []), pic, *([blank(box[2])] if line[k]["x0"] - box[2] > 1.9 else [])]
        self.columns = [gl for gl in lines]
        self.rows = self.group(lines)

    @staticmethod
    def restore(blocks, marks):
        """MuPDF's text reader loses an accent that ends a line or a cell. Put each one back on its letter."""
        spans = [s for b in blocks for l in b.get("lines", []) for s in l["spans"]]
        have = [(c["c"], *c["origin"]) for s in spans for c in s["chars"] if unicodedata.combining(c["c"])]
        # The reader can report an accent a little way off where it is drawn: pair the close ones first.
        for dx, dy in ((1.4, 1.4), (1.4, 3.6), (5.5, 3.6)):
            rest = []
            for m, x, y in marks:
                same = min((h for h in have if h[0] == m and abs(h[1] - x) < dx and abs(h[2] - y) < dy), key=lambda h: abs(h[1] - x) + abs(h[2] - y), default=None)
                if same: have.remove(same)
                else: rest.append((m, x, y))
            marks = rest
        for m, x, y in marks:
            best = None
            for s in spans:
                r = s["bbox"]
                if not (r[0] - 3 < x < r[2] + 3 and r[1] - 3 < y < r[3] + 3): continue
                for i, c in enumerate(s["chars"]):
                    if unicodedata.combining(c["c"]) or not c["c"].strip() or c["c"] == "\u200b": continue
                    # An accent is drawn from the point where its letter ends.
                    d = min(abs(c["bbox"][2] - x), abs(c["bbox"][3] - y) + 9 if abs(c["bbox"][2] - x) > 4 else 99) + abs(c["origin"][1] - y) * .8
                    if best is None or d < best[0]: best = (d, s, i)
            if not best or best[0] > 6:
                if m == "\u0334":           # a tilde standing by itself, for reduplication
                    box = (x, y - 8, x + 5, y + 2)
                    ch = {"c": "~", "origin": (x, y), "bbox": box}
                    blocks.append({"lines": [{"dir": (1, 0), "bbox": box, "spans": [{"size": 10, "font": "", "bbox": box, "chars": [ch]}]}]})
                continue
            _, s, i = best
            base = s["chars"][i]
            while i + 1 < len(s["chars"]) and unicodedata.combining(s["chars"][i + 1]["c"]): i += 1
            if m in unicodedata.normalize("NFD", "".join(c["c"] for c in s["chars"][best[2]:i + 1])): continue   # already merged into its letter
            s["chars"].insert(i + 1, {**base, "c": m, "bbox": (base["bbox"][2], base["bbox"][1], base["bbox"][2], base["bbox"][3])})

    def letters_drawn(self):
        """Rare Ethiopic letters that no font had are small pictures in the line."""
        if self.n not in DRAWN: return []
        small = [list(r) for r in [*self.images, *self.odd] if r[2] - r[0] < 22 and r[3] - r[1] < 18]
        out = []
        for r in sorted(small):
            if out and r[0] < out[-1][2] + 1 and r[1] < out[-1][3] + 1.5 and r[3] > out[-1][1] - 1.5: out[-1] = [min(out[-1][0], r[0]), min(out[-1][1], r[1]), max(out[-1][2], r[2]), max(out[-1][3], r[3])]
            else: out.append(r)
        return [r for r in out if r[2] - r[0] > 3 and r[3] - r[1] > 3]

    def read_drawings(self, pg):
        self.boxes, self.rules, self.shades, self.odd, self.braces = [], [], [], [], []
        self.left = 57 if self.n % 2 == 0 else 67.7
        for g in pg.get_drawings():
            r = g["rect"]
            fill = g.get("fill")
            if r.width > 355 and 44 < r.y0 < 52 and r.height < 1: self.left = r.x0; continue
            if g["type"] == "f" and fill and all(i[0] == "re" for i in g["items"]):
                if len(g["items"]) > 1:
                    if .6 < min(fill) and fill[0] < .89: self.shades += [(*i[1], 2) for i in g["items"]]
                    elif min(fill) <= .6: self.rules += [(*i[1], "") for i in g["items"] if min(i[1].width, i[1].height) < 1.3]
                    else: self.boxes += [list(i[1]) for i in g["items"] if i[1].width > 40 and i[1].height > 8]
                elif min(r.width, r.height) < 1.3: self.rules.append((r.x0, r.y0, r.x1, r.y1, ""))
                elif all(near(a, b, .015) for a, b in zip(fill, GREY)) and r.height > 8 and r.width > 40: self.boxes.append(list(r))
                elif min(fill) > .6: self.shades.append((*r, 2 if fill[0] < .89 else 0 if fill[0] > .92 else 1))
                else: self.odd.append(tuple(r))
                continue
            dash = "" if (g.get("dashes") or "[] 0").startswith("[]") else "dot"
            for it in g["items"]:
                if it[0] == "l" and (near(it[1].x, it[2].x, .3) or near(it[1].y, it[2].y, .3)):
                    a, b = it[1], it[2]
                    self.rules.append((min(a.x, b.x), min(a.y, b.y), max(a.x, b.x), max(a.y, b.y), dash))
                elif it[0] == "re":
                    q = it[1]
                    if g["type"] != "f": self.rules += [(q.x0, q.y0, q.x1, q.y0, dash), (q.x0, q.y1, q.x1, q.y1, dash), (q.x0, q.y0, q.x0, q.y1, dash), (q.x1, q.y0, q.x1, q.y1, dash)]
                else: self.odd.append(tuple(r))
        self.images = [tuple(i["bbox"]) for i in pg.get_image_info()]
        # A box can be painted in strips.
        self.boxes.sort(key=lambda b: (b[1], b[0])); out = []
        for b in self.boxes:
            for o in out:
                if b[0] < o[2] + 1 and b[2] > o[0] - 1 and b[1] < o[3] + 1.5 and b[3] > o[1] - 1.5:
                    o[:] = [min(o[0], b[0]), min(o[1], b[1]), max(o[2], b[2]), max(o[3], b[3])]; break
            else: out.append(b)
        self.boxes = out

    @staticmethod
    def join_braces(parts):
        out = []
        for b in sorted(parts, key=lambda b: (round(b[0]), b[1])):
            if out and near(out[-1][0], b[0], 2) and b[1] <= out[-1][3] + 1 and b[4] == out[-1][4] == "{": out[-1][3] = max(out[-1][3], b[3])
            else: out.append(b)
        return out

    def group(self, lines):
        def base(gl):
            z = max(g["z"] for g in gl if g["c"].strip())
            return Counter(round(g["y"], 1) for g in gl if g["z"] > z * .8 and g["c"].strip()).most_common(1)[0][0]
        rows = []
        for y, gl in sorted(((base(gl), gl) for gl in lines), key=lambda p: p[0]):
            if rows and y - rows[-1][0] < 2.2: rows[-1][1].append(gl)
            else: rows.append([y, [gl]])
        # A few pages are printed off their usual margin: every line starts and ends too far right.
        ends = [(min(g["x0"] for gl in q for g in gl if g["c"].strip()), max(g["x1"] for gl in q for g in gl if g["c"].strip())) for y, q in rows if y > 52]
        far = [b - self.left - WIDTH for _, b in ends if b - self.left > WIDTH + 5]
        if len(far) > 3 and max(far) - min(far) < 2 and min(a for a, _ in ends) - self.left > min(far) - 2:
            self.left = min(a for a, _ in ends)
        out = []
        for _, parts in rows:
            parts.sort(key=lambda gl: min(g["x0"] for g in gl if g["c"].strip()))
            out.append(Row([g for gl in parts for g in [*gl, {**gl[-1], "c": " ", "x0": gl[-1]["x1"]}]], self.left))
        return [r for r in out if r.y > 52]


DOC = None
def start(pdf):
    global DOC
    DOC = pymupdf.open(pdf)
def count(pages): return letters(DOC, pages)
def read(job): return [Page(DOC, n, job[1]) for n in job[0]]


# ---- pages -> blocks ----------------------------------------------------
def slug(s): return re.sub(r"[^a-z]+", "-", s.lower()).strip("-")
def text_of(chars): return "".join(c for c, _ in chars)


class Importer:
    def __init__(self, pdf, out):
        self.pdf, self.doc, self.out = str(pdf), pymupdf.open(pdf), out
        (out / "fig").mkdir(parents=True, exist_ok=True)
        self.outline()
        todo = [n for c in self.toc for n in range(c["from"], c["to"])]
        with ProcessPoolExecutor(min(8, os.cpu_count() or 2), initializer=start, initargs=(self.pdf,)) as pool:
            seen = defaultdict(Counter)
            for part in pool.map(count, [todo[i::40] for i in range(0, 40, 4)]):
                for font, c in part.items(): seen[font].update(c)
            plain = plain_offsets(seen)
            self.pages = {p.n: p for ps in pool.map(read, [(todo[i:i + 25], plain) for i in range(0, len(todo), 25)]) for p in ps}
        self.problems = []

    def outline(self):
        """Chapters and their pages, from the PDF's own table of contents."""
        toc = [(lv, re.sub(r"\s+", " ", t).strip(), p) for lv, t, p in self.doc.get_toc()]
        tops, part = [], None
        for lv, t, p in toc:
            if lv == 1 and t.startswith("Part "): part = t.split(": ", 1)[1]; tops.append({"stop": p, "from": p}); continue
            name = t.split(" • ")[0]
            m = re.match(r"(\d+)\. (.*)", name)
            if lv > 2 and not m: continue        # chapter 19 is filed a level too deep
            if m: tops.append({"id": f"ch{m[1]}", "label": f"Chapter {m[1]}", "title": m[2], "part": part, "from": p, "stop": p})
            else: tops.append({"id": slug(name), "label": "", "title": name, "part": None, "from": p, "stop": p})
        for a, b in zip(tops, [*tops[1:], {"stop": END}]): a["to"] = b["stop"]
        self.toc = [t for t in tops if "id" in t and t["title"] not in SKIP]
        self.heads = [(re.sub(r"\s+", " ", t), p) for lv, t, p in toc if lv > 2 and not re.match(r"\d+\. ", t)]

    # ---- joining lines
    @staticmethod
    def join(a, b):
        """Two lines of one paragraph. The PDF marks its own hyphens as soft."""
        while a and a[-1][0] == " ": a = a[:-1]
        b = b[next((i for i, c in enumerate(b) if c[0] != " "), len(b)):]
        if a and a[-1][0] == "\xad": return a[:-1] + b
        if a and b and a[-1][0] in "-–—/": return a + b
        return a + ([(" ", tuple(k for k in a[-1][1] if k in b[0][1]))] if a and b else []) + b

    @staticmethod
    def runs(chars):
        r = squash([(c, m) for c, m in chars if c not in "\xad\ufeff"])
        if r: r[0][0] = r[0][0].lstrip(); r[-1][0] = r[-1][0].rstrip()
        return [[unicodedata.normalize("NFC", t), m] for t, m in r if t]

    # ---- plates and pictures
    def plate(self, p, rows, area=None, ex=False):
        """Lines of text at their places on the page, with the rules and shading between them."""
        L = p.left
        if area: x0, y0, x1, y1 = area
        else:
            x0, x1 = L, L + max(WIDTH, max(r.x1 for r in rows))
            y0, y1 = rows[0].y - 9.5, rows[-1].y + 4
        inside = lambda r: r[0] > x0 - 2 and r[2] < x1 + 2 and r[1] > y0 - 3 and r[3] < y1 + 3
        lines = []
        for r in rows:
            segs = r.segs()
            for i, s in enumerate(segs):
                a, b = s[0][2] + L - x0, s[-1][3] + L - x0
                room = (segs[i + 1][0][2] + L - x0 - a - 2.8) if i + 1 < len(segs) else max(x1 - x0 - a, b - a)
                o = {"x": round(a, 1), "y": round(r.y - y0, 1), "w": round(max(room, (b - a) * .9), 1), "r": self.runs([(c, m) for c, m, _, _ in s])}
                if not near(r.size, 9 if area else 10, .3): o["z"] = round(r.size, 1)
                lines.append(o)
        for box, up, gl in p.turned:
            if not inside(box): continue
            row = Row([{**g, "y": 0} if g["z"] > 6.5 else {**g, "y": 2} for g in gl], 0)
            lines.append({"x": round((box[2] if up else box[0]) - x0, 1), "y": round((box[3] if up else box[1]) - y0, 1), "w": round(box[3] - box[1], 1),
                          "z": round(row.size, 1), "turn": "up" if up else "down", "r": self.runs(row.chars())})
        o = {"t": "plate", "page": p.n, "w": round(x1 - x0, 1), "h": round(y1 - y0, 1), "lines": lines}
        rel = lambda r: [round(r[0] - x0, 1), round(r[1] - y0, 1), round(r[2] - x0, 1), round(r[3] - y0, 1)]
        rules = [rel(r) + [r[4]] for r in self.merge_rules([r for r in p.rules if inside(r)])]
        rules += [rel(b) + [b[4]] for b in p.braces if inside(b)]
        shades = [rel(s) + [s[4]] for s in p.shades if inside(s)]
        if rules: o["rules"] = rules
        if shades: o["shades"] = shades
        if not area: o["ex"] = 1
        if p.n not in DRAWN and any(inside(d) for d in p.odd): self.problems.append(f"p. {p.n}: a plate has a drawing that isn't a straight line")
        return o

    @staticmethod
    def merge_rules(rules):
        """Table rules are drawn a cell at a time."""
        out = []
        for flat in (True, False):
            a, b, c = (0, 2, 1) if flat else (1, 3, 0)
            mine = [list(r) for r in rules if (r[3] - r[1] < 1.4) == flat]
            for r in sorted(mine, key=lambda r: (round(r[c], 1), r[4], r[a])):
                if out and out[-1][5] == flat and near(out[-1][c], r[c], .3) and out[-1][4] == r[4] and r[a] <= out[-1][b] + 1: out[-1][b] = max(out[-1][b], r[b])
                else: out.append(r + [flat])
        return out

    def picture(self, p, area, words):
        clip = pymupdf.Rect(area)
        k = sum(1 for f in self.figs if f.startswith(f"p{p.n}-")) + 1
        name = f"p{p.n}-{k}.png"; self.figs.append(name)
        self.doc[p.n - 1].get_pixmap(clip=clip, dpi=260).save(self.out / "fig" / name)
        return {"t": "fig", "page": p.n, "src": name, **({"photo": 1} if p.n == 1244 else {}), "w": round(clip.width), "h": round(clip.height), "alt": words, "ex": False}

    # ---- one page
    def heading(self, r):
        if "Semibold" in r.font and near(r.size, 16, .3): return "h1"
        if "Semibold" in r.font and (near(r.size, 14, .3) or near(r.size, 13, .3)): return "h2"
        if near(r.size, 12.5, .2) and "It" in r.font: return "h3"
        if near(r.size, 10.5, .15) and "It" in r.font and re.match(r"\d+(\.\d+){3,}", r.text): return "h4"

    def is_body(self, r):
        if r.x0 > 8 and re.match(r"\(([ivx]+|[a-z])\)", r.text) and self.after_marker(r) > 3.4: return False
        return -1.5 < r.x0 < 11.8 and r.widest() < 12 and not EXAMPLE.match(r.text) and not re.match(r"[•]", r.text) or (
            -1.5 < r.x0 < 11.8 and bool(EXAMPLE.match(r.text)) and self.after_marker(r) < 4)

    @staticmethod
    def after_marker(r):
        real = [g for g in r.g if g[0].strip()]
        i = next(i for i, g in enumerate(real) if g[0] == ")")
        return real[i + 1][2] - real[i][3] if i + 1 < len(real) else 99

    def items(self, p):
        """The page as [kind, payload] in reading order, and its footnotes."""
        rows, out = list(p.rows), []
        rows = [r for r in rows if r.text not in ("(continued)",)]
        if rows and re.fullmatch(r"\d+", rows[-1].text) and rows[-1].y > 640: rows.pop()
        # tables
        for b in p.boxes:
            mine = [r for r in rows if b[1] - 1 < r.y - 3 < b[3] + 1 and r.x0 + p.left > b[0] - 2 and r.x1 + p.left < b[2] + 6]
            if not mine: continue
            rows = [r for r in rows if r not in mine]
            cap = []
            while mine and "Semibold" in mine[0].font and mine[0].size > 9.8 and (cap or CAPTION.match(mine[0].text)): cap.append(mine.pop(0))
            top = cap[-1].y + 4 if cap else b[1]
            c = []
            for r in cap: c = self.join(c, r.chars()) if c else r.chars()
            if c: out.append((b[1], "cap", c))
            if mine: out.append((b[1] + .1, "block", self.plate(p, mine, (b[0], top, b[2], b[3]))))
        # maps and figures, which stand above their captions
        above = 50                         # where the previous picture's caption ended
        for cap in [r for r in rows if CAPTION.match(r.text) and "b" in next(g for g in r.g if g[0].strip())[1]]:
            i = rows.index(cap); j = i
            while j > 0:
                q = rows[j - 1]
                if self.heading(q) or CAPTION.match(q.text) and "b" in q.g[0][1]: break
                if self.is_body(q) and q.size > 9.6 and (q.x1 > 200 or q.x0 < 1 or 9 < q.x0 < 11): break
                j -= 1
            floor = max([above, rows[j - 1].y + 4 if j else 50] + [b[3] + 1 for b in p.boxes if b[3] < cap.y])
            own = rows[j:i]
            art = [r[:4] for r in [*p.rules, *p.shades, *p.images, *p.odd] if r[1] > floor - 1 and r[3] < cap.y] + [t[0] for t in p.turned if floor < t[0][1] < cap.y]
            art += [(r.x0 + p.left, r.y - r.size, r.x1 + p.left, r.y + 3) for r in own]
            if not art: self.problems.append(f"p. {p.n}: nothing found above {cap.text!r}"); continue
            area = (min(a[0] for a in art) - 3, max(floor, min(a[1] for a in art) - 3), max(a[2] for a in art) + 3, min(cap.y - 9, max(a[3] for a in art) + 3))
            words = " ".join([cap.text, *(r.text for r in own), *("".join(g["c"] for g in t[2]) for t in p.turned if area[1] < t[0][1] < area[3])])
            out.append((area[1], "block", self.picture(p, area, words)))
            out.append((cap.y, "cap", cap.chars()))
            above = cap.y + 4
            rows = [r for r in rows if r not in own and r is not cap]
        # footnotes
        k = len(rows)
        while k and rows[k - 1].size < 9.2: k -= 1
        notes = []
        for r in rows[k:]:
            m = re.match(r"\s*(\d{1,2})(?!\d)", "".join(c for c, m, *_ in r.g if "sup" in m or c == " ")) if "sup" in next(g[1] for g in r.g if g[0].strip()) else None
            if m:
                g = r.chars(); cut = next(i for i, c in enumerate(g) if c[0].strip() and "sup" not in c[1])
                notes.append([m[1], g[cut:]])
            elif r.text.startswith("†"): notes.append(["†", r.chars()[r.chars().index(("†", r.chars()[0][1])) + 1:] if r.chars()[0][0] == "†" else r.chars()])
            elif re.match(r"\(?(Source|Adapted|Based)", r.text): out.append((r.y, "attrib", r.chars()))
            elif notes: notes[-1][1] = self.join(notes[-1][1], r.chars())
            elif r.x0 < 1.5 and r.size > 8.5: notes.append([None, r.chars()])
            else: k = rows.index(r) + 1; out.append((r.y, "row", r))
        rows = [r for r in rows[:k] if not any(o[2] is r for o in out)]
        for r in rows:
            h = self.heading(r)
            out.append((r.y, h, r) if h else (r.y, "attrib", r.chars()) if re.match(r"\(?Source: ", r.text) and r.x0 > 60 else (r.y, "row", r))
        return sorted(out, key=lambda o: o[0]), notes

    # ---- a chapter
    def chapter(self, c):
        self.secs, self.cur, self.last = [], None, None
        title, by = [], []
        for n in range(c["from"], c["to"]):
            p = self.pages[n]
            if n == c["from"]:
                big = [r for r in p.rows if r.size > 17.5]
                if c["label"]: by = [r for r in p.rows if near(r.size, 16, .3) and "Semibold" not in r.font]
                elif c["title"] == "Preface": by = [r for r in p.rows if near(r.size, 16, .3)]
                p.rows = [r for r in p.rows if r not in big and r not in by]
            if c["title"] == "References": self.references(p)
            elif c["title"].startswith("Index"): self.index(p)
            else: self.prose(p, c)
        self.mend()
        by = " ".join(r.text for r in by).replace("†", "").strip()
        return re.sub(r"\s+", " ", by)

    def mend(self):
        """Rejoin sentences that a page break, or a table at the top of the next page, cut in two."""
        for s in self.secs:
            prev, keep, cut = None, [], False
            for b in s["blocks"]:
                if b["t"] in ("h2", "h3"): prev = None
                if b["t"] == "cap": cut = True
                if b["t"] == "p" and not b.get("fn"):
                    first = next((c for c in b["c"] if c[0].strip()), (" ", ()))
                    if prev and not b.get("mk") and first[0].islower() and "sc" not in first[1] and "i" not in first[1] and (cut or b["page"] > prev["page"]) and not re.search(r"[.:;!?][)”’]*\d*\s*$", text_of(prev["c"])):
                        prev["c"] = self.join(prev["c"], b["c"]); continue
                    prev, cut = b, False
                keep.append(b)
            s["blocks"] = keep

    def section(self, title, page):
        self.secs.append({"title": title, "page": page, "blocks": []}); self.last = None

    def put(self, b, c, page):
        if not self.secs: self.section(c["title"], page)
        self.secs[-1]["blocks"].append(b); return b

    def prose(self, p, c):
        items, notes = self.items(p)
        if not self.secs and not any(k == "h1" for _, k, _ in items[:1]): self.section(c["title"], p.n)
        fresh = True                       # no running text on this page yet
        prev, shown, here = None, [], []   # last row, waiting example rows, blocks touched on this page

        def flush():
            if shown:
                for b in self.display(p, shown): here.append(self.put(b, c, p.n))
                shown.clear()
        for i, (y, kind, it) in enumerate(items):
            if kind != "row" or self.is_body(it): flush()
            if kind in ("h1", "h2", "h3", "h4"):
                if prev and prev[0] == kind and y - prev[1] < it.size * 1.75 and not re.match(r"\d+\.\d", it.text):
                    if kind == "h1": self.secs[-1]["title"] = text_of(self.join([(k, ()) for k in self.secs[-1]["title"]], it.chars())).strip()
                    else: self.head["c"] = self.join(self.head["c"], it.chars())
                elif kind == "h1": self.section(it.text, p.n)
                else:
                    self.head = {"t": "h2" if kind == "h2" else "h3", "page": p.n, "c": it.chars()}
                    here.append(self.put(self.head, c, p.n))
                prev, self.last, fresh = (kind, y), None, False
            elif kind == "cap": here.append(self.put({"t": "cap", "page": p.n, "c": it}, c, p.n))
            elif kind == "attrib": here.append(self.put({"t": "attrib", "page": p.n, "c": it}, c, p.n))
            elif kind == "block": here.append(self.put(it, c, p.n))
            elif not self.is_body(it): shown.append(it); prev, self.last, fresh = ("show", y), None, False
            else:
                gap = y - prev[1] if prev and prev[0] == "p" else 0
                indent = 8 < it.x0 < 11.8
                if self.last and not indent and gap < it.size * 1.6 and (fresh and self.full or prev and prev[0] == "p"):
                    self.last["c"] = self.join(self.last["c"], it.chars())
                    if self.last not in here: here.append(self.last)
                else: self.last = {"t": "p", "page": p.n, "c": it.chars()}; here.append(self.put(self.last, c, p.n))
                prev, fresh, self.full = ("p", y), False, it.x1 > WIDTH * .93     # a short line ends its paragraph
        flush()
        self.footnotes(notes, here, c, p.n)

    def footnotes(self, notes, here, c, page):
        """Put each note under the paragraph or table that calls it."""
        for num, chars in notes:
            if num is None:
                if getattr(self, "note", None): self.note["c"] = self.join(self.note["c"], chars)
                else: self.problems.append(f"p. {page}: a footnote starts without a number")
                continue
            self.note = {"t": "p", "fn": 1, "mk": num, "page": page, "c": chars}
            def calls(b):
                if b["t"] == "plate": rs = [r for l in b["lines"] for r in l["r"]]
                elif b["t"] == "fig" or b.get("fn"): return False
                else: rs = squash(b["c"])
                return any("sup" in m.split() and t.strip(" ,.") == num for t, m in rs)
            at = [b for b in here if calls(b)]
            for s in reversed(self.secs):
                bs = s["blocks"]
                k = next((i for i, b in enumerate(bs) if at and b is at[-1]), None)
                if k is None: continue
                k += 1
                while k < len(bs) and (bs[k].get("fn") or at[-1]["t"] == "cap" and bs[k]["t"] == "plate"): k += 1
                bs.insert(k, self.note); break
            else:
                if num != "†": self.problems.append(f"p. {page}: no caller found for footnote {num}")
                self.put(self.note, c, page)

    def display(self, p, rows):
        """Indented lines: a list if its items wrap like prose, otherwise a plate."""
        items, ok = [], True
        for r in rows:
            m = LIST.match(re.sub(r"\s+", " ", r.text))
            if m:
                real = [g for g in r.g if g[0].strip()]
                k = len(m[1].replace(" ", ""))
                rest = real[k:]
                if not rest: ok = False; break
                cut = r.g.index(rest[0])
                body = r.g[cut:]
                gap = max((b[2] - a[3] for a, b in zip(rest, rest[1:])), default=0)
                items.append({"mk": m[1], "c": [(c, k) for c, k, _, _ in body], "x": rest[0][2], "x1": r.x1, "off": r.x0, "n": 1})
                ok = ok and gap < 7
            elif items and near(r.x0, items[-1]["x"], 2) and r.widest() < 7:
                items[-1]["c"] = self.join(items[-1]["c"], r.chars()); items[-1]["n"] += 1
                ok = ok and items[-1]["x1"] > WIDTH * .8
                items[-1]["x1"] = r.x1
            else: ok = False
            if not ok: break
        # "(12) a. ..." with nothing wrapped is an example, not a list.
        if ok and items and (any(i["n"] > 1 for i in items) or items[0]["mk"][0] in "•–" or re.match(r"\([ivx]+\)|\d+\.", items[0]["mk"])) and not (
                EXAMPLE.match(items[0]["mk"]) and items[0]["off"] < 2):
            return [{"t": "p", "page": p.n, "mk": i["mk"], "c": i["c"]} for i in items]
        # A quotation: every line but the last runs to the right edge.
        if len(rows) > 1 and all(near(r.x0, rows[0].x0, 11) and r.widest() < 7 for r in rows) and all(r.x1 > WIDTH * .88 for r in rows[:-1]):
            c = rows[0].chars()
            for r in rows[1:]: c = self.join(c, r.chars())
            return [{"t": "p", "page": p.n, "in": 1, "c": c}]
        # Separate the numbered examples, so each can be scrolled and found on its own.
        groups = []
        for r in rows:
            if not groups or (r.x0 < 2 and EXAMPLE.match(r.text)): groups.append([])
            groups[-1].append(r)
        return [self.plate(p, g) for g in groups]

    def references(self, p):
        for r in p.rows:
            if re.fullmatch(r"[A-Z]", r.text) and "Semibold" in r.font: self.section(r.text, p.n); continue
            if not self.secs: self.section("References", p.n)
            starts = r.x0 < 4 if len(self.secs) > 1 else r.x0 > 8 or not self.last
            if starts or not self.last:
                self.last = self.put({"t": "p", "page": p.n, "c": r.chars()}, None, p.n)
                if len(self.secs) > 1: self.last["hang"] = 1
            else: self.last["c"] = self.join(self.last["c"], r.chars())

    def index(self, p):
        full = [r for r in p.rows if r.x0 < 100 and r.x1 > 200 and r.widest() < 7 and r.y < 300 and not self.secs[1:]]
        if full:                             # with the short last lines of its paragraphs
            end = full[-1].y
            for r in p.rows:
                if end < r.y < end + 12.5: end = r.y
            full = [r for r in p.rows if full[0].y <= r.y <= end]
        if not self.secs: self.section("About this index", p.n)
        for r in full:
            if self.last and r.y - self.last["y"] < 13: self.last["c"] = self.join(self.last["c"], r.chars())
            else: self.last = self.put({"t": "p", "page": p.n, "c": r.chars()}, None, p.n)
            self.last["y"] = r.y
        low = full[-1].y + 2 if full else 52
        sides = ([], [])
        for gl in p.columns:
            if max(g["y"] for g in gl) <= low or not (52 < gl[0]["y"]): continue
            x = min(g["x0"] for g in gl if g["c"].strip()) - p.left
            sides[x > 182].append(gl)
        for k, side in enumerate(sides):
            for r in p.group(side) if side else []:
                off = r.x0 - (185.8 if k else 0)
                if off > 14 and self.last: self.last["c"] = self.join(self.last["c"], r.chars()); continue
                first = next((ch for ch in unicodedata.normalize("NFD", r.text).upper() if "A" <= ch <= "Z"), "")
                if off < 4 and first and (len(self.secs) == 1 or self.secs[-1]["title"] < first): self.section(first, p.n)
                self.last = self.put({"t": "p", "page": p.n, "hang": 1, "c": r.chars()}, None, p.n)
                if off >= 4: self.last["in"] = 1

    # ---- the whole book
    def run(self):
        self.figs = []
        book = {"id": "ethiopian", "title": "The Oxford Handbook of Ethiopian Languages", "author": "Ronny Meyer, Bedilu Wakjira and Zelealem Leyew, editors",
                "edition": "Oxford University Press, 2023", "pageOffset": PAGE_OFFSET, "reference": True, "start": "preface.1", "chapters": [], "answers": {}, "answersIntro": []}
        names = {self.key(t): t for t, _ in self.heads}     # small capitals can hide a capital letter
        for c in self.toc:
            by = self.chapter(c)
            secs = [s for s in self.secs if s["blocks"]]
            for i, s in enumerate(secs):
                s["id"] = f"{c['id']}.{i + 1}"
                s["title"] = names.get(self.key(s["title"]), re.sub(r"\s+", " ", s["title"]).strip())
                for k, b in enumerate(s["blocks"]):
                    b["id"] = f"{s['id']}.{k + 1}"
                    if b["t"] in ("h2", "h3"): b["c"] = [(k, tuple(m for m in ms if m not in "bi")) for k, ms in b["c"]]
                    if "c" in b: b["r"] = self.runs(b.pop("c"))
                    b.pop("y", None)
            ch = {"id": c["id"], "label": c["label"], "title": c["title"], "part": c["part"], "epigraph": None, "sections": secs}
            if by: ch["by"] = by
            book["chapters"].append(ch)
        for n in DRAWN:
            for i, r in enumerate(self.pages[n].drawn):
                self.doc[n - 1].get_pixmap(clip=pymupdf.Rect(r), dpi=500).save(self.out / "fig" / f"p{n}-letter{i}.png")
        self.check(book)
        self.doc[0].get_pixmap(dpi=140).save(self.out / "fig" / "cover.png")
        (self.out / "book.json").write_text(json.dumps(book, ensure_ascii=False, separators=(",", ":")))
        return book

    @staticmethod
    def key(t): return re.sub(r"[^\w.]", "", unicodedata.normalize("NFC", t)).lower()

    def check(self, book):
        """Every heading in the PDF's outline should have come through."""
        key = self.key
        got = {key(s["title"]) for c in book["chapters"] for s in c["sections"]}
        got |= {key("".join(t for t, _ in b["r"])) for c in book["chapters"] for s in c["sections"] for b in s["blocks"] if b["t"] in ("h2", "h3")}
        self.problems += [f"p. {p}: heading not found: {t}" for t, p in self.heads if key(t) not in got]
