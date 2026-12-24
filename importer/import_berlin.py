"""Convert Isaiah Berlin's books into one book.json each, kept together in a folder of the library.

Run it through import_book.py, giving it the directory that holds the books.

Nine are PDFs laid out alike: body text at one size, quotations a size smaller,
footnotes smaller again at the foot of the page. "The Crooked Timber of Humanity"
is read from its EPUB, which already says what each paragraph is. An essay is a
chapter, cut into sections where the book numbers its parts.
"""
import json, re, zipfile
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
import pymupdf
from common import LIGATURES, Joiner, near, squash

pymupdf.TOOLS.mupdf_display_errors(False)

FOLDER = "Isaiah Berlin"
# words in the file's name -> id, title, edition
BOOKS = {
    "Against the Current": ("berlin-against", "Against the Current: Essays in the History of Ideas", "Second edition, Princeton University Press, 2013"),
    "Concepts and Categories": ("berlin-categories", "Concepts and Categories: Philosophical Essays", "Second edition, Princeton University Press, 2013"),
    "Crooked Timber": ("berlin-timber", "The Crooked Timber of Humanity: Chapters in the History of Ideas", "Second edition, Princeton University Press, 2013"),
    "Freedom and Its Betrayal": ("berlin-freedom", "Freedom and Its Betrayal: Six Enemies of Human Liberty", "Second edition, Princeton University Press, 2014"),
    "Hedgehog and the Fox": ("berlin-hedgehog", "The Hedgehog and the Fox: An Essay on Tolstoy’s View of History", "Second edition, Princeton University Press, 2013"),
    "Karl Marx": ("berlin-marx", "Karl Marx: His Life and Environment", "Fifth edition, Princeton University Press, 2013"),
    "Personal Impressions": ("berlin-impressions", "Personal Impressions", "Third edition, Princeton University Press, 2014"),
    "Power of Ideas": ("berlin-power", "The Power of Ideas", "Second edition, Princeton University Press, 2013"),
    "Roots of Romanticism": ("berlin-roots", "The Roots of Romanticism", "Second edition, Princeton University Press, 2013"),
    "Soviet Mind": ("berlin-soviet", "The Soviet Mind: Russian Culture under Communism", "Brookings Institution Press, 2004"),
}
SKIP = re.compile(r"(cover|title|copyright|dedication|contents|list of illustrations)( page)?$", re.I)
BACK = re.compile(r"(index|references|glossary|further reading|guide to|afterword)", re.I)
NUMERAL = re.compile(r"[IVXΙ]+$|[ivx]+$")
ROMAN = r"[ivxl]+"
# Set in a font that has Greek shapes on Latin letters.
GREEK = "‘πόλλ’ οἶδ’ ἀλώπηξ, ἀλλ’ ἐχῖνος ἓν μέγα.’ "
SMALL = {"a", "an", "and", "as", "at", "before", "by", "for", "in", "of", "on", "or", "the", "to", "with"}


def text_of(chars): return "".join(c for c, _ in chars)
def flat(t): return re.sub(r"\W", "", t).lower()
def titled(t):
    """OXFORD PHILOSOPHY BEFORE THE WAR -> Oxford Philosophy before the War"""
    t = re.sub(r"\s+", " ", t).strip()
    if t.upper() != t and t.lower() != t or NUMERAL.match(t): return t
    return " ".join(w if i and w in SMALL else re.sub(r"[^\W\d_]", lambda m: m[0].upper(), w, count=1) for i, w in enumerate(t.lower().split()))


class Row:
    """One line of print. Positions are counted from the left edge of the text."""
    def __init__(self, glyphs, left, page):
        real = [g for g in glyphs if g["c"].strip()]
        sizes = Counter(round(g["z"], 1) for g in real)
        top = max(sizes)
        self.size = max((z for z in sizes if z > top * .8), key=lambda z: sizes[z])
        self.y = Counter(round(g["y"], 1) for g in real if g["z"] > top * .8).most_common(1)[0][0]
        self.page, self.g = page, []
        for g in glyphs:
            face, m = g["f"].split("-")[-1], []
            if "Bd" in face: m.append("b")
            if "It" in face: m.append("i")
            if face.endswith("SC") and g["c"].isalpha(): m.append("sc")
            if g["z"] < self.size * .82 and g["y"] < self.y - 1: m = ["sup"]
            self.g.append((g["c"], tuple(m), g["x0"] - left, g["x1"] - left))
        self.x0, self.x1 = min(g["x0"] for g in real) - left, max(g["x1"] for g in real) - left
        self.chars = [(c, m) for c, m, _, _ in self.g]
        while self.chars and self.chars[0][0] == " ": self.chars.pop(0)
        while self.chars and self.chars[-1][0] == " ": self.chars.pop()
        self.text = text_of(self.chars)
        self.italic = sum("i" in m for c, m in self.chars if c.strip()) > .7 * len(real)
        self.bold = "b" in self.chars[0][1] or "b" in self.chars[-1][1]

    def widest_gap(self):
        real = [g for g in self.g if g[0].strip()]
        return max((b[2] - a[3] for a, b in zip(real, real[1:])), default=0)


class Line:
    def __init__(self, chars): self.chars, self.text = chars, text_of(chars)


