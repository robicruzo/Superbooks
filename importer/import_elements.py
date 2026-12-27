"""Two Cambridge Elements, Jacob McNulty's Hegel and Marx and Botakoz Kassymbekova's Imperial Innocence, and the preprint of
David Papineau's Causation, which is a Word document. All three are PDFs with their own text.

A note opens where its number stands, and is listed at the end of its section. Diagrams and photographs become pictures.
"""
import re
from pathlib import Path
import pymupdf
from common import LIGATURES, Joiner, squash
from import_dostoyevsky import text_of, trim
from import_novels import Novel, plain
from import_worlds import World

pymupdf.TOOLS.mupdf_display_errors(False)
# Arrows and signs in fonts that number them their own way.
SIGNS = {"Wingdings": {"ß": "←", "à": "→"}, "SymbolMT": {"¹": "≠", "Õ": "⊥"}}


class Row:
    def __init__(self, glyphs):
        """Glyphs that share a line: (character, font, size, baseline, x0, x1)."""
        g = sorted(glyphs, key=lambda g: g[4]); ink = [x for x in g if x[0].strip()] or g; sizes = [x[2] for x in ink]
        self.size = max(set(sizes), key=lambda s: (sizes.count(s), s)); base = [x[3] for x in ink if x[2] == self.size]; self.y = max(set(base), key=base.count)
        self.x0, self.x1, self.font = ink[0][4], ink[-1][5], next(x[1] for x in ink if x[2] == self.size); self.blank = not any(x[0].strip() for x in g)
        self.chars, self.at = [], []
        for c, font, size, y, x0, x1 in g:
            m = ("i",) * bool(re.search(r"Ital|\.B?I($|\+)", font)) + ("b",) * bool(re.search(r"Bold|\.BI?($|\+)", font))
            if size < self.size * .85 and c.strip(): m += ("sup",) if y < self.y - 1 else ("sub",)
            if c == " " and (not self.chars or self.chars[-1][0] == " " or x0 < self.at[-1][1] - 1): continue
            if ink and self.at and c.strip() and x0 - max(b for (a, b), (k, _) in zip(self.at, self.chars) if k.strip()) > 45: self.chars.append(("\u2003", ())); self.at.append((x0 - 1, x0 - 1))
            elif c.strip() and self.at and self.chars[-1][0] != " " and (x0 - max(b for _, b in self.at[-3:]) > size * .17 or self.text_dash()): self.chars.append((" ", ())); self.at.append((x0, x0))
            self.chars.append((c, m)); self.at.append((x0, x1))
        while self.chars and self.chars[-1][0] == " ": self.chars.pop(); self.at.pop()
        keep = [i for i, (c, _) in enumerate(self.chars) if c != "\xad" or i == len(self.chars) - 1]; self.chars = [(self.chars[i][0].replace("\xad", "-"), self.chars[i][1]) for i in keep]; self.at = [self.at[i] for i in keep]
        for i, (c, m) in enumerate(self.chars):         # a space keeps the marks it has on both sides
            if c == " " and 0 < i < len(self.chars) - 1: self.chars[i] = (c, tuple(k for k in self.chars[i - 1][1] if k in self.chars[i + 1][1] and k not in ("sup", "sub")))
        self.text = text_of(self.chars)

    def text_dash(self): return len(self.chars) > 1 and self.chars[-1][0] == "–" and self.chars[-2][0] == " "

    def cells(self, gap=7):
        """What stands apart on the line: [(x0, x1, characters)]."""
        out = []
        for c, (a, b) in zip(self.chars, self.at):
            if c[0] == "\u2003": continue
            if not c[0].strip(): out and out[-1][2].append(c); continue
            if out and a - out[-1][1] < gap: out[-1][2].append(c); out[-1][1] = b
            else: out.append([a, b, [c]])
        return [(a, b, trim(c)) for a, b, c in out]


