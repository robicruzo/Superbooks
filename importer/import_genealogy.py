"""Friedrich Nietzsche, On the Genealogy of Morality, from the PDF of Cambridge's revised edition.

The footnotes open from their numbers and are listed under their section. The Greek, set in a font with codes of its
own, is written out below, with the accents and the kappas that the page has wrong. Volume and book numbers printed as
old-style figures ("11, 26") are Roman numerals here.
"""
import re
from pathlib import Path
import pymupdf
from common import LIGATURES, Joiner
from import_dostoyevsky import text_of, trim
from import_econbooks import Book, plain

GREEK = {"e0sqlov": "ἐσθλός", "xaxo/v": "κακός", "deilo/v": "δειλός", "a0gaqo/v": "ἀγαθός", "me/lav": "μέλας", "tou/tw| ni/xa": "τούτῳ νίκα", "dei/laiov": "δείλαιος", "ponhro/v": "πονηρός", "moxqhro/v": "μοχθηρός",
         "oi+zurov": "ὀϊζυρός", "a1nolbov": "ἄνολβος", "tlh/mwn": "τλήμων", "duvtuxe~in": "δυστυχεῖν", "cumfora/": "ξυμφορά", "en’ pra/ttein": "εὖ πράττειν", "gennaˆiov": "γενναῖος", "r9aqnmi/a": "ῥαθυμία", "ei0v": "εἰς", "9(e(auto/n": "ἑαυτόν", "xa/sm’ o0do0ntwn": "χάσμ’ ὀδόντων"}
SLIPS = {"Fin-gal": "Fingal", "Day-break": "Daybreak", "clap-trap": "claptrap", "wide-spread": "widespread"}      # hyphens left from an older setting
ROMAN = {"1": "I", "11": "II"}
ESSAYS = [(43, "Preface", ""), (50, "‘Good and Evil’, ‘Good and Bad’", "First essay"), (75, "‘Guilt’, ‘bad conscience’ and related matters", "Second essay"), (108, "What do ascetic ideals mean?", "Third essay")]
MORE = [(163, "Human, All Too Human"), (173, "Daybreak"), (185, "Beyond Good and Evil"), (198, "The Gay Science"), (204, "‘The Greek State’ (1871/2)"), (214, "‘Homer’s Contest’")]


def spaced(line):
    """A line's pieces, with the spaces that some lines leave out put back where there is a gap between letters."""
    out, end = [], None
    for s in line["spans"]:
        t = ""
        for ch in s["chars"]:
            x0, x1 = ch["bbox"][0], ch["bbox"][2]
            if end is not None and x0 - end > s["size"] * .085 and ch["c"] != " " and (t[-1:] or out and out[-1]["text"][-1:]) not in (" ", ""): t += " "
            t += ch["c"]; end = x1
        out.append({**s, "text": t})
    return out


class Row:
    def __init__(self, spans, page):
        main = max(spans, key=lambda s: len(s["text"].strip()) * (s["size"] > 7 or 0.1)); self.page, self.x, self.y, self.end = page, spans[0]["bbox"][0], main["origin"][1], spans[-1]["bbox"][2]
        self.size = round(main["size"], 1); self.font = main["font"]; self.calls = []; c = []; self.sign = ""
        for s in spans:
            if s["size"] < 5.5 and s["text"].strip().isdigit(): self.sign += s["text"].strip()
            elif s["text"].strip(): break
        for s in spans:
            small = s["size"] < main["size"] * .72 and re.fullmatch(r"\s*\d+\s*", s["text"]) and main["size"] > 7
            marks = ("sup", f"@fn#{page}-{s['text'].strip()}") if small else ("i",) if "Italic" in s["font"] else ("b",) if "Bold" in s["font"] else ()
            if small: self.calls.append(s["text"].strip())
            c += [(ch, marks) for g in s["text"] for ch in LIGATURES.get(g, g) if not (small and ch == " ")]
        out = []
        for i, (ch, ms) in enumerate(c):
            if ch in "‒": ch = "–"
            if ch == " " and out and out[-1][0] == " ": continue
            if ch in ",.;:)’" and out and out[-1][0] == " " and len(out) > 1 and out[-2][0] not in "–—. " and ch != "’" and "SPI" not in self.font and not (ch == "." and text_of(c[i:i + 3]) == ". ."): out.pop()
            out.append((ch, ms))
        c = trim(out); t = text_of(c)
        for a, b in (GREEK | SLIPS).items():
            while a in t:
                i = t.index(a); c[i:i + len(a)] = plain(b); t = text_of(c)
        for a, b in (("bc", "BC"), ("bc)", "BC)"), ("ad155", "AD 155")):
            if m := re.search(rf"(?<![\w]){re.escape(a)}(?![\w])", t): c[m.start():m.end()] = plain(b); t = text_of(c)
        self.chars, self.text = c, t


