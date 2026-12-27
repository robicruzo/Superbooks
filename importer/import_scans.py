"""Two books from the Internet Archive's scans: Helen Sword's The Writer's Diet and Joseph L. Graves Jr.'s The Emperor's New Clothes.

The PDFs are pictures of pages. Vision reads them twice (scan.py), and where a word of the first reading is no word, the second
reading or the scan's own text decides. A note's number is read badly or not at all, but it stands above the line, and
the numbers run on, so each is counted. Tables and figures are kept as pictures, without the yellow marker of the copy's last reader.
"""
import json, os, re, statistics
from collections import Counter
from difflib import SequenceMatcher
from multiprocessing import Pool
from pathlib import Path
import pymupdf
from common import Joiner, near, squash
from import_dostoyevsky import text_of, trim
from import_higham import curl, latin, pair, tidy
from import_novels import plain
from import_worlds import World
from scan import DPI, K, gather, scan

pymupdf.TOOLS.mupdf_display_errors(False)
PENS = {"orange": (238, 178, 154), "yellow": (240, 226, 90), "blue": (155, 221, 234), "green": (204, 219, 116), "pink": (240, 205, 212)}
STOPS = ".,;:?!)]"


def looks(job):
    """How heavy each word is printed, and the color it is marked with."""
    import numpy as np
    src, n, keep = job; pix = pymupdf.open(src)[n].get_pixmap(dpi=DPI); page = json.loads((Path(keep) / f"{n}.json").read_text())
    a = np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.stride)[:, :pix.w * 3].reshape(pix.h, pix.w, 3).astype(float); out = []
    for l in page["lines"]:
        for w in l["w"]:
            x0, y0, x1, y1 = (int(v * K) for v in w[1:5]); c = a[max(0, y0):y1, max(0, x0):x1]
            if c.shape[0] < 5 or c.shape[1] < 5: out.append([0, None]); continue
            g = c.mean(axis=2); ink = np.median(g[g >= np.percentile(g, 60)]) - g > 35; edge = np.abs(np.diff(ink.astype(int), axis=1)).sum() / 2
            mid = c[c.shape[0] // 5:-(c.shape[0] // 5)].reshape(-1, 3); m = mid[mid.max(axis=1) > 190]; strong = m[m.max(axis=1) - m.min(axis=1) > 22]
            pen = None
            if len(m) and len(strong) > .3 * len(m): s = np.median(strong, axis=0); pen = min(PENS, key=lambda k: sum((s[i] - PENS[k][i]) ** 2 for i in range(3)))
            out.append([round(float(ink.sum() / max(1, edge)), 1), pen])
    return n, out


class Word:
    def __init__(self, w): self.said, self.x0, self.y0, self.x1, self.y1, self.slant = w; self.t = re.sub(r"([a-z.][.,:])[iạẠỗồ]+(?=[A-Z])", r'\1 "', re.sub(r",(?=[A-Z][a-z])", ", ", re.sub(r"^[ỗạẠ]+(?=[A-Z])|(?<=[a-z])i(?=[A-Z][a-z]+$)", lambda m: ', "' if m[0] == "i" else '"', latin(re.sub("[«»]", '"', self.said).replace("по.", "no.").replace("1Q", "IQ"))))); self.it = 9 < self.slant < 23; self.bold = False; self.pen = None; self.note = False
    @property
    def mid(self): return (self.y0 + self.y1) / 2


class Row:
    def __init__(self, words, left=0):
        self.w = sorted(words, key=lambda w: w.x0); self.x0, self.x1 = self.w[0].x0, max(w.x1 for w in self.w); self.y = statistics.median(w.mid for w in self.w); self.left = left
    @property
    def dx(self): return self.x0 - self.left
    @property
    def chars(self):
        out, was = [], ()
        for i, w in enumerate(self.w):
            m = ("i",) * w.it + ("b",) * w.bold; pen = (f"pen p-{w.pen}",) if w.pen else ()
            if i: out.append((" ", tuple(k for k in m if k in was)))
            out += [(c, m + pen) for c in w.t]; was = m
            if w.note: out.append(("\0", ("?note",)))
        return out
    @property
    def text(self): return text_of(self.chars).replace("\0", "")


class Scan(World, Joiner):
    """A scanned book. `rows(n)` is a page's lines, settled."""
    WEIGH, TOP, FIXES, SAID, PLAIN, NOTES = False, 32, {}, {}, set(), 0
    LEFT = 3                    # how far a line may stand from the margin and still begin there

    def __init__(self, src, shelf):
        self.doc = pymupdf.open(src); self.out = Path(shelf) / self.id; (self.out / "fig").mkdir(parents=True, exist_ok=True)
        self.chapters, self.terms, self.notes, self.used, self.feet, self.problems, self.mended, self.targets, self.log, self.raised = [], {}, {}, set(), [], [], set(), {}, [], []
        self.z = type("Front", (), {"read": lambda _, name: self.front()})(); self.cover = "cover"; self.now = None
        keep = Path(src).parent / self.KEEP; self.raw = scan(src, range(len(self.doc)), keep)
        if self.WEIGH:
            with Pool(min(6, os.cpu_count() or 4)) as pool: self.look = dict(pool.map(looks, [(str(src), n, str(keep)) for n in self.WEIGH]))
        self.learn([l["t"] for p in self.raw.values() for l in p["lines"]])
        self.count = Counter(w for p in self.raw.values() for k in ("again", "old") for o in p[k] for w in re.findall(r"[a-z]+", o[0].lower()))

    def front(self): return self.doc[0].get_pixmap(dpi=200).tobytes("png")

    def word(self, t):
        """Whether the letters of `t` make a word."""
        ws = re.findall(r"[a-z]+", t.lower().replace("'s", "").replace("’s", ""))
        return bool(ws) and all(w in self.dict or self.vocab[w] > 2 or any(w[:-len(e)] + r in self.dict for e, r in (("est", ""), ("est", "e"), ("iest", "y"), ("ied", "y"), ("ier", "y"), ("s", ""), ("es", ""), ("ies", "y"), ("ed", ""), ("ed", "e"), ("ing", ""), ("ing", "e"), ("er", ""), ("ers", "")) if w.endswith(e)) or re.search(r"([bdglmnprt])\1(ed|ing|est|er)$", w) and re.sub(r"(.)\1(ed|ing|est|er)$", r"\1", w) in self.dict for w in ws)

    def beside(self, page, w):
        return ["".join(o[0] for o in sorted((o for o in page[k] if w.x0 - 1 < (o[1] + o[3]) / 2 < w.x1 + 1 and near((o[2] + o[4]) / 2, w.mid, 5)), key=lambda o: o[1])) for k in ("again", "old")]

    def settle(self, n, page, w, ups, last):
        b, c = self.beside(page, w); t = w.t; core = lambda s: re.sub(r"[^A-Za-z'-]", "", s)
        if (fix := next((v + w.said[len(s):] * v.startswith("CCR") for (k, s), v in sorted(self.SAID.items(), key=lambda x: -len(x[0][1])) if k == n and w.said.startswith(s)), None)) is not None: w.t = fix; self.fixed.add((n, w.said)); return
        # A note's number: something that is no letter, after the word's last stop.
        raised = [u for u in ups if w.x1 - 9 < u[0] < w.x1 + 7 and u[2] > self.TALL]
        tail = re.search(r"""(?:[a-z]{2}|[)\]]|IQ|\d{3}\)?)[.,;:?!)\]"']+(\d{1,2}|[*°®©‹»]|[^\x00-\x7f—–’”éèêëäöüñç½±×•→]+)["'I!]?$""", w.said)
        mark = n < self.NOTES and (tail or raised and any(re.search(r"""[A-Za-z][.,;:?!)\]"'”’]*[^A-Za-z\s.,;:?!)\]"\-—–”]|['"”’][^A-Za-z]$""", x) for x in (w.said, b, c)) or raised and max(u[2] for u in raised) > 2.8 and re.search(r"[.?!;:,)]\W*$", c + w.said))
        if mark and not re.search(r"[A-Z-]\d+\W*$", w.said) and not any(n == k and w.said.startswith(s) for k, s in self.PLAIN):
            w.note = True; heads = [m[1] for x in (w.said, b, c) if (m := re.match(r"""(\W*[A-Za-z][A-Za-z'’-]*[A-Za-z]|\W*[A-Za-z])""", x))]
            best = max(heads, key=lambda h: (self.word(h), heads.count(h), -len(h))) if heads else t; best = re.sub(r"['’-]+$", "", best)
            stops = [m[1] for x in (w.said, b, c) if (m := re.search(r"[A-Za-z\d]([.,;:?!)\]]*)[^A-Za-z.,;:?!)\]]*[*1I!i]?$", x))]; stops = [s for s in stops if s]
            w.t = best + (max(stops, key=lambda s: (stops.count(s), -len(s))) if stops else "")
            if re.match(r"\W*\d", w.said): w.t = re.match(r"[\d.,]+\)?\.?", w.said)[0]
            self.log.append(("note", n, w.said, b, c, w.t)); self.raised.append((n, w.x0, w.y0, w.x1, w.y1, w.t)); return
        low = core(t).lower(); other = [x for i, ch in enumerate(low) if ch in "ft" and low not in ("to", "at", "it") and (x := low[:i] + "tf"[ch == "t"] + low[i + 1:]) and self.word(x) and (low in ("tew", "ot", "tor", "trom") or self.vocab[x] > 25 * self.vocab[low] or self.vocab[x] > self.vocab[low] and x in (core(b).lower(), core(c).lower()) and low not in (core(b).lower(), core(c).lower()))]
        if other and low in t.lower(): i = t.lower().index(low); self.log.append(("f or t", n, t, other[0])); w.t = t[:i] + "".join(o.upper() if p.isupper() else o for p, o in zip(t[i:], other[0])) + t[i + len(low):]; return
        if core(t) and len(core(t)) > 2 and not self.word(core(t).strip("'-")):
            half = t.endswith("-") or last
            for x in (b, c) if not re.search("[À-ÿ]", t) else ():
                if self.word(core(x)) and x.lower() != t.lower() and abs(len(x) - len(t)) < 3 and core(x) and not half: self.log.append(("spelling", n, t, x)); w.t = x; return
            if not half and t.islower() or not half and t[1:].islower():
                found = [x for i, ch in enumerate(t) if ch in "ft" and self.word(core(x := t[:i] + "tf"[ch == "t"] + t[i + 1:])) and self.count[core(x).lower()] + self.vocab[core(x).lower()] > self.count[core(t).lower()]]
                if found: self.log.append(("letter", n, t, found[0])); w.t = found[0]; return
                self.log.append(("no word", n, t, b, c))
        elif re.search(r"\d", t) and b and c and t not in (b, c.replace("”", '"')) and re.sub(r"\D", "", b) == re.sub(r"\D", "", c): self.log.append(("digits", n, t, b)); w.t = b

    def rows(self, n):
        page = self.raw[n]; words, look = [], iter(self.look[n]) if self.WEIGH and n in self.look else None
        for l in sorted(page["lines"], key=lambda l: l["box"][1]) if not look else page["lines"]:
            ws = [Word(w) for w in l["w"]]
            for w in ws:
                if look: weight, w.pen = next(look); w.bold = weight > 6.7 and len(re.sub(r"\W", "", w.t)) > 1
            for i, w in enumerate(ws): self.settle(n, page, w, l["up"], i == len(ws) - 1 or i == 0)
            for d in l["long"]:
                for w in ws:
                    if w.x0 - 1 < (d[0] + d[1]) / 2 < w.x1 + 1 and "-" in w.t.rstrip("-") + "x": want = ((d[0] + d[1]) / 2 - w.x0) / (w.x1 - w.x0) * len(w.t); i = min((i for i, ch in enumerate(w.t) if ch == "-"), key=lambda i: abs(i - want), default=None); w.t = w.t if i is None or not self.DASHES else w.t[:i] + "—" + w.t[i + 1:]
            # where two lines were read across each other, a word may come twice
            words += [w for w in ws if not any(near(w.mid, o.mid, 5) and min(w.x1, o.x1) - max(w.x0, o.x0) > .5 * min(w.x1 - w.x0, o.x1 - o.x0) for o in words if re.search(r"\w", o.t) or not re.search(r"\w", w.t))]
        words = [w for w in words if w.mid > self.TOP]
        rows = sorted((Row(r) for r in gather(words, lambda w: (w.x0, w.y0, w.x1, w.y1))), key=lambda r: r.y)
        for r in rows:                                      # a short word is too small to judge alone, so ask its neighbors
            for i, w in enumerate(r.w):
                by = [x for x in r.w[max(0, i - 1):i + 2] if x is not w]
                if (len(re.sub(r"\W", "", w.t)) < 3 or re.fullmatch(r"\W*\d+\W*", w.t)) and by: w.it = all(x.it for x in by) and not re.search(r"\d", w.t)
                if len(re.sub(r"\W", "", w.t)) < 2 and by and re.search(r"\w", w.t): w.bold = all(x.bold for x in by)
        wide = [round(r.x0) for r in rows if r.x1 - r.x0 > self.WIDE]; self.edge = left = min((x for x in wide if sum(near(x, y, 2) for y in wide) > max(1, len(wide) * .25)), default=self.edge)
        for r in rows: r.left = left
        return self.repair(n, rows)

    edge = 0
    def repair(self, n, rows): return rows

    # A paragraph is gathered line by line, then its notes are counted and its quotation marks curled.
    def end(self):
        if self.now:
            t, chars, more = self.now; self.now = None; return self.put(t, self.finish(chars), **more)

    def new(self, r, t="p", drop=0, **more): self.end(); self.now = [t, trim(list(r.chars)[drop:]), more]
    def add(self, r, line=False): self.now[1] = self.now[1] + [("\n", ())] + r.chars if line else self.join(self.now[1], r)

    def join(self, chars, row):
        end = text_of(chars[-30:]); m = re.search(r"([a-z]+)$", end); k = re.match(r"[a-z]+", row.text)
        # a hyphen lost at the end of a line
        if m and k and not self.word(m[1]) and self.word(m[1] + k[0]) and row.left and len(m[1]) > 1: self.log.append(("lost hyphen", m[1], k[0])); return chars + row.chars
        return super().join(chars, row)

    def finish(self, chars):
        out, open_ = [], False
        for i, (c, m) in enumerate(chars):
            if c == '"': open_ = not open_
            if c == "\0":
                if len(out) > 1 and out[-1][0] in "?!" and out[-2][0] in ".)": out.pop()       # the number itself, misread
                if open_ and (out and out[-1][0] in STOPS): out.append(('"', ())); open_ = False
                self.at += 1; key = f"{self.where}:{self.at}"
                if key not in self.notes: self.problems.append(("no such note", key, text_of(out[-30:]))); continue
                out += [(d, (f"@{key}",)) for d in str(self.at)]
            else: out.append((c, m))
        return self.polish(out)

    def polish(self, chars):
        """Curl the quotation marks and set the dots, keeping a note's number whole."""
        safe, held = [], []
        for c, m in chars:
            if m and m[0][:1] == "@":
                if safe and safe[-1][1] == ("note",) and held[-1][0][1] == m: held[-1].append((c, m)); continue
                safe.append(("1", ("note",))); held.append([(c, m)])
            else: safe.append((c, m))
        t = "".join(c for c, _ in safe)
        for a, b in ((r"(?<=\s)\" (?=\w)", '"'), (r"(?<=[\w,.)?!”\"]) - (?=[\w“\"])" if self.DASHES else r" - ", "—" if self.DASHES else " – "), (r"S[oO][uU][rR][cC][eE]:", "Source:"), (r"N[oO][tT][eE]:", "Note:"), (r"(?<=\d)\((?=\d{4}\):)", " (")):
            for m in reversed(list(re.finditer(a, t))): safe[m.start():m.end()] = [(ch, safe[m.start()][1]) for ch in b]; t = "".join(c for c, _ in safe)
        if re.match(r"[aª°º*]S?(This|The|Standard) ", t): safe[0] = ("a", ("sup",))
        safe = pair(curl(tidy(safe))); out = []
        for c, m in safe: out += held.pop(0) if m == ("note",) else [(c, m)]
        t = text_of(out)
        for a, b in self.FIXES.items():
            i = t.find(a)
            while i >= 0:                                   # only what differs is set anew, so the rest keeps its style
                new = []
                for op, p, q, u, v in SequenceMatcher(None, a, b, False).get_opcodes(): new += out[i + p:i + q] if op == "equal" else [(c, out[max(i, i + p - (p == q))][1]) for c in b[u:v]]
                out = out[:i] + new + out[i + len(a):]; t = text_of(out); self.fixed.add(a); i = t.find(a, i + len(b))
        return out

    fixed = set(); at = 0; where = ""
    def begin(self, where): self.where, self.at = where, 0

    def shot(self, n, box, name, alt, dpi=300, clean=True, **more):
        """A piece of a page. The red light alone doesn't see yellow marker."""
        import numpy as np
        pix = self.doc[n].get_pixmap(dpi=dpi, clip=pymupdf.Rect(box)); path = self.out / "fig" / f"{name}.png"
        if clean:
            a = np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.stride)[:, :pix.w * 3].reshape(pix.h, pix.w, 3)[:, :, 0].astype(float); white = np.percentile(a, 60) - 14
            a = np.clip((a - 45) / (white - 45), 0, 1) * 255; pymupdf.Pixmap(pymupdf.csGRAY, pix.w, pix.h, a.astype(np.uint8).tobytes(), False).save(path)
        else: pix.save(path)
        return self.put("fig", src=f"{name}.png", w=round((box[2] - box[0]) * 1.3), h=round((box[3] - box[1]) * 1.3), alt=alt, ex=False, **more)