class Flow(World, Joiner):
    """A book whose pages are read as rows. `pages` holds the rows of each, without its header and number."""
    def __init__(self, src, shelf):
        self.doc = pymupdf.open(src); self.out = Path(shelf) / self.id; (self.out / "fig").mkdir(parents=True, exist_ok=True)
        self.chapters, self.terms, self.notes, self.used, self.feet, self.problems, self.mended, self.targets = [], {}, {}, set(), [], [], set(), {}
        self.z = type("Front", (), {"read": lambda _, name: self.doc[0].get_pixmap(dpi=220).tobytes("png")})(); self.cover = "cover"
        self.pages = {n: self.rows(self.doc[n]) for n in range(1, len(self.doc))}
        self.learn([r.text for rows in self.pages.values() for r in rows])

    def rows(self, page):
        lines = []
        for b in page.get_text("rawdict", flags=pymupdf.TEXT_PRESERVE_WHITESPACE | pymupdf.TEXT_PRESERVE_LIGATURES)["blocks"]:
            for l in b.get("lines", []):
                if l["dir"][0] < .9: continue
                for s in l["spans"]:
                    signs = next((v for k, v in SIGNS.items() if s["font"].startswith(k)), {})
                    last = None
                    for ch in s["chars"]:
                        c = ch["c"]; c = signs.get(c, LIGATURES.get(c, c)); c = " " if c.isspace() else "-" if c == "‐" else c; x0, x1 = ch["bbox"][0], ch["bbox"][2]
                        if x1 - x0 < .1 and last is not None and c != " ": x0 = x1 = last + .01     # the rest of a joined letter
                        last = x0
                        if c not in "\u200b\ufeff" and ord(c[0]) >= 32: lines += [(x, s["font"], round(s["size"], 1), ch["origin"][1], x0, x1) for x in c]
        rows = []
        for g in sorted(lines, key=lambda g: g[3]):
            def near(r):
                size = max([x[2] for x in r if x[0].strip()] or [r[0][2]]); base = next((x[3] for x in r if x[2] == size and x[0].strip()), r[0][3])
                return abs(base - g[3]) < (6 if min(size, g[2]) < .85 * max(size, g[2]) else 2)
            hit = next((r for r in reversed(rows[-3:]) if near(r)), None)
            hit.append(g) if hit else rows.append([g])
        return sorted(map(Row, rows), key=lambda r: r.y)

    HYPHENS = {"goal-directedness", "double-mindedness", "just-explained", "anti-entropic", "in-house", "turno-prosvetitel"}
    def join(self, chars, row):
        end = text_of(chars[-30:])
        if end.endswith(" –"): return chars + [(" ", ())] + row.chars
        m = re.search(r"([a-z]+)-$", end); n = re.match(r"[a-z]+", row.text)
        return chars + row.chars if m and n and f"{m[1]}-{n[0]}" in self.HYPHENS else super().join(chars, row)

    def footnotes(self, small, first, last=999):
        """Take the notes off each page. One that runs over is continued on the next."""
        for n, rows in self.pages.items():
            if not first <= n < last: continue
            k = len(rows)
            while k and small(rows[k - 1]): k -= 1
            while k < len(rows) and rows[k].blank: k += 1
            prev = None
            for r in rows[k:]:
                if r.blank: prev = "new" if prev else None; continue
                m = re.match(r"(\d+)\s*", r.text)
                if m and "sup" in r.chars[0][1] or m and m[1] in self.plain_numbers: at = self.note([m[1]], m[1], [r.chars[m.end():]]) or m[1]
                elif prev == "new": self.notes[at]["ps"].append(list(r.chars))
                else: ps = self.notes[at]["ps"]; ps[-1] = ps[-1] + [("\n", ())] + r.chars if prev and self.ended(prev, r) else self.join(ps[-1], r)
                prev = r
            del rows[k:]

    plain_numbers = ()
    def ended(self, prev, r): return False

    def calls(self, chars):
        """Raised numbers that have a note open it."""
        out = list(chars); t = "".join(c if "sup" in m else "\0" for c, m in chars)
        for m in re.finditer(r"\d+", t):
            if m[0] in self.notes and m[0] not in self.called:
                self.called.add(m[0])
                for i in range(m.start(), m.end()): out[i] = (out[i][0], (f"@{m[0]}",))
        return out

    def shot(self, n, box, name, alt, photo=False, dpi=300):
        self.doc[n].get_pixmap(dpi=dpi, clip=pymupdf.Rect(box)).save(self.out / "fig" / f"{name}.png"); w, h = box[2] - box[0], box[3] - box[1]
        return self.put("fig", src=f"{name}.png", w=round(w * 1.05), h=round(h * 1.05), alt=alt, ex=False, **({"photo": 1} if photo else {}))

    def end(self):
        """The paragraph being read is whole."""
        if self.now: more = self.now.pop("more"); b = self.put("p", self.calls(self.now.pop("c")), **more); self.now = None; return b

    def new(self, row, **more): self.end(); self.now = {"c": list(row.chars), "more": more, "x0": row.x0}
    def add(self, row, line=False): self.now["c"] = self.now["c"] + [("\n", ())] + row.chars if line else self.join(self.now["c"], row)


