# /// script
# requires-python = ">=3.11"
# dependencies = ["pymupdf"]
# ///
"""Convert the 13th edition PDF of Williams & Bizup's "Style" into book.json.

Usage: uv run importer/import_style.py <book.pdf> [output-dir]

Everything here is keyed to how that PDF was typeset: red bars mark examples,
black bars mark boxes, and thick or thin strokes over words are the author's
color marking and underlining.
"""
import json, re, sys
from collections import Counter
from pathlib import Path
import pymupdf

pymupdf.TOOLS.mupdf_display_errors(False)

FIRST, LAST = 12, 227            # Introduction .. Glossary (PDF page numbers)
ANSWERS = range(228, 234)
PAGE_OFFSET = 11                 # printed page = PDF page - 11
SKIP = {16, 33, 34, 95, 96, 122, 169, 170}   # part title pages, blanks
# Diagrams with no example bar beside them: page -> [(top, bottom)]
FIGURES = {37: [(424, 463), (512, 625)], 38: [(120, 172), (203, 254)], 73: [(56, 140)],
           93: [(308, 430)], 104: [(343, 625)], 176: [(345, 440)]}
PARTS = [(12, None), (16, "Style as Choice"), (34, "Clarity"), (96, "Clarity of Form"),
         (122, "Grace"), (170, "Ethics"), (191, None)]
WORDS = {"One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve"}
MARKER = re.compile(r"^(\d{1,2}[a-z]?\.|[a-z]\.|•|[-–](?=\s))\s*")
EXERCISE = re.compile(r"(?i)exercise\s+(\d+\.\d+)\s*$")
# Symbol fonts whose characters decode to unrelated letters.
GLYPHS = {("PearsonMATHPROPi01", ":"): "→", ("PearsonMATHPRO02", "S"): "→", ("PearsonMATHPRO08", "S"): "→",
          ("PearsonMATHPRO01", "m"): "μ", ("ZapfDingbatsStd", "❑"): "☐"}
LIGATURES = {"ﬁ": "fi", "ﬂ": "fl", "ﬀ": "ff", "ﬃ": "ffi", "ﬄ": "ffl", "\xa0": " "}
TERMINAL = re.compile(r"[.?!:;…][”’\"')\]]*$")


def near(a, b, tol): return abs(a - b) <= tol
def color_near(c, want): return c and all(near(a, b, .06) for a, b in zip(c, want))


def color_name(c):
    for name, want in (("char", (.67, .63, 0)), ("act", (.82, .46, .63)), ("green", (.6, .79, .23))):
        if color_near(c, want): return name