class Genealogy(Book, Joiner):
    id, title, author = "nietzsche-genealogy", "On the Genealogy of Morality", "Friedrich Nietzsche"
    edition, shelf = "Edited by Keith Ansell-Pearson, translated by Carol Diethe. Revised student edition, Cambridge University Press, 2007", "Friedrich Nietzsche"
    offset, begins, chapterlinks = 40, "Preface", False

    def cover(self):
        doc = pymupdf.open(self.src); doc[0].get_pixmap(dpi=200).save(self.out / "fig/cover.png")

    def rows(self, n):
        """The lines of a page: its text, and its notes."""
        lines = {}
        for b in self.doc[n].get_text("rawdict")["blocks"]:
            for l in b.get("lines", []):
                s = [s for s in spaced(l) if s["text"].strip() or s["text"] == " "]
                if any(x["text"].strip() for x in s): lines.setdefault(len(lines), s)
        text, notes = [], []
        for s in lines.values():
            r = Row(s, n)
            if r.y < 36 and r.size > 9.6 or r.y > 524: continue     # the running head and the page number
            if text and abs(text[-1].y - r.y) < 2 and r.x > text[-1].end - 3 and self.columns is False: text[-1].chars += [(" ", ())] + r.chars; text[-1].text += " " + r.text; text[-1].end = r.end; text[-1].calls += r.calls; continue
            (notes if r.size < 7.8 and n > 7 and n < 223 else text).append(r)
        return text, notes

    def build(self):
        self.doc = pymupdf.open(self.src); self.columns = False; self.pages = {n: self.rows(n) for n in range(6, 223)}; self.starts = {}
        self.learn([r.text for t, f in self.pages.values() for r in t + f]); self.numbered()
        self.piece(8, 9, "Acknowledgements and a note on the text", "Introductory", extra=1); self.piece(9, 13, "A note on the revised edition", "Introductory", extra=1)
        self.piece(13, 30, "Introduction: on Nietzsche’s critique of morality", "Introductory"); self.chapters[-1]["by"] = "By Keith Ansell-Pearson"; self.years()
        self.list_(33, 37, "Further reading"); self.piece(37, 41, "Biographical synopses", "Introductory", names=True, extra=1)
        ends = [a for a, *_ in ESSAYS[1:]] + [161]
        for (a, title, label), z in zip(ESSAYS, ends): self.piece(a, z, title, "On the Genealogy of Morality: A Polemic", label)
        said = self.pages[161][0]; ends = [a for a, _ in MORE[1:]] + [223]
        for (a, title), z in zip(MORE, ends):
            self.piece(a, z, title, "Supplementary material", before=said if a == 163 else ())
        self.columns = True; self.index(223, 227, "Index of names"); self.index(227, 236, "Index of subjects")

    def numbered(self):
        """The notes at the foot of each page. A note may run on to the next page."""
        self.said = {}; last = None
        for n, (text, notes) in self.pages.items():
            calls = [c for r in text for c in r.calls]
            for r in notes:
                sign = r.sign and next((c for c in sorted(calls, key=len, reverse=True) if r.sign.endswith(c)), None)       # some have a stray digit before them
                if sign and (n, sign) not in self.said: last = self.said[n, sign] = [(ch, tuple(x for x in ms if x[0] != "@" and x != "sup")) for ch, ms in trim(r.chars[len(r.sign):])]
                elif last is not None: r.text and last.__setitem__(slice(None), self.join(last, r))
                else: self.problems.append(("loose note", n, r.text[:50]))
            for c in calls:
                if (n, c) not in self.said: self.problems.append(("no note", n, c, [r.text[:24] for r in notes]))

    def join(self, a, r):
        """"No-more-laughing", broken after its first hyphen, keeps it."""
        return a + r.chars if text_of(a).endswith("no-") and r.text.startswith("more-") else super().join(a, r)

    def at_(self, n): return {"page": n, "ids": []}

    def open_(self, n, title, part, label="", **extra): self.page = n; self.chapter(title, part, label, **extra)

    def piece(self, a, z, title, part, label="", names=False, before=(), **extra):
        self.open_(a, title, part, label, **extra); chars, more, page, last = [], {}, a, None; pages = {a: [*before, *self.pages[a][0]]}
        def flush():
            nonlocal chars, more
            if chars: self.put(self.at_(page), "p", chars, **more)
            chars, more = [], {}
        for n in range(a, z):
            text = pages.get(n, self.pages[n][0])
            for r in text:
                if r.size > 13: continue
                if r.size == 12:
                    flush(); t = r.text
                    if n == a and r.y < 200 and part != "Introductory": continue                                  # the chapter's own title
                    if "SPI" not in r.font and re.match(r"(1|11), \d+$", t): x, _, y = t.partition(","); t = f"{ROMAN[x]},{y}"
                    t = re.sub(r"(?<=Volume )(1|11)\b|(?<=Book )1\b", lambda m: ROMAN[m[0]], t)
                    if label == "Second essay" and not t[0].isdigit(): continue
                    self.section(t, self.at_(n)); last = None; self.starts.setdefault(n, self.chapters[-1]["sections"][-1]["id"]); continue
                fresh = last is None; new = not fresh and last.page != n; gap = 0 if new or fresh else r.y - last.y; quote = r.size == 9.0
                was = last is not None and last.size == 9.0
                if fresh or 5 < r.x - 28 < 14 and r.size > 9.1 or gap > 17 or quote != was or names and "b" in r.chars[0][1] or quote and r.x > 150:
                    flush(); page = n
                    if quote: more["in"] = 1
                    elif gap > 17 and not names and r.x < 32: more["gap"] = 1
                chars = self.join(chars, r) if chars else list(r.chars)
                if n not in self.starts: s = self.chapters[-1]["sections"][-1]; self.starts[n] = f"{s['id']}/{s['id']}.{len(s['blocks']) + 1}"
                last = r
        flush()

    def years(self):
        """The chronology: a year, and what happened in it."""
        self.open_(30, "Chronology", "Introductory", extra=1); rows = []
        for n in range(30, 33):
            for r in self.pages[n][0]:
                if r.size > 13: continue
                m = re.match(r"\d{4}(?:–\d+)?(?=$| )", r.text) if r.x < 40 else None
                if m: rows.append([[(ch, ("b",)) for ch in m[0]], trim(r.chars[m.end():])])
                elif not rows[-1][1]: rows[-1][1] = list(r.chars)
                elif re.match(r"(?:\d+ )?(?:January|February|March|April|May|June|July|August|September|October|November|December|Spring|Summer|Autumn|Winter)[^:]{0,24}: ", r.text): rows[-1][1] += plain(" ") + r.chars
                else: rows[-1][1] = self.join(rows[-1][1], r)
        self.put(self.at_(30), "table", rows=rows)

    def list_(self, a, z, title):
        self.open_(a, title, "Introductory", extra=1); entries = []
        def flush():
            for n, c in entries: self.put(self.at_(n), "p", c, hang=1)
            entries.clear()
        for n in range(a, z):
            for r in self.pages[n][0]:
                if r.size > 13: continue
                if r.size == 12: flush(); self.section(r.text, self.at_(n), extra=1)
                elif r.x < 34 or not entries: entries.append((n, list(r.chars)))
                else: entries[-1] = (entries[-1][0], self.join(entries[-1][1], r))
        flush()

    def index(self, a, z, title):
        self.open_(a, title, "Back matter", extra=1); entries = []
        for n in range(a, z):
            text = [r for r in self.rows(n)[0] if r.size < 9]; text.sort(key=lambda r: (r.x > 160, r.y))
            for side in (False, True):
                col = [r for r in text if (r.x > 160) is side]
                for i, r in enumerate(col):
                    if r.x - (169 if side else 28) < 6: entries.append([n, list(r.chars), i > 0 and r.y - col[i - 1].y > 14 or i == 0])
                    elif entries: entries[-1][1] = self.join(entries[-1][1], r)
        letter = ""
        for n, c, gap in entries:
            t = text_of(c); first = t.lstrip("‘")[0].upper()
            for m in re.finditer(r"(?<![\w])(\d+)(?:[–-](\d+))?(?: ?n ?\d+)?(?!\w)", t):
                whole = m[2] and m[1][:max(0, len(m[1]) - len(m[2]))] + m[2]
                for k, x in ((1, m[1]), (2, whole)):
                    to = x and self.starts.get(int(x) + 40)
                    if to: c[m.start(k):m.end(k)] = [(ch, (*ms, f"to:{to}")) for ch, ms in c[m.start(k):m.end(k)]]
                    elif x and x not in ("184", "192"): self.problems.append(("index", t[:40], x))
            self.put(self.at_(n), "p", c, hang=1, **({"gap": 1} if letter and first != letter else {})); letter = first

    def link(self):
        """Each number in the text gets its note, and the note is listed under that section."""
        for (n, sign), body in self.said.items(): self.note({**self.at_(n), "ids": [f"fn#{n}-{sign}"]}, sign, body, foot=True)
        super().link()
        for c in self.chapters:
            for s in c["sections"]:
                last = s["page"]
                for b in s["blocks"]:
                    if b.get("fn"): b["page"] = last
                    last = b["page"]


def find(path):
    if Path(path).suffix.lower() != ".pdf": return False
    try: doc = pymupdf.open(path); return len(doc) == 243 and "Genealogy of Morality" in (doc.metadata.get("title") or "")
    except Exception: return False