class Element(Flow):
    """The pages of one series: 10-point text, 9-point quotations, headings in a sans serif."""
    LINK = r"(?:Figure|Table|Section) \d+\b"
    first_page, last_page = 7, 0

    def build(self):
        self.now, self.called = None, set(); part = self.title.split(":")[0]
        for rows in self.pages.values(): rows[:] = [r for r in rows if not r.blank and r.y > 50]
        self.footnotes(lambda r: r.size < 8.5 and "Times" not in r.font, 6, self.last_page)
        self.cites = {}
        abstract = [r for r in self.pages[4] if 8 < r.size < 9.5 and r.x0 > 60]; a = next(i for i, r in enumerate(abstract) if r.text.startswith("Abstract")); z = next(i for i, r in enumerate(abstract) if r.text.startswith("Keywords"))
        self.alone("Abstract"); self.new(abstract[a])
        for r in abstract[a + 1:z]: self.add(r)
        self.now["c"] = trim([c for c in self.now["c"]][len("Abstract:"):]); self.end()
        heading = None
        for n in range(6, self.last_page):
            rows = self.pages[n]; left = 52 if n % 2 else 65; left = min((r.x0 for r in rows if r.size == 10 and r.x0 < 70), default=left); skip = set(); prev = None
            floats = self.floats(n, rows, skip)
            for i, r in enumerate(rows):
                for y in [y for y in floats if y < r.y]: self.held += floats.pop(y); prev = None
                if i in skip: continue
                gap = r.y - prev.y if prev else 0; x = r.x0 - left; full = r.x1 > left + 300
                if r.size > 10.5 or re.search("Segoe|AdvTT[0e]", r.font) and r.size > 9:
                    self.end(); self.release(); t = r.text; strong = r.size > 12 or bool(re.search("Semibold|Bold|e260c838", r.font))
                    if heading and heading[0] is prev and r.y - prev.y < 18: heading[1](f"{heading[2]} {t}"); heading = (r, heading[1], f"{heading[2]} {t}")
                    elif strong:
                        t = re.sub(r"^(\d+) ", r"\1. ", t); back = t in ("Abbreviations", "References", "Bibliography"); self.alone(t, part="Back matter" if back else part, extra=back); self.back = t if back else ""; c = self.chapters[-1]
                        if m := re.match(r"\d+", t): self.targets[f"Section {m[0]}"] = f"{c['id']}.1"
                        def rename(t, c=c): c["title"] = c["sections"][0]["title"] = t
                        heading = (r, rename, t)
                    else:
                        self.section(t); s = self.chapters[-1]["sections"][-1]
                        def rename(t, s=s): s["title"] = t
                        heading = (r, rename, t)
                elif self.back:
                    if x < 5: self.new(r, hang=1)
                    else: self.add(r)
                    if self.back == "Abbreviations" and x < 5: k = len(r.text.split()[0]); self.now["c"] = [(c, ("b",)) if j < k else (c, m) for j, (c, m) in enumerate(self.now["c"])]
                elif r.size < 8.5: self.end(); self.put("attrib", r.chars)
                elif r.size == 9:
                    going = self.now and self.now["more"].get("in") and (gap < 14)
                    if not going: self.new(r, **{"in": 1}); self.short = not full and r.x1 < left + 285
                    elif self.short and r.x0 < self.now["x0"] + 13: self.now["more"]["verse"] = 1; self.add(r, line=True); self.short = r.x1 < left + 285
                    else: self.add(r); self.short = r.x1 < left + 285
                elif m := re.match(r"(\d\)) ", r.text): self.new(r, mk=m[1]); self.now["c"] = trim(self.now["c"][len(m[0]):])
                elif re.match(r"•", r.text): self.new(r, mk="•"); self.now["c"] = trim(self.now["c"][1:])
                elif self.now and self.now["more"].get("mk") and x > 5 and gap < 16: self.add(r)
                elif x > 5 or not self.now or self.now["more"] or gap > 17: self.new(r); self.release_after = True
                else: self.add(r)
                prev = r
            for y in list(floats): self.held += floats.pop(y)
        self.end(); self.release(); self.cite()

    back = ""; short = False
    def new(self, row, **more):
        self.end(); self.release(); super().new(row, **more)

    held = []
    def release(self):
        """A picture on a page waits for the end of the paragraph that runs on around it."""
        held, self.held = self.held, []
        for f in held: f()

    def floats(self, n, rows, skip):
        """Photographs and tables with their captions: {height on the page: [what puts it in the book]}."""
        out = {}
        for m in self.doc[n].get_image_info():
            x0, y0, x1, y1 = m["bbox"]
            k = next(i for i, r in enumerate(rows) if r.y > y1 and r.text.startswith("Figure")); e = k + 1
            while e < len(rows) and rows[e].y - rows[e - 1].y < 15 and rows[e].x0 > 80 and rows[e].x1 < 370: e += 1
            skip.update(range(k, e)); cap = rows[k].chars
            for r in rows[k + 1:e]: cap = self.join(cap, r)
            def show(box=(x0, y0, x1, y1), cap=cap):
                name = re.match(r"Figure \d+", text_of(cap))[0]; b = self.shot(n, box, name.lower().replace(" ", ""), text_of(cap), True, 400); b["w"], b["h"] = round(b["w"] * 1.6), round(b["h"] * 1.6); self.put("cap", cap); self.targets[name] = f"{self.here()['id']}/{b['id']}"
            out[y0] = [show]
        for k, r in enumerate(rows):
            if not re.match(r"Table \d+ ", r.text) or "b" not in r.chars[0][1]: continue
            rules = sorted({round(g["rect"].y0) for g in self.doc[n].get_drawings() if g["rect"].width > 20 and g["rect"].y0 > r.y}); top, floor = rules[0], rules[-1]
            here = [i for i, x in enumerate(rows) if i >= k]; skip.update(here); cap = r.chars
            for i in here[1:]:
                if rows[i].y < top: cap = self.join(cap, rows[i])
            head = next(y for y in rules if y > top + 8); body = [rows[i].cells() for i in here if head < rows[i].y < floor]; cols = [(a, b) for a, b, _ in max(body, key=len)]
            def spot(a, b): return min(range(len(cols)), key=lambda j: abs((cols[j][0] + cols[j][1]) / 2 - (a + b) / 2) if j else abs(cols[0][0] - a))
            heads = [[] for _ in cols]
            for i in here:
                if top < rows[i].y < head:
                    for a, b, c in rows[i].cells(4): j = spot(a, b); heads[j] = self.join(heads[j], type("R", (), {"chars": c, "text": text_of(c)})) if heads[j] else c
            table = [heads]
            for cells in body:
                if len(cells) == 1: table[-1][0] = table[-1][0] + [(" ", ())] + cells[0][2]; continue
                line = [[] for _ in cols]
                for a, b, c in cells: line[spot(a, b)] = c
                table.append(line)
            notes = []
            for i in here:
                if rows[i].y > floor: notes = notes + [list(rows[i].chars)] if re.match(r"\*|Source", rows[i].text) else notes[:-1] + [self.join(notes[-1], rows[i])]
            def show(cap=cap, table=table, notes=notes):
                c = self.put("cap", cap); self.targets[re.match(r"Table \d+", text_of(cap))[0]] = f"{self.here()['id']}/{c['id']}"; self.put("table", rows=[[squash(x) for x in line] for line in table])
                for x in notes: self.put("cap", x)
            out[r.y] = [show]; break
        return out

    def cite(self):
        """A year in the text leads to the work it stands for: the one by the last person named before it."""
        refs = [(s["id"], b) for c in self.chapters if c["title"] in ("References", "Bibliography") for s in c["sections"] for b in s["blocks"]]; self.cited = 0; self.loose = []; works = {}
        for sid, b in refs:
            t = text_of(b["r"]); m = re.search(r"\b((?:1[6-9]|20)\d\d(?:/\d{4})?[a-z]?|[Ff]orthcoming)\b", t)
            if m: works.setdefault(m[1], []).append((re.split(r"[,.(]", t)[0].strip().split()[-1], f"{sid}/{b['id']}"))
        ids = {b["id"] for _, b in refs}
        def link(runs):
            t = text_of(runs); marks = [m for x, m in runs for _ in x]; to = {}
            for m in re.finditer(r"\b(?:1[6-9]|20)\d\d[a-z]?\b", t):
                before = t[max(0, m.start() - 90):m.start()]; hits = [(before.rfind(who), to_) for who, to_ in works.get(m[0], ()) if who in before]
                if hits and re.search(r"[(;,] ?$|[A-Z]\w+ $|al\. $|\d[a-z]?, $", before): at, place = max(hits); to.update({i: place for i in range(m.start(), m.end())}); self.cited += 1
                elif re.search(r"[A-Z][\w’]+,? \(?$", before) and re.match(r"[:;),]", t[m.end():]): self.loose.append(t[max(0, m.start() - 25):m.end() + 3])
            return squash([(c, (*m.split(), *([f"to:{to[i]}"] if i in to and "term:" not in m else []))) for i, (c, m) in enumerate(zip(t, marks))])
        for c in self.chapters:
            for s in c["sections"]:
                for b in s["blocks"]:
                    if b["t"] == "p" and b["id"] not in ids: b["r"] = link(b["r"])
        for n in self.terms.values(): n["def"] = link(n["def"])