class Page:
    def __init__(self, doc, n):
        self.n, self.pg = n, doc[n - 1]
        self.left = 42 if n % 2 == 0 else 48
        self.strokes, bars, black, self.braces = [], [], [], []
        for g in self.pg.get_drawings():
            c, w, r = g.get("color") or g.get("fill"), g.get("width") or 0, g["rect"]
            if g["type"] == "f" and color_near(c, (.88, .09, .25)) and r.width < 1.5: bars.append((r.y0, r.y1))
            elif w == 1 and color_near(c, (.88, .09, .25)): bars.append((r.y0, r.y1))
            elif near(w, 8, .1) and r.width < 1.5: black.append((r.y0, r.y1, c))
            elif .9 < w < 1.1 and r.height > 5 and r.width > 1.5: self.braces.append((r.y0, r.y1))
            for it in g["items"]:
                if it[0] == "l" and near(it[1].y, it[2].y, .6) and w:
                    self.strokes.append((min(it[1].x, it[2].x), max(it[1].x, it[2].x), it[1].y, w, color_name(c)))
        self.bars = self.merge(bars, 3)
        # A box is a black bar, capped with color where the box starts.
        self.boxes = []
        for y0, y1, c in sorted(black, key=lambda b: b[0]):
            cap = not color_near(c, (.14, .12, .13))
            if self.boxes and not cap and y0 - self.boxes[-1][1] < 3: self.boxes[-1][1] = max(y1, self.boxes[-1][1])
            elif self.boxes and cap and y0 >= self.boxes[-1][0] - 1 and y1 <= self.boxes[-1][1] + 1 and near(y0, self.boxes[-1][0], 2): self.boxes[-1][2] = True
            else: self.boxes.append([y0, y1, cap])
        self.figs = list(FIGURES.get(n, []))
        for y0, y1 in self.bars:
            inside = [b for b in self.braces if b[0] < y1 and b[1] > y0]
            if inside: self.figs.append((min([y0] + [b[0] for b in inside]) - 3, max([y1] + [b[1] for b in inside]) + 3))
        self.figs = self.merge(self.figs, 0)
        self.rows = self.read_rows()

    @staticmethod
    def lift(small, line):
        """Move a number centered over a word to the start of that word."""
        words = []
        for c, _ in sorted(line, key=lambda c: c[0]["bbox"][0]):
            if not c["c"].strip(): continue
            if words and c["bbox"][0] - words[-1][1] < 1.4: words[-1][1] = c["bbox"][2]
            else: words.append([c["bbox"][0], c["bbox"][2]])
        for c, _ in small:
            x0, y0, x1, y1 = c["bbox"]
            for a, b in words:
                if a < (x0 + x1) / 2 < b: c["bbox"] = (a - .5, y0, a - .1, y1)

    @staticmethod
    def merge(spans, gap):
        out = []
        for a, b in sorted(spans):
            if out and a - out[-1][1] <= gap: out[-1] = (out[-1][0], max(b, out[-1][1]))
            else: out.append((a, b))
        return out

    def read_rows(self):
        chars = []
        for b in self.pg.get_text("rawdict")["blocks"]:
            for l in b.get("lines", []):
                if abs(l["dir"][1]) > .1: continue
                for s in l["spans"]:
                    for ch in s["chars"]:
                        ch["c"] = GLYPHS.get((s["font"], ch["c"]), LIGATURES.get(ch["c"], ch["c"]))
                        if ch["bbox"][1] >= 48: chars.append((ch, s))
        caps = [c for c in chars if c[1]["size"] > 40 or 26 < c[1]["size"] < 30]
        self.cap = caps[0][0] if len(caps) == 1 else None
        if self.cap: chars.remove(caps[0])
        # Group characters into visual rows by baseline.
        chars.sort(key=lambda c: c[0]["origin"][1])
        groups = []
        for c in chars:
            if groups and c[0]["origin"][1] - groups[-1][0] <= 2.6: groups[-1][1].append(c)
            else: groups.append([c[0]["origin"][1], [c]])
        # Small numbers printed just above a line belong to that line.
        for i in range(len(groups) - 1, 0, -1):
            (ya, a), (yb, b) = groups[i - 1], groups[i]
            if yb - ya < 5 and max(s["size"] for _, s in a) < 7.5 < max(s["size"] for _, s in b):
                self.lift(a, b); groups[i] = [yb, a + b]; del groups[i - 1]
        rows = [r for r in (Row(g, self) for _, g in groups) if r.text]
        return [r for r in rows if not (r.y > 600 and re.fullmatch(r"\d+", r.text))]


