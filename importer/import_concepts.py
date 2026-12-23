"""Convert the PDF of "Working with Concepts" (Elkins, ed., Cambridge, 2026) into book.json.

Run it through import_book.py.

A collection of essays to read and look things up in, so there are no exercises.
Tables become "plates", as in the handbook: real text, placed where the page puts
it. Figures become pictures. The PDF's own links say which reference a citation
means, and which page an index entry is on.
"""
import json, re
from collections import defaultdict
from pathlib import Path
import pymupdf
from common import LIGATURES, Joiner, near, squash
from import_ethiopian import Importer as Handbook, Row as Line

pymupdf.TOOLS.mupdf_display_errors(False)

PAGE_OFFSET = 26                 # printed page = PDF page - 26
WIDTH = 336                      # of the text on every page
EQUATIONS = (463, 464)           # fractions set on lines of their own
FRACTIONS = 473                   # fractions set inside a glossary entry
SKIP = {"Cover", "Half-title page", "Additional material", "Title page", "Copyright page", "Contents", "List of Figures", "List of Tables"}
CAPTION = re.compile(r"([Tt]able|Figure) \d+\.\d+[a-z]?(?=\s)")
MARKER = re.compile(r"\s*(\(\d{1,2}\)|\([a-z]\)|\d{1,2}\.|[a-z]\.|[•–])\s")
HANGING = re.compile(r"References|Glossary|Contributors", re.I)


class Row(Line):
    def __init__(self, glyphs, left):
        super().__init__(glyphs, left)
        self.g = [(c, m + ((g["link"],) if g.get("link") else ()), a, b) for (c, m, a, b), g in zip(self.g, glyphs)]
        self.italic = "It" in self.font.split("-")[-1]


class Page:
    def __init__(self, doc, i, links):
        pg = doc[i]
        self.n, self.left = i + 1, 54 if i % 2 == 0 else 42
        self.turned, self.braces, self.shades, self.odd, self.rules, self.art = [], [], [], [], [], []
        # A few tables and figures are printed sideways. Turn everything on those pages upright.
        up = pg.rotation_matrix
        self.sideways = pg.rotation != 0
        self.height = pg.rect.height
        here = []
        for l in pg.get_links():
            if l["kind"] != pymupdf.LINK_NAMED: continue
            links.append({"page": self.n, "to": l["page"] + 1 if isinstance(l["page"], int) and l["page"] >= 0 else None, "name": l.get("nameddest")})
            here.append((pymupdf.Rect(l["from"]), f"link:{len(links) - 1}"))
        lines = []
        for b in pg.get_text("rawdict", flags=pymupdf.TEXT_PRESERVE_WHITESPACE)["blocks"]:
            for l in b.get("lines", []):
                gl = []
                turn = pymupdf.Point(l["dir"]) * pymupdf.Matrix(up.a, up.b, up.c, up.d, 0, 0)
                near_ = [(r, k) for r, k in here if self.sideways or r.intersects(l["bbox"])]
                for s in l["spans"]:
                    if s["font"].startswith("NotoSans"): continue        # the download notice
                    for ch in s["chars"]:
                        c = LIGATURES.get(ch["c"], ch["c"])
                        if c in "\u200b\ufeff\xad" or ord(c[0]) < 32 and c not in "\t\n": continue
                        box, y = ch["bbox"], ch["origin"][1]
                        if self.sideways: box, y = tuple(pymupdf.Rect(box) * up), (pymupdf.Point(ch["origin"]) * up).y
                        mx, my = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
                        gl.append({"c": " " if c in "\t\n\u2002\u2003\u2009\u200a\u2005\u2006" else c, "x0": box[0], "x1": box[2], "y0": box[1], "y1": box[3], "y": y, "z": s["size"], "f": s["font"], "sc": False,
                                   "link": next((k for r, k in near_ if r.x0 <= mx <= r.x1 and r.y0 <= my <= r.y1), None)})
                if not any(g["c"].strip() for g in gl): continue
                if turn.x < .9: self.art.append(tuple(pymupdf.Rect(l["bbox"]) * up)); continue
                lines.append(gl)
        for g in pg.get_drawings():
            r = pymupdf.Rect(g["rect"]) * up
            if r.y0 > self.height - 30 or r.height > 640: continue
            if min(r.width, r.height) < 1.5: self.rules.append((r.x0, r.y0, r.x1, r.y1, ""))
            self.art.append(tuple(r))
        self.art += [tuple(pymupdf.Rect(m["bbox"]) * up) for m in pg.get_image_info()] if i else []
        if self.sideways: self.left = min(g["x0"] for gl in lines for g in gl if g["c"].strip() and g["f"].startswith("Sabon"))
        if self.n == FRACTIONS:
            for x0, y, x1, *_ in [r for r in self.rules if 40 < r[2] - r[0] < 150]:
                mine = [g for gl in lines for g in gl if x0 - 1 < (g["x0"] + g["x1"]) / 2 < x1 + 1 and abs(g["y"] - 2 - y) < 13]
                top, low = [g for g in mine if g["y"] < y], [g for g in mine if g["y"] > y + 5]
                base = next((g["y"] for gl in lines for g in gl if abs(g["y"] - y - 3) < 2.6 and g["x1"] < x0 and g["c"].strip()), y + 3)
                put = [{**top[0], "c": "("}, *top, *[{**top[0], "c": c} for c in ")/("], *low, {**top[0], "c": ")"}]
                step = (x1 - x0) / len(put)
                lines = [k for k in ([g for g in gl if not any(g is m for m in mine)] for gl in lines) if any(g["c"].strip() for g in k)]
                lines.append([{**g, "x0": x0 + i * step, "x1": x0 + (i + 1) * step, "y": base} for i, g in enumerate(put)])
        self.lines = lines
        self.rows = self.group(lines, self.left)

    @staticmethod
    def group(lines, left):
        def base(gl):
            z = max(g["z"] for g in gl if g["c"].strip())
            ys = [round(g["y"], 1) for g in gl if g["z"] > z * .8 and g["c"].strip()]
            return max(set(ys), key=ys.count)
        rows = []
        for y, gl in sorted(((base(gl), gl) for gl in lines), key=lambda p: p[0]):
            if rows and y - rows[-1][0] < 2.6: rows[-1][1].append(gl)
            else: rows.append([y, [gl]])
        out = []
        for _, parts in rows:
            parts.sort(key=lambda gl: min(g["x0"] for g in gl if g["c"].strip()))
            out.append(Row([g for gl in parts for g in [*gl, {**gl[-1], "c": " ", "x0": gl[-1]["x1"], "link": None}]], left))
        return out


