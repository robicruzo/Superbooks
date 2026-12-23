# /// script
# requires-python = ">=3.11"
# dependencies = ["pymupdf"]
# ///
"""Convert the 5th edition PDF of Howard-Snyder's "The Power of Logic" into book.json.

Usage: uv run importer/import_logic.py <book.pdf> [output-dir]

Everything here is keyed to how that PDF was typeset. Text, arguments and
proofs become real text. Truth tables, Venn diagrams, argument diagrams and
fractions are cut out as pictures, because their meaning is in the layout.
"""
import json, re, sys
from pathlib import Path
import pymupdf
from common import LIGATURES, Joiner, near, squash

pymupdf.TOOLS.mupdf_display_errors(False)

BODY, KEY, GLOSSARY = range(23, 580), range(581, 649), range(651, 668)
PAGE_OFFSET = 22                 # printed page = PDF page - 22
WIDTH = 339
BLUE = 0x00aeef
GLYPHS = {("MathematicalPiOTF1", "1"): "+", ("MathematicalPiOTF1", "2"): "−", ("MathematicalPiOTF1", "3"): "×",
          ("MathematicalPiOTF1", "5"): "=", ("MathematicalPiOTF1", "6"): "±", ("MathematicalPiOTF1", "$"): "≥",
          ("MathematicalPiOTF1", "#"): "≤", ("MathematicalPiOTF3", "y"): "/", ("RapierPlain", "P"): "𝒫",
          ("RapierPlain", "Q"): "𝒬", ("ZapfDingbatsStd", "■"): "•"}
LEAD = {"body": 12.5, "ex": 11, "box": 11, "item": 12, "ans": 10, "foot": 9, "note": 11}
NUMBERED = re.compile(r"^(So,\s*)?([1-9]\d?\.|[A-H]\.(?=\s*\d\.))\s*")
LISTED = re.compile(r"^(\d{1,2}\.|[a-z]\.|•)\s+")
TERMINAL = re.compile(r"[.?!:;…][”’\"')\]]*[\d*]*$")


def rgb(c): return tuple(round(x, 2) for x in c) if c else None
def text_of(chars): return "".join(c[0] for c in chars)


class Row:
    """One printed line, or one column's share of it."""
    def __init__(self, glyphs, y, left):
        self.g = sorted(glyphs, key=lambda g: g["x0"])
        self.y, self.left = y, left
        self.x0, self.x1 = self.g[0]["x0"] - left, self.g[-1]["x1"] - left
        big = [g for g in self.g if g["size"] > 7.2] or self.g
        self.size = max(g["size"] for g in big)
        self.top = min(g["y"] - g["size"] * .8 for g in self.g)
        fonts = {}
        for g in big: fonts[g["font"]] = fonts.get(g["font"], 0) + 1
        self.font = max(fonts, key=fonts.get)
        self.first = self.g[0]
        self.star = self.first["c"] == "*" and len(self.g) > 1 and "-Bd" in self.g[1]["font"]
        if self.star: self.g = self.g[1:]; self.first = self.g[0]
        self.chars, self.segs, prev = [], [], None
        for g in self.g:
            m = self.marks(g)
            gap = g["x0"] - prev["x1"] if prev else 99
            if prev and gap > max(1.25, .135 * min(g["size"], prev["size"], 10.5)):
                shared = tuple(k for k in self.chars[-1][1] if k in m)
                self.chars.append((" ", shared))
            if gap > 9.5: self.segs.append({"x0": g["x0"] - left, "at": len(self.chars)})
            self.chars.append((g["c"], m)); self.segs[-1]["x1"] = g["x1"] - left; self.segs[-1]["end"] = len(self.chars)
            prev = g
        self.text = text_of(self.chars)
        first = re.match(r"\S+", self.text).group()
        self.wordw = self.g[min(len(first), len(self.g)) - 1]["x1"] - self.g[0]["x0"]

    def marks(self, g):
        f, m = g["font"], []
        if re.search(r"Bold|-Bd|-Md|-Blk|-Heavy", f): m.append("b")
        if re.search(r"Ital|It$|Itali", f): m.append("i")
        if g["size"] < 6.3:
            if g["y"] < self.y - .9: m.append("sup")
            elif g["y"] > self.y + .7: m.append("sub")
        return tuple(m)

    @property
    def bold_number(self):
        """The number of an exercise item, or the letter of a matching option."""
        if "-Bd" not in self.first["font"] or self.first["color"] == BLUE: return None
        m = re.match(r"(\d{1,2}|[A-Z])\s?\.\s*", self.text)
        return m

    def part(self, lo, hi):
        """The glyphs between two x positions, as a row of their own."""
        g = [g for g in self.g if lo <= g["x0"] - self.left < hi]
        if self.star and lo <= self.x0 < hi: g = [dict(self.g[0], c="*", x0=self.x0 + self.left, x1=self.x0 + self.left + 4, color=BLUE, size=10)] + g
        return Row(g, self.y, self.left) if g else None