class Row:
    def __init__(self, group, page):
        real = [c for c in group if c[0]["c"].strip()]
        self.text, self.segs = "", []
        if not real: return
        self.page = page
        self.size = max((s["size"] for c, s in real if "Dingbat" not in s["font"]), default=9)
        base = Counter(round(c["origin"][1], 1) for c, s in real if s["size"] > self.size * .85)
        self.base = base.most_common(1)[0][0] if base else real[0][0]["origin"][1]
        self.y = self.base
        big = Counter(s["font"] for _, s in real)
        self.font, self.color = big.most_common(1)[0][0], Counter(s["color"] for _, s in real).most_common(1)[0][0]
        real.sort(key=lambda c: c[0]["bbox"][0])
        spaces = [c[0]["bbox"] for c in group if not c[0]["c"].strip()]
        self.check = real[0][0]["c"] == "✓"
        if self.check: real = real[1:]
        if not real: return
        prev, seg = None, None
        for ch, s in real:
            x0, x1 = ch["bbox"][0], ch["bbox"][2]
            m = self.marks(ch, s)
            if prev is not None:
                gap = x0 - prev
                head = "".join(c for c, _ in seg["c"])
                if gap > 12 and not (len(self.segs) == 1 and MARKER.fullmatch(head + " ")):
                    seg = None
                elif gap > 1.4 or any(prev - 1 < (a + c) / 2 < x0 + 1 for a, _, c, _ in spaces):
                    pm = seg["c"][-1][1]
                    seg["c"].append((" ", tuple(k for k in pm if k in m)))
            if seg is None:
                seg = {"x0": x0 - page.left, "c": []}
                self.segs.append(seg)
            seg["c"].append((ch["c"], m)); seg.setdefault("x", []).append((x0 - page.left, x1 - page.left, len(seg["c"]) - 1)); seg["x1"] = x1 - page.left
            prev = x1
        self.x0, self.x1 = self.segs[0]["x0"], self.segs[-1]["x1"]
        self.chars = [c for i, sg in enumerate(self.segs) for c in ([(" ", ())] if i else []) + sg["c"]]
        self.text = "".join(c for c, _ in self.chars)
        w = re.match(r"\S+", self.text)
        self.wordw = (len(w.group()) / max(len(self.text), 1)) * (self.x1 - self.x0)
        # x where text starts after a list marker
        self.marker = MARKER.match(self.text)

    def marks(self, ch, s):
        f, m = s["font"], []
        x, y = (ch["bbox"][0] + ch["bbox"][2]) / 2, ch["origin"][1]
        if "Bold" in f or f.endswith(("-Bd", "-Md", "Heavy")): m.append("b")
        if "Ital" in f or f.endswith("It"): m.append("i")
        if "-SC" in f: m.append("sc")
        elif s["size"] < self.size * .86:
            if y > self.base + .8: m.append("sub")
            elif y < self.base - 1.2: m.append("sup")
            elif ch["c"].isupper() or not ch["c"].isalpha(): m.append("sc")
        if s["color"] in (0xd5172c, 0xe1173f, 0xd1182c): m.append("red")
        for a, b, sy, w, col in self.page.strokes:
            if not a - .3 <= x <= b + .3: continue
            if w > 5 and col and -8 < sy - y < 3: m.append(col)
            elif w <= 1 and 0 < sy - y < 4: m.append("u")
            elif w <= 1 and -5 < sy - y < -1: m.append("s")
        return tuple(dict.fromkeys(m))


def squash(chars):
    """Characters with marks -> [[text, "marks"], ...]"""
    runs = []
    for c, m in chars:
        if c == " " and runs and runs[-1][0].endswith(" "): continue
        k = " ".join(m)
        if runs and runs[-1][1] == k: runs[-1][0] += c
        else: runs.append([c, k])
    return runs