def key(t): return re.sub(r"\W", "", t).lower()
def text_of(chars): return "".join(c for c, _ in chars)
def tidy(t): return re.sub(r"\s+", " ", t.replace("\ufeff", "")).strip()


class Importer(Joiner):
    plate, merge_rules, picture = Handbook.plate, staticmethod(Handbook.merge_rules), Handbook.picture

    def __init__(self, pdf, out):
        self.doc, self.out = pymupdf.open(pdf), Path(out)
        (self.out / "fig").mkdir(parents=True, exist_ok=True)
        self.links, self.figs, self.problems = [], [], []
        self.pages = {i + 1: Page(self.doc, i, self.links) for i in range(14, len(self.doc))}
        self.learn([r.text for p in self.pages.values() for r in p.rows])
        self.outline()

    def outline(self):
        toc = [(lv, tidy(t), p) for lv, t, p in self.doc.get_toc()]
        self.toc, self.heads, part = [], defaultdict(list), None
        for lv, t, p in toc:
            if t in SKIP: continue
            m = re.match(r"(\d+) (.*)", t)
            if lv == 1 and re.match(r"Part |Research Notes \d", t):
                part = re.sub(r"^(Part [IVX]+|Research Notes \d+:) ", "", t); self.toc.append({"from": p}); continue
            if m and lv == 2: self.toc.append({"id": f"ch{m[1]}", "label": f"Chapter {m[1]}", "title": m[2], "part": part, "from": p, "deep": 3})
            elif lv == 1:
                name = t.replace("List of ", "")
                self.toc.append({"id": key(name.split(":")[0]), "label": "", "title": name, "part": None, "from": p, "deep": 2})
            else: self.heads[p].append([lv - self.toc[-1]["deep"] + (1 if t.startswith("Appendix") and lv == 2 else 0) if not t.startswith("Appendix") else 0, t])
        for a, b in zip(self.toc, [*self.toc[1:], {"from": len(self.doc) + 1}]): a["to"] = b["from"]
        self.toc = [t for t in self.toc if "id" in t]

    # ---- text
    def join(self, a, row):
        c = row.chars()
        while c and c[0][0] == " ": c = c[1:]
        while a and a[-1][0] == " ": a = a[:-1]
        row = Loose(c)
        return Joiner.join(self, a, row)

    @staticmethod
    def runs(chars):
        r = [x for x in squash(chars) if x[0]]
        if r: r[0][0] = r[0][0].lstrip(); r[-1][0] = r[-1][0].rstrip()
        return [x for x in r if x[0]]

    def put(self, b): self.secs[-1]["blocks"].append(b); return b
    def section(self, title, page):
        self.secs.append({"title": title, "page": page, "blocks": []}); self.last = None

    # ---- one page
    def floats(self, p):
        """Take tables and figures off the page: [(y, blocks)], and the rows that are left."""
        rows, out, above = list(p.rows), [], 0        # above: where the last table or caption ended
        body = lambda r: near(r.size, 10, .1) and r.font.startswith("Sabon")
        k = 0
        # A sideways table can run on without a caption or a rule at the top.
        going = p.sideways and bool(rows) and near(rows[0].size, 9, .1) and rows[0].font.startswith("Sabon") and not CAPTION.match(rows[0].text)
        if going: p.rules.append((p.left, rows[0].y - 11, p.left + 40, rows[0].y - 11, ""))
        while k < len(rows):
            m = CAPTION.match(rows[k].text) if 8.7 < rows[k].size < 9.8 and "Sabon" in rows[k].font else None
            if going: m = ("", "Table")
            if not m: k += 1; continue
            cap = rows[k]
            if m[1] in ("Table", "table"):
                rules = sorted(r for r in p.rules if r[2] - r[0] > 20 and r[1] > cap.y - (12 if going else 0))
                top = min((r[1] for r in rules), default=None)
                j = k
                while j < len(rows) and rows[j].y < top: j += 1
                end = j
                while end < len(rows) and not body(rows[end]) and not (rows[end].size > 10.5 and rows[end].y > top + 30) and not CAPTION.match(rows[end].text): end += 1
                stop = rows[end].y - 8 if end < len(rows) else 9999
                floor = max(r[1] for r in rules if r[1] < stop)
                # A table that goes on overleaf has no rule at its foot. Its notes are in smaller type.
                floor = max([floor] + [r.y + 5 for r in rows[j:end] if r.size > 8.7 and r.text != "(continued)"])
                c = []
                for r in rows[k:j]: c = self.join(c, r) if c else r.chars()
                blocks = [] if going or re.search(r"\(cont(\.|inued)\)", text_of(c)) else [{"t": "cap", "page": p.n, "c": c}]
                inner = [r for r in rows[j:end] if r.y < floor + 1]
                right = max([r[2] for r in rules if r[1] < stop] + [r.x1 + p.left for r in inner])
                left = min([r[0] for r in rules if r[1] < stop] + [r.x0 + p.left for r in inner])
                blocks.append(self.plate(p, inner, (left, top - 1, right, floor + 1)))
                rest = [r for r in rows[j:end] if r.y > floor + 1 and r.text not in ("(continued)",)]
                used = len(rest)
                # Notes under the table; numbered footnotes at the foot of the page are not part of it.
                for u, r in enumerate(rest):
                    if u and r.y - rest[u - 1].y > 15 or re.match(r"\d", r.text) and "sup" in next(g[1] for g in r.g if g[0].strip()): used = u; break
                if rest and rest[0].y - floor > 26: used = 0
                n = []
                for r in rest[:used]: n = self.join(n, r) if n else r.chars()
                if n: blocks.append({"t": "p", "fn": 1, "page": p.n, "c": n})
                gone = set(map(id, [*rows[k:j], *inner, *rest[:used]])) | {id(r) for r in rows[j:end] if r.text == "(continued)"}
                going = False
                above = max([floor + 2] + [r.y + 4 for r in rest[:used]])
                out.append((cap.y, blocks)); rows = [r for r in rows if id(r) not in gone]
            else:
                j = k
                while j and not body(rows[j - 1]) and not (rows[j - 1].size > 10.5 and "Sabon" in rows[j - 1].font) and not CAPTION.match(rows[j - 1].text): j -= 1
                floor = max(above, rows[j - 1].y + 4 if j else 0)
                e = k + 1
                while e < len(rows) and near(rows[e].size, 9, .1) and rows[e].y - rows[e - 1].y < 13 and "Sabon" in rows[e].font: e += 1
                own = rows[j:k]
                art = [a for a in p.art if a[1] > floor - 2 and a[3] < cap.y + 2] + [(r.x0 + p.left, r.y - r.size, r.x1 + p.left, r.y + 3) for r in own]
                if not art: self.problems.append(f"p. {p.n}: nothing found above {cap.text!r}"); k += 1; continue
                area = (min(a[0] for a in art) - 3, max(floor, min(a[1] for a in art) - 3), max(a[2] for a in art) + 3, min(cap.y - 7.5, max(a[3] for a in art) + 3))
                words = " ".join([cap.text, *(r.text for r in own)])
                c = []
                for r in rows[k:e]: c = self.join(c, r) if c else r.chars()
                out.append((area[1], [self.picture(p, area, words), {"t": "cap", "page": p.n, "c": c}]))
                above = rows[e - 1].y + 4
                rows = rows[:j] + rows[e:]; k = j
        if p.n in EQUATIONS:
            for x0, y, x1, *_ in [r for r in p.rules if r[2] - r[0] > 100]:
                own = [r for r in rows if abs(r.y - 3 - y) < 13]
                area = (min(r.x0 for r in own) + p.left - 2, y - 13, x1 + 3, y + 12)
                out.append((y, [self.picture(p, area, " ".join(r.text for r in own))])); rows = [r for r in rows if r not in own]
        return out, rows

    def page(self, p, c, first):
        rows = [r for r in p.rows if not (r.y < (54 if not p.sideways else 0) or re.fullmatch(r"[\dxvi]+", r.text) and r.y > 585)]
        if first:
            by = [r for r in rows if near(r.size, 12, .1) and "Bold" not in r.font and r.y < 260]
            c["by"] = tidy(" ".join(r.text for r in by))
            rows = [r for r in rows if r not in by and not (r.size > 12.5 and r.y < 260)]
        p.rows = rows
        items, rows = self.floats(p)
        # footnotes
        k = len(rows)
        while k and rows[k - 1].size < 8.6 and "Sabon" in rows[k - 1].font: k -= 1
        for r in rows[k:]:
            lead = re.match(r"\s*(\d{1,3}|\*)", "".join(ch if "sup" in m or ch == " " else "\0" for ch, m, *_ in r.g))
            if lead:
                g = r.chars(); cut = next(i for i, (ch, m) in enumerate(g) if ch.strip() and "sup" not in m)
                self.notes.append({"t": "p", "fn": 1, "mk": lead[1], "page": p.n, "c": g[cut:]})
            elif first and r.x0 < 3 and not (self.notes and self.notes[-1]["page"] == p.n): 
                self.notes.append({"t": "p", "fn": 1, "page": p.n, "c": r.chars()})
            elif self.notes: self.notes[-1]["c"] = self.join(self.notes[-1]["c"], r)
            else: self.problems.append(f"p. {p.n}: stray small line {r.text[:50]!r}")
        rows = rows[:k]
        # headings
        for deep, t in self.heads[p.n]:
            for a in range(len(rows)):
                hit = next((b for b in range(a + 1, min(a + 5, len(rows) + 1)) if key("".join(r.text for r in rows[a:b])) == key(t)), None)
                if hit: break
            else: hit = None
            if hit:
                items.append((rows[a].y, (deep, t))); rows[a:hit] = []
            else:
                # Some headings open their paragraph.
                lead = next((r for r in rows if key(r.text).startswith(key(t)[:24]) and "b" in next(g[1] for g in r.g if g[0].strip())), None)
                if not lead: self.problems.append(f"p. {p.n}: heading not found: {t}")
        for r in rows:
            # A few subheadings are missing from the PDF's outline.
            bold = r.x0 < 3 and near(r.size, 10, .1) and r.x1 < 250 and all("b" in g[1] and "i" not in g[1] for g in r.g if g[0].strip()) and not HANGING.search(self.secs[-1]["title"])
            items.append((r.y, (1, r.text) if bold else r))
        items.sort(key=lambda i: i[0])
        flow = [it for _, it in items if isinstance(it, Row)]
        prev = None
        for y, it in items:
            if isinstance(it, list):
                for b in it: self.put(b)
                if p.n in EQUATIONS: self.last = None
                prev = None
            elif isinstance(it, tuple):
                deep, t = it
                # An appendix keeps its own parts; the chapter's references come after it.
                if self.secs[-1]["title"].startswith("Appendix") and t != "References" and not t.startswith("Appendix"): deep += 1
                if deep == 0: self.section(t, p.n)
                else: self.put({"t": "h2" if deep == 1 else "h3", "page": p.n, "c": [(ch, ()) for ch in t]}); self.last = None
                prev = None
            else:
                self.line(p, it, flow, y - prev if prev else 0)
                prev = y

    def line(self, p, r, flow, gap):
        last, hanging = self.last, HANGING.search(self.secs[-1]["title"]) and not re.search("Appendix", self.secs[-1]["title"]) or HANGING.search(self.sub() or "")
        def new(**b): self.last = self.put({"page": p.n, "t": "p", "c": r.chars(), **b}); self.shape = {"x": b.get("x", r.x0), "full": r.x1 > WIDTH - 12}; return self.last
        def more(): last["c"] = self.join(last["c"], r); self.shape["full"] = r.x1 > WIDTH - 12
        if hanging and r.size < 10.2:
            if last and last.get("hang") and r.x0 > 5: return more()
            if r.x0 < 5: return new(hang=1)
        if near(r.size, 9, .1) and "Sabon" in r.font:                 # a quotation
            if last and last.get("in") and self.shape.get("quote") and gap < 14 and r.x0 < 8: return more()
            b = new(**{"in": 1}); self.shape["quote"] = True; return b
        m = MARKER.match("".join(g[0] for g in r.g) + " ")
        if m and r.x0 < 32 and (m[1] != "–"):
            g = r.g[m.end(1):]; k = next((i for i, x in enumerate(g) if x[0].strip()), None)
            tab = k is not None and g[k][2] - r.g[m.end(1) - 1][3] > 3.2
            if k is not None and (tab or m[1] == "•") and r.x0 > (4 if m[1] != "•" else -2):
                b = new(mk=m[1], c=[(ch, mm) for ch, mm, *_ in g[k:]], x=g[k][2]); b.pop("x")
                if r.x0 > 21: b["in"] = 1
                return b
        if last and last.get("mk") and near(r.x0, self.shape["x"], 3): return more()
        if last and last.get("in") and not last.get("mk") and near(r.x0, self.shape["x"], 1.5) and gap < 16: return more()
        # Paragraphs that open with a bold phrase are set in like a list.
        if last and not last.get("mk") and not last.get("in") and near(self.shape["x"], 12, 1.5) and near(r.x0, 22, 1.5) and gap < 16: return more()
        if r.x0 < 4:
            if last and not last.get("mk") and not last.get("in") and gap < 15.5: return more()
            return new()
        # Lines set in from the margin: a quotation if they wrap like one, otherwise the start of a paragraph.
        i = flow.index(r); nxt = flow[i + 1] if i + 1 < len(flow) else None
        if nxt and near(nxt.x0, r.x0, 1) and nxt.y - r.y < 14 and r.x1 > WIDTH - r.x0 - 14 and not MARKER.match(nxt.text + " "):
            b = new(**{"in": 1}); self.shape["x"] = r.x0; return b
        if r.x0 > 16: self.odd.append((p.n, round(r.x0), r.text[:60]))
        return new()

    def sub(self): return next((text_of(b["c"]) for b in reversed(self.secs[-1]["blocks"]) if b["t"] in ("h2", "h3")), None)

    # ---- a chapter
    def chapter(self, c):
        self.secs, self.last, self.notes, self.shape = [], None, [], {}
        self.section(c["title"], c["from"])
        for n in range(c["from"], c["to"]):
            if c["id"] == "index": self.index(self.pages[n], n == c["from"])
            else: self.page(self.pages[n], c, n == c["from"])
        for note in self.notes:
            if "mk" not in note: self.secs[0]["blocks"].insert(0, note); continue
            for s in self.secs:
                k = next((i for i, b in enumerate(s["blocks"]) if not b.get("fn") and b["page"] <= note["page"] and self.calls(b, note)), None)
                if k is None: continue
                k += 1
                while k < len(s["blocks"]) and s["blocks"][k].get("fn"): k += 1
                s["blocks"].insert(k, note); break
            else: self.problems.append(f"p. {note['page']}: nothing calls footnote {note['mk']}"); self.secs[-1]["blocks"].append(note)
        if len(self.secs) > 1 and all(b.get("fn") for b in self.secs[0]["blocks"]):
            self.secs[1]["blocks"][:0] = self.secs.pop(0)["blocks"]
        return [s for s in self.secs if s["blocks"]]

    @staticmethod
    def calls(b, note):
        rs = [r for l in b["lines"] for r in l["r"]] if b["t"] == "plate" else squash(b["c"]) if "c" in b else []
        # Links split a run, so look at raised numbers whole.
        got, on = [], False
        for t, m in rs:
            if "sup" in m.split():
                if on: got[-1] += t
                else: got.append(t)
                on = True
            else: on = False
        return note["page"] - b["page"] < 3 and any(note["mk"] in re.split(r"[ ,]+", g.strip()) for g in got)

    def index(self, p, first):
        sides = ([], [])
        for gl in p.lines:
            real = [g for g in gl if g["c"].strip()]
            if min(g["y"] for g in real) < 54 or max(g["z"] for g in real) > 9: continue
            sides[min(g["x0"] for g in real) - p.left > 165].append(gl)
        for side in sides:
            if not side: continue
            left = min(g["x0"] for gl in side for g in gl if g["c"].strip())
            for r in p.group(side, left):
                if r.x0 > 20 and self.last: self.last["c"] = self.join(self.last["c"], r); continue
                letter = next((ch for ch in r.text.upper() if "A" <= ch <= "Z"), "")
                if r.x0 < 4 and letter and (len(self.secs) == 1 or self.secs[-1]["title"] < letter): self.section(letter, p.n)
                self.last = self.put({"t": "p", "page": p.n, "hang": 1, "c": r.chars()})
                if r.x0 > 4: self.last["in"] = 1 if r.x0 < 12 else 2

    # ---- links
    def resolve(self, book):
        """Turn the PDF's links, which name only a page, into links to the thing itself."""
        caps, chapters, refs, starts, entries, heads = {}, {}, defaultdict(list), {}, [], {}
        for c in book["chapters"]:
            if c["label"]: chapters[c["label"]] = c["sections"][0]["id"]
            for s in c["sections"]:
                heads.setdefault(s["page"], s["id"])
                for b in s["blocks"]:
                    t = "".join(t for t, _ in b.get("r", []))
                    if b["t"] in ("h2", "h3"): heads.setdefault(b["page"], f"{s['id']}/{b['id']}")
                    here = f"{s['id']}/{b['id']}"
                    starts.setdefault(b["page"], here)
                    if b["t"] == "cap": caps[CAPTION.match(t)[0]] = here
                    if c["id"] == "index": entries.append((t, here, b))
                    elif b.get("hang"): refs[c["id"]].append((t, here, b["page"]))
        at = {n: c["id"] for c in self.toc for n in range(c["from"], c["to"])}
        count = defaultdict(int)
        def find(link, word, before, c, inside):
            to = link["to"]; word = word.strip(" .,;:()")
            if not to: return None
            m = re.match(r"(Table|Figure) ?(\d+\.\d+[a-z]?)?", word)
            if m or re.match(r"\d+\.\d+[a-z]?$", word) and at.get(to, "")[:2] == "ch":
                num = m and m[2] or re.search(r"\d+\.\d+[a-z]?", word + " " + inside)
                num = num if isinstance(num, str) else num and num[0]
                return next((caps[k] for k in (f"Table {num}", f"Figure {num}", f"Figure {num}a", f"Figure {num[:-1]}") if k in caps and (not m or k.startswith(m[1]))), None)
            if at.get(to) == "index" and c == "index":
                w = key(word)
                hit = next((h for t, h, b in entries if not b.get("in") and w and key(re.split(r",? \d|\. See", t)[0]) == w), None)
                return hit or next((h for t, h, b in entries if not b.get("in") and len(w) > 4 and key(t).startswith(w)), None)
            if c == "index": return starts.get(to)
            if re.match(r"Chapters?|\d{1,2}$", word) and to in [x["from"] for x in self.toc]: return next(f"{x['id']}.1" for x in self.toc if x["from"] == to)
            y = re.search(r"\d{4}[a-z]?|forthcoming|n\.d", word)
            if y:
                pool = [(t, h) for t, h, pg in refs[at.get(to)] if to - 1 <= pg <= to and y[0] in t[:260]]
                pool = pool or [(t, h) for t, h, pg in refs[at.get(to)] if y[0] in t[:260]]
                near_ = before[-600:]
                best = None
                for t, h in pool:
                    names = re.findall(r"[^\W\d_][\w’'-]+", re.split(r"\d{4}|forthcoming|n\.d", t)[0])
                    lead = names[0] if names else ""
                    spot = near_.rfind(lead)
                    if spot < 0: continue
                    rest = sum(1 for n in names[1:] if len(n) > 3 and n in near_[spot:]) - .3 * sum(1 for n in names[1:] if len(n) > 3 and n not in near_[spot:])
                    score = (spot, rest)
                    if best is None or score > best[0]: best = (score, h)
                if best: return best[1]
                return pool[0][1] if len(pool) == 1 else None
            if re.search("[a-z]{3}", word) and "ibid" not in word.lower(): return heads.get(to) or starts.get(to) or next((f"{x['id']}.1" for x in self.toc if x["from"] >= to), None)
            return None
        for c in book["chapters"]:
            for s in c["sections"]:
                for b in s["blocks"]:
                    for rs in ([l["r"] for l in b["lines"]] if b["t"] == "plate" else [b["r"]] if "r" in b else []):
                        whole, n = "".join(t for t, _ in rs), 0
                        for r in rs:
                            m = re.search(r"link:(\d+)", r[1])
                            if m:
                                rest = r[1].replace(m[0], "").split(); hit = None
                                if "sup" not in rest:
                                    hit = find(self.links[int(m[1])], r[0], whole[:n], c["id"], whole[n:n + 40])
                                    count["found" if hit else "lost"] += 1
                                    if not hit: self.lost.append((b["page"], whole[max(0, n - 60):n] + "[" + r[0] + "]", self.links[int(m[1])]["to"]))
                                r[1] = " ".join(rest + ([f"to:{hit}"] if hit else []))
                            n += len(r[0])
                        out = []
                        for t, m in rs:
                            if out and out[-1][1] == m: out[-1][0] += t
                            else: out.append([t, m])
                        rs[:] = out
        return dict(count)

    # ---- the whole book
    def run(self):
        self.odd, self.lost = [], []
        book = {"id": "concepts", "title": "Working with Concepts", "author": "David Collier; Zachary Elkins, editor",
                "edition": "Cambridge University Press, 2026", "pageOffset": PAGE_OFFSET, "reference": True, "linked": True, "start": "preface.1", "chapters": [], "answers": {}, "answersIntro": []}
        for c in self.toc:
            secs = self.chapter(c)
            for i, s in enumerate(secs):
                s["id"] = f"{c['id']}.{i + 1}"
                for k, b in enumerate(s["blocks"]):
                    b["id"] = f"{s['id']}.{k + 1}"
                    if "c" in b: b["r"] = self.runs(b.pop("c"))
            ch = {"id": c["id"], "label": c["label"], "title": c["title"], "part": c["part"], "epigraph": None, "sections": secs}
            if c.get("by"): ch["by"] = c["by"]
            book["chapters"].append(ch)
        self.count = self.resolve(book)
        self.doc[0].get_pixmap(dpi=140).save(self.out / "fig" / "cover.png")
        (self.out / "book.json").write_text(json.dumps(book, ensure_ascii=False, separators=(",", ":")))
        for t in self.problems: print("  " + t)
        return book


class Loose:
    """A row as Joiner wants it."""
    def __init__(self, chars): self.chars, self.text = chars, text_of(chars)