class McNulty(Element):
    id, title, author = "mcnulty-hegel", "Hegel and Marx", "Jacob McNulty"
    edition = "Cambridge Elements in the Philosophy of Georg Wilhelm Friedrich Hegel. Cambridge University Press, 2026"; opens = "Preface"; last_page = 78


class Kassymbekova(Element):
    id, title, author = "kassymbekova-innocence", "Imperial Innocence: A Cultural History of Russo-Soviet Settler Colonialism", "Botakoz Kassymbekova"
    edition = "Cambridge Elements in Soviet and Post-Soviet History. Cambridge University Press, 2026"; opens = "Introduction: Russia’s Imperial Innocence"; last_page = 86


class Papineau(Flow):
    id, title, author = "papineau-causation", "Causation: Science, Statistics and Metaphysics", "David Papineau"
    edition = "The author’s preprint, 2026"; opens = "Preface"; LINK = r"[Cc]hapter \d+\b|(?:[Ff]igure|[Ss]ection) \d+\.\d+\b"
    RIGHT, plain_numbers = 527, ("61",)

    def ended(self, prev, r):
        """A line that stops well before it had to stops there on purpose."""
        word = r.text.split()[0]; return prev.x1 + sum(b - a for a, b in r.at[:len(word)]) + 40 < self.RIGHT and "http" not in r.text

    def build(self):
        self.now, self.called = None, set(); body = {}
        for n, rows in self.pages.items(): rows[:] = [r for r in rows if r.y < 790]
        self.footnotes(lambda r: r.size < 11, 4)
        self.log = []; part, ended = None, True
        for n in range(4, 229):
            rows = self.diagrams(n); prev = None; blank = False
            while rows and isinstance(rows[-1], Row) and rows[-1].blank: rows.pop(); blank = True
            for i, r in enumerate(rows):
                if callable(r): self.end(); r(); ended = True; continue
                if r.blank: ended = True; continue
                t = r.text; bold = all("b" in m or not c.strip() for c, m in r.chars); fresh = ended or not self.now
                if prev is None and not fresh and re.search(r"[.?!)”]\d*$", text_of(self.now["c"])) and t[0].isupper(): self.log.append((n, text_of(self.now["c"])[-40:], t[:40]))
                head = re.match(r"(Chapter \d+)\s*[—-]*\s*(.*)", t, re.I) if bold else None
                if n < 30 and bold and head and fresh or n >= 34 and head and bold and fresh: self.end(); self.alone(f"{head[1].split()[1]}. {head[2]}", part="Causation", extra=0); self.targets[head[1].capitalize()] = f"{self.here()['id']}"; self.plan = False; self.kind = ""
                elif bold and fresh and t in ("Preface", "Personal Postscript", "References", "Bibliography", "Analytic Table of Contents") or t.startswith("Index ["): self.end(); self.alone(t, part=None if t == "Preface" else "Causation" if t.startswith("Analytic") else "Back matter"); self.kind = t
                elif bold and re.match(r"Plan of", t): self.new(r); self.plan = True
                elif getattr(self, "plan", False) and not ended and bold: self.end(); self.now = {"c": list(r.chars), "more": {}, "x0": r.x0}
                elif bold and fresh and re.match(r"\d+\.\d+\s", t) and self.kind != "Analytic Table of Contents": self.end(); self.plan = False; self.section(t); self.targets[f"section {t.split()[0]}"] = self.here()["id"]; heading = r
                elif bold and prev is heading and not ended: s = self.here(); s["title"] += " " + t; heading = r
                elif fresh and re.match(r"\d+\.\d+\.\d+ ", t): self.end(); self.put("h2", plain(t))
                elif self.kind == "Analytic Table of Contents":
                    if fresh or re.match(r"\d+\.\d+ ", t) and "b" in r.chars[0][1]: self.new(r)
                    else: self.add(r)
                elif fresh:
                    self.new(r, **({"hang": 1} if self.kind in ("References", "Bibliography") else {"in": 1} if r.x0 > 90 else {}))
                else:
                    short = prev is not None and self.kind not in ("References", "Bibliography") and self.ended(prev, r)
                    if short: self.now["more"]["verse"] = 1; self.shorts.append((n, prev.text[-50:], t[:40]))
                    self.add(r, line=short)
                prev, ended = r, False
            ended = ended and bool(rows) and not isinstance(rows[-1], Row) or blank
        self.end()

    kind = ""; shorts = []

    def drawn(self, n):
        """The arrows and lines on a page, without the white behind the words and the rules over notes and under links."""
        return [g["rect"] for g in self.doc[n].get_drawings() if not (g["type"] == "f" and g.get("fill") and min(g["fill"]) > .9 or g["rect"].height < 2 and (g["rect"].y0 > 500 or g["rect"].width > 100) or g["rect"].height < 2 and n > 160)]

    def diagrams(self, n):
        """The page's rows, with each diagram in its place: what stands between a paragraph and the words "figure 2.1"."""
        rows, left = list(self.pages[n]), self.drawn(n)
        letters = lambda r: r.blank or len(re.sub(r"\s", "", r.text)) < 13 and "=" not in r.text and not re.match(r"figure|Graphically|\d+\.\d|Chapter", r.text) and r.x0 < 480 and not re.search("[a-z]{3}", r.text)
        def picture(page, rows, top, floor, marks):
            own = [r for r in rows if not callable(r) and not r.blank and top < r.y < floor and letters(r)]; box = pymupdf.Rect(marks[0])
            for m in marks: box |= m
            for r in own: box |= pymupdf.Rect(r.x0, r.y - 11, r.x1, r.y + 4)
            area = (max(60, box.x0 - 6), box.y0 - 3, box.x1 + 6, box.y1 + 3); self.count += 1; name = f"d{self.count}"; words = ", ".join(r.text for r in own)
            return lambda: self.shot(page, area, name, f"Arrows between {words}")
        def back(rows, k):
            while k and not callable(rows[k - 1]) and letters(rows[k - 1]): k -= 1
            return k
        i = 0
        while i < len(rows):
            r = rows[i]
            if callable(r) or not re.fullmatch(r"figure \d+\.\d+", r.text): i += 1; continue
            k = back(rows, i); top = rows[k - 1].y + 4 if k and not callable(rows[k - 1]) else self.floor if k else 0; self.floor = r.y; marks = [m for m in left if top - 3 < m.y0 < r.y]
            if marks: left = [m for m in left if m not in marks]; rows[k:i] = [picture(n, rows, top, r.y, marks)]; i = k + 1
            elif self.waiting: rows[k:i] = [self.waiting]; self.waiting = None; i = k + 1
            else: self.problems.append(("no diagram", n, r.text))
            rows[i] = self.caption(r.text); i += 1
        self.floor = 0
        if left:
            k = back(rows, len(rows)); top = rows[k - 1].y + 4 if k and not callable(rows[k - 1]) else 0
            low = [m for m in left if m.y0 > top - 3]
            if low and len(rows) - k > 1: self.waiting = picture(n, rows, top, 790, low); del rows[k:]
            else: self.problems.append(("lines on the page", n, [tuple(map(round, m)) for m in left][:4]))
        return rows

    count = floor = 0; waiting = None
    def caption(self, t):
        def show():
            self.put("cap", plain(t[0].upper() + t[1:])); self.targets[t] = f"{self.here()['id']}/{self.here()['blocks'][-2]['id']}"
        return show

    def link(self, runs):
        for k in list(self.targets): self.targets.setdefault(k[0].swapcase() + k[1:], self.targets[k])
        return super().link(runs)


def find(path):
    if Path(path).suffix.lower() != ".pdf": return None
    try: d = pymupdf.open(path); t = " ".join(d[i].get_text() for i in range(min(5, len(d))))
    except Exception: return None
    return next((b for key, pages, b in (("9781009638951", 80, McNulty), ("9781009371643", 88, Kassymbekova), ("CAUSATION: SCIENCE, STATISTICS and METAPHYSICS", 232, Papineau)) if key in t and len(d) == pages), None)