class Graves(Scan):
    id, title, author = "graves-emperor", "The Emperor’s New Clothes: Biological Theories of Race at the Millennium", "Joseph L. Graves Jr."
    edition = "Rutgers University Press, 2001"; opens = "Introduction. Racial Thinking: Complaints and Disorders"; KEEP = "scan-graves"; TALL = 2.8; WIDE = 270; DASHES = True
    FIXES = {"‘native” populations": "“native” populations", "‘The Heritability of IQ": "“The Heritability of IQ", "‘weeds,”": "“weeds,”", "persons of color. ’": "persons of color.”", "“biological features;": "“biological” features;", "“group selectionist;": "“group selectionist”;", "“fact of inherent": "“fact” of inherent", "mighty race and “Africa": "mighty race” and “Africa",
        "Examining in the United States Army (1921)": "Examining in the United States Army” (1921)", "Coming Millenniumi http": "Coming Millennium,” http", "Aa = 1—S,, and aa = 1—S, where": "Aa = 1 − s₁, and aa = 1 − s₂, where", "where s, = selec": "where s₁ = selec", "trait and s, = selec": "trait and s₂ = selec", "Rerieu": "Review", "PÉcole": "l’École", "abcpol|": "abcpoll", "S—alpha": "5-alpha", "CCR5 )": "CCR5⁻)", "CCR5 CCR5⁻": "CCR5⁻ CCR5⁻", "N.].": "N.J.", "fashionable!” ” “Very": "fashionable!” “Very", "Selectioni Proceedings": "Selection,” Proceedings", "Kames, Preliminary Discourse": "Kames, “Preliminary Discourse", "Human Diversity, Evolutionary": "Human Diversity,” Evolutionary", "African Americans, “Journal": "African Americans,” Journal", "Hypothesis The Bebauioral": "Hypothesis,” The Behavioral", "qui l’habitent . . . i John": "qui l’habitent . . .”; John", "Jeftrey": "Jeffrey", "Hetcrozygosity": "Heterozygosity", "descendants black?": "descendants black.", "as a Negro?": "as a Negro.", "eight genes?": "eight genes.", "these genotypes?": "these genotypes.", "and minority?": "and minority.", "hereditary genius. Witness": "hereditary genius.” Witness", "races- The": "races—The", "sub- 90": "sub-90", }
    LINK = r"[Ff]igures? \d+\.\d+|[Tt]ables? (?:\d+|[AB])\.\d+|[Cc]hapters? \d+|[Aa]ppendix [AB]|[Pp]art \d\b"
    # where a chapter opens: page of the PDF, its place among the notes, its title
    OPEN = {12: (None, "Acknowledgments", None), 16: ("Introduction", "Introduction. Racial Thinking: Complaints and Disorders", "Introduction"),
        28: (None, "The Origin of the Race Concept", "Part 1. The Origin of the Race Concept"), 30: ("Chapter 1", "1. The Earliest Theories: Race before the Age of Discovery", ""), 38: ("Chapter 2", "2. Colonialism, Slavery, and Race in the New World", ""),
        52: ("Chapter 3", "3. Pre-Darwinian Theories of Biology and Race", ""), 68: (None, "Darwin and the Survival of Scientific Racism", "Part 2. Darwin and the Survival of Scientific Racism"), 70: ("Chapter 4", "4. Darwinism Revolutionizes Anthropology", ""),
        89: ("Chapter 5", "5. Race and Social Darwinism", ""), 101: ("Chapter 6", "6. Pseudoscience and the Founding of Eugenics", ""), 120: (None, "Applications and Misapplications of Darwinism", "Part 3. Applications and Misapplications of Darwinism"),
        122: ("Chapter 7", "7. Mendelism, the Neo-Darwinian Synthesis, and the Growth of Eugenics", ""), 143: ("Chapter 8", "8. Eugenics, Race, and Fascism: The Road to Auschwitz Went through Cold Spring Harbor", ""),
        155: ("Chapter 9", "9. The Retreat and Postwar Revival of Scientific Racism", ""), 170: ("Part Four", "Biological Theories of Race at the Millennium", "Part 4. Biological Theories of Race at the Millennium"),
        172: ("Chapter 10", "10. The Race and IQ Fallacy", ""), 188: ("Chapter 11", "11. The Race and Disease Fallacy", ""), 208: ("Conclusion", "Conclusion. What Can or Will We Do without Race?", "Conclusion"),
        216: ("Appendix A", "Appendix A. Admixture of Genes in Human Populations", "Back matter"), 219: ("Appendix B", "Appendix B. The Calculation and Significance of Genetic Distance in Human Populations", "")}
    NOTES, BIBLIOGRAPHY, INDEX = 222, 236, 250
    # pages with a table or figure at the top, and where the text goes on
    FLOATS = {49: 300, 54: 393, 56: 236, 59: 483, 62: 311, 81: 261, 82: 286, 87: 311, 93: 316, 94: 315, 95: 314, 104: 232, 108: 341, 110: 210, 125: 442, 127: 344, 128: 326, 133: 405, 159: 145, 161: 382, 163: 496, 164: 179, 180: 342, 184: 184, 187: 208, 192: 362, 193: 322, 195: 999, 196: 999, 203: 157, 217: 320, 218: 219, 220: 400}
    WHOLE = {125, 127, 128, 161, 192, 193}      # their captions have signs in them
    # What stands in the picture where the reading is wrong; \0 is a note's number that was lost in a word.
    SAID = {(24, "species!"): "species!\0", (35, "features."): "features.\0", (50, "combined."): "combined.\0", (55, "Negroes.'"): "Negroes.\0", (61, "scalps."): "scalps.\0", (63, "volume."): "volume.\0", (64, 'correct."'): "correct.\0",
        (71, "thatạ"): "that ‘all", (71, "added]ạ"): "added].”\0", (77, "EyreẠ"): "Eyre.”\0", (78, 'installed."'): "installed.”\0", (80, "nationsiạ"): "nations.”\0", (82, "racesại"): "races.”\0", (84, 'intimate."'): "intimate.”\0", (90, "proclaimed"): "proclaimed: “Mr.", (90, "societyi"): "society.”\0", (94, "whites."): "whites.\0", (99, "sinại"): "sin.”\0", (110, 'trait."'): "trait.”\0",
        (107, "emigration"): "emigration”\0", (113, "Ạạhered"): "“hereditary", (118, "2,581,820"): "2,581,820.\0", (123, "2N"): "2ᴺ.", (123, "2⅔"): "2³,", (123, "223"): "2²³,", (124, "phenotype.!"): "phenotype.\0", (134, "discussed."): "discussed.\0", (139, "scientistsi"): "scientists.\0 It", (144, "Jewish"): "Jewish.\0", (146, "growingạ"): "growing “yellow", (148, "destruction."): "destruction.”\0", (148, "people:"): "people: “We",
        (149, "Berlin.'"): "Berlin.\0", (152, 'doctrines."'): "doctrines.”\0", (210, "historically"): "ourselves as “black,” “brown,” “red,” “white,” or “yellow.” In particular, historically", (214, "created"): "problems created", (144, "creativity,"): "idea of a higher “essence.” This “essence” was the source not only of all creativity,", (154, "tionsạ"): "tions.\0 Thus,", (154, "respectivelyỊ"): "respectively.\0 Here", (154, "arsồi"): "ars”", (164, "racesại"): "races.”\0", (164, "differences."): "differences.\0", (171, 'Say."'): "Say.”\0", (171, 'variation."'): "variation.”\0", (179, "century."): "century.\0", (183, "0.129"): "0.129.\0", (188, "populations.*"): "populations.”", (188, "ạẠIMP"): "“IMPORTANT",
        (192, "fifteen."): "fifteen.\0", (200, "individuals.'"): "individuals.\0", (201, "England."): "England.\0", (204, "circumcision."): "circumcision.\0", (204, "Rushton)"): "Rushton).\0", (208, "millennium."): "millennium.\0", (212, "racist."): "racist.\0", (216, "locus.'"): "locus.\0", (111, "added]ạ"): "added].”\0", (112, "knownẠ"): "known.”\0", (118, "chieftainsạ"): "chieftains.”\0", (129, "dayiẠ"): "day.”\0", (138, "accuratelyạ"): "accurately.”\0", (138, "personạ"): "person.”\0", (142, "generallyi"): "generally.”\0", (149, "lawsiạ"): "laws.”\0", (178, "averageạ"): "average?”\0", (153, "eliminateỊ"): "eliminate.\0", (188, "osteoporosisẠ"): "osteoporosis.”", (62, "stature,'"): "stature,\0", (64, "Negroạ"): "Negro.”\0", (89, 'war."'): "war.”\0",
        (226, "(1921)"): "(1921), cited", (232, '"ạThe'): "“The", (248, "pseudoobscuraạ"): "pseudoobscura,”", (232, "1921-1990i"): "1921–1990,”", (233, "Americansạ"): "Americans,” Journal", (241, "Statesại"): "States.”", (242, "Jennings,ạ"): "Jennings, “Heredity,", (244, "Hubby,Ạ"): "Hubby, “A", (244, "LivshitsiẠ"): "Livshits, “The", (247, "al.iẠ"): "al., “Prostate", (247, "Reichardt,Ạ"): "Reichardt, “Genetic", (247, "Orgoren,ạ"): "Orgoren, “Heredity,", (248, "Blacksi"): "Blacks,”", (248, "Gillum,&"): "Gillum, “Obesity", (248, "Varady,"): "Varady, “Eth-", (248, "Hubby,ạ"): "Hubby, “A",
        (203, "(CCRS"): "(CCR5", (203, "CCRS-)"): "CCR5⁻)", (203, "CCRS+"): "CCR5⁺", (203, "(CCRS+"): "(CCR5⁺", (203, "(CCR5+"): "(CCR5⁺", (203, "CCR5+)"): "CCR5⁺)", (203, "CCRS"): "CCR5", (54, "Naturalists"): "Table 3.1. Eighteenth-Century Naturalists", (44, "theAtrican"): "the African", (104, "Gobincau,"): "Gobineau,", (106, "snown"): "shown", (47, "tathered"): "fathered"}
    PLAIN = {(49, "sketchy"), (60, "races"), (78, "evolution"), (89, '"legally'), (92, "intelligence"), (98, "them"), (117, "Jewish"), (130, "marry"), (149, "movements"), (149, "Grant"), (158, "'balance"), (188, "populations"), (190, "variability"), (191, "populations"), (203, ""), (133, ""), (220, ""), (221, ""), (128, ""), (216, "A.")}
    # quotations, which only the space around them sets apart
    QUOTES = {16: "The trumpets blew", 21: "1. A local", 112: "A traveller in", 114: "Their dullness", 134: "The socially", 136: "An important point", 153: "When a people", 165: "The concept of race is"}
    QUOTES2 = ("Racial doctrine is the outcome", "From the biological standpoint")

    def build(self):
        self.gather_notes(); held = []
        for n in range(12, self.NOTES):
            if n in (14, 15): continue
            if n in self.OPEN:
                self.end(); self.count_up(); where, title, part = self.OPEN[n]
                if part != "": self.part = part
                self.alone(title, part=self.part); self.begin(where or ""); s = self.here()["id"]
                if m := re.match(r"(\d+)\. ", title): self.targets[f"chapter {m[1]}"] = s
                if m := re.match(r"Appendix [AB]", title): self.targets[m[0].lower()] = s
                if m := re.match(r"Part \d", self.part or ""): self.targets.setdefault(m[0].lower(), s)
            rows = self.rows(n)
            if not rows: continue
            if n in self.OPEN: k = next(i for i, r in enumerate(rows) if i and r.y - rows[i - 1].y > 34 and r.x1 - r.x0 > 200 or r.text.startswith(("The Four", "Early Develop", "Race in Ant"))); rows = [r for r in rows[k:] if r.y < 582]
            floats = []
            if n in self.FLOATS:
                top = [r for r in rows if r.y < self.FLOATS[n]]; rows = [r for r in rows if r not in top]; floats = self.floats(n, top)
            self.prose(n, rows, floats)
        self.end(); self.count_up(); self.back()

    part = None
    def count_up(self):
        if self.where: 
            want = sum(k.startswith(self.where + ":") for k in self.notes)
            if want != self.at: self.problems.append(("notes", self.where, "found", self.at, "of", want))

    # formulas, written out: page, from, to, and what stands there
    WRITTEN = {181: [(445, 458, "eq", "V_{p} = V_{g} + V_{e} + V_{g×e} + Cov(g,e) + V_{error},"), (470, 507, "p", "where V_{g} = variance of genetic origin, V_{e} = variance of environmental origin, V_{g×e} = variance due to gene × environment interaction, Cov(g,e) = the covariance of genes and environment, and V_{error} = variance due to")],
        182: [(95, 105, "eq", "V_{p} = V_{g} + V_{e} + V_{error}.")],
        221: [(58, 68, "+", "Sewall Wright's 1951 measure of genetic distance was called F_{ST}:"), (80, 95, "eq", "F_{ST} = V_{p}/P_{avg} (1 − P_{avg}),"), (105, 150, "p", "where V_{p} = the variance between gene frequencies of a set of n populations and P_{avg} = their average gene frequency. Other commonly used measures are Nei's index of genetic similarity (I_{N}), Nei's index of genetic difference (D_{N}), and Rogers's index of genetic similarity (S_{R}):"),
            (165, 178, "eq", "I_{N} (for locus, i = 1, m) = Σ(p_{ix} * p_{iy}) / [(Σ p_{ix}^{2}) (Σ p_{iy}^{2})]^{1/2}"), (184, 196, "eq", "D_{N} = −ln(I_{N})"), (200, 214, "eq", "S_{R} = 1 − [1/2 Σ(p_{ix} − p_{iy})]^{1/2},"), (225, 248, "p", "where p_{ix} = frequency of allele i in population (or species) X and p_{iy} = frequency of allele i in population (or species) Y.")]}
    def written(self, kind, t):
        chars = [(c, m) for a, b, c_ in re.findall(r"([^_^]+)|([_^])\{([^}]*)\}", t) for c, m in ([(c, ()) for c in a] if a else [(c, ("sub" if b == "_" else "sup",)) for c in c_])]
        if kind == "+": self.now[1] += [(" ", ())] + chars
        else: self.end(); self.now = ["p", chars, {"eq": 1} if kind == "eq" else {}]

    def prose(self, n, rows, floats):
        # The margin, which leans as the page was laid.
        def fit(lean): xs = [r.x0 - lean * r.y for r in rows]; x = max(xs, key=lambda x: (sum(near(x, y, 1.5) for y in xs), -x)); return sum(near(x, y, 1.5) for y in xs), x, lean
        _, left, lean = max((fit(k / 500) for k in range(-12, 13)), key=lambda f: (f[0], -abs(f[2]))) if rows else (0, 0, 0)
        if len(rows) < 6: left, lean = min((r.x0 for r in rows), default=0), 0
        for r in rows: r.left = left + lean * r.y
        prev, held = None, floats; made = set()
        def let():
            for f in held: f()
            held.clear()
        for i, r in enumerate(rows):
            if w := next((w for w in self.WRITTEN.get(n, ()) if w[0] - 6 <= r.w[0].y0 <= w[1]), None):
                if w not in made: made.add(w); self.written(*w[2:])
                prev = r; continue
            gap = r.y - prev.y if prev else 0; after = rows[i + 1].y - r.y if i + 1 < len(rows) else 0; t = r.text
            if t.startswith(self.TWO): self.end(); let(); self.section(t.strip()); self.quote = False; self.two = prev = r; self.fresh = True; continue
            if (gap > 19 or not prev) and (after > 18) and r.x1 - r.x0 < 345 and not re.search(r"[.,:]$", t) and self.started(prev, n) and not re.match(r"V[pP]|[SDF]\w* ?=|I[NM]? ", t):
                self.end(); let(); self.section(t.strip()); self.fresh = True; self.quote = False; prev = r; continue
            if self.two is prev and prev and gap < 16 and after > 17: s = self.here(); s["title"] += " " + text_of(self.polish(r.chars)); self.two = prev = r; continue
            if t.startswith("Hans Christian Andersen, The"): self.end(); self.put("attrib", self.polish(r.chars)); self.quote = False; prev = r; continue
            m = re.match(r"([•·.-]|\d\.) ", t); head = gap > 21 or not prev and n in self.OPEN; self.two = None
            if n in self.QUOTES and t.startswith(self.QUOTES[n]) or t.startswith(self.QUOTES2): self.new(r); self.now[2]["in"] = 1; self.quote = r.x0; let()
            elif m and r.dx > 6 and (head or self.now and self.now[2].get("mk")): self.new(r, drop=len(m[0]), mk="•" if m[1] in "•·.-" else m[1]); let(); self.quote = False
            elif self.now and self.now[2].get("eq") and not head: self.new(r)
            elif self.now and self.now[2].get("mk"): self.add(r) if r.dx > 17 else self.new(r)
            elif r.text.startswith(self.GO_ON): self.add(r)
            elif head and self.quote: self.quote = False; self.new(r)
            elif self.quote and self.now: self.add(r) if r.x0 < self.quote + 7 or prev is None else (self.new(r), self.now[2].update({"in": 1}))
            elif r.dx > 7 or head or self.fresh or not self.now: self.new(r); let(); self.now[2].update({"in": 1} if self.quote else {})
            else: self.add(r)
            self.fresh = False; prev = r
        if held: self.waiting = [*self.waiting, *held]

    GO_ON = ("ourselves as “black", "problems created positive", "idea of a higher")         # a line before was skipped, so the space is no new paragraph
    TWO = ("The Impact of Natural Selection on", "Early Developments of the", "Paul on the Road")
    def section(self, title, *a, **k):
        title = text_of(self.polish([(c, ()) for c in title])).replace("Stage is Set", "Stage Is Set").replace("Gene X", "Gene ×")
        if len(self.chapters[-1]["sections"]) == 1 and not self.here()["blocks"] and not k: self.here()["title"] = title; return self.here()
        return super().section(title, *a, **k)

    quote = fresh = False; two = None; waiting = ()
    def started(self, prev, n): return True

    def end(self):
        super().end()
        w, self.waiting = self.waiting, ()
        for f in w: f()

    def floats(self, n, rows):
        out = []; k = 0; words = lambda rs: " ".join(r.text for r in rs)
        def cap(rs):
            chars = rs[0].chars
            for r in rs[1:]: chars = self.join(chars, r)
            return self.polish([c for c in chars if c[0] != "\0"])
        while k < len(rows):
            r = rows[k]
            if r.text.startswith("Table"):
                a = k + 1
                while rows[a].y - rows[a - 1].y < 12.5: a += 1
                b = next((i for i in range(a, len(rows)) if re.match(r"S[oO][uU][rR]|N[oO][tT][eE]:|[a-zº°ª*]{1,2} ?(This|The|S and|Standard)\b|aS and", rows[i].text)), None)
                if b is None: b = len(rows)          # Table 9.3 names no source
                c = b + 1
                while c < len(rows) and not rows[c].text.startswith("Table"): c += 1
                title, grid, under = rows[k:a], (min(x.x0 for x in rows[a:b]) - 8, rows[a - 1].y + 6, max(x.x1 for x in rows[a:b]) + 10, rows[b].y - 6 if b < len(rows) else rows[-1].y + 9), rows[b:c]; name = re.match(r"Table \w+\.\d+", r.text)[0]
                def show(title=title, grid=grid, under=under, name=name, inside=words(rows[a:b])):
                    self.targets[name.lower()] = f"{self.here()['id']}/{self.put('cap', cap(title))['id']}"; self.shot(n, grid, name.lower().replace(" ", "").replace(".", "-"), f"{name}: {inside}")
                    parts = [[]]
                    for r in under:
                        if parts[-1] and re.match(r"N[oO][tT][eE]:|[a-zº°ª*]{1,2} ?(This|The|Standard)\b|S[oO][uU][rR]", r.text): parts.append([])
                        parts[-1].append(r)
                    for p in filter(None, parts): self.put("cap", [(ch, m) for ch, m in cap(p)])
                out.append(show); k = c
            elif any(x.text.startswith("Figure") for x in rows[k:]) or n in self.WHOLE:
                b = next((i for i in range(k, len(rows)) if rows[i].text.startswith("Figure")), len(rows)); name = re.match(r"Figure \d+\.\d+", rows[b].text)[0]; under = rows[b:]
                box = (12, 37, 380, rows[-1].y + 8 if n in self.WHOLE else rows[b].y - 6)
                def show(box=box, name=name, under=under):
                    f = self.shot(n, box, name.lower().replace(" ", "").replace(".", "-"), words(under) if n in self.WHOLE else name); self.targets[name.lower()] = f"{self.here()['id']}/{f['id']}"
                    if n not in self.WHOLE: self.put("cap", cap(under))
                out.append(show); k = len(rows)
            else: self.problems.append(("float", n, r.text)); k = len(rows)
        return out

    HEAD = re.compile(r"(Introduction|Chapter \d+|Conclusion|Appendix A|Part Four|ppendix А)(?:\. |$)")
    def entries(self, a, b):
        """The notes' and the bibliography's lines, in paragraphs under each heading."""
        out = []; where = None
        for n in range(a, b):
            rows = self.rows(n); rows = [r for r in rows if r.y < 585 and not re.fullmatch(r"Notes|Bibliography", r.text)]; prev = None
            for i, r in enumerate(rows):
                m = self.HEAD.match(r.text)
                if m and r.dx < 5 and (not prev or r.y - prev.y > 17 or r.x1 - r.x0 < 250): out.append(("head", m[1].replace("ppendix А", "Appendix A"), r.text))
                elif out[-1][0] == "head" and out[-1][2].endswith(("and the",)) and r.dx < 5: out[-1] = ("head", out[-1][1], out[-1][2] + " " + r.text)
                elif r.dx > 6 or out[-1][0] == "head": out.append(["p", list(r.chars)])
                else: out[-1][1] = self.join(out[-1][1], r)
                prev = r
        return out

    def gather_notes(self):
        where, n = None, 0
        for e in self.entries(self.NOTES, self.BIBLIOGRAPHY - 1):
            if e[0] == "head": where, n = e[1], 0; continue
            t = text_of(e[1]); m = re.match(r"(\d+|[Il])\. ", t)
            if not m: self.log.append(("note runs on", where, n, t[:60])); self.notes[f"{where}:{n}"]["ps"].append(self.polish([c for c in e[1] if c[0] != "\0"])); continue
            n += 1
            if m[1] != str(n): self.problems.append(("note number", where, m[1], "for", n, t[:40]))
            self.note([f"{where}:{n}"], str(n), [self.polish(trim([c for c in e[1][m.end():] if c[0] != "\0"]))])

    def back(self):
        self.alone("Bibliography", part="Back matter")
        for e in self.entries(self.BIBLIOGRAPHY, self.INDEX - 1):
            if e[0] == "head": self.section(e[2])
            else: self.put("p", self.polish([c for c in e[1] if c[0] != "\0"]))

    def link(self, runs):
        for k in list(self.targets): self.targets.setdefault(k[0].upper() + k[1:], self.targets[k])
        return super().link(runs)