class Importer:
    def __init__(self, pdf, out):
        self.doc, self.out = pymupdf.open(pdf), out
        (out / "fig").mkdir(parents=True, exist_ok=True)
        self.pages = {n: Page(self.doc, n) for n in [*range(FIRST, LAST + 1), *ANSWERS] if n not in SKIP}
        self.vocab, self.hyphened = Counter(), Counter()
        for p in self.pages.values():
            for r in p.rows:
                body = re.sub(r"\S+-$", "", r.text)
                self.vocab.update(w.lower() for w in re.findall(r"[A-Za-z]+", body))
                self.hyphened.update(w.lower() for w in re.findall(r"[A-Za-z]+(?:-[A-Za-z]+)+", body))
        d = Path("/usr/share/dict/words")
        self.dict = set(d.read_text().lower().split()) if d.exists() else set()

    def join(self, chars, row):
        """Append a row to a paragraph, undoing end-of-line hyphenation."""
        a = re.search(r"([A-Za-z]+(?:-[A-Za-z]+)*)-$", "".join(c for c, _ in chars[-40:]))
        b = re.match(r"[A-Za-z]+", row.text)
        if a and b:
            x, y = a.group(1).lower(), b.group().lower()
            last = x.split("-")[-1]
            keep = b.group()[0].isupper() or f"{x}-{y}" in self.hyphened or (
                last + y not in self.vocab and last + y not in self.dict and last in self.dict and y in self.dict and len(last) > 2 and len(y) > 2)
            return (chars if keep else chars[:-1]) + row.chars
        if chars and chars[-1][0] in "—–/": return chars + row.chars
        shared = tuple(k for k in chars[-1][1] if k in row.chars[0][1]) if chars else ()
        return chars + [(" ", shared)] + row.chars

    # ---- rows -> blocks -------------------------------------------------
    def context(self, p, r):
        mid = r.base - 3
        for i, (a, b) in enumerate(p.figs):
            if a <= mid <= b: return ("fig", i)
        for i, (a, b, _) in enumerate(p.boxes):
            if a - 2 <= mid <= b + 2 and r.x0 > 12: return ("box", i)
        for a, b in p.bars:
            if a - 3 <= mid <= b + 3 and r.x0 > 4: return ("ex", 0)
        return ("body", 0)

    def is_heading(self, r):
        if r.size >= 11.5 and r.color in (0x9e005d, 0x9c005f): return "h1"
        if near(r.size, 12, .3) and r.color in (0x73b9, 0x73af): return "h2"

    def blocks(self, rows, ctx, page):
        """Split consecutive rows sharing a context into paragraphs, items and tables."""
        right = {"body": 344, "ex": 329, "box": 338}[ctx]
        out, cur, prev = [], None, None
        for r in rows:
            gap = r.y - prev.y if prev else 99
            h = ctx == "body" and self.is_heading(r)
            if len(r.segs) == 1 and cur and cur["t"] == "table" and gap < 34: self.split_at_columns(r, cur["rows"][-1])
            multi = len(r.segs) > 1
            full = next((x for x in reversed(cur["rows"]) if len(x.segs) > 1), None) if cur and cur["t"] == "table" else None
            if multi and full and gap < r.size * 1.4 and len(r.segs) == len(full.segs) and not any(
                    TERMINAL.search("".join(c for c, _ in s["c"])) for s in full.segs) and TERMINAL.search(r.text): r.cont = True
            if EXERCISE.match(r.text) and r.size < 14: cur = {"t": "ex", "c": r.chars}; out.append(cur)
            elif h:
                if cur and cur["t"] == h and gap < 18: cur["c"] = self.join(cur["c"], r)
                else: cur = {"t": h, "c": r.chars}; out.append(cur)
            elif multi or (cur and cur["t"] == "table" and gap < 24 and r.color == 0xd5172c):
                if not (cur and cur["t"] == "table" and gap < 34): cur = {"t": "table", "rows": []}; out.append(cur)
                cur["rows"].append(r)
            elif cur and cur["t"] == "table" and gap < r.size * 1.75 and full and any(near(r.x0, s["x0"], 8) for s in full.segs[1:]):
                r.cont = True; cur["rows"].append(r)
            elif cur and cur["t"] == "table" and gap < r.size * 1.6 and full and r.text[0].islower() and 0 < r.x0 - full.segs[-1]["x0"] < 30:
                r.cont = True; cur["rows"].append(r)
            elif r.text[0] in "—–" and r.x0 > 40:
                cur = {"t": "attrib", "c": r.chars}; out.append(cur)
            elif cur and cur["t"] == "attrib" and gap < 16 and r.x0 > 40:
                cur["c"] = self.join(cur["c"], r)
            elif cur and cur["t"] == "p" and self.continues(cur, prev, r, gap, ctx, right):
                if cur["rest"] is None: cur["rest"] = r.x0
                cur["c"] = self.join(cur["c"], r); cur["x1"] = r.x1
            else:
                cur = {"t": "p", "c": r.chars, "x0": r.x0, "rest": None, "x1": r.x1, "check": r.check}
                out.append(cur)
            cur.setdefault("ctx", ctx); cur.setdefault("page", page); cur["end"] = page; cur["last"] = r
            prev = r
        return out

    @staticmethod
    def split_at_columns(r, above):
        """A row under a table can have cells too close together to notice."""
        seg = r.segs[0]
        for col in above.segs[1:]:
            for (_, xa, ia), (xb, _, ib) in zip(seg["x"], seg["x"][1:]):
                if near(xb, col["x0"], 2.5) and xb - xa > 7:
                    left = {"x0": seg["x0"], "x1": xa, "c": seg["c"][:ia + 1], "x": []}
                    right = {"x0": xb, "x1": seg["x1"], "c": seg["c"][ib:], "x": []}
                    r.segs = [left, right]; return

    def continues(self, cur, prev, r, gap, ctx, right):
        if r.check or gap > r.size * 1.62: return False
        lone = ctx == "body" and cur["x0"] < 24 and not MARKER.match("".join(c for c, _ in cur["c"][:5]))
        if r.marker and not (cur["rest"] is not None and near(r.x0, cur["rest"], 1.5) and re.match(r"[a-z]\.", r.text)): return False
        if prev.x1 + r.wordw + 3 < right - 30 and not prev.text.endswith("-"): return False
        if cur["rest"] is not None: return near(r.x0, cur["rest"], 3)
        dx = r.x0 - cur["x0"]
        if -20 < dx < -10 and prev.x1 > right - 12: return True      # indented first line
        if lone and near(cur["x0"], 18, 3): return near(r.x0, 0, 3) or (8 < dx < 32 and prev.x1 > right - 20)
        if lone and cur["x0"] < 3 and near(dx, 18, 3): return False   # next paragraph
        hanging = MARKER.match("".join(c for c, _ in cur["c"][:5])) or prev.x1 > right - 20
        if 0 < dx < 70 and prev.x1 > right - 12 and r.text[0].islower(): return True
        return near(dx, 0, 3) or (0 < dx < 32 and bool(hanging))

    def page_items(self, n):
        """[(kind, payload)] in reading order: figure, box, or loose blocks."""
        p, items = self.pages[n], []
        runs = []
        for r in p.rows:
            c = self.context(p, r)
            attrib = r.text[0] in "—–" and r.x0 > 40
            if c[0] == "ex" and (attrib or (runs and getattr(runs[-1][1][-1], "attrib", False) and r.x0 > 40 and r.y - runs[-1][1][-1].y < 16)):
                r.attrib, c = True, ("body", 0)
            r.attrib = getattr(r, "attrib", False) or attrib
            if c[0] == "body" and runs and runs[-1][0][0] == "ex":     # last line just past the end of its bar
                last = runs[-1][1][-1]
                if r.size < 9.3 and near(r.x0, last.x0, 1) and r.y - last.y < 13 and r.text[0].islower(): c = runs[-1][0]
            if runs and runs[-1][0] == c: runs[-1][1].append(r)
            else: runs.append((c, [r]))
        done = set()
        for (kind, i), rows in runs:
            if kind == "fig":
                if i in done: continue
                done.add(i)
                items.append(("fig", self.figure(p, i)))
            elif kind == "box":
                parts = [["", []]]
                for r in rows:
                    if r.size >= 14: parts.append([r.text, []])
                    else: parts[-1][1].append(r)
                for title, body in parts:
                    if title or body:
                        items.append(("box", {"title": title, "cont": not title, "blocks": self.blocks(body, "box", n), "page": n}))
            else:
                items.append(("blocks", self.blocks(rows, kind, n)))
        return items

    def figure(self, p, i):
        y0, y1 = p.figs[i]
        clip = pymupdf.Rect(p.left - 4, y0, p.left + 366, y1)
        words = " ".join(r.text for r in p.rows if y0 <= r.base - 3 <= y1)
        # Leave out the red example bar; the page adds its own.
        barred = any(a < y1 and b > y0 for a, b in p.bars)
        if barred: clip.x0 = p.left + 3
        name = f"p{p.n}-{i + 1}.png"
        pix = p.pg.get_pixmap(clip=clip, dpi=260); pix.save(self.out / "fig" / name)
        return {"t": "fig", "src": name, "w": round(clip.width), "h": round(clip.height), "alt": words, "ex": barred, "page": p.n}

    # ---- stitching pages ------------------------------------------------
    def text(self, b): return "".join(c for c, _ in b["c"])

    def stitches(self, a, b):
        """Does block b continue block a across a page break or a floating box?"""
        if a["t"] == b["t"] == "attrib": return False
        if a["t"] != "p" or b["t"] != "p" or a["ctx"] != b["ctx"] or b["check"]: return False
        if MARKER.match(self.text(b)) and not self.text(a).endswith("-"): return False
        ta, tb = self.text(a), self.text(b)
        marked = MARKER.match(ta)
        want = a["rest"] if a["rest"] is not None else None
        aligned = near(b["x0"], want, 4) if want is not None else (
            8 < b["x0"] - a["x0"] < 26 if marked else near(b["x0"], a["x0"], 4) or near(b["x0"], a["x0"] - 18, 3))
        if not aligned: return False
        if re.match(r"[a-z]", tb): return True
        if not TERMINAL.search(ta): return b["page"] != a["end"]
        rest = a["rest"] if a["rest"] is not None else (0 if a["ctx"] == "body" else a["x0"])
        full = {"body": 344, "ex": 329, "box": 338}[a["ctx"]]
        return b["page"] != a["end"] and near(b["x0"], rest, 2) and a["x1"] > full - 4 and not (a["ctx"] == "body" and near(b["x0"], 18, 3))

    def absorb(self, a, b):
        a["c"], a["x1"], a["end"] = self.join_blocks(a, b), b["x1"], b["page"]
        if a["rest"] is None: a["rest"] = b["rest"] if b["rest"] is not None else b["x0"]

    def join_blocks(self, a, b):
        class R: pass
        r = R(); r.chars, r.text = b["c"], self.text(b)
        return self.join(a["c"], r)

    def flow(self, pages):
        out, prev_loose, prev_box = [], None, None
        for n in pages:
            if n not in self.pages: continue
            for kind, it in self.page_items(n):
                if kind == "fig": out.append(it); prev_loose = None
                elif kind == "box":
                    if it["cont"] and prev_box:
                        bl = it["blocks"]
                        if bl and prev_box["blocks"] and self.stitches(prev_box["blocks"][-1], bl[0]):
                            self.absorb(prev_box["blocks"][-1], bl.pop(0))
                        prev_box["blocks"] += bl
                    else: prev_box = {"t": "box", **it}; out.append(prev_box)
                else:
                    for b in it:
                        if prev_loose and prev_loose["t"] == "table" and b["t"] == "p" and b["page"] != prev_loose["page"] \
                                and near(b["x0"], prev_loose["rows"][0].segs[-1]["x0"], 8) and prev_loose["ctx"] == b["ctx"]:
                            prev_loose["tail"] = b; continue           # last cell runs onto the next page
                        if prev_loose and self.stitches(prev_loose, b): self.absorb(prev_loose, b); continue
                        out.append(b); prev_loose = b
        return out

    # ---- cleanup for output ---------------------------------------------
    def finish(self, b):
        if b["t"] == "fig": return b
        if b["t"] == "box":
            title = re.sub(r"\s+", " ", b["title"])
            m = re.match(r"Exercise (\d+\.\d+)\s*(.*)", title)
            kind = "exercise" if m else "tip" if "Tip" in title else "point"
            o = {"t": "box", "kind": kind, "title": title, "page": b["page"], "blocks": [self.finish(x) for x in b["blocks"]]}
            if m: o["ex"] = m.group(1)
            return o
        if b["t"] == "table": return self.table(b)
        o = {"t": b["t"], "page": b["page"]}
        chars = b["c"]
        if b["t"] == "p":
            txt = self.text(b)
            m = MARKER.match(txt)
            if b["ctx"] == "ex": o["exm"] = 1
            if b["check"]: o["check"] = 1
            if m:
                o["mk"] = m.group(1); chars = chars[m.end():]
                if "b" in b["c"][0][1]: o["mb"] = 1
            base = {"body": 0, "ex": 18, "box": 19}[b["ctx"]]
            ind = b["x0"] - base
            if b["ctx"] == "body" and not m and b["rest"] is not None and b["x0"] < 24 and b["rest"] < 5: ind = 0
            if b["ctx"] == "body" and not m and near(b["x0"], 18, 2) and b["last"].size > 9.2 and b["rest"] is None: ind = 0
            lvl = max(0, round(ind / 14))
            if lvl: o["in"] = min(lvl, 8)
        o["r"] = squash(chars)
        o["r"][0][0] = o["r"][0][0].lstrip(); o["r"][-1][0] = o["r"][-1][0].rstrip()
        return o

    def table(self, b):
        cols = []
        for r in b["rows"]:
            for s in r.segs: cols.append([s["x0"], s["x1"]])
        cols.sort(); merged = []
        for a, z in cols:
            if merged and a < merged[-1][1] + 1: merged[-1][1] = max(z, merged[-1][1])
            else: merged.append([a, z])
        rows = []
        for r in b["rows"]:
            cells = [[] for _ in merged]
            for s in r.segs:
                i = next(i for i, (a, z) in enumerate(merged) if a - .1 <= s["x0"] <= z + .1)
                cells[i] += ([(" ", ())] if cells[i] else []) + s["c"]
            if getattr(r, "cont", False) and rows:
                for i, c in enumerate(cells):
                    if c:
                        class R: pass
                        x = R(); x.chars, x.text = c, "".join(k for k, _ in c)
                        rows[-1][i] = self.join(rows[-1][i], x) if rows[-1][i] else c
            else:
                rows.append(cells)
                if r.check: rows[-1][0] = [("✓", ()), (" ", ())] + rows[-1][0]
        if "tail" in b: rows[-1][-1] = self.join_blocks({"c": rows[-1][-1]}, b["tail"])
        o = {"t": "table", "page": b["page"], "rows": [[squash(c) for c in row] for row in rows]}
        if b["ctx"] == "ex": o["exm"] = 1
        return o

    # ---- the whole book -------------------------------------------------
    def chapters(self):
        toc = [(t.strip(), p) for _, t, p in self.doc.get_toc()]
        keep = [(t, p) for t, p in toc if FIRST <= p <= LAST and not t.startswith("Part ")]
        out = []
        for i, (t, p) in enumerate(keep):
            end = keep[i + 1][1] if i + 1 < len(keep) else LAST + 1
            m = re.match(r"Lesson (\w+) (.*)", t)
            if m and m.group(1) in WORDS:
                num = ["One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve"].index(m.group(1)) + 1
                cid, label, title = f"lesson-{num}", f"Lesson {num}", m.group(2)
            elif t.startswith("Appendix"):
                a, title = t.split(":"); label = a; cid = "appendix-" + str(a.count("I"))
            else: cid, label, title = t.lower(), "", t
            part = [name for start, name in PARTS if start <= p][-1]
            out.append((cid, label, title.strip(), part, range(p, end)))
        return out

    def opening(self, p):
        """Take the chapter number, title and epigraph off the first page."""
        rows = [r for r in p.rows if r.size < 19]
        if len(rows) == len(p.rows): return None
        cap = p.cap
        stop = cap["origin"][1] - 35 if cap else 345
        epi = []
        while rows and (rows[0].x0 > 5 or "Ital" in rows[0].font) and rows[0].y < stop and not rows[0].text[0].isdigit(): epi.append(rows.pop(0))
        if cap and rows:
            rows[0].chars, rows[0].text = [(cap["c"], ())] + rows[0].chars, cap["c"] + rows[0].text
            for r in rows[:4]:
                if r.y <= cap["origin"][1] + 2: r.x0 = 0
        p.rows = rows
        if not epi: return None
        quotes = []
        for r in epi:
            if r.text.startswith("—") and quotes: quotes[-1]["by"].append(r)
            elif not quotes or (quotes[-1]["by"] and "Ital" in r.font): quotes.append({"q": [r], "by": []})
            else: quotes[-1]["by" if quotes[-1]["by"] else "q"].append(r)
        def cat(rs):
            c = []
            for r in rs: c = self.join(c, r) if c else r.chars
            return squash(c)
        return [{"q": cat(e["q"]), "by": cat(e["by"])} for e in quotes]

    def run(self):
        book = {"id": "style", "title": "Style: Lessons in Clarity and Grace", "author": "Joseph M. Williams and Joseph Bizup",
                "edition": "Thirteenth edition", "pageOffset": PAGE_OFFSET, "chapters": []}
        for cid, label, title, part, pages in self.chapters():
            epi = self.opening(self.pages[pages[0]])
            secs = [{"title": title, "blocks": []}]
            for b in self.flow(pages):
                f = self.finish(b)
                if f["t"] == "h1": secs.append({"title": "".join(t for t, _ in f["r"]), "r": f["r"], "page": f["page"], "blocks": []})
                else: secs[-1]["blocks"].append(f)
            secs = [s for s in secs if s["blocks"]]
            for i, s in enumerate(secs):
                s["id"] = f"{cid}.{i + 1}"; s.setdefault("page", pages[0])
                k = 0
                for b in s["blocks"]:
                    k += 1; b["id"] = f"{s['id']}.{k}"
                    for j, x in enumerate(b.get("blocks", [])): x["id"] = f"{b['id']}.{j + 1}"
            book["chapters"].append({"id": cid, "label": label, "title": title, "part": part, "epigraph": epi, "sections": secs})
        self.doc[0].get_pixmap(dpi=140).save(self.out / "fig" / "cover.png")
        book["answers"] = self.answers()
        book["answersIntro"] = self.intro
        (self.out / "book.json").write_text(json.dumps(book, ensure_ascii=False))
        return book

    def answers(self):
        self.pages[228].rows = [r for r in self.pages[228].rows if r.size < 19]
        out, cur = {}, None
        for b in self.flow(ANSWERS):
            f = self.finish(b)
            txt = "".join(t for t, _ in f.get("r", []))
            m = EXERCISE.match(txt)
            if m: cur = out.setdefault(m.group(1), [])
            elif cur is None: self.intro = f["r"]
            else:
                f.pop("in", None); f["id"] = "ans"; cur.append(f)
        return out


if __name__ == "__main__":
    if len(sys.argv) < 2: sys.exit(__doc__)
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path.home() / ".superbooks" / "books" / "style"
    book = Importer(sys.argv[1], out).run()
    n = sum(len(s["blocks"]) for c in book["chapters"] for s in c["sections"])
    print(f"{book['title']}: {len(book['chapters'])} chapters, {sum(len(c['sections']) for c in book['chapters'])} sections, {n} blocks -> {out}")