class Page:
    def __init__(self, doc, n, key=False):
        self.n, self.pg, self.key = n, doc[n - 1], key
        self.left = 78 if n % 2 else 57
        glyphs = self.read()
        self.shapes(glyphs)
        self.rows = self.group(glyphs)
        self.find_figures()

    def read(self):
        out, self.bars = [], []
        for b in self.pg.get_text("rawdict")["blocks"]:
            for l in b.get("lines", []):
                for s in l["spans"]:
                    for ch in s["chars"]:
                        c, (x0, y0, x1, y1) = ch["c"], ch["bbox"]
                        y = ch["origin"][1]
                        if not c.strip() or y < 60 or y > 632 or not self.left - 25 < x0 < self.left + 360: continue
                        if c == "_" and s["size"] > 11: self.bars.append((x0, x1, y)); continue
                        if x1 - x0 < .05 and out and out[-1]["c"] == "f":      # second half of a split ligature
                            half = (out[-1]["x0"] + out[-1]["x1"]) / 2
                            x0, x1, out[-1]["x1"] = half, out[-1]["x1"], half
                        c = GLYPHS.get((s["font"], c), LIGATURES.get(c, c))
                        out.append({"c": c, "x0": x0, "x1": x1, "y": y, "font": s["font"], "size": s["size"],
                                    "color": s["color"], "flat": abs(l["dir"][1]) < .1})
        return out

    def group(self, glyphs):
        big = sorted((g for g in glyphs if g["size"] > 6.95 and g["flat"]), key=lambda g: g["y"])
        lines = []
        for g in big:
            if lines and g["y"] - lines[-1][0] <= 2.2: lines[-1][1].append(g)
            else: lines.append([g["y"], [g]])
        for g in glyphs:
            if g["size"] > 6.95 or not g["flat"]: continue
            near_x = [l for l in lines if -5 < g["y"] - l[0] < 3.5]
            if near_x: min(near_x, key=lambda l: (min(abs(k["x1"] - g["x0"]) for k in l[1]) > 14, abs(g["y"] - l[0] + 2)))[1].append(g)
            else: lines.append([g["y"], [g]])
        lines.sort(key=lambda l: l[0])
        # The main baseline is the one most of the line sits on.
        return [Row(gs, max({k["y"] for k in gs}, key=lambda y: sum(near(k["y"], y, .3) for k in gs if k["size"] > 6.95)), self.left) for _, gs in lines]

    def shapes(self, glyphs):
        """Sort the page's drawings into boxes, brackets and parts of figures."""
        L = self.left
        self.boxes, self.brackets, heads, bodies, parts, self.grids, blanks = [], [], [], [], [], [], []
        ornament = any(g["size"] > 16 and "Popp" in g["font"] for g in glyphs)
        for d in self.pg.get_drawings():
            r = d["rect"]
            if ornament and r.y1 < 140: continue
            if r.y0 > 640 or r.y1 < 60 or r.x0 < L - 25 or r.x1 > L + 362: continue
            fill, line, w = rgb(d.get("fill")), rgb(d.get("color")), d.get("width") or 0
            h, wide = r.height, r.width > 320
            if fill == (0, .68, .94) and wide: heads.append(r)
            elif wide and "f" in d["type"] and h > 14: (bodies if fill == (.83, .94, .99) else self.boxes).append(r if fill == (.83, .94, .99) else (r.y0, r.y1, None))
            elif fill == (0, .73, .95) or (fill == (.15, .14, .14) and r.width > 15) or (r.x0 < L + 12 and r.width > 20 and near(r.width, h, 4) and fill in ((.14, .12, .13), (.15, .14, .14))): continue
            elif line == (0, .68, .94) and near(w, 1.5, .1): continue                      # dotted rule
            elif line == (0, .68, .94) and wide and d["items"][0][0] == "re": self.grids.append(r)
            elif line in ((0, .68, .94), (0, .73, .95)) and r.width < 45 and h > 20 and any(i[0] == "l" for i in d["items"]) and len(d["items"]) >= 3 and r.width > 5:
                self.brackets.append((r.x0 - L, r.y0, r.y1))
            elif h < 1 and (near(w, .25, .02) or near(w, .45, .02)): continue              # footnote rule, underline
            elif h < 1 and 15 < r.width < 24 and r.x0 < L + 6: continue                    # blank to fill in
            elif line == (0, .68, .94) and w == .5 and wide and h < 1: continue
            elif fill == (0, .68, .94) and r.width < 15 and h < 15 and r.width > 9: continue  # numbered corner in a grid
            elif h < 1 and line == (.14, .12, .13) and 10 < r.width < 40: blanks.append(r)
            elif wide and h > 30 and d["type"] == "s" and line == (0, .68, .94): bodies.append(r)
            else: parts.append(r)
        self.parts = parts
        for r in blanks:                       # a blank left inside a sentence
            row = [g for g in glyphs if 0 <= r.y0 - g["y"] < 4]
            if any(0 < r.x0 - g["x1"] < 8 for g in row) and any(0 < g["x0"] - r.x1 < 8 for g in row):
                g = min(row, key=lambda g: abs(g["x0"] - r.x1))
                glyphs.append({**g, "c": "___", "x0": r.x0, "x1": r.x1})
            else: parts.append(r)
        for h in heads:
            body = [b for b in bodies if b.y1 > h.y0 and b.y0 < h.y1 + 6]
            end = max([b.y1 for b in body], default=h.y1)
            self.boxes.append((h.y0, end, h.y1))
        for b in bodies:
            if not any(y0 - 1 <= b.y0 and b.y1 <= y1 + 1 for y0, y1, _ in self.boxes): self.boxes.append((b.y0, b.y1, None))
        self.boxes = sorted(set(self.boxes))

    def find_figures(self):
        """Merge neighboring drawings and their labels into figures: (top, bottom, x0, x1)."""
        L, figs = self.left, []
        for r in self.parts: figs.append([r.y0, r.y1, r.x0 - L, r.x1 - L])
        for r in self.grids: figs = [f for f in figs if not (r.y0 - 2 <= f[0] and f[1] <= r.y1 + 2)] + [[r.y0, r.y1, 0, WIDTH]]
        for x0, x1, y in self.bars: figs.append([y - 9, y + 11, x0 - L, x1 - L])
        self.figs = self.merge(figs, 12 if not self.key else 4)
        labels = [r for r in self.rows for _ in [0] if any("Futura" in g["font"] for g in r.g)]
        for f in self.figs:
            for r in labels:
                for g in r.g:
                    if "Futura" in g["font"] and f[0] - 16 < g["y"] < f[1] + 22: f[0], f[1] = min(f[0], g["y"] - 8), max(f[1], g["y"] + 3)
        # Drawings with no text but labels between them are one diagram. (Slanted labels are not in rows.)
        if not self.key:
            whole = []
            for f in sorted(self.figs):
                between = [r for r in self.rows if whole and whole[-1][1] - 4 < r.y < f[0] + 4]
                if whole and 0 < f[0] - whole[-1][1] < 90 and all(r in labels for r in between):
                    a = whole[-1]; whole[-1] = [a[0], max(a[1], f[1]), min(a[2], f[2]), max(a[3], f[3])]
                else: whole.append(f)
            self.figs = whole
        # Letters printed over the words they stand for only make sense in place.
        self.notes = [r for r in self.rows if all(g["color"] == BLUE and "-MdIt" in g["font"] or "-BdIt" in g["font"] and g["color"] == BLUE and g["size"] < 8.5 for g in r.g)]
        if not self.key:
            # Proof schemas with a column of dots are drawings in all but name.
            for a in (r for r in self.rows if re.fullmatch(r"[. ]+", r.text)):
                y0 = y1 = a.y
                for r in self.rows:
                    if r.y > y1 and r.y - y1 < 17 and r.font.startswith("Helvetica") or r.y == a.y: y1 = r.y
                for r in reversed(self.rows):
                    if r.y < y0 and y0 - r.y < 17 and "Goudy" not in r.first["font"]: y0 = r.y
                self.figs.append([y0 - 8, y1 + 3, 0, WIDTH])
            for a in self.notes:
                if any(f[0] <= a.y <= f[1] for f in self.figs): continue
                end = a.y + 3
                for r in self.rows:
                    if a.y < r.y and r.y - end < 12.5 and r.font.startswith("Helvetica"): end = r.y + 3
                self.figs.append([a.y - 8, end, 0, WIDTH])
        self.figs = [f for f in self.merge(self.figs, 1 if not self.key else 4) if f[1] - f[0] > 6]

    @staticmethod
    def merge(figs, gap):
        out = []
        for f in sorted(figs):
            if out and f[0] - out[-1][1] <= gap: out[-1] = [out[-1][0], max(f[1], out[-1][1]), min(f[2], out[-1][2]), max(f[3], out[-1][3])]
            else: out.append(list(f))
        return out