def group(lines, left, page):
    def base(gl):
        z = max(g["z"] for g in gl if g["c"].strip())
        return Counter(round(g["y"], 1) for g in gl if g["z"] > z * .8 and g["c"].strip()).most_common(1)[0][0]
    rows = []
    for y, gl in sorted(((base(gl), gl) for gl in lines), key=lambda p: p[0]):
        if rows and y - rows[-1][0] < 2.6: rows[-1][1].append(gl)
        else: rows.append([y, [gl]])
    out = []
    for _, parts in rows:
        parts.sort(key=lambda gl: gl[0]["x0"])
        out.append(Row([g for gl in parts for g in [*gl, {**gl[-1], "c": " ", "x0": gl[-1]["x1"]}]], left, page))
    return out


class Shelf(Joiner):
    """What the PDFs and the EPUB share: placing notes, resolving links, writing the book."""
    def __init__(self, src, out, name, title, edition):
        self.src, self.out = src, Path(out) / name
        (self.out / "fig").mkdir(parents=True, exist_ok=True)
        self.book = {"id": name, "title": title, "author": FOLDER, "edition": edition, "folder": FOLDER, "linked": True, "answers": {}, "answersIntro": []}
        self.chapters, self.notes, self.problems = [], {}, []
        self.learn([])

    def join(self, chars, row):
        if not chars: return list(row.chars)
        if chars and chars[-1][0] == "\xad": return chars[:-1] + row.chars
        # "co-" at the end of a line, then "compiles"
        m, w = re.search(r"\b(co|non|anti|pre|self|semi)-$", text_of(chars[-8:]), re.I), re.match(r"[a-z]+", row.text)
        if m and w and m[1].lower() + w[0] not in self.vocab and m[1].lower() + w[0] not in self.dict and (w[0] in self.dict or w[0] in self.vocab): return chars + row.chars
        return super().join(chars, row)

    def chapter(self, title, page, part, by=None, label=""):
        back = title.lower() == "index"
        self.chapters.append({"id": "index" if back else f"c{len(self.chapters) + 1}", "label": label, "title": title, "part": part, "by": by, "epigraph": None, "sections": []})
        self.chapters[-1]["sections"].append({"title": title, "page": page, "blocks": [], **({"extra": 1} if back else {})})

    def open(self, title, page):
        c = self.chapters[-1]
        if len(c["sections"]) == 1 and all(b.get("fn") for b in c["sections"][0]["blocks"]):       # nothing yet but the epigraph's notes
            c["sections"][0]["title"] = title; return
        c["sections"].append({"title": title, "page": page, "blocks": []})

    def put(self, t, chars, page, calls=(), **more):
        """Add a paragraph, and under it the footnotes it calls."""
        blocks = self.chapters[-1]["sections"][-1]["blocks"]
        chars = [(c, m) for c, m in chars if c != "\xad"]
        blocks.append({"t": t, "page": page, "c": chars, "pages": sorted({p for p, _ in calls} | set(more.pop("pages", ())) | {page}), **more})
        for k in calls:
            if k in self.notes and not self.notes[k].get("used"): self.note(blocks, k)

    def note(self, blocks, k):
        n = self.notes[k]; n["used"] = True
        b = {"t": "p", "page": k[0], "c": [(c, m) for c, m in n["c"] if c != "\xad"], "mk": k[1], "fn": 1, "pages": [k[0]]}
        n["b"] = b; blocks.append(b)

    def strays(self):
        """Notes whose number wasn't found in the text go at the end of what their page holds."""
        for k, n in self.notes.items():
            if n.get("used"): continue
            at = [(s["blocks"], i) for c in self.chapters for s in c["sections"] for i, b in enumerate(s["blocks"]) if k[0] in b["pages"]]
            if k[1]: self.problems.append(("stray note", k))
            if at: tail = []; self.note(tail, k); at[-1][0].insert(at[-1][1] + 1, tail[0])

    def finish(self):
        self.strays()
        start, held, count = {}, {}, 0
        for c in self.chapters:
            for i, s in enumerate(c["sections"], 1):
                s["id"] = f"{c['id']}.{i}"
                for j, b in enumerate(s["blocks"], 1):
                    b["id"] = f"{s['id']}.{j}"
                    if c["id"] == "index" or b.get("fn"): continue
                    start.setdefault(b["page"], f"{s['id']}/{b['id']}")
                    for p in b["pages"]: held.setdefault(p, f"{s['id']}/{b['id']}")
        home = {id(b): s["id"] for c in self.chapters for s in c["sections"] for b in s["blocks"]}
        noted = {k: f"{home[id(n['b'])]}/{n['b']['id']}" for k, n in self.notes.items() if "b" in n}

        def page(n):
            p = self.labels.get(n)
            return start.get(p) or held.get(p)
        def link(b, a, z, to):
            nonlocal count
            if not to or any(m.startswith("to:") for _, ms in b["c"][a:z] for m in ms) or any("sup" in ms for _, ms in b["c"][a:z]): return
            b["c"][a:z] = [(c, (*m, f"to:{to}")) for c, m in b["c"][a:z]]; count += 1
        for c in self.chapters:
            for s in c["sections"]:
                for b in s["blocks"]:
                    if "c" not in b: continue
                    t = text_of(b["c"])
                    if c["id"] == "index":
                        for m in re.finditer(rf"(?<=[,;:] )(\d{{1,3}}|{ROMAN})(?:–(?:\d+|{ROMAN}))?(?=n|[,;.\s]|$)", t): link(b, *m.span(), page(m[1]))
                        continue
                    if b.pop("ref", None):
                        m = re.match(r"\d+|" + ROMAN, t); link(b, *m.span(), page(m[0]))
                    # "99/4" is note 4 on page 99.
                    for m in re.finditer(rf"(?<![\w/.–])(\d{{1,3}}|{ROMAN})/(\d{{1,2}})(?![\w/])", t): link(b, *m.span(), noted.get((self.labels.get(m[1]), m[2])))
                    for m in re.finditer(rf"(?<![\w/.])(\d{{1,3}}|{ROMAN})(?:–\d+)?(?=(?:, \d{{1,3}}(?:–\d+)?)* (?:above|below)\b)", t): link(b, *m.span(), page(m[1]))
        for c in self.chapters:
            if not c["by"]: del c["by"]
            for s in c["sections"]:
                for b in s["blocks"]:
                    b.pop("pages", None)
                    if "c" in b: b["r"] = squash(b.pop("c"))
        self.book.update(chapters=self.chapters, pageOffset=self.offset)
        first = next((c for c in self.chapters if c["part"] not in (None, "Back matter")), self.chapters[0])
        self.book["start"] = first["sections"][0]["id"]
        (self.out / "book.json").write_text(json.dumps(self.book, ensure_ascii=False, separators=(",", ":")))
        self.book["links"], self.book["problems"] = count, self.problems
        return self.book