class Diet(Scan):
    id, title, author, folder = "sword-diet", "The Writer’s Diet: A Guide to Fit Prose", "Helen Sword", "Writing and Rhetoric"
    edition = "University of Chicago Press, 2016"; opens = "Introduction: The Writer’s Diet"; KEEP = "scan-diet"; TALL = 2.4; WIDE = 200; DASHES = False; TOP = 31; NOTES = 83
    LINK = r"[Cc]hapter \d|WritersDiet Test example \d"
    OPEN = {8: "Acknowledgments", 10: "Introduction: The Writer’s Diet", 14: "1. Verbal verve", 26: "2. Noun density", 38: "3. Prepositional podge", 48: "4. Ad-dictions", 58: "5. Waste words", 72: "Afterword: Healthy writing", 76: "Appendix: The WritersDiet Test", 88: "About the author"}
    TESTS = {25, 37, 47, 57, 71, 74, 79, 82}; SANS = {23, 24, 35, 36, 45, 46, 55, 56, 68, 69, 70, 77, 78, 80, 81} | TESTS; WEIGH = sorted(SANS); PENNED = TESTS | {77}
    HEADS = ("Who needs the Writer", "The WritersDiet Test\0", "How to use this book", "Key principles in this", "From passive to active", "From lazy to lively", "Energy bars for", "Grammatical forensics", "Abstract to concrete and back", "Prepositions with pep", "Commuter marriage", "Ad-ditions and sub", "Adverb alternatives", "Ad-word dump",
        "Shake it out", "Analyze this", "That's no good", "Getting over there")
    VERSE = ("Whether 'tis", "Who would fardels", "all I loved to slide", "Hope is the thing", "city of delights", "signature pink", "Student: The black", "Shakespeare: All the", "But soft", "The quality of mercy", ". There is another sky")
    # charts and diagrams, kept as pictures: from, to, name, in color
    CHARTS = {36: [(114, 208, "bureaucracy", 0), (277, 372, "fire", 0)], 78: [(116, 222, "chart-blank", 1), (342, 478, "chart-overall", 1)], 79: [(218, 324, "chart-7", 1)], 80: [(18, 152, "chart-7-overall", 1)], 88: [(28, 168, "author", 1)]}
    LABELS = {"verbs": "orange", "nouns": "blue", "prepositions": "green", "adjectives": "yellow", "it,": "pink"}
    VALUES = ("Heart attack", "Flabby", "Needs toning", "Fit & trim", "Lean")

    FIXES = {"the researchẠi": "the research.”", "South Americaạyou": "South America,” you", "particular sceneạ": "particular scene”", "DickensạẠỊi": "Dickens’", "down in the rainỊạ-": "down in the rain” –", "ills we haveẠạ": "ills we have,”", "“no traveler returns.”’": "“no traveler returns.”", "theyll swing": "they’ll swing", "the mouths outer rim": "the mouth’s outer rim", "-ồẠạin the": "– “in the", "tip of the snoutằ-": "tip of the snout” –", "hook-ing his": "hooking his", "as a ‘large open": "as a “large open", "authorsồimeaning": "authors’ meaning", "Pro Choice?": "Pro-Choice?", "“being asked to think about it.": "“being asked” to think about it.", "[Evolutionary biology |": "[Evolutionary biology]", "special ization": "specialization", "task specific ways": "task-specific ways", "own index?": "own index.", "a be verb neutralizes": "a be-verb neutralizes", "“I was made to feel inferior means": "“I was made to feel inferior” means", "lard factor” (to borrow a phrase from Richard A. Lanham) of 29": "lard factor” (to borrow a phrase from Richard A. Lanham) of 29%.", "In the first tour sentences": "In the first four sentences", "More precisely; they": "More precisely, they", "their vocabulary; seeking": "their vocabulary, seeking", "which tunctions within": "which functions within", "no “big picture advice": "no “big picture” advice", "tongue-in cheek": "tongue-in-cheek", "is “flabby or fit.": "is “flabby” or fit.", "try to identity overall": "try to identify overall", "the test otters a": "the test offers a", "Do Hike the results?": "Do I like the results?", "looking ‘flabby”": "looking “flabby”", "Writers Diet Test": "WritersDiet Test", "the meaning of sentence": "the meaning of a sentence", "passive voice either in": "passive voice – either in", "a sentence iỊHis": "a sentence (“His", "of a lifetime”). to": "of a lifetime”), to", "“¡” (” The": "“I” (“The", "burned aliveạ.": "burned alive”).", "students were taught takes": "students were taught” takes", "learnedịẠỊẠi": "learned.”", "writing a paragraph or a page": "writing – a paragraph or a page", "so-called active verbs": "so-called “active” verbs", "do and use convey": "do and use – convey", "the Symbotc Order": "the Symbolic Order", "arguing that. while": "arguing that, while", "peer-reviewed higher education on journal": "peer-reviewed higher education journal", "identify fat to perk": "identify fail to perk", "long as witches” wands": "long as witches’ wands", "non pathological": "non-pathological", "witches wands and magicians® swords": "witches’ wands and magicians’ swords", "Sobels descriptive": "Sobel’s descriptive", "better part of human history . . . For": "better part of human history. . . . For", "and compassesồạ.": "and compasses”).", "as ment or tion (confine > con": "as ment or tion (confine → con", "paragraphs center": "paragraph’s center", "implementationẠạiConcrete": "implementation.” Concrete", "channelsồican": "channels” can", "excellenceẠạblah": "excellence,” blah", "King Ir’sẠỗI Have a DreamiỊạispeech": "King Jr.’s “I Have a Dream” speech", "text and his abstract language — aside": "text – and his abstract language – aside", "In Kings vision": "In King’s vision", "suffixes ton, ism": "suffixes tion, ism", "histonan Robert": "historian Robert", "decisions, uttention": "decisions, attention", "phonesthemic. semantic": "phonesthemic, semantic", "easy-to swallow words such as new. “hard,” “soft and": "easy-to-swallow words such as new, “hard,” “soft” and", "slopes. plunging": "slopes, plunging", "mire? It so, you": "mire? If so, you", "baked caulitlower": "baked cauliflower", "the 40s and sos in": "the 40s and 50s in", "in favor ofỗẠỗạsystem": "in favor of “system", "Ishtar Gate??": "Ishtar Gate", "this is me?": "this is me", "(thave provided)": "(have provided)", "(through, onto. from)": "(through, onto, from)", "in a Single paragraph": "in a single paragraph", "reunite subject anc verb": "reunite subject and verb", "at Troy. the blast": "at Troy, the blast", "Adalaide Morris. the": "Adalaide Morris, the", "link togetner": "link together", "“academic ad-words, especially": "“academic” ad-words, especially", "She telt taint, to": "She felt faint, to", "surfeit of ad words": "surfeit of ad-words", "this actionpacked": "this action-packed", "endof-the-bill": "end-of-the-bill", "defy gravity; stringing": "defy gravity, stringing", "pitch me i the mire": "pitch me i’ the mire", "he bid “em.”": "he bid ’em.", "suppling redundant": "supplying redundant", "accompanving nouns": "accompanying nouns", "influencing students” outcomes": "influencing students’ outcomes", "“zombie noun cousins": "“zombie noun” cousins", "pale with griet": "pale with grief", "‘But Bill,” 1 protested": "“But Bill,” I protested", "about Dawkinsại affection": "about Dawkins’ affection", "with ad words,": "with ad-words,", "motor car. It was a": "motor car. . . . It was a", "steering wheel Books": "steering wheel. Books", "this article i am": "this article I am", "recurring patterns in your writing": "recurring patterns in your writing.", "Whether ‘tis": "Whether ’tis", "raked back window?": "raked back window.", "than It really is": "than it really is", "even fun.”": "even fun.", "covers) What happens": "covers). What happens", "new ones for example.": "new ones: for example,", "Banville’s adjective rich": "Banville’s adjective-rich", "you admire or. conversely": "you admire – or, conversely", "handful of scholars From": "handful of scholars. From", "criminology. exploring": "criminology, exploring", "on state crime The": "on state crime. The", "the neo-conservative chil of": "the neo-conservative chill of", "criminology journal al contains": "criminology journal contains", "verb driven, concrete": "verb-driven, concrete", "academic ad-words i is this": "“academic ad-words.” Is this", "ad word addiction": "ad-word addiction", "there ~ collectively": "there – collectively", "Merchunt": "Merchant", "is not straind": "is not strain’d", "ẠỊis mightiest": "’Tis mightiest", "“full participationạiBut": "“full participation.” But", "shorthand forạẠạthe fact": "shorthand for “the fact", "ironically, a linguist has": "ironically, a linguist – has", "the spirits” lessons": "the spirits’ lessons", "double this “This was looked": "double this (“This was looked", "this was balked encompasses": "this was balked”) encompasses", "That ‘-os Show": "That ’70s Show", "old men? “The points": "old men,” he points", "pas sage": "passage", "logorrhoed asỗẠprose": "logorrhoea as “prose", "concrete languagằ": "concrete language”:", "at hrst glance": "at first glance", "pokes tun at": "pokes fun at", "a sentences subject": "a sentence’s subject", "world than there are nowẠạwhat": "world than there are now,” what", "thereclauses lend": "there-clauses lend", "(Sociology)": "[Sociology]", "[Literary studies |": "[Literary studies]", "[History |": "[History]", "Evenin daytime": "Even in daytime", "the farmers” metier": "the farmers’ metier", "too temptingẠồ is": "too tempting”) is", "The third it. like": "The third it, like", "unal alienable": "unalienable", "by contrast. the": "by contrast, the", "pro tests by": "protests by", "about the noun. whereas": "about the noun, whereas", "countingạthe word there”)": "counting “the word there”)", "bit the child) provides": "bit the child”) provides", "are unfairẠỊEasy": "are unfair.” Easy", "(“this word):": "(“this word”);", "not yet In our usage. ": "not yet. In our usage, ", "ongoing activity The": "ongoing activity. The", "Furthermore. it": "Furthermore, it", "dynamic concept In": "dynamic concept. In", "issues of legitimacy. of the": "issues of legitimacy, of the", "resources. if it": "resources, if it", "as we see it It places": "as we see it. It places", "concrete language, Uninspiring verbs stands, places, suggests contribute": "concrete language. Uninspiring verbs (stands, places, suggests) contribute", "prepositional phases": "prepositional phrases", "multiple be verbs": "multiple be-verbs", "their students” illiteracy": "their students’ illiteracy", "and quotations Do not": "and quotations. Do not", "am, is. are": "am, is, are", "(‘He got up": "(“He got up", "following suffixes. able": "following suffixes: able", "ary. ent": "ary, ent", "it, this. that": "it, this, that", "individual ratings Lean -1. Fit": "individual ratings: Lean = 1; Fit", "for Example 7 This": "for Example 7. This", "This 100 word": "This 100-word", "However. the": "However, the", "of zombie nouns” (12)": "of “zombie nouns” (12)", "text box Shorter": "text box. Shorter", "(100 -500": "(100–500", "(500-1000": "(500–1000", "5-7 =": "5–7 =", "8-11 =": "8–11 =", "12-23 =": "12–23 =", "24-63 =": "24–63 =", "“WritersDiet fitness rating for": "“WritersDiet fitness rating” for", "“See fu.l diagnosis.”": "“See full diagnosis.”", "website carefully. especially": "website carefully, especially", "(FAQS)": "(FAQs)", "computer with wif access": "computer with wifi access", "being, been)": "being, been)."}
    SAID = {(74, "Se-verbs"): "Be-verbs", (71, "veros"): "verbs", (17, "despair."): "despair . . .\0", (21, "feeding"): "feeding.\0", (27, "imaginationiẠ"): "imagination.\0", (33, "ourselves"): "ourselves.\0", (20, "ofthe"): "of the", (20, "a®large"): "a ‘large", (32, "giveỗto"): "give “to", (33, "iạiWe"): "(“We", (74, "ba"): "be", (74, "babes"): "babes", (74, "babies"): "babies", (74, "per"): "o’er", (74, "ar"): "at", (37, "fun"): "fun.\0", (37, "fun)"): "fun)", (53, '"honey'): "“honey-colored skin,” “thin arms,” “brown bobbed hair,” “long lashes,” “big bright", (53, "mouth"): "mouth”);", (82, "vérbs"): "verbs", (82, "Fourscore"): "Four score", (25, "educat"): "education",
        (37, "intersperses"): "intersperses “zombie", (45, "(e.g.i"): "(e.g. “a", (53, "Dawkinsồ"): "Dawkins’ elegant", (57, "jou"): "journal", (59, "bagi"): "bag,” it", (59, "readeri"): "readers’ ability", (63, "ạhe"): "“The", (63, "balkedạ"): "balked", (63, "iạỊThis"): "“This", (68, "iạiMany"): "(“Many", (68, "(ithis"): "(“this", (71, "Unispin"): "Uninspiring", (73, "chefồ"): "chefs’ restaurants,", (77, "1nce"): "ance", (77, '"Waste'): "“Waste", (77, "words®"): "words”:", (77, "Verbs:"): "• Verbs:", (81, "pdt,"): "pdf,", (81, "diagnosisẠ"): "diagnosis.”", (81, "pictureiạ"): "picture” view", (69, "ienable"): "alienable", (45, "careồ"): "care”)", (32, "soughtiẠ"): "sought.\0"}
    PLAIN = {(10, "WRITER"), (29, "3"), (37, "("), (55, "effect"), (55, "indispens"), (63, "Cat"), (68, "meanings"), (70, "right"), (77, "words"), (82, "trim")}

    def section(self, title, **k): return super().section(text_of(self.polish([(c, ()) for c in title])), **k)

    def front(self):
        """A library's label covers the author's name on the scan, so draw the cover again: words struck by a marker, on cream."""
        import numpy as np
        W, H, rng = 1094, 1540, np.random.default_rng(7); page = np.ones((H, W, 3)) * (240, 235, 221)
        def smooth(a, k): return np.apply_along_axis(lambda v: np.convolve(np.pad(v, k, mode="edge"), np.ones(2 * k + 1) / (2 * k + 1), "valid"), 0, a)
        def stroke(x0, y0, x1, y1, color):
            h, w = y1 - y0, x1 - x0; ys = np.arange(h); grain = rng.random((h, w)); edge = lambda n, k, a: smooth(rng.normal(size=n), k) * a
            left, right, top, foot = 14 + edge(h, 9, 26), w - 14 + edge(h, 9, 26), 8 + edge(w, 40, 26), h - 8 + edge(w, 40, 26)
            xs, yy = np.meshgrid(np.arange(w), ys); inside = (xs > left[:, None]) & (xs < right[:, None]) & (yy > top) & (yy < foot)
            ends = np.maximum(np.exp(-(xs - left[:, None]) / 14), np.exp(-(right[:, None] - xs) / 9)); seam = np.exp(-((yy - h * .52 - edge(w, 60, 20)) / 3) ** 2) * .3
            ink = np.clip(.7 + .22 * (grain - .5) * 2 + .1 * smooth(rng.normal(size=(h, w)), 2) + np.clip(ends, 0, 1) * .45 + seam, .25, 1)[..., None] * inside[..., None]
            page[y0:y1, x0:x1] = page[y0:y1, x0:x1] * (1 - ink) + np.array(color) * ink
        yellow = (250, 214, 5)
        for s in ((44, 40, 966, 214, yellow), (36, 256, 1044, 436, (22, 176, 220)), (40, 470, 870, 642, (222, 50, 100)), (74, 1210, 660, 1440, yellow)): stroke(*s)
        doc = pymupdf.open(); p = doc.new_page(width=W, height=H); p.insert_image(p.rect, pixmap=pymupdf.Pixmap(pymupdf.csRGB, W, H, page.astype(np.uint8).tobytes(), False))
        font = pymupdf.Font(fontfile="/System/Library/Fonts/Supplemental/Rockwell.ttc"); pen = pymupdf.TextWriter(p.rect)
        for x, y, size, s in ((130, 202, 178, "The"), (130, 412, 178, "Writer’s"), (130, 618, 178, "Diet"), (128, 884, 70, "A Guide to Fit Prose"), (128, 1358, 74, "Helen Sword")): pen.append((x, y), s, font, size)
        pen.write_text(p, color=(.17, .17, .18)); return p.get_pixmap().tobytes("png")

    # Slanting letters look italic when they aren't: these are, only beside others that are.
    LEAN = set("saw way ways every very say saying two own away yet your you vary grow grows sow were are gave easy worry waxy war show who why how was".split())
    BE = set("is am are was were be being been it this that there".split())

    def repair(self, n, rows):
        ws = [w for r in rows for w in r.w]; core = lambda w: re.sub(r"[^a-z]", "", w.t.lower())
        for a, b in zip(ws, ws[1:]):                        # a note's number, read again as a word
            if a.note and re.fullmatch(r"[\d‘’'*°+s_]{1,3}", b.t): b.t = ""
        for r in rows: r.w = [w for w in r.w if w.t]
        ws = [w for r in rows for w in r.w]
        if n not in self.PENNED:
            for w in ws: w.pen = None
        firm = [w.it and core(w) not in self.LEAN for w in ws]
        for i, w in enumerate(ws):
            if core(w) in self.LEAN: w.it = any(firm[j] for j in (i - 1, i + 1) if 0 <= j < len(ws)) and (w.t[-1:] in ",)" or i and ws[i - 1].t[-1:] == ",")
        return rows

    # words spoken of as words, which are set in italics but are too short to be measured
    ITALIC = [r"\b(ad|be|it|that|there|was|which)-(?=word|verb|phrase|clause|quota)", r"look at (it) first", r"imbued (it)\b", r"I get (it)”", r"bag,” (it) equals", r"repetition of (it)\b", r"(\bIt) droppeth", r"beneath: (it)\b", r"(\bIt) blesseth", r"mightiest: (it)\b", r"noun, (it) prevents", r"she caught (it)\b", r"Here, (it)\b", r"window and broke (it)\b", r"Because (it) could", r"employ (it) as", r"nebulous (it)\b", r"as we see (it: It) places the emphasis on what partial participation is not, or not yet\.\d",
        r"(?:first|second|third|double|one) (it)\b", r"^(It) (?:tends|can|appears|is my|is a truth|is interesting)\b", r"expectation and (is)\b", r"novel, (The Sea)", r"about (how, why) and (how often)", r"repeated (its)\b", r"“the word (there)”", r"regard (it) as", r"prose with (it)\b", r"like (it), pulls", r"(?:the )?words? (it)[,:]", r"in crime – (it)\b", r"Use (it) and", r"exploit (its) amb", r"or “(It’s) in", r"predicates, (it) soon", r"pacemaker, (it) causes", r"that (it) is not really", r"does (it) take", r"to do (it) is", r"\] (It) is important", r"\] Is (it) the", r"as (it) does for", r"What is (it) doing", r"find (it) all too tempting”", r"what (it) stands", r"does (it) occur", r"forms of (be)\b", r"two (be) phrases", r"\((be, do, show)\)", r"\((is, am, are, was, were, be, being, been)\)", r"\((is, are, be)\)", r"\((have, do, show)\)", r"such as (grow, fling)\b", r"for example (is, was, are)", r"old standby (is) will", r"We need (is) in", r"when (is and are) become", r"energy than (is and are)", r"verb (was) a whopping", r"^(Is, describes, is to be; are, have been, is)\.", r"^(Is) equals", r"– (see, give, use, enhance) –",
        r"such as (scan, crawl, exploit, retrieve, download, track, locate, suck, chew, parasitize, bore, store, cultivate and interact)\b", r"excalibur, (wrist, mirror)\b", r"(water, hands) or (moon)\b", r"(light, sea anemones)\b", r"such as (ment) or (tion)\b", r"(induce, lead, determine)\b", r"\((of, in, from, with)\)", r"\((of, for, in, by, to)\)", r"\((at, in, on, past, after, up, down, into, of, along, through, until, across, out)\)", r"(slopes, valleys, eyes, brain, finish line, mire)\b", r"(of, of, with, with, in, in, of)\b", r"verb \((is)\)", r"\(a (bug in the rug, a cat on the mat)\)", r"\((shut in, shut out, shut off, shut up)\)", r"(From Russia with Love, On the Waterfront, Outside over There)\b", r"like (in) or (on) to", r"The (of) strings",
        r"(able, ac, al, ant, ary, ent, ful, ible, ic, ive, less, ous)\b", r"\((stands, places, is)\)", r"\((in, to, of, on)\)", r"suffixes:? (ion, ism, ty, ment, ness, ance) or (ence)", r"\((precision) tool", r"(am, is, are, was, were, be, being, been)\.", r"\((Felicity, Namibia)\)", r"\((prism, city, dance)\)", r"(about, above, across, after, against, along, among, around, at, before, behind, below, beneath, beside, between, beyond, by, down, during, for, from, in, inside, into, like, near, of, off, on, onto, out, outside, over, past, since, through, throughout, till, to, toward, under, underneath, until, up, upon, with, within, without)\.", r"Highlight (to) even", r"“(to) run", r"got (up from) the", r"words (it, this, that) and (there)\b", r"with (possess)\b", r"utilize for (use)\b", r"like (make, do) and (use)\b", r"were (taught)\b", r"students (learned)\b", r"such as (distinguish, describe, maintain, argue)\b", r"verb, (depends),", r"nouns – (switchpoints, spark, flash, glance, Helen, Achilles, Troy, blast, stairs, flash, heavens, beach, Egypt)\b", r"such as (decisions, attention) and (consequence)\b", r"such as (tint, taint) and (romp)\b", r"such as (disciplinary, phonesthemic, semantic) and (evaluative)\b", r"such as (new, “hard,” “soft”) and even (fun)\b", r"verbs \((stands, places, suggests)\)", r"ambiguous (its)\b", r"\((scrutinize, dissect, recount, capture)\)",
        r"four pernicious “waste words”: (it, this, that) and (there)\b", r"^The words (it, this, that) and (there)\b", r"nouns \((vase)\)", r"(suck, fall, make, hear, curse, pinch, fright, pitch, lead, bid)\b", r"urchin-shows, mire, firebrand, dark, (way)\)", r"– (that) performs", r"variant (of the) –", r"(That Girl; That ’70s Show; That Darn Cat)!", r"(suffer, take arms, oppose) –", r"(be) verb neutralizes", r"multiple (be) verbs", r"the word (of) occurs", r"\((through, onto, from)\)", r"quo \((in, of, by)\)", r"nominalizing suffixes (tion, ism, ty, ment, ness, ance) or (ence)\b", r"\((specify → specific, institute → institution → institutional)\)", r"\((confine → confinement; reflect → reflection)\)", r"use the word (there) at least", r"of the word (there) except"]
    UPRIGHT = [r"honey-colored( skin,” “)thin( arms,” “)brown bobbed( hair,” “)long( lashes,” “)big bright( mouth”\);)", r"oppose( – )", r"such( as )accurate", r"institutional\.?\)?( In )phrases", r"shut( eyes, on )the", r"conceded that( yes, it)", r"no better( way to)", r"adjectives( such as)"]

    def polish(self, chars):
        out = super().polish(chars); t = text_of(out)
        for on, L in ((True, self.ITALIC), (False, self.UPRIGHT)):
            for p in L:
                for m in re.finditer(p, t):
                    for g in range(1, len(m.groups()) + 1):
                        for i in range(*m.span(g)):
                            if out[i][1][:1] and out[i][1][0][:1] == "@": continue
                            k = tuple(x for x in out[i][1] if x != "i"); out[i] = (out[i][0], (("i",) + k) if on else k)
        return out

    def build(self):
        self.references(); self.begin("Notes"); self.mode = None
        for n in range(8, 89):
            if n in (9, 75, 87) or 83 <= n < 88: continue
            if n in self.OPEN:
                self.end(); self.alone(self.OPEN[n]); self.mode = None
                if m := re.match(r"(\d)\. ", self.OPEN[n]): self.targets[f"chapter {m[1]}"] = self.targets[f"Chapter {m[1]}"] = self.here()["id"]
            rows = [r for r in self.rows(n) if not (re.fullmatch(r"[\W_]*[\divxlVIX]+[\W_]*", r.text) and r.y > 470)]
            if n in self.OPEN: rows = [r for r in rows if r.y > (100 if n == 8 else 60 if n in (10, 72, 76) else 0 if n == 88 else 190)]
            left = min(r.x0 for r in rows if r.x1 - r.x0 > 60 and not r.text.startswith((". ", "• ")))
            for r in rows: r.left = left if n != 67 else 44
            self.page(n, rows)
        self.end(); want = sum(k.startswith("Notes:") for k in self.notes)
        if self.at != want: self.problems.append(("notes", self.at, "of", want))
        self.alone("References"); self.put("p", self.credit)
        for i in range(1, want + 1): self.put("p", [(c, ()) for c in f"{i}. "] + [c for p in self.notes[f"Notes:{i}"]["ps"] for c in p], hang=1)

    def page(self, n, rows):
        prev, sans, charts = None, n in self.SANS, list(self.CHARTS.get(n, ())); k = 0
        while k < len(rows):
            r = rows[k]; k += 1; t = r.text; gap = r.y - prev.y if prev else 0
            if not re.search(r"\w", t): continue
            if t.startswith("mouth”"): self.add(r); prev = r; continue      # a line before it was skipped
            if charts and r.y > charts[0][0]:
                y0, y1, name, color = charts.pop(0); inside = " ".join(x.text for x in rows if y0 < x.y < y1); self.end(); self.mode = None
                if name == "author": self.shot(n, (30, y0, 134, y1), name, "Helen Sword", clean=False, photo=1)
                elif name.startswith("chart"): self.chart(name)
                else: self.shot(n, (rows[0].left - 6, y0, 345, y1), name, inside, clean=not color)
                rows = [x for x in rows if not y0 < x.y < y1]; k = sum(x.y <= y0 for x in rows); prev = None; continue
            if t == "Exercises" or re.match(r"WritersDiet Test (example \d|Instructions)", t):
                if "Instructions" in t: t += " " + rows[k].text; k += 1
                self.end(); self.section(t); self.mode = None; prev = rows[k - 1]; self.targets[t] = self.here()["id"]
                if "example" in t: k = self.sample(n, rows, k); prev = rows[k - 1]
                continue
            if any(t.startswith(h.rstrip("\0")) and (h[-1] != "\0" or t == h[:-1]) for h in self.HEADS) and r.x1 - r.x0 < 250:
                self.end(); self.put("h3", self.polish([(c, ()) for c in t.rstrip(":")])); self.mode = None; prev = r; self.fresh = True; continue
            if n == 76 and t.startswith("Lean"): k = self.table([(x.w, 40) for x in rows[k - 1:k + 6] if x.y < 280], k - 1, 100); prev = None; self.mode = "t"; continue
            if t.startswith("Comments:"): self.end(); self.mode = None; self.new(r); prev = r; continue
            m = re.match(r"([•–-]) " if n == 33 else r"([•.–-]) ", t); verse = t.startswith(self.VERSE) or t.startswith("Poet:")
            if m and r.dx > 6 and (m[1] in "•." or n == 77): self.new(r, drop=2, mk="–" if m[1] in "–-" else "•"); self.mode = "mk"; self.verse = verse
            elif self.mode == "mk" and r.dx > 16 and gap < 21: self.add(r, line=self.verse)
            elif r.dx >= 17 or sans and r.dx >= 9 and (gap > 21 or self.mode == "in"):
                if self.mode == "in" and gap < 21 and self.now: self.add(r, line=self.verse)
                else: self.new(r); self.now[2]["in"] = 1; self.mode = "in"; self.verse = verse
            elif self.mode or r.dx > (9 if sans else 7) or not self.now or gap > 21 or self.fresh: self.new(r); self.mode = None
            else: self.add(r)
            if self.verse and self.mode and self.now: self.now[2]["verse"] = 1
            self.fresh = False; prev = r
    verse = False

    def table(self, rows, k, split):
        """Two columns: what stands left of `split`, and the rest."""
        self.end(); out = []
        for ws, _ in rows:
            a, b = [w for w in ws if w.x0 < split], [w for w in ws if w.x0 >= split]
            if a: out.append([Row(a).chars, Row(b).chars if b else []])
            elif out: out[-1][1] = out[-1][1] + [(" ", ())] + Row(b).chars
            k += 1
        self.put("table", rows=[[squash(self.marks(self.polish(c))) for c in r] for r in out]); return k

    def sample(self, n, rows, k):
        """A passage marked with the five pens, and how it was rated."""
        if n != 74:
            for r in rows[k:next((i for i in range(k, len(rows)) if rows[i].text.startswith(("WritersDiet fitness", "Comments")) or n == 79 and rows[i].y > 200), len(rows))]:
                for w in r.w:
                    c = re.sub(r"[^a-z]", "", w.t.lower()); w.bold = False
                    w.pen = "pink" if c in ("it", "this", "that", "there") else "orange" if c in ("is", "am", "are", "was", "were", "be", "been", "being") else None if w.pen in ("pink", "orange") else w.pen
        else:
            for r in rows:
                for a, w in zip(list(r.w), r.w[1:]):        # two of the marked words can't be read through the ink
                    if (a.t, w.t) == ("what", "I"): w.t = "is"
                    if (a.t, w.t) == ("she", "my"): lost = Word(["is", w.x0 - .5, w.y0, w.x0 - .1, w.y1, 0]); r.w = sorted(r.w + [lost], key=lambda w: w.x0)
            for w in (w for r in rows for w in r.w):
                if w.t.startswith("Be-verbs"): w.pen = "orange"
                elif w.t.lower() in ("will", "be", "is") and rows[k].y < 200: w.pen = "orange" if w.mid < 200 else None
                elif w.pen == "orange": w.pen = "pink" if w.mid > 320 else None
        if n == 74:
            while not rows[k].text.startswith("Be-verbs"): self.new(rows[k]) if self.now is None else self.add(rows[k]); k += 1
            while k < len(rows):
                r = rows[k]; k += 1
                if r.text.startswith("*") : self.new(r); self.now[1] = self.now[1]
                elif rows[k - 2].text.startswith("*"): self.add(r)
                elif r.text.rstrip("*") in ("Be-verbs", "Nominalizations", "Prepositions", "Ad-dictions", "Waste words"): self.end(); self.put("p", [(c, ("b",) + m) for c, m in r.chars]); self.now = None
                elif self.now: self.add(r, line=True); self.now[2]["verse"] = 1
                else: self.new(r); self.now[2]["in"] = 1
            return k
        stop = next((i for i in range(k, len(rows)) if rows[i].text.startswith("WritersDiet fitness")), None); end = stop or next(i for i in range(k, len(rows)) if rows[i].y > 200)
        for i in range(k, end):
            if i == k: self.new(rows[i]); self.now[2]["in"] = 1
            elif re.fullmatch(r"\d+", rows[i].text): self.now[1].append(("\0", ("?note",)))
            else: self.add(rows[i])
        self.end()
        if not stop: return end
        self.put("p", [(c, ("b",)) for c in rows[stop].text]); out = []; k = stop + 1
        while not rows[k].text.startswith("Comments"):
            t = rows[k].text; k += 1; v = next((v for v in self.VALUES if t.endswith(v)), None); pen = next((c for l, c in self.LABELS.items() if t.startswith(l)), None); label = t[:-len(v)].strip() if v else t
            if not v: self.problems.append(("rating", n, t)); continue
            b = ("b",) if label == "Overall" else (); out.append([squash([(c, (f"pen p-{pen}",) if pen else b) for c in label.replace(" / ", "/")]), squash([(c, b) for c in v])])
        if len(out) != 6: self.problems.append(("ratings", n, len(out)))
        self.put("table", rows=out); return k

    def references(self):
        """The numbered sources, which the raised numbers in the text call. Their print is too small to read well, so they were copied out."""
        self.credit = [(c, ()) for c in "All examples of student writing in this book come from open-access internet sites such as www.directessays.com. All otherwise uncredited examples were composed by the author."]
        for i, t in enumerate(REFERENCES.split("\n"), 1): self.note([f"Notes:{i}"], str(i), [[(c, ("i",) * (k % 2)) for k, part in enumerate(t.split("*")) for c in part]])

    def chart(self, name):
        """The scoring charts, as tables."""
        cell = lambda t, *m: squash([(c, m) for c in t]); pen = dict(zip(("Verbs", "Nouns", "Prepositions", "Ad-words", "Waste words"), ("orange", "blue", "green", "yellow", "pink"))); mark = lambda k: f"pen p-{pen[k]}"
        rows = (("<3", "<4", "<14", "<6", "<3", "Lean"), ("3", "4", "14–15", "6–7", "3", "Fit & trim"), ("4", "5", "16–17", "8–9", "4", "Needs toning"), ("5", "6", "18–19", "10–11", "5", "Flabby"), ("6+", "7+", "20+", "12+", "6+", "Heart attack"))
        hits = {"chart-7": {(0, 0), (4, 1), (0, 2), (1, 3), (1, 4)}}.get(name, ()); label = {"chart-blank": "Blank scoring chart (100 words)", "chart-7": "Scoring chart, example 7", "chart-overall": "Overall fitness rating calculation", "chart-7-overall": "Overall fitness rating, example 7"}[name]
        self.put("p", [(c, ("b",)) for c in label])
        if "overall" in name:
            got = {"Verbs": ("Lean", "1"), "Nouns": ("Heart attack", "32"), "Prepositions": ("Lean", "1"), "Ad-words": ("Fit & trim", "2"), "Waste words": ("Fit & trim", "2")} if "7" in name else {}
            table = [[cell("Category", "b"), cell("Fitness rating", "b"), cell("Score", "b")], *([cell(k, mark(k)), *(cell(v) for v in got.get(k, ("", "")))] for k in pen), [[], cell("Total score", "b"), cell("38" if got else "", "b")], [[], cell("Overall fitness rating", "b"), cell("Flabby" if got else "", "b")]]
        else: table = [[*(cell(k, mark(k)) for k in pen), cell("Fitness rating", "b")], *([*(cell(v, *([mark(list(pen)[j])] if (i, j) in hits else [])) for j, v in enumerate(r[:5])), cell(r[5], "b")] for i, r in enumerate(rows))]
        self.put("table", rows=table)