class Importer(Joiner):
    def __init__(self, pdf, out):
        self.doc, self.out, self.shots = pymupdf.open(pdf), out, 0
        (out / "fig").mkdir(parents=True, exist_ok=True)
        for old in (out / "fig").glob("*.png"): old.unlink()
        self.pages = {n: Page(self.doc, n, n in KEY) for n in [*BODY, *KEY, *GLOSSARY] if self.doc[n - 1].get_text().strip()}
        self.learn(r.text for p in self.pages.values() for r in p.rows)

    # ---- figures ----------------------------------------------------------
    def figure(self, p, y0, y1, x0=None, x1=None, rows=None):
        """Cut a region out of the page. Without x limits, trim to what is drawn."""
        rows = [r for r in (p.rows if rows is None else rows) if y0 - 1 <= r.y <= y1 + 2]
        if x0 is None:
            xs = [(r.x0, r.x1) for r in rows] + [(f[2], f[3]) for f in p.figs if f[0] < y1 and f[1] > y0]
            x0, x1 = min(a for a, _ in xs) - 3, max(b for _, b in xs) + 4
        clip = pymupdf.Rect(p.left + x0, y0 - 2, p.left + x1, y1 + 2)
        self.shots += 1
        name = f"p{p.n}-{self.shots}.png"
        p.pg.get_pixmap(clip=clip, dpi=230).save(self.out / "fig" / name)
        words = re.sub(r"\s+", " ", " ".join(r.text for r in rows)).strip()
        return {"t": "fig", "src": name, "w": round(clip.width), "h": round(clip.height), "alt": words, "ex": False, "page": p.n}

    # ---- lines -> blocks --------------------------------------------------
    def table_runs(self, rows, kind):
        """Mark stretches of lines set in columns, such as proofs."""
        flags = []
        for r in rows:
            segs = self.cells(r)
            flags.append("" if kind == "body" and len(r.segs) < 3 else "multi" if len([s for s in segs if not s["num"]]) > 1 else
                         "num" if kind not in ("box", "body") and (any(s["num"] for s in segs) or kind == "ex" and not re.search(r"[A-Za-z]{2}|^\d", r.text)) else "")
        runs, i = [], 0
        while i < len(rows):
            j, cols = i, set()
            if kind == "ex" and flags[i] != "multi" and self.starts_item(rows[i], kind) and len(re.findall(r"[a-z]{2,}", rows[i].text)) > 3:
                j = i + 1                    # an argument in words, printed right above its proof
                while j < len(rows) and not flags[j] and rows[j].y - rows[j - 1].y < LEAD[kind] * 1.3: j += 1
                if runs and not runs[-1][0]: runs[-1][1].extend(rows[i:j])
                else: runs.append((False, rows[i:j]))
                i = j; continue
            while j < len(rows):
                r = rows[j]
                if j > i and rows[j].y - rows[j - 1].y > LEAD[kind] * 1.9: break
                if j > i and self.starts_item(r, kind) and flags[j] != "multi": break
                if j > i and kind in ("item", "ans") and r.bold_number: break
                wraps = flags[j] == "" and j > i and any(near(r.x0, c, 7) for c in cols if c > min(cols) + 6)
                if not flags[j] and not wraps: break
                cols |= {s["x0"] for s in self.cells(r)}
                j += 1
            if j > i and "multi" in flags[i:j]: runs.append((True, rows[i:j])); i = j
            else:
                k = max(j, i + 1)
                if runs and not runs[-1][0]: runs[-1][1].extend(rows[i:k])
                else: runs.append((False, rows[i:k]))
                i = k
        return runs

    def cells(self, r):
        """A line's columns, with the line number of a proof split off."""
        if hasattr(r, "_cells"): return r._cells
        out, skip = [], 0
        if r.bold_number and r.bold_number.group(1).isdigit(): skip = r.bold_number.end()
        for s in r.segs:
            a, z = max(s["at"], skip), s["end"]
            if a >= z: continue
            ch = r.chars[a:z]
            x = r.g[len([c for c in r.chars[:a] if c[0] != " "])]["x0"] - r.left
            m = NUMBERED.match(text_of(ch)) if not out or all(c["num"] for c in out) else None
            if m and m.end() < len(ch):
                xx = r.g[len([c for c in r.chars[:a + m.end()] if c[0] != " "])]["x0"] - r.left
                out.append({"x0": x, "c": ch[:m.end()], "num": True}); out.append({"x0": xx, "c": ch[m.end():], "num": False})
            else: out.append({"x0": x, "c": ch, "num": bool(re.fullmatch(r"(So,\s*)?(\d{1,2}\.|So,|[A-H]\.)", text_of(ch).strip())) and s is not r.segs[-1]})
        for c in out:                        # a conclusion lines up by its formula, not its ∴
            t = text_of(c["c"])
            if t.startswith("∴") and len(t.strip()) > 1:
                g = next(i for i, g in enumerate(r.g) if g["c"] == "∴" and g["x0"] - r.left >= c["x0"] - 1)
                c["alt"] = r.g[g + 1]["x0"] - r.left
        r._cells = out
        return out

    def starts_item(self, r, kind):
        if kind in ("item", "ans"): return bool(r.bold_number)
        return r.first["color"] == BLUE and bool(re.match(r"\d|[a-z]\.|Rule|Tip|Principle|Step", r.text))

    def table(self, rows, kind, p):
        every = [c for r in rows for c in self.cells(r)]
        plain = [c["x0"] for c in every if "alt" not in c]
        for c in every:
            if "alt" in c and any(near(c["alt"], x, 4) for x in plain): c["x0"] = min(plain, key=lambda x: abs(x - c["alt"]))
        xs = sorted(c["x0"] for c in every)
        cols = []
        for x in xs:
            if not cols or x - cols[-1][-1] > 6: cols.append([x])
            else: cols[-1].append(x)
        at = lambda x: next(i for i, c in enumerate(cols) if c[0] <= x <= c[-1])
        numbered = sum(any(c["num"] for c in self.cells(r)) for r in rows) > len(rows) / 2
        out, depth, prev = [], [], None
        for r in rows:
            cs = self.cells(r)
            if kind in ("item", "ans"): cont = numbered and not any(c["num"] for c in cs)
            else: cont = prev is not None and r.y - prev.y < LEAD[kind] * 1.13
            if numbered and prev is not None and not any(c["num"] for c in cs) and r.y - prev.y < LEAD[kind] * 1.5 and r.text[0].islower(): cont = True
            if cont and out and not numbered:          # formulas stack; words and unfinished formulas wrap
                cont = all(re.search(r"[A-Za-z]{2}", text_of(c["c"])) or re.search(r"[•∨→↔(\[]$|[a-z]{3}$", text_of(out[-1][at(c["x0"])]).strip()) for c in cs)
            if cont and out: line = out[-1]
            else:
                line = [[] for _ in cols]; out.append(line)
                depth.append(sum(y0 - 3 <= r.y - 3 <= y1 + 2 for _, y0, y1 in p.brackets))
            for c in cs:
                i = at(c["x0"])
                line[i] = self.add(line[i], c["c"])
            prev = r
        b = {"t": "table", "page": p.n, "rows": [[self.runs(c) for c in l] for l in out], "kind": kind}
        if any(depth): b["d"] = depth
        if kind == "ex": b["exm"] = 1
        return b

    def add(self, a, b):
        class R: pass
        r = R(); r.chars, r.text = b, text_of(b)
        return self.join(a, r) if a else list(b)

    @staticmethod
    def runs(chars):
        if not chars: return []
        r = squash(chars)
        r[0][0], r[-1][0] = r[0][0].lstrip(), r[-1][0].rstrip()
        return [x for x in r if x[0]] or [["", ""]]

    def paragraphs(self, rows, kind, p, right=WIDTH):
        """Turn consecutive lines of one kind into paragraphs, list items and tables."""
        out = []
        tabular = kind in ("ex", "box", "item", "ans") or kind == "body" and any(len(r.segs) > 2 and r.x0 > 15 for r in rows)
        for is_table, group in (self.table_runs(rows, kind) if tabular else [(False, rows)]):
            if is_table:
                r = group[0]
                if kind in ("item", "ans") and r.bold_number: out.append(self.lead_in(r, kind, p))
                out.append(self.table(group, kind, p)); continue
            cur, prev = None, None
            for r in group:
                if cur and not self.breaks(cur, prev, r, kind, right): cur["c"] = self.add(cur["c"], r.chars); cur["rest"] = r.x0
                else:
                    cur = {"t": "p", "c": list(r.chars), "x0": r.x0, "rest": None, "kind": kind, "page": p.n, "row": r}
                    if self.starts_item(r, kind) and re.match(r"(\d{1,2}|[A-Z])\s?\.", r.text): cur["num"] = True
                    out.append(cur)
                cur["last"], cur["right"], prev = r, right, r
        return out

    def lead_in(self, r, kind, p):
        m = re.match(r"(\d{1,2}|[A-Z])\s?\.?\s*", r.text)
        return {"t": "p", "c": list(r.chars[:m.end()]), "x0": r.x0, "rest": None, "kind": kind, "page": p.n, "row": r, "last": r, "right": 0, "num": True}

    def breaks(self, cur, prev, r, kind, right):
        gap = r.y - prev.y
        if gap > LEAD[kind] * (1.18 if kind in ("ex", "box") else 1.13 if kind == "item" else 1.25): return True
        if self.starts_item(r, kind): return True
        if "BoldItalic" in r.first["font"] and kind == "item": return True
        rest = cur["rest"]
        if kind == "body":
            if r.x0 > 18 and prev.x0 < 6: return True
            if LISTED.match(r.text) and (rest is None or r.x0 < rest - 3 or not self.full(prev, r, right)): return True
        elif kind in ("note", "foot"):
            if re.match(r"\d{1,2}\.\s", r.text) and r.x0 < 20: return True
            if kind == "foot" and r.text[0] in "*†": return True
        elif NUMBERED.match(r.text) and (rest is None or r.x0 < rest - 3 or not self.full(prev, r, right)) or r.text[0] == "∴" and kind != "ex": return True
        if re.match(r"[a-z]{2,}[ ,.;]", r.text): return False
        return prev.x1 + r.wordw < right - 45 if kind in ("ex", "box") else not self.full(prev, r, right)

    @staticmethod
    def full(prev, r, right):
        """Was the line above so full that this line's first word had to wrap?"""
        slack = 11 if TERMINAL.search(prev.text) or len(re.findall(r"[A-Za-z]{2,}", prev.text)) < 4 else 45
        return prev.text.endswith("-") or prev.x1 + r.wordw + 2.5 > right - slack

    # ---- cleanup ----------------------------------------------------------
    def finish(self, b):
        if b["t"] == "box" and b["kind"] == "exercise":
            # When numbering starts over, the first list was for reference, not questions.
            nums = [x for x in b["blocks"] if x.get("num") and not x.get("option")]
            again = [i for i, x in enumerate(nums) if i and text_of(x["c"]).startswith("1.")]
            for x in nums[:again[-1]] if again else []: x["ref"] = True
        if b["t"] == "box": return {**b, "blocks": [self.finish(x) for x in b["blocks"]]}
        if b["t"] == "table": b.pop("kind")
        if b["t"] != "p": return b
        kind, chars = b["kind"], b["c"]
        o = {"t": "p", "page": b["page"]}
        if kind == "ex": o["exm"] = 1
        if kind == "foot": o["fn"] = 1
        txt = text_of(chars)
        m = re.match(r"(\d{1,2}|[A-Z])\s?\.\s*", txt) if b.get("num") else LISTED.match(txt) if kind in ("body", "note", "box") else None
        if m:
            o["mk"] = m.group(1) + ("" if m.group(1).endswith((".", "•")) else ".")
            if b.get("num"): o["mb"] = 1
            if b["row"].star: o["st"] = 1
            if b.get("ref"): o["ref"] = 1
            chars = chars[m.end():]
        base = {"body": 0, "ex": 24, "box": 16, "item": 11, "ans": 11, "note": 11, "foot": 0}[kind]
        if kind == "body" and not m: ind = 0 if b["rest"] is not None and b["rest"] < 6 or near(b["x0"], 24, 3) else b["x0"]
        else: ind = b["x0"] - base
        lvl = round(ind / 13)
        if kind in ("item", "ans") and not b.get("num"):
            lvl = 0
            if (b["x0"] > 8 or re.match(r"So, *\d\.", b["row"].text)) and not b.get("intro") and not b["row"].text.startswith("Note"): o["ln"] = lvl = 1
        if kind == "ex" and not m and lvl > 0: o["ln"] = 1
        if lvl > 0 and not b.get("num"): o["in"] = min(lvl, 6)
        o["r"] = self.runs(chars) or [["", ""]]
        return o

    # ---- one page ---------------------------------------------------------
    def kind(self, r):
        f, s = r.first["font"], r.first["size"]
        if s > 14 and "Popp" in f: return "h1" if s < 16 else "skip"
        if near(s, 11, .3) and "Popp" in f: return "h1"
        if near(s, 13, .3) and "Popp" in f: return "h2"
        if near(s, 9, .1) and "Popp" in f: return "h3"
        if near(s, 12, .1) and "Blk" in f: return "exercise" if r.text.startswith("EXERCISE") else "notes"
        if near(s, 10.5, .1) and "-Bd" in f and r.first["color"] == BLUE: return "part"
        if near(s, 8, .1) and "Popp" in f: return "skip"
        if sum(g["size"] < 7.8 for g in r.g) > len(r.g) / 2: return "foot"
        if sum(near(g["size"], 9.5, .1) or near(g["size"], 9, .1) for g in r.g) > len(r.g) / 2 and "Goudy" in r.font: return "note"
        if r.bold_number: return "item"
        if near(r.size, 10, .2) and any(near(g["size"], 10, .1) and "Goudy" in g["font"] for g in r.g): return "item"
        if "Helvetica" in r.font or r.size < 9.6 and "Goudy" not in r.font: return "ex"
        return "body"

    def columns(self, rows, limit=90):
        """Read a two-column stretch down one side, then the other: [(rows, x start, right edge)]."""
        def splits(r):
            for s in r.segs[1:] + (r.segs[:1] if r.x0 > limit else []):
                g = r.g[len([c for c in r.chars[:s["at"]] if c[0] != " "]):]
                star = g[0]["c"] == "*" and len(g) > 1
                t = "".join(k["c"] for k in g[star:star + 3])
                if s["x0"] > limit and "-Bd" in g[star]["font"] and g[star]["color"] != BLUE and re.match(r"(\d{1,2}|[A-Z])\.", t): return s["x0"]
        marks = [(i, splits(r)) for i, r in enumerate(rows)]
        marks = [(i, x) for i, x in marks if x]
        if not marks: return [(rows, 0, WIDTH)]
        lo = min(x for _, x in marks) - 7
        first = marks[0][0]
        while first and rows[first].y - rows[first - 1].y < 3: first -= 1
        last = marks[-1][0]
        for i in range(last + 1, len(rows)):
            if rows[i].x0 < lo < rows[i].x1 and not any(s["x0"] >= lo - 1 for s in rows[i].segs): break
            last = i
        mid = rows[first:last + 1]
        a, b = [r.part(-30, lo) for r in mid], [r.part(lo, 400) for r in mid]
        out = [(rows[:first], 0, WIDTH)] if first else []
        out += [([r for r in a if r], 0, lo - 4)]
        for part, x, w in self.columns(self.shift([r for r in b if r], lo), limit):      # there may be a third
            out.append((part, lo + x, w if w != WIDTH else WIDTH - lo))
        rest = rows[last + 1:]
        return out + (self.columns(rest, limit) if rest else [])

    @staticmethod
    def shift(rows, lo):
        """Measure a right-hand column from its own left edge."""
        return [Row(([dict(r.g[0], c="*", x0=r.x0 + r.left, x1=r.x0 + r.left + 3, color=BLUE, size=10)] if r.star else []) + r.g, r.y, r.left + lo) for r in rows]

    def elements(self, p):
        """The page in reading order: figures, boxes, and runs of like lines."""
        used, items = set(), []
        for y0, y1, head in p.boxes:
            rows = [r for r in p.rows if y0 - 1 <= r.y <= y1 + 1]
            used |= {id(r) for r in rows}
            title = " ".join(r.text for r in rows if head and r.y <= head)
            inside = [r for r in rows if not head or r.y > head]
            pictured = [f for f in p.figs if f[0] < y1 and f[1] > (head or y0)]
            if pictured: blocks = [self.figure(p, (head or y0) + 3, y1 - 3, 1, WIDTH - 5)]
            else: blocks = self.paragraphs(inside, "box", p, WIDTH - 12)
            p.figs = [f for f in p.figs if f not in pictured]
            if not head:
                for b in blocks: b["x0"] = 16
            items.append((y0, "box", {"t": "box", "kind": "point", "title": title, "page": p.n, "blocks": blocks}))
        figs = []
        for f in p.figs:
            rows = [r for r in p.rows if id(r) not in used and f[0] - 1 <= r.y <= f[1] + 2]
            used |= {id(r) for r in rows}
            f[0], f[1] = min([f[0]] + [r.top for r in rows]), max([f[1]] + [r.y + 2 for r in rows])
            figs.append((f[0], "fig", self.figure(p, f[0], f[1])))
        items += figs
        run = []
        stops = sorted(y for y, _, _ in items)
        for r in (r for r in p.rows if id(r) not in used):
            k = self.kind(r)
            if k == "skip": continue
            if k in ("item", "body") and run and run[-1][1] == "part" and not r.bold_number and r.y - run[-1][2][-1].y < 13.5: k = "part"
            if run and run[-1][1] == k and not any(run[-1][2][-1].y < y < r.y for y in stops): run[-1][2].append(r)
            else: run.append((r.y - r.size, k, [r]))
        return sorted(items + run, key=lambda i: i[0])

    # ---- the whole book ---------------------------------------------------
    def body(self):
        chapters, state = [], {"sec": None, "box": None, "loose": None}
        def section(title, page, **more):
            state.update(sec={"title": title, "page": page, "blocks": [], "foot": [], **more}, box=None, loose=None)
            chapters[-1]["sections"].append(state["sec"])
        for n in BODY:
            p = self.pages.get(n)
            if not p: continue
            opener = [r for r in p.rows if r.first["size"] > 16 and "Popp" in r.first["font"]]
            if opener:
                cap = next(r for r in p.rows if any(near(g["size"], 30, .1) and g["color"] == BLUE for g in r.g))
                num = len(chapters) + 1
                title = " ".join(r.text for r in opener if r is not cap and near(r.first["size"], 30, .1))
                chapters.append({"num": num, "title": title.strip(), "sections": []})
                section("Opening", n)
                g = [dict(g, size=10.5, font="GoudyStd") if g["size"] > 16 else g for g in cap.g]
                g[0] = dict(g[0], x1=g[1]["x0"])
                p.rows = [Row(g, cap.y, p.left) if r is cap else r for r in p.rows if r is cap or r not in opener]
            pending = None
            for _, k, it in self.elements(p):
                sec = state["sec"]
                here = state["box"]["blocks"] if state["box"] else sec["blocks"]
                if k in ("h1", "h2") and pending == k:              # heading set on two lines
                    sec["title"] += " " + " ".join(r.text for r in it); continue
                pending = k
                if k in ("h1", "h2"): section(" ".join(r.text for r in it), n, sub=k == "h2")
                elif k == "h3": here.append({"t": "h2", "page": n, "r": [[" ".join(r.text for r in it).capitalize(), ""]]})
                elif k == "notes": section("Notes", n)
                elif k == "exercise":
                    ex = re.search(r"\d+\.\d+", it[0].text).group()
                    section(f"Exercise {ex}", n, ex=ex)
                elif k == "part": self.part(state, it, p)
                elif k == "fig": here.append(it); state["loose"] = None
                elif k == "box":
                    last = here[-1] if here else None
                    if it["title"] and re.search(r"\(?continued\)?", it["title"], re.I) and state.get("lastbox"): state["lastbox"]["blocks"] += it["blocks"]; continue
                    here.append(it)
                    if it["title"]: state["lastbox"] = it
                elif k == "foot":
                    more = self.paragraphs(it, "foot", p)
                    if sec["foot"] and more[0]["c"][0][0] not in "*†": sec["foot"][-1]["c"] = self.add(sec["foot"][-1]["c"], more.pop(0)["c"])
                    sec["foot"] += more
                else: self.text(state, it, k, p)
        return chapters

    def part(self, state, rows, p):
        """'PART A: Matching  In the space provided…' opens a set of exercise items."""
        chars = []
        for r in rows: chars = self.add(chars, r.chars) if chars else list(r.chars)
        count = sum(1 for r in rows for g in r.g if "-Bd" in g["font"] and near(g["size"], 10.5, .1))
        seen = cut = 0
        for i, c in enumerate(chars):
            if c[0] != " ": seen += 1
            if seen == count: cut = i + 1; break
        title = text_of(chars[:cut]).strip()
        m = re.match(r"P(?:ART|art)\s*([A-Z])\s*:?\s*(.*)", title)
        ex = state["sec"]["ex"]
        state["box"] = {"t": "box", "kind": "exercise", "title": f"Part {m.group(1)}: {m.group(2)}".rstrip(": ") if m else title, "ex": f"{ex}.{m.group(1)}" if m else ex, "page": p.n, "blocks": []}
        state["sec"]["blocks"].append(state["box"]); state["loose"] = None
        rest = chars[cut:]
        if text_of(rest).strip():
            b = {"t": "p", "c": rest, "x0": 0, "rest": 0, "kind": "item", "intro": True, "page": p.n, "row": rows[0], "last": rows[-1], "right": WIDTH}
            state["box"]["blocks"].append(b); state["loose"] = b

    def text(self, state, rows, kind, p):
        sec = state["sec"]
        if kind == "item" and "ex" in sec and not state["box"] and any(r.bold_number for r in rows):
            first = next(i for i, r in enumerate(rows) if r.bold_number)
            if first: self.text(state, rows[:first], kind, p); rows = rows[first:]
            state["box"] = {"t": "box", "kind": "exercise", "title": sec["title"], "ex": sec["ex"], "page": p.n, "blocks": []}
            sec["blocks"].append(state["box"])
        here = state["box"]["blocks"] if state["box"] else sec["blocks"]
        groups = self.columns(rows) if kind == "item" else [(rows, 0, WIDTH)]
        lettered = []
        for part, lo, right in groups:
            if not part: continue
            blocks = self.paragraphs(part, kind, p, right)
            letters = lo and part[0].bold_number and part[0].bold_number.group(1).isalpha()
            for i, b in enumerate(blocks):
                if letters: b["option"] = True
                loose = state["loose"]
                if letters and i == 0 and part[0].bold_number is None: loose = None
                if loose and i == 0 and self.stitches(loose, b, here): loose["c"] = self.add(loose["c"], b["c"]); loose["last"] = b["last"]; loose["rest"] = b["x0"]; continue
                (lettered if letters else here).append(b)
            real = [b for b in blocks if b["t"] == "p"]
            if real and not letters: state["loose"] = real[-1] if blocks[-1]["t"] == "p" and here[-1:] == [real[-1]] else state["loose"] if len(blocks) == 1 and blocks[0] not in here else None
        if lettered:                                  # matching: choices come before the items
            at = next((i for i, b in enumerate(here) if b.get("num") and not b.get("option")), 0)
            old = [i for i, b in enumerate(here) if b.get("option")]
            at = old[-1] + 1 if old else at
            here[at:at] = lettered

    def stitches(self, a, b, here):
        """Does b carry on a paragraph that a page break or box interrupted?"""
        if b["t"] != "p" or b.get("num") or a["t"] != "p": return False
        ka, kb = a["kind"], b["kind"]
        if ka != kb: return False
        ta, tb = text_of(a["c"]), text_of(b["c"])
        if a.get("intro"): return b["x0"] < 6 and b["page"] != a["page"] and self.full(a["last"], b["row"], WIDTH)
        if NUMBERED.match(tb) or tb[0] == "∴" or LISTED.match(tb) and kb == "body": return False
        if not self.full(a["last"], b["row"], a["right"]): return False
        if kb == "body" and near(b["x0"], 24, 4) and not LISTED.match(ta): return False
        if re.match(r"[a-z(]", tb) or not TERMINAL.search(ta): return b["page"] != a["page"] or tb[0].islower()
        return b["page"] != a["page"] and here[-1:] == [a]

    # ---- answer key -------------------------------------------------------
    def answers(self):
        out, ex, name, cur = {}, None, None, []
        for n in KEY:
            p = self.pages.get(n)
            if not p: continue
            rows = [r for r in p.rows if not ("Popp" in r.first["font"])]
            run = []
            def flush():
                if run: self.answer_rows(p, list(run), cur, end); run.clear()
            for i, r in enumerate(rows):
                f, s, blue = r.first["font"], r.first["size"], r.first["color"] == BLUE
                end = r.top - 1
                head = None
                if "-Blk" in f and near(s, 10, .1): flush(); continue
                if blue and "-BdIt" in f and near(s, 9, .1) and r.text.startswith("EXERCISE"):
                    flush(); ex = name = re.search(r"\d+\.\d+", r.text).group(); cur = out.setdefault(name, []); continue
                m = re.match(r"P(?:art|ART) ([A-Z])\b", r.text) if blue and "-Bd" in f and near(s, 9, .1) else None
                if m: flush(); name = f"{ex}.{m.group(1)}"; cur = out.setdefault(name, []); continue
                if blue and "-Bd" in f and near(s, 9, .1): continue       # second line of a long heading
                run.append(r)
            end = 632
            flush()
        for k in [k for k in out if "." not in k[k.index(".") + 1:] and f"{k}.A" in out]:
            out[f"{k}.A"][:0] = out.pop(k)            # a remark on the whole exercise
        return out

    def answer_rows(self, p, rows, cur, end):
        notes = {id(r) for r in p.notes}
        for part, lo, right in self.columns(rows):
            if not part: continue
            # An item starts at its number, or at the letters printed just above it.
            starts = [i for i, r in enumerate(part) if r.bold_number and r.bold_number.group(1).isdigit()]
            heads = [i - 1 if i and all(g["color"] == BLUE for g in part[i - 1].g) and part[i].y - part[i - 1].y < 14 else i for i in starts]
            cuts = [0] + [h for h in heads if h] + [len(part)]
            for a, z in zip(cuts, cuts[1:]):
                group = part[a:z]
                if not group: continue
                y0 = group[0].top
                y1 = part[z].top - 1 if z < len(part) else min([end] + [r.top - 1 for r in rows if r.y > part[-1].y + 2 and lo and r.x1 > lo] )
                number = next((r for r in group if r.bold_number and r.bold_number.group(1).isdigit()), None)
                x0, x1 = lo - 2, lo + right + (0 if lo else 8 if right == WIDTH else 3)
                art = [f for f in p.parts if y0 - 3 < (f.y0 + f.y1) / 2 < y1 + 3 and f.x1 - p.left > x0 + 2 and f.x0 - p.left < x1]
                art += [pymupdf.Rect(a0, y - 9, a1, y + 10) for a0, a1, y in p.bars if y0 - 3 < y < y1 + 3]
                blue = [r for r in group if all(g["color"] == BLUE for g in r.g)]
                if not art and not blue:
                    blocks = self.paragraphs(group, "ans", p, right)
                    if cur and cur[-1].get("c") and blocks and not blocks[0].get("num") and blocks[0]["t"] == "p" and a == 0 and self.stitches(cur[-1], blocks[0], cur):
                        cur[-1]["c"] = self.add(cur[-1]["c"], blocks.pop(0)["c"])
                    cur += blocks; continue
                bottom = max([r.y + 3 for r in group] + [f.y1 + 2 for f in art])
                top = min([y0] + [f.y0 - 2 for f in art])
                labels = [r for r in p.rows if any("Futura" in g["font"] for g in r.g) and top - 10 < r.y < bottom + 12]
                if labels and art: top = min([top] + [r.top for r in labels if r.y > y0]); bottom = max([bottom] + [r.y + 3 for r in labels if r.y < y1 + 1])
                left = x0
                if number:
                    cur.append(self.lead_in(number, "ans", p))
                    k = number.bold_number.end()
                    left = number.g[len([c for c in number.chars[:k] if c[0] != " "])]["x0"] - p.left - 3 if k < len(number.chars) else x0
                    if any(r.x0 + (lo if lo else 0) < left for r in group if r is not number): left = lo + number.x0 + 13
                cur.append(self.figure(p, top, bottom, left, x1, group))

    # ---- glossary ---------------------------------------------------------
    def glossary(self):
        entries = []
        for n in GLOSSARY:
            p = self.pages.get(n)
            if not p: continue
            for lo, hi in ((-10, 168), (168, 360)):
                keep = None
                for r in (r.part(lo, hi) for r in p.rows):
                    if not r or r.first["size"] > 12: continue
                    x = r.x0 - max(lo, 0) - (6 if lo > 0 else 0)
                    if x < 7:
                        keep = "Bold" in r.first["font"] and len(r.text) > 1
                        if keep: entries.append({"c": list(r.chars), "page": n})
                    elif x < 18: keep = False
                    elif keep is not False and entries: entries[-1]["c"] = self.add(entries[-1]["c"], r.chars);
        out = []
        for e in entries:
            t = text_of(e["c"])
            if ":" not in t or t.startswith("Bold"): continue
            m = re.search(r",?\s*\d[\d–,\s]*$", t)
            chars = e["c"][:m.start()] if m else e["c"]
            out.append({"t": "p", "page": e["page"], "r": self.runs(chars)})
        return out

    # ---- output -----------------------------------------------------------
    def run(self):
        book = {"id": "logic", "title": "The Power of Logic", "author": "Frances Howard-Snyder, Daniel Howard-Snyder and Ryan Wasserman",
                "edition": "Fifth edition", "pageOffset": PAGE_OFFSET, "marking": True, "sectionRefs": True, "chapters": []}
        for ch in self.body():
            cid, secs = f"chapter-{ch['num']}", []
            for s in ch["sections"]:
                blocks = [self.finish(b) for b in s["blocks"] + s["foot"]]
                title = re.sub(r"^(\d+\.\d+)(?=\S)", r"\1 ", re.sub(r"\s+", " ", s["title"])).strip()
                o = {"title": title, "page": s["page"], "blocks": blocks}
                if s.get("sub"): o["sub"] = 1
                if title == "Opening": o["title"] = ch["title"]
                for b in blocks:
                    if b.get("ex") and ch["num"] in (7, 8, 9): b["sym"] = 1        # the chapters on symbolic logic
                secs.append(o)
            self.number(cid, secs)
            book["chapters"].append({"id": cid, "label": f"Chapter {ch['num']}", "title": ch["title"], "part": None, "epigraph": None, "sections": [s for s in secs if s["blocks"]]})
        gl = [{"title": "Glossary", "page": GLOSSARY[0], "blocks": self.glossary()}]
        self.number("glossary", gl)
        book["chapters"].append({"id": "glossary", "label": "", "title": "Glossary", "part": None, "epigraph": None, "sections": gl})
        self.doc[0].get_pixmap(dpi=140).save(self.out / "fig" / "cover.png")
        book["answers"] = {k: [{**self.finish(b), "id": "ans"} for b in v] for k, v in self.answers().items() if v}
        book["answersIntro"] = []
        (self.out / "book.json").write_text(json.dumps(book, ensure_ascii=False))
        return book

    @staticmethod
    def number(cid, secs):
        def label(blocks, parent):
            for k, b in enumerate(blocks):
                b["id"] = f"{parent}.{k + 1}"
                label(b.get("blocks", []), b["id"])
        for i, s in enumerate(secs):
            s["id"] = f"{cid}.{i + 1}"
            label(s["blocks"], s["id"])


if __name__ == "__main__":
    if len(sys.argv) < 2: sys.exit(__doc__)
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path.home() / ".superbooks" / "books" / "logic"
    book = Importer(sys.argv[1], out).run()
    n = sum(len(s["blocks"]) for c in book["chapters"] for s in c["sections"])
    print(f"{book['title']}: {len(book['chapters'])} chapters, {sum(len(c['sections']) for c in book['chapters'])} sections, {n} blocks -> {out}")