class Pdf(Shelf):
    def run(self):
        self.doc = pymupdf.open(self.src)
        n = len(self.doc)
        self.labels = {}
        for i in range(n): self.labels.setdefault(self.doc[i].get_label(), i + 1)
        self.offset = self.labels["1"] - 1
        self.soviet = self.book["id"] == "berlin-soviet"
        self.outline()
        self.turned = defaultdict(list)             # captions printed up the side of the page
        raw = {p: self.glyphs(p) for p in range(self.toc[0]["from"], n + 1)}
        self.measure(raw)
        self.rows, self.pics = {}, defaultdict(list)
        for p, lines in raw.items(): self.rows[p] = group([l for l in lines if not self.running(l)], self.edge(p, lines), p) if p < self.index else []
        self.learn([r.text.replace("\xad", "") for rows in self.rows.values() for r in rows])
        for p in list(self.rows): self.lift_pictures(p); self.lift_notes(p)
        for c, end in zip(self.toc, [c["from"] for c in self.toc[1:]] + [n + 1]):
            if c["title"] == "Index": self.read_index(c, raw, end)
            else: self.read(c, [r for p in range(c["from"], end) for r in self.rows[p]], end)
        if not self.cover(): self.doc[0].get_pixmap(matrix=pymupdf.Matrix(1.4, 1.4)).save(self.out / "fig/cover.png")
        return self.finish()

    def cover(self):
        jpg = Path(self.src).with_suffix(".jpg")
        if not jpg.exists(): return False
        pix = pymupdf.Pixmap(str(jpg))
        while pix.width > 900: pix.shrink(1)
        pix.save(self.out / "fig/cover.png")
        return True

    def outline(self):
        toc = [(lv, re.sub(r"\s+", " ", t).strip(), p) for lv, t, p in self.doc.get_toc()]
        self.toc, part = [], None
        for i, (lv, t, p) in enumerate(toc):
            if lv == 1: part = None
            if i + 1 < len(toc) and toc[i + 1][0] > lv: part = titled(t); continue
            if SKIP.match(t): continue
            by, label = None, ""
            if m := re.match(r"(Foreword|Introduction|Afterword|Preface) by (.+)", t): t, by = m[1], m[2]
            if m := re.match(r"(\d+)\.? (.+)", t): label, t = f"Chapter {m[1]}", m[2]
            if self.soviet: t = re.sub(r", (December )?\d{4}$", "", t)
            if part == "Karl Marx" or part and part.startswith("Against"): part = "Main text"
            front = not self.doc[p - 1].get_label().isdigit()
            self.toc.append({"title": titled(t) if t.isupper() else t, "from": p, "by": by, "label": label,
                             "part": None if front else "Back matter" if BACK.match(t) else part if part and part != "Main text" else "Appendix" if t.startswith("Appendix to") else "Chapters" if label else "Essays"})
        self.index = next(c["from"] for c in self.toc if c["title"] == "Index")

    def glyphs(self, p):
        out = []
        for b in self.doc[p - 1].get_text("rawdict", flags=pymupdf.TEXT_PRESERVE_WHITESPACE)["blocks"]:
            for l in b.get("lines", []):
                if l["dir"][0] < .9: self.turned[p].append((l["bbox"][0], "".join(ch["c"] for s in l["spans"] for ch in s["chars"]))); continue
                gl, greek = [], False
                for s in l["spans"]:
                    for ch in s["chars"]:
                        c = LIGATURES.get(ch["c"], ch["c"])
                        if "MathematicalPi" in s["font"]: c = "′"
                        if "GreekSF" in s["font"]:
                            if greek: continue
                            c, greek = GREEK, True
                        elif greek and s["size"] < 8.5 and c in "’‘ .\xa0" and not any(g["c"] == "A" for g in gl): continue
                        if c in "\u200b\ufeff" or ord(c[0]) < 32 and c not in "\t\n": continue
                        if greek and c == GREEK:
                            while gl and gl[-1]["c"] in "‘ ": gl.pop()
                        gl.append({"c": " " if c in "\t\n\u2002\u2003\u2009\u200a\u2005\u2006\u2007\u2008" else c, "x0": ch["bbox"][0], "x1": ch["bbox"][2], "y": ch["origin"][1], "z": s["size"], "f": s["font"]})
                while gl and not gl[0]["c"].strip(): gl.pop(0)
                while gl and not gl[-1]["c"].strip(): gl.pop()
                if gl: out.append(gl)
        return out

    def running(self, gl):
        """Running heads and page numbers."""
        t, y = "".join(g["c"] for g in gl).strip(), gl[0]["y"]
        if self.soviet: return y < 62 or y > 575 and re.fullmatch(r"\d+|" + ROMAN, t)
        return y < self.head + 3

    def measure(self, raw):
        self.head = 0 if self.soviet else Counter(round(gl[0]["y"]) for ls in raw.values() for gl in ls if any(g["c"] == "•" for g in gl) and gl[0]["y"] < 100).most_common(1)[0][0] + 1
        size, left, right = Counter(), [Counter(), Counter()], [Counter(), Counter()]
        for p, ls in raw.items():
            for gl in ls:
                z = round(gl[len(gl) // 2]["z"], 1); size[z] += 1
                if near(z, 11, .3): left[p % 2][round(gl[0]["x0"], 1)] += 1; right[p % 2][round(gl[-1]["x1"])] += 1
        self.body = size.most_common(1)[0][0]
        self.left = [c.most_common(1)[0][0] for c in left]
        self.width = right[0].most_common(1)[0][0] - self.left[0]
        self.lead = 16 if self.book["id"] == "berlin-hedgehog" else 14
        self.fine = 9.1

    def edge(self, p, lines):
        """The left edge of the text, which strays a little on some pages."""
        at = Counter(round(gl[0]["x0"], 1) for gl in lines if near(gl[len(gl) // 2]["z"], self.body, .3)).most_common(1)
        if self.soviet and p >= 214 and not (at and at[0][1] > 7): at = sorted((x, n) for x, n in Counter(round(gl[0]["x0"], 1) for gl in lines).items() if n > 3)
        return at[0][0] if at and at[0][1] > (3 if self.soviet else 7) and near(at[0][0], self.left[p % 2], 20) else self.left[p % 2]

    def lift_pictures(self, p):
        page = self.doc[p - 1]
        for k, m in enumerate(page.get_image_info(), 1):
            box = pymupdf.Rect(m["bbox"]) & page.rect
            if box.width < 40 or box.height < 40: continue
            name = f"p{p}-{k}.png"
            side = self.turned.pop(p, [])
            page.get_pixmap(matrix=pymupdf.Matrix(2.6, 2.6).prerotate(90 if side else 0), clip=box).save(self.out / "fig" / name)
            cap, last = [], box.y1
            for r in [r for r in self.rows[p] if r.y > box.y1 - 2]:
                if r.y - last > (34 if not cap else 15) or r.size > 10.1 or r.g[0][1] == ("sup",): break
                cap.append(r); last = r.y
            over = [r for r in self.rows[p] if box.y0 + 4 < r.y < box.y1 - 2 and len(r.text) > 20 and not any(r is c for c in cap)]
            cap = over + cap
            self.rows[p] = [r for r in self.rows[p] if not any(r is c for c in cap) and not (box.y0 + 4 < r.y < box.y1 - 4)]
            words = []
            for r in cap: words = self.join(words, r)
            if side: words = [(c, ()) for c in re.sub(r"\s+", " ", " ".join(t for _, t in sorted(side))).strip()]; box = pymupdf.Rect(0, 0, box.height, box.width)
            self.pics[p].append(({"t": "fig", "page": p, "src": name, "w": round(box.width), "h": round(box.height), "alt": re.sub(r"\d$", "", text_of(words)) or "Picture", "ex": False, "photo": 1, "pages": [p]}, words))

    def lift_notes(self, p):
        """Take the footnotes off the bottom of a page."""
        rows, i = self.rows[p], len(self.rows[p])
        while i and rows[i - 1].size <= min(self.fine, rows[-1].size + .3): i -= 1
        def opens(r): return r.g[0][1] == ("sup",) and r.g[0][0].isdigit()
        # Small print above the first number is the end of a note from the page before, or a list that belongs to the text
        last = self.open_note if getattr(self, "open_page", 0) == p - 1 else None
        if i < len(rows) and not last and i and rows[i].x0 < 1.5: last = self.notes[(p, "")] = {"c": []}      # a note with no number
        if i < len(rows) and not opens(rows[i]) and not (last and i and rows[i].x0 < 3): i = next((j for j in range(i, len(rows)) if opens(rows[j])), len(rows))
        for r in rows[i:]:
            cur, prev = [], None
            for c, m, a, b in r.g:
                if m == ("sup",) and c.isdigit() and (prev is None or a - prev > 5 or prev_sup):
                    if prev is not None and prev_sup and not text_of(cur).strip():       # the second digit of a number
                        self.notes.pop((p, num))
                        if held: self.notes[(p, num)] = held
                        num += c
                    else:
                        if last and cur: last["c"] = self.join(last["c"], Line(self.trim(cur)))
                        num, cur = c, []
                    held = self.notes.get((p, num)); last = self.notes[(p, num)] = {"c": []}
                    prev, prev_sup = b, True
                    continue
                cur.append((c, m))
                if c.strip(): prev, prev_sup = b, False
            cur = self.trim(cur)
            if cur:
                if not last: self.problems.append(("small text", p, r.text[:60])); continue
                last["c"] = self.join(last["c"], Line(cur)) if last["c"] else cur
        if i < len(rows): self.open_note, self.open_page = last, p
        self.rows[p] = rows[:i]

    @staticmethod
    def trim(chars):
        while chars and chars[0][0] in " \xa0": chars = chars[1:]
        while chars and chars[-1][0] == " ": chars = chars[:-1]
        return chars

    def kind(self, r):
        middle = near((r.x0 + r.x1) / 2, self.width / 2, 9)
        if r.size > self.body + .8 and middle and not r.bold: return "head"
        if self.soviet and near(r.size, 11, .05) and middle and r.x0 > 40 and (r.italic or "sc" in r.chars[-1][1] or re.fullmatch(r"[\d–]+", r.text)): return "head"
        return "quote" if r.size < self.body - .4 else "body"

    def read(self, c, rows, end):
        first, refs = c["from"], c["title"] == "References"
        alone = Counter(r.page for r in rows)       # a page with only the book's name on it
        rows = [r for r in rows if not (alone[r.page] == 1 and flat(r.text) in flat(self.book["title"]))]
        # The title, and the name or date under it
        titles = [r for r in rows if r.page == first and (r.size > 13.5 or r.size > 11.5 and (r.text.isdigit() or flat(r.text) in flat(c["title"]) and len(flat(r.text)) > 3))]
        rows = [r for r in rows if not any(r is t for t in titles)]
        if titles and titles[0].text.startswith("Note to the"): c["title"] = titles[0].text        # the outline has "Preface"
        if len(rows) > 2 and rows[0].page == first and near(rows[0].size, 12, .5) and not rows[0].italic and rows[1].italic and rows[1].size < 11.6 and rows[1].x0 > 60 and c["part"] is None:
            c["title"] += ": " + titled(rows.pop(0).text)
        by = []
        if c["by"] and rows and flat(rows[0].text) == flat(c["by"]): rows.pop(0)
        while rows and rows[0].page == first and (rows[0].size < 11.2 and rows[0].italic and rows[0].x0 > 25 and near((rows[0].x0 + rows[0].x1) / 2, self.width / 2, 12) or rows[0].size > 11.2 and rows[0].italic and (self.soviet or rows[0].text.startswith("For "))) and not any("sup" in m for _, m in rows[0].chars): by.append(rows.pop(0).text)
        self.chapter(c["title"], first, c["part"], c["by"] or " ".join(by) or None, c["label"])
        heads = [r for r in rows if self.kind(r) == "head" and not r.italic]
        numbered = any(NUMERAL.match(r.text) for r in heads)
        split = not numbered and len(heads) > 1 and end - first > 8 and not refs
        waiting, i = [], 0

        def flush():
            for fig, words in waiting:
                self.put_figure(fig, words)
            waiting.clear()
        seen = set()
        def see(p):
            for q in range(first, p + 1):
                if q not in seen: seen.add(q); waiting.extend(self.pics.get(q, ()))
        while i < len(rows):
            r, k = rows[i], self.kind(rows[i])
            if refs and r.page > first and r.size > 11.5 and r.italic and r.text.startswith(("Page", "Reference")): i += 1; continue
            if k == "head":
                see(r.page - 1 if r.page > first else first); flush()
                run = [r]; i += 1
                while i < len(rows) and self.kind(rows[i]) == "head" and rows[i].page == r.page and rows[i].italic == r.italic and rows[i].y - run[-1].y < 17 and not NUMERAL.match(run[-1].text): run.append(rows[i]); i += 1
                chars = []
                for x in run: chars = self.join(chars, x)
                calls = self.calls(run); text = titled(text_of([(a, m) for a, m in chars if "sup" not in m and a != "\xad"]))
                if text == "*": self.put("p", [(a, ()) for a in "* * *"], r.page); continue
                if NUMERAL.match(text):
                    text = text.replace("Ι", "I").upper()
                    if i < len(rows) and self.kind(rows[i]) == "head" and not rows[i].italic and rows[i].page == r.page:
                        more = []
                        while i < len(rows) and self.kind(rows[i]) == "head" and not rows[i].italic: more.append(rows[i].text); i += 1
                        text = f"{text}. {titled(' '.join(more))}"
                    self.open(text, r.page)
                elif not r.italic and (split or numbered and re.match("Appendix|Postscript", text)): self.open(text, r.page)
                else: self.put("h3" if r.italic and not self.soviet else "h2", [(a, ()) for a in text], r.page)
                for key in calls:
                    if key in self.notes: self.note(self.chapters[-1]["sections"][-1]["blocks"], key)
                continue
            j = i
            while j < len(rows) and self.kind(rows[j]) == k: j += 1
            block = rows[i:j]
            opening = k == "quote" and block[-1].page == first and min(x.x0 for x in block) > 7 and not (i and any(self.kind(x) == "body" for x in rows[:i]))
            if opening: self.epigraph(block, plain=i == 0 or NUMERAL.match(rows[j].text if j < len(rows) else "") is not None)
            else: self.paragraphs(block, k, refs, see, flush)
            i = j
        see(end - 1); flush()

    def put_figure(self, fig, words):
        self.chapters[-1]["sections"][-1]["blocks"].append(fig)
        if words: self.put("cap", words, fig["page"], [(fig["page"], n) for n in re.findall(r"\d+", "".join(c if m == ("sup",) else " " for c, m in words))])

    @staticmethod
    def calls(rows):
        return [(r.page, n) for r in rows for n in re.findall(r"\d+", "".join(c if m == ("sup",) else " " for c, m in r.chars))]

    def epigraph(self, rows, plain):
        """Quotations between a title and the text, each with its author under it."""
        sets = [[rows[0]]]
        for a, b in zip(rows, rows[1:]):
            if b.page != a.page or b.y - a.y > self.lead * 1.5: sets.append([])
            sets[-1].append(b)
        out, late = [], []
        for s in sets:
            by = s[-1] if len(s) > 1 and (near((s[-1].x0 + s[-1].x1) / 2, self.width / 2, 12) or s[-1].y - s[-2].y > self.lead * 1.15 or s[-1].x0 > s[0].x0 + 15) and s[-1].text[0].isupper() else None
            said = s[:-1] if by else s
            q = []
            verse = sum(r.text.lstrip("‘[“")[:1].isupper() for r in said) > .7 * len(said) and len(said) > 1
            for r in said: q = q + [("\n", ())] + r.chars if verse and q else self.join(q, r)
            if by is None and len(said) > 4: self.paragraphs(said, "quote", False, lambda p: None, lambda: None); continue
            if plain: out.append({"q": q, "by": by.chars if by else []}); late += self.calls(s)
            else:
                lines = [[]]
                for ch in q:
                    if ch[0] == "\n": lines.append([])
                    else: lines[-1].append(ch)
                for l in lines: self.put("p", l, s[0].page, **{"in": 1})
                if by: self.put("attrib", by.chars, by.page)
                blocks = self.chapters[-1]["sections"][-1]["blocks"]
                for key in self.calls(s):
                    if key in self.notes: self.note(blocks, key)
        if out:
            self.chapters[-1]["epigraph"] = [{"q": squash([c for c in e["q"] if c[0] != "\xad"]), "by": squash(e["by"])} for e in out]
            self.late = [k for k in late if k in self.notes]
            for key in self.late: self.note(self.chapters[-1]["sections"][-1]["blocks"], key)

    def paragraphs(self, rows, k, refs, see, flush):
        """Cut a run of lines of one size into paragraphs."""
        edge = min(r.x0 for r in rows) if k == "quote" else 0
        inset = 1 if k == "quote" and edge > 7 else 0
        limit = self.width - (edge if k == "quote" else 0)
        paras, prev = [], None
        small = k == "quote" and rows[0].size < 9.5          # a list whose entries hang
        for r in rows:
            x = r.x0 - edge
            tail = r.x0 > self.width * .36 and near(r.x1, self.width, 7)
            if refs and k == "body":
                # A page number in the margin, the words quoted in bold, then their source
                lead = re.match(r"(\d+|" + ROMAN + r") +(?=\S)", r.text) if r.x0 < 6 and (r.bold or r.widest_gap() > 14) else None
                new = prev is None or bool(lead) or r.bold != prev.bold or (r.page == prev.page and r.y - prev.y > self.lead * 1.3) or 9 < x < 15 and not prev.x0 > 20
            else:
                lead = None
                listed = bool(paras and paras[-1].get("item"))
                item = re.match(r"(\d{1,2}\.|\((?:[a-z]|[ivx]+)\)) +\S", r.text) if k == "body" and x < (6 if r.text[0] != "(" else 17) else None
                if not (listed or prev is None or r.page == prev.page and r.y - prev.y > self.lead * 1.3 or prev.x1 < limit - 30): item = None
                r.tail, r.set, r.new = tail, False, True
                if item: paras.append({"rows": [r], "lead": None, "tail": False, "item": item[1], "gap": True}); prev = r; continue
                if listed and x > 6 and not tail and (r.page != prev.page or r.y - prev.y < self.lead * 1.3): paras[-1]["rows"].append(r); prev = r; continue
                if small:
                    if x > 5 and paras: paras[-1]["rows"].append(r)
                    else: paras.append({"rows": [r], "lead": None, "tail": False, "hang": 1})
                    prev = r; continue
                new = prev is None or tail or prev.tail or x > 6 and not (prev.x0 - edge > 6 and near(prev.x0, r.x0, 1.5) and prev.set) \
                    or r.page == prev.page and r.y - prev.y > (13 if self.soviet and k == "quote" else self.lead) * 1.3 \
                    or k == "body" and r.page == prev.page and prev.x1 < limit - 40 \
                    or k == "body" and r.page != prev.page and prev.x1 < limit - 40 \
                    or r.page != prev.page and prev.x1 < limit - 25 and re.search(r"[.?!’)\]]\d*$", prev.text) is not None
            r.tail = tail
            # A whole paragraph set in from the edge, such as an item in a list
            r.set = x > 6 and prev is not None and near(prev.x0, r.x0, 1.5) and prev.page == r.page and prev.x1 > limit - 6 and prev.new
            if r.set and not tail and not prev.tail: new = False
            r.new = new
            if new: paras.append({"rows": [r], "lead": lead, "tail": tail, "gap": prev is None or r.page != prev.page or r.y - prev.y > self.lead * 1.3})
            else: paras[-1]["rows"].append(r)
            prev = r
        for p in paras:
            rs = p["rows"]
            see(rs[0].page - 1); flush()
            full = sum(r.x1 > limit - 8 for r in rs[:-1])
            verse = not p["tail"] and len(rs) > 1 and full < .4 * (len(rs) - 1) and sum(r.text.lstrip("‘[“(…. ")[:1].isupper() for r in rs) > .65 * len(rs)
            more = {"in": inset} if inset else {}
            if p["tail"]:
                t = rs[0].chars
                if rs[0].text.lower() == rs[0].text and len(rs[0].text) < 24: t = [(c.upper() if len(rs[0].text) < 7 or not a or a[0] == " " else c, m) for (c, m), a in zip(t, [None, *t])]
                self.put("attrib", t, rs[0].page, self.calls(rs)); continue
            if verse and not refs:
                for n, r in enumerate(rs): self.put("p", r.chars, r.page, self.calls([r]) if n == len(rs) - 1 else [], **more, **({"ln": 1} if n else {}))
                for r in rs[:-1]:
                    for key in self.calls([r]):
                        if key in self.notes and not self.notes[key].get("used"): self.note(self.chapters[-1]["sections"][-1]["blocks"], key)
                continue
            chars = []
            for r in rs: chars = self.join(chars, r)
            words = [m for c, m in chars if c.isalpha() and "sup" not in m]
            if k == "body" and not refs and len(rs) == 1 and p.get("gap") and rs[0].x0 < 6 and rs[0].x1 < limit - 20 and words and all("i" in m for m in words) and len(rs[0].text) < 80:
                self.put("h3", [(c, m if "sup" in m else ()) for c, m in chars], rs[0].page, self.calls(rs)); continue
            if p.get("item"): more["mk"] = p["item"]; chars = self.trim(chars[len(more["mk"]):])
            if p.get("hang"): more["hang"] = 1
            if m := re.match(r"(ib|fb|sl|bw|mi|rj|bm|hh)[ \u2003]+(?=[A-Z‘\[…])", text_of(chars[:6])): chars[:len(m[1])] = [(c.upper(), ("b",)) for c in m[1]]
            if p["lead"]: more["ref"] = 1
            see(rs[-1].page - 1)
            self.put("p", chars, rs[0].page, self.calls(rs), pages=[r.page for r in rs], **more)

    def read_index(self, c, raw, end):
        self.chapter("Index", c["from"], c["part"])
        paras = []
        for p in range(c["from"], end):
            left = self.left[p % 2]; middle = left + self.width / 2 - 4
            lines = [l for l in raw[p] if not self.running(l) and l[0]["z"] < 12.5 and "".join(g["c"] for g in l).strip().lower() != "index"]
            if p > c["from"] and any(l[0]["z"] > 12.5 and not self.running(l) for l in raw[p]): break        # the publisher's list of other lectures
            wide = [l for l in lines if l[0]["x0"] < middle - 6 and l[-1]["x1"] > middle + 12]
            floor = max((l[0]["y"] for l in wide), default=0) + (12 if wide else 0)
            top = [l for l in lines if l[0]["y"] < floor or l[0]["z"] > 9.5]
            if top:
                rows = group(top, left, p)
                if len(rows) == 1 or not wide: self.chapters[-1]["by"] = rows[0].text; rows = rows[1:]
                elif near(rows[0].size, 10, .1): self.chapters[-1]["by"] = rows.pop(0).text
                chars = []
                for r in rows: chars = self.join(chars, r)
                if chars: self.put("p", chars, p)
            for side in (0, 1):
                col = [l for l in lines if not any(l is t for t in top) and (l[0]["x0"] >= middle) == bool(side)]
                if not col: continue
                rows = group(col, left, p); edge = min(r.x0 for r in rows)
                for r in rows:
                    if r.x0 - edge > 4 and paras: paras[-1][0] = self.join(paras[-1][0], r)
                    else: paras.append([r.chars, p])
        for chars, p in paras: self.put("p", chars, p, hang=1)



class Pages(HTMLParser):
    """The paragraphs of one file of an EPUB: class, characters, and where printed pages begin."""
    def __init__(self):
        super().__init__(); self.small = False; self.out, self.on, self.marks, self.page = [], None, [], None
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "p": self.on = {"k": a.get("class", ""), "c": [], "page": None, "pages": set(), "calls": []}; self.out.append(self.on)
        if (a.get("id") or "").startswith("page_"):
            self.page = a["id"][5:]
            if self.on is not None: self.on["pages"].add(self.page)
        if self.on is not None and self.on["page"] is None: self.on["page"] = self.page
        if tag == "br" and self.on is not None: self.on["c"].append(("\n", ()))
        if tag in ("i", "em"): self.marks.append("i")
        if tag == "sup": self.marks.append("sup")
        if tag == "small": self.small = True
        if tag == "a" and (a.get("href") or "").startswith("#fn") and self.on is not None: self.on["calls"].append((self.page, a["href"][1:]))
        if tag == "a" and self.on is not None and (a.get("id") or "").startswith("fn"): self.on["id"] = a["id"]
        if tag == "img" and self.on is not None: self.on["img"] = a["src"]
    def handle_endtag(self, tag):
        if tag in ("i", "em") and "i" in self.marks: self.marks.remove("i")
        if tag == "sup" and "sup" in self.marks: self.marks.remove("sup")
        if tag == "small": self.small = False
        if tag == "p": self.on = None
    def handle_data(self, data):
        if self.on is None: return
        if self.small and (len(self.on["c"]) < 60 or self.on["k"] in ("cn", "cnn", "fmh")): data = data.lower()        # small capitals
        for c in data:
            c = LIGATURES.get(c, c)
            if c in "\u200b\ufeff": continue
            c = " " if c.isspace() else c
            if c == " " and (not self.on["c"] or self.on["c"][-1][0] == " "): continue
            self.on["c"].append((c, tuple(dict.fromkeys(self.marks))))
            if c.strip(): self.on["pages"].add(self.page)


class Epub(Shelf):
    FILES = ["forward", "editor", "note", *(f"ch{i}" for i in range(1, 10)), "app", "index"]

    def run(self):
        z = zipfile.ZipFile(self.src)
        parts = {}
        for f in self.FILES:
            h = Pages(); h.feed(z.read(f"OEBPS/{f}.xhtml").decode()); h.close(); parts[f] = h.out
        self.offset = 40
        def number(p): return 0 if p is None else int(p) + 40 if p.isdigit() else roman(p)
        for f, ps in parts.items():
            for p in ps:
                p["n"] = number(p["page"]); p["pp"] = {number(x) for x in p["pages"] if x}
        self.labels = {x: number(x) for ps in parts.values() for p in ps for x in p["pages"] if x}
        for f, ps in parts.items(): self.file(f, ps)
        (self.out / "fig/cover.png").write_bytes(pymupdf.Pixmap(z.read("OEBPS/images/cover.jpg")).tobytes("png"))
        return self.finish()

    def file(self, f, ps):
        # Notes are at the end of the file. Each keeps the page its number is on.
        called = {}
        for p in ps:
            if p["k"] != "fnt":
                for page, to in p["calls"]: called[to] = page
        names = {}
        for p in ps:
            if p["k"] != "fnt": continue
            if "id" not in p:
                if names: last["c"] += [(" ", ()), *p["c"]]
                continue
            text = text_of(p["c"]); num = re.match(r"\d+", text)[0]
            page = called.get(p["id"]); key = (self.labels.get(page, 0), num)
            while key in self.notes: key = (key[0], key[1] + "′")
            last = self.notes[key] = {"c": Pdf.trim(p["c"][len(num):])}; names[p["id"]] = key
        heads = [p for p in ps if p["k"] in ("cn", "cnn", "fmh")]
        front = f in ("forward", "editor", "note")
        part = None if front else "Back matter" if f == "index" else "Appendix" if f == "app" else "Essays"
        title = []; begun = False; quote = None
        for p in ps:
            k, chars, calls = p["k"], Pdf.trim(p["c"]), [names[t] for _, t in p["calls"] if t in names]
            text = text_of([c for c in chars if c[1] != ("sup",)]).replace("\n", " ").strip()
            if k == "fnt" or not text: continue
            if k in ("cn", "cnn", "fmh"):
                if begun and k != "fmh" or begun and f == "app": begun = False; title = []
                if text.upper().startswith("APPENDIX TO THE SECOND"): continue
                title.append(titled(text)); self.at = p["n"]; continue
            if not begun:
                begun = True; name = title[0] + "".join((", " if ":" in title[0] else ": ") + t for t in title[1:]); self.chapter(name, self.at or p["n"], part); quote = None
            c = self.chapters[-1]
            if k in ("h-1", "fmhau", "editor", "fm-edit") and not c["by"] and not calls and len(text) < 40: c["by"] = text; continue
            if k in ("chext", "chextc", "exthang") and not c["sections"][-1]["blocks"] or k in ("chext", "chextc") or k in ("h-1", "fmhau", "editor") and not c["sections"][-1]["blocks"]:
                c["epigraph"] = c["epigraph"] or []
                if c["epigraph"] and not c["epigraph"][-1]["by"]: c["epigraph"][-1]["by"] = squash(chars)
                else: c["epigraph"].append({"q": squash(chars), "by": []})
                e = c["epigraph"][-1]
                if k == "fmhau" and "\n" in text_of(chars): i = text_of(chars).index("\n"); e["q"], e["by"] = squash(chars[:i]), squash(chars[i + 1:])
                quote = [*(quote or []), *calls]; continue
            if k == "h1" and NUMERAL.match(text): self.open(text, p["n"])
            elif k in ("h1", "h2", "h3", "h4"): self.put("h2" if k in ("h1", "h2") else "h3", [(ch, ()) for ch in titled(text)], p["n"], calls)
            elif k.startswith("index"): self.put("p", chars, p["n"], hang=1)
            elif k == "right":
                for l in text.split("  ") if "\n" not in text_of(chars) else text_of(chars).split("\n"): self.put("attrib", [(ch, ()) for ch in l.strip()], p["n"])
            else:
                lines = [[]]
                for ch in chars:
                    if ch[0] == "\n": lines.append([])
                    else: lines[-1].append(ch)
                inset = {"in": 1} if k in ("ext", "ext-ind", "exthang", "sindent", "sindents", "snoindents") else {}
                for i, l in enumerate(lines): self.put("p", Pdf.trim(l), p["n"], calls if i == len(lines) - 1 else [], pages=p["pp"], **inset, **({"ln": 1} if i else {}))
            if quote:
                for key in quote: self.note(c["sections"][-1]["blocks"], key)
                quote = None


def roman(s):
    v = [{"i": 1, "v": 5, "x": 10, "l": 50}[c] for c in s]
    return sum(-a if a < b else a for a, b in zip(v, v[1:] + [0]))


def find(folder):
    """The file to read for each book: the EPUB of the one that has it, otherwise the PDF."""
    out = {}
    for f in sorted(Path(folder).rglob("*")):
        key = next((k for k in BOOKS if k in f.name), None)
        if key and f.suffix.lower() == (".epub" if key == "Crooked Timber" else ".pdf"): out[key] = f
    return out


def convert(job):
    key, src, shelf = job
    return (Epub if key == "Crooked Timber" else Pdf)(str(src), shelf, *BOOKS[key]).run()


def run(folder, shelf):
    jobs = [(k, f, str(shelf)) for k, f in find(folder).items()]
    with ProcessPoolExecutor(4) as pool: return list(pool.map(convert, jobs))