REFERENCES = """Richard Lanham, *Revising Prose*, Third Edition (New York: Macmillan, 1992), 4.
Charles Dickens, *A Tale of Two Cities*, Chapter 1.
William Shakespeare, *Hamlet*, Act III, Scene 1.
John McPhee, “The Founding Fish,” *The New York Times*, 8 December 2002.
R. Fagin, “Inverting Schema Mappings,” *ACM Transactions on Database Systems* 32.4, Article 25 (November 2007): 1.
Mickael Le Gac et al, “Phylogenetic Evidence of Host-specific Cryptic Species in the Anther Smut Fungus,” *Evolution* 61.1 (2007): 15.
Panagiotis G. Ipeirotis et al, “Towards a Query Optimizer for Text-centric Tasks,” *ACM Transactions on Database Systems* 32.4, Article 21 (November 2007): 2.
Richard Leschen and Thomas Buckley, “Multistate Characters and Diet Shifts: Evolution of Erotylidae (Coleoptera),” *Systematic Biology* 56.1 (2007): 97.
Claudia Lapping, “Recodifications of Academic Positions and Reiterations of Desire: Change but Continuity in Gendered Subjectivities,” *Studies in Higher Education* 31:4 (2006): 423.
Robert Morgan, *Sigodlin* (Middletown, CT: Wesleyan University Press, 1990), 58. Quoted by permission of the author.
Kathryn A. Becker-Blease et al, “A Genetic Analysis of Individual Differences in Dissociative Behaviors in Childhood and Adolescence,” *Journal of Child Psychology and Psychiatry* 45.3 (March 2004): 522.
Alison Gopnik, *The Philosophical Baby: What Children’s Minds Tell Us About Truth, Love, and the Meaning of Life* (New York: Farrar, Straus and Giroux, 2009), 50, 53.
Emily Dickinson, Poem 254, in *The Complete Poems of Emily Dickinson*, ed. Thomas H. Johnson (Boston: Little, Brown, 1960), 116.
A. S. Byatt, *Possession: A Romance* (New York: Vintage, 1991), 63.
Dava Sobel, *Longitude* (New York: Penguin, 1996), 4–5.
Helen Sword, “Zombie Nouns,” *The New York Times*, 23 July 2012.
Lori A. Fidler and J. David Johnson, “Communication and Innovation Implementation,” *Academy of Management Review* 9.4 (1984): 704.
William Shakespeare, *A Midsummer Night’s Dream*, Act V, Scene 1.
George Smoot, “Looking for the Big Bang,” in *Galileo’s Commandment: An Anthology of Great Science Writing*, ed. Edmund Blair Bolles (London: Little, Brown, 1999), 239–40.
Kwame Anthony Appiah, *Cosmopolitanism: Ethics in a World of Strangers* (New York: Norton, 2006), xi.
Joan Didion, “On Self Respect,” in *Slouching Towards Bethlehem* (London: Andre Deutsch, 1969), 143–44.
Gary Younge, *The Speech: The Story Behind Dr. Martin Luther King Jr.’s Dream* (Chicago: Haymarket Books, 2013), 118.
Anne Salmond, *The Trial of the Cannibal Dog: Captain Cook in the South Seas* (London: Penguin, 2003), xix–xx.
Robert N. Proctor, “‘-Logos,’ ‘-Ismos,’ and ‘-Ikos’: The Political Iconicity of Denominative Suffixes in Science (or, Phonesthemic Tints and Taints in the Coining of Science Domain Names),” *Isis* 98:2 (2007): 290.
Lanham, *op. cit.*, 5.
Benjamin Robinson, “Socialism’s Other Modernity: Quality, Quantity and the Measure of the Human,” *Modernism/Modernity* 10.4 (2003): 709.
Michele Leggott, “milk and honey taken far far away (ii),” in *Milk & Honey* (Auckland: Auckland University Press, 2005), 44. Quoted by permission of the author.
Michele Leggott, “27,” in *Like This?* (Christchurch: Caxton Press, 1988), 27. Quoted by permission of the author.
Renée Riese Hubert and Judd D. Hubert, “Reading Gertrude Stein in the Light of the Book Artists,” *Modernism/Modernity* 10.4 (2003): 683.
Claire Colebrook, “The Sense of Space: On the Specificity of Affect in Deleuze and Guattari,” *Postmodern Culture* 15.1 (2004): par. 2.
Adalaide Morris, *How to Live/What to Do: H.D.’s Cultural Poetics* (Urbana: University of Illinois Press, 2003), 79.
Glen David Gold, *Carter Beats the Devil* (New York: Hyperion, 2001), 91.
William Shakespeare, *The Tempest*, Act II, Scene 2.
Josipa Roksa, “Does the Vocational Focus of Community Colleges Hinder Students’ Educational Attainment?” *Review of Higher Education* 29.4 (2006): 499.
Vladimir Nabokov, *Lolita* (New York: Berkley Books, 1977), 14.
William Shakespeare, *Romeo and Juliet*, Act II, Scene 2.
Richard Dawkins, obituary for W. D. Hamilton, in *The Independent*, 3 October 2000.
John Banville, *The Sea* (London: Picador, 2005), 6.
Russell Hogg, “Criminology, Crime and Politics Before and After 9/11,” *Australian and New Zealand Journal of Criminology* 40:1 (2007): 83.
William Shakespeare, *The Merchant of Venice*, Act VI, Scene 1.
Jean Lave and Etienne Wenger, *Situated Learning: Legitimate Peripheral Participation* (Cambridge: Cambridge University Press, 1991), 35.
Bruce Tesar, “Using Inconsistency Detection to Overcome Structural Ambiguity,” *Linguistic Inquiry* 35.2 (2004): 231.
Rachel Oberter, “Esoteric Art Confronting the Public Eye: The Abstract Spirit Drawings of Georgiana Houghton,” *Victorian Studies* 48.2 (2005): 223.
“High Anxiety in the Andes,” *Journal of Democracy* 12.2 (2001): 5. Unsigned editorial.
William Shakespeare, *Twelfth Night*, Act III, Scene 2.
http://en.wikipedia.org/wiki/Logorrhoea; accessed March 2007. (This entry has since been revised, and the quoted passage has disappeared.)
William Shakespeare, *The Winter’s Tale*, Act V, Scene 2.
Emily Dickinson, Poem 2, in *The Complete Poems of Emily Dickinson*, ed. Thomas H. Johnson (Boston: Little, Brown, 1960), 4.
Mark Sainsbury, “Is There Higher-Order Vagueness?” *Philosophical Quarterly* 41.163 (1991): 168.
Stephen Wolfram, *A New Kind of Science* (Champaign: Wolfram Media, 2002), 784.
Margarita Estévez-Abe, “Gender Bias in Skills and Social Policies: The Varieties of Capitalism Perspective on Sex Segregation,” *Social Politics: International Studies in Gender, State and Society* 12.2 (2005): 184.
Tony Jackson, “Writing and the Disembodiment of Language,” *Philosophy and Literature* 27.1 (2003): 117–18.
Judith Butler, “Giving an Account of Oneself,” *Diacritics* 31.4 (2001): 22–23.
Loren C. Eiseley, “Little Men and Flying Saucers,” *Harper’s* 206.1234 (March 1953): 86.
Geoff Cunfer, “Manure Matters on the Great Plains Frontier,” *Journal of Interdisciplinary History* 34.4 (2004): 539.
Jeff Karon, “Deception and Intentional Transparency: The Case of Writing,” *Philosophy and Literature* 27.1 (2003): 134.
Sandra M. Gilbert and Susan Gubar, *The Madwoman in the Attic: The Woman Writer and the Nineteenth-Century Literary Imagination* (New Haven: Yale University Press, 1979), 337.
Lave and Wenger, *op. cit.*, 35.
William Shakespeare, *The Taming of the Shrew*, Act III, Scene 2; *Othello*, Act I, Scene 3; *A Midsummer Night’s Dream*, Act III, Scene 2; *Richard III*, Act IV, Scene 1; *Hamlet*, Act III, Scene 1.
Stephanie Gilmore and Elizabeth Kaminski, “A Part and Apart: Lesbian and Straight Feminist Activists Negotiate Identity in a Second-Wave Organization,” *Journal of the History of Sexuality* 16:1 (2007): 99."""


def find(path):
    if Path(path).suffix.lower() != ".pdf": return None
    try: d = pymupdf.open(path); key = d.metadata.get("keywords") or ""
    except Exception: return None
    return next((b for k, b in (("emperorsnewcloth0000grav", Graves), ("writersdietguide0000swor", Diet)) if k in key), None)
