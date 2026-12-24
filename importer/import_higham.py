"""John Higham, Strangers in the Land (2nd edition, Atheneum), from the Internet Archive's scan.

The PDF is pictures of pages over an old, poor layer of text. Vision reads the pictures again, twice,
and where one reading is doubtful the other and the old layer decide (scan.py, and `settle` here).
A note opens where its number stands; the notes are also a chapter at the back, as in the book.
"""
import json, re, statistics
from collections import Counter
from copy import copy
from difflib import SequenceMatcher
from multiprocessing import Pool
from pathlib import Path
import pymupdf
from common import Joiner, near, squash
from scan import PLAIN, gather, scan

OFFSET = 20                     # so that the preface, on pages in roman numerals, comes before page 1
PREFACE, OPENING = range(8, 11), 15
PLATES = range(226, 234)        # eight pages of pictures, not numbered, between pages 212 and 213
FIRST = {1: 16, 2: 25, 3: 48, 4: 81, 5: 119, 6: 144, 7: 171, 8: 207, 9: 255, 10: 285, 11: 321}
NOTES, BIBLIOGRAPHY, INDEX = 352, 420, 434
END = 453                       # after it come the publisher's advertisements
WORDS = ["One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven"]
ITALIC = range(10, 23)
# What each plate holds, top to bottom: pictures (some printed sideways) and the words under them.
PICTURES = {
    226: [("pic", (6, 9, 284, 99)), ("cap", (0, 101, 294, 156)), ("pic", (7, 160, 284, 501))],
    227: [("pic", (14, 14, 262, 188)), ("cap", (200, 0, 294, 13)), ("pic", (10, 276, 270, 520)), ("cap", (200, 521, 294, 540)), ("cap", (0, 194, 294, 268))],
    228: [("pic", (24, 0, 277, 372), 90), ("cap", (0, 378, 294, 464))],
    229: [("pic", (5, 8, 288, 379)), ("cap", (0, 385, 294, 437))],
    230: [("pic", (8, 3, 285, 366)), ("cap", (0, 373, 294, 426))],
    231: [("pic", (14, 4, 194, 213)), ("cap", (198, 180, 294, 202)), ("pic", (98, 302, 288, 510)), ("cap", (0, 455, 97, 496)), ("cap", (0, 228, 294, 284))],
    232: [("pic", (2, 8, 277, 362)), ("cap", (0, 385, 294, 472))],
    233: [("pic", (6, 4, 292, 310)), ("cap", (0, 320, 294, 360))],
}


def printed(n):
    """The number printed on a page of the PDF, plus OFFSET."""
    return n - 3 if n < 15 else n - (21 if n > 233 else 13) + OFFSET


def text_of(chars): return "".join(c for c, _ in chars)
def same(a, b): return a.translate(PLAIN) == b.translate(PLAIN)


# Checked against the enlarged pictures of every note number (printed page: the word before it).
MISSED = {56: "equality.", 167: "it.", 180: "foe.", 193: "men.", 224: "disorder.", 242: 'kiss."', 261: 'birth."', 262: "ruin.", 277: "stock."}
TRAILING = {56, 193, 262, 277}                      # the quotation ends in dots, then the mark
FALSE = {40: ["Gospel"], 45: ["stress"], 80: ["A.P.A"], 81: ["A.P"], 133: ["race"], 176: ["end"], 64: ["a"], 231: ["Palmer"], 258: ["coercion"], 264: ["Chapter", "New"]}
STARS = {141: "comparisons", 228: "1918", 304: "centers"}      # the book's only footnotes
# Notes whose own number was misread or lost (PDF page: what the line opens with, and its number).
SMUDGED = {352: (">.", 7), 363: ("so.", 50), 370: ("So.", 50), 373: ("1or.", 101), 411: ("6-", 67), 416: ("Brinley,", 48)}
SMUDGED2 = {370: ("^6.", 56)}
SCRAPS = {46: "sinly", 145: "bedes", 158: "al,", 174: "puser", 177: "feel"}     # bits of a line read twice
# Short last lines Vision passed over, down each page.
LOST = {356: ["698."], 358: ["p. 6."], 361: ["375."], 362: ["p. 18."], 371: ["331.", "317."], 382: ["133-45."], 383: ["107."], 386: ["62-63."], 387: ["307."], 390: ["1952)."], 391: ["296."],
    392: ["1914.", "321."], 398: ["61-67."], 400: ["136."], 401: ["147.", "18-23."], 407: ["330."], 408: ["1304."], 409: ["270.", "65."]}
# Slips no rule catches, each checked against the picture of its page.
SLIPS = [x.split(" > ") for x in """
Social Gospel,\u00bb Pass > Social Gospel." Pass|and\u1ea1break > and "break|immigrant\u1ebecritics > immigrants' critics|visa'\u1eb1from > visa" from|Ideasi\u1ea1iJournal > Ideas," Journal
Legislation (6\u2039 p. Cong. > Legislation (61 Cong.|space'\u00bf" see > space" see|5/^? Annual > 51st Annual|I.R.L.\u1ea1 Oct > I.R.L.," Oct|Worker\u1ebeournal > Workers' Journal
Panic, 19\u00bb Harper > Panic," Harper|3073\u20137\u0119 > 3073\u201374.|\u0130bid. > Ibid.|2^2\u201333 > 232\u201333|367\u0161\u017a > 367|\u00be8 More > More|spring of 1806 > spring of 1896
group"a sep > group "a sep|Frank a"typ > Frank a "typ|A. merican > American|trolics > frolics|selfcontained > self-contained|a amarvelous > a marvelous|tounded > founded|Komanist > Romanist|churchoperated > church-operated
Kepublican > Republican|Kegional > Regional|homogencous > homogeneous|a aseries > a series|eftectively > effectively|fourished > flourished|nexibility > flexibility|empirebuilders > empire-builders|Ouilook > Outlook
biologistsgave > biologists gave|dehned > defined|unA merican > un-American|nativisin > nativism|conservausm > conservatism|Teutonisin > Teutonism|tunctioning > functioning|ofhcers > officers|r\u00e9gime in hassia > r\u00e9gime in Russia
torbidding > forbidding|vermininfested > vermin-infested|Luropeans > Europeans|htted > fitted|Boisheviks > Bolsheviks|midtwenties > mid-twenties|Kyobei > Kyohei|Probibit > Prohibit|Rairoads > Railroads|Kowland > Rowland
Schauffer Taking > Schauffler, Taking|Cedar Kapids > Cedar Rapids|1 ranscript > Transcript|Iransplanted > Transplanted|eacherously rolonged > eacherously prolonged|opinionmakers > opinion-makers|Rowland 1. > Rowland T.|II Progresso > Il Progresso
nd-tumble > and-tumble|in deportation the nation > In deportation the nation|Im.migration Investigation (52 i Sess., 2090), 694 > Immigration Investigation (52 Cong., 1 Sess., House Report 2090), 681-694
1900), I; > 1900), 1;|White, 'Election > White, "Election|Moffett, 'Little > Moffett, "Little|Kellor, ''Eng > Kellor, "Eng
"scum' > "scum"|"old' > "old"|"Slavic' > "Slavic"|Century," " New > Century," New|I.R.L.," ," March > I.R.L.," March|1873\u20131874i Menn > 1873\u20131874," Menn|1906i (State > 1906" (State|Rowland Lappan > Rowland Tappan|States, i Lipp > States," Lipp
Press, ' 175 > Press," 175|crimes' of > crimes" of|Immigration' and "Lynch > Immigration" and "Lynch|Wisconsin, Wisconsin Mag > Wisconsin," Wisconsin Mag|Immigration, 612 > Immigration," 612|Ourselves Atlantic > Ourselves," Atlantic|Victory, World's > Victory," World's
I.W.W. Forum > I.W.W." Forum|Growers, Pacific > Growers," Pacific|Sweeney Mental > Sweeney, "Mental|Matthews, The Anglo > Matthews, "The Anglo|Brinley, Shall We > Brinley, "Shall We|(guilt by assoc > ("guilt by assoc|News,"is > News, "is|Malin,"Space > Malin, "Space
(or "Gothic) > (or "Gothic")|crime, said a > crime," said a|"operatives pried > "operatives" pried|"Protocols' reached > "Protocols" reached|heroes to live in? " > heroes to live in.'|'survival of the fittest. > 'survival of the fittest.'|"hey protested > they protested|143\u201345, 1990 > 143\u201345, 199.|3\u20134- . , Cong., House Report 681- > 3\u20134.
; vequota bill > ; vetoes quota bill|Moderh > Modern
$roo,- ooo > $100,000|ad boc > ad hoc|priests'windows > priests' windows|sausagesi > sausages.|think oi E > think of E|at avereur of > at an hour of|unless ot course > unless of course|urvan sin > urban sin|resultsraces > results\u2014races
repoits > reports|ol Nations > of Nations|2669 ft. > 2669 ff.|Sinith > Smith|Cabill > Cahill|Capeh > Capen|Conventon > Convention|see Ibe New Internation l > see The New International|Wash-Ington > Washington|Lammany > Tammany
easter 1 social > eastern social|law of 192 1 > law of 1921|chapter 1 pass > chapter I pass|Horace BushiThe True Wealth neWel of Nations, Clark > Horace Bushnell, "The True Wealth or Weal of Nations," Clark
280, 3\u20134 > 280, 314|79. 343 > 79, 343|\u2014Passing 274 314 of the > \u2014\u2014Passing of the|mentioned, 265, 266, > mentioned, 265, 266, 274, 314
Waldo, 21, 65, > Waldo, 21, 65, 131
1924), 146, > 1924), 146, 171.|Kinzer, "A.P.A." 414 > Kinzer, "A.P.A.," 339\u201348, 366\u201367, 414|XIX (1908), and "The Tend > XIX (1908), 755, and "The Tend|bill, 309, pushes > bill, 309, 311, 368; pushes
estimate to $1, > estimate to $1,500.|protessing > professing|manners and customs. > manners and customs. .|most widely related. > most widely related. .|. . the old cry > . . . the old cry|Celt and It Roman > Celt and Roman|should mix. Pa. The > should mix. . . . The|normalcy normalcy > normalcy|throwbacks. . You > throwbacks. . . . You|species, are you" > species, are you?"|more,"says > more," says
casily > easily|carly > early|casy > easy|castern > eastern|over-fow > over-flow|brief furry > brief flurry|fre arm > fire arm|knite > knife|retusing > refusing|the lowa > the Iowa|and lyler > and Tyler|tutile > futile|I hey > They
Berthoft > Berthoff|Koy L. > Roy L.|, Imigration > , Immigration|ALVII > XLVII|AXIX > XXIX|IIl. > Ill.|Lec, Joseph > Lee, Joseph|LeonE. > Leon E.|, PP. > , pp.
""".strip().replace("\n", "|").split("|")]
LOOKALIKE = str.maketrans("МауоОІерсбЗзгİóÓõ×", "MayoOIepc6332I666x")


def latin(t):
    """Vision sometimes answers with a Cyrillic or Turkish letter that looks like the one printed."""
    if re.search(r"[\dıбЗзгÓóỐ]", t) and not re.search(r"[A-HJ-NP-RT-Za-kmnp-zéạỊẠẾ]", t):
        t = t.translate(LOOKALIKE).replace("Ố", "6").replace("ı", "1"); t = re.sub(r"(?<=\d)°", "0", t); t = re.sub(r"(?<=\d)[Il]|[Il](?=\d)", "1", t)
    elif not re.search(r"[ạỊẠẾ]", t): t = t.translate(LOOKALIKE) if re.search(r"[Мау]", t) else t.replace("ı", "i")
    t = re.sub(r"^[•.]{2,3}$", lambda m: " ".join("." * len(m[0])), t).replace("•", ".") if re.fullmatch(r"[•.]+", t) else t
    t = re.sub(r"^!!(?=,|$)", "II", t); t = re.sub(r"^!II", "III", t)
    return re.sub(r"(?<=[\dA-Za-z])•", ".", t)


class Word:
    def __init__(self, w): self.t, self.x0, self.y0, self.x1, self.y1, self.slant = w; self.mark = self.shape = None; self.old = False; self.said = self.t; self.t = latin(self.t); self.it = False
    @property
    def mid(self): return (self.y0 + self.y1) / 2


class Row:
    def __init__(self, words, left=0):
        self.w = sorted(words, key=lambda w: w.x0)
        self.x0, self.x1 = self.w[0].x0, max(w.x1 for w in self.w)
        self.y = statistics.median(w.mid for w in self.w); self.h = statistics.median(w.y1 - w.y0 for w in self.w)
    @property
    def text(self): return text_of(self.chars)
    @property
    def chars(self):
        out = []
        for i, w in enumerate(self.w):
            it = ("i",) if w.it else ()
            if i: out.append((" ", it if self.w[i - 1].it else ()))
            out += [(c, it) for c in w.t]
            if w.mark: out.append((w.mark, ("note",)))
        return out
    def number(self, n, instead, edge):
        """Give a note the number it lost, in place of its first word or before it."""
        w = copy(self.w[0]); w.t, w.mark, w.it = f"{n}.", None, False
        self.w = [w, *self.w[1 if instead else 0:]]; self.x0 = edge


def BOX(w): return w.x0, w.y0, w.x1, w.y1


class Page:
    """One page's words, settled between the three readings."""
    def __init__(self, n, raw, log, count):
        self.n, self.log, self.count = n, log, count
        self.ups, self.long, self.words = [], [], []
        for k, l in enumerate(raw["lines"]):
            ws = [Word(w) for w in l["w"]]; self.words += ws
            for w in ws: w.line = k
            for i, f in l["fig"].items(): ws[int(i)].shape = f
            self.ups += [(*u, l["box"][1], l["box"][3]) for u in l["up"]]; self.long += [(*d, l["box"][1], l["box"][3]) for d in l["long"]]
        self.others = [[(latin(w[0]), (w[1] + w[3]) / 2, (w[2] + w[4]) / 2, w[1], w[3]) for w in raw[k]] for k in ("again", "old")]
        self.half = 999                                     # the gutter between the index's columns moves from page to page
        if n >= INDEX:
            over = {x: sum(w.x0 < x < w.x1 for w in self.words) for x in range(125, 172)}
            free = [x for x in over if over[x] == min(over.values())]
            runs = []
            for x in free: runs[-1].append(x) if runs and x - runs[-1][-1] == 1 else runs.append([x])
            best = max(runs, key=len); self.half = (best[0] + best[-1]) / 2
        self.near = []
        for k in self.others:
            self.near.append({})
            for o in k: self.near[-1].setdefault(int(o[2] // 10), []).append(o)
        self.garbled()
        self.marks()
        self.corrections()
        for w in self.words: self.settle(w)
        self.rescue()

    def garbled(self):
        """Put each word on the line of the old layer it stands on, since that layer's lines are steady. Then mend the lines
        Vision read twice, lost or garbled even when it read them alone, which the old layer has with its own small mistakes."""
        def said(ws): return re.sub(r"[^A-Za-z0-9]", "", "".join(w.t for w in sorted(ws, key=lambda w: w.x0)))
        def like(a, b): return SequenceMatcher(None, said(a), said(b), False).ratio()
        def share(ws): ws = [re.sub(r"\W", "", w.t).lower() for w in ws]; ws = [w for w in ws if w.isalpha()]; return sum(self.count[w] > 2 for w in ws) / max(1, len(ws))
        half = self.half; lost = list(LOST.get(self.n, ()))
        old = [Word([o[0], o[3], o[2] - 5, o[4], o[2] + 5, 0]) for o in self.others[1]]
        rows = [r for side in (0, 1) for r in gather([w for w in old if (w.x0 > half) == bool(side)], BOX)]
        on = [[] for _ in rows]
        for w in self.words:
            best = min(((abs(min(r, key=lambda x: abs(x.x0 - w.x0)).mid - w.mid), i) for i, r in enumerate(rows) if (r[0].x0 > half) == (w.x0 > half)), default=(99, 0))
            if best[0] < 5.6: on[best[1]].append(w)
        for row, now in zip(rows, on):
            lines = {}
            for w in now: lines.setdefault(w.line, []).append(w)
            for a in list(lines):                           # two readings of one line
                for b in list(lines):
                    if a < b and a in lines and b in lines:
                        ax, bx = ((min(w.x0 for w in lines[k]), max(w.x1 for w in lines[k])) for k in (a, b))
                        if min(ax[1], bx[1]) - max(ax[0], bx[0]) < 15: continue
                        def fit(k, x): return like(lines[k], [w for w in row if x[0] - 4 < (w.x0 + w.x1) / 2 < x[1] + 4]) * min(1, (x[1] - x[0]) / max(ax[1] - ax[0], bx[1] - bx[0]) + .3)
                        worse = a if fit(a, ax) < fit(b, bx) else b
                        self.log.append(("read twice", self.n, " ".join(w.t for w in lines[worse]))); gone = lines.pop(worse); self.words = [w for w in self.words if w not in gone]; now[:] = [w for w in now if w not in gone]
            for w in now:
                level = min(row, key=lambda x: abs(x.x0 - w.x0)).mid; w.y0, w.y1 = level - (w.y1 - w.y0) / 2, level + (w.y1 - w.y0) / 2
            letters = len(re.findall(r"[A-Za-z]", "".join(w.t for w in row)))
            if not now and letters < 3 and lost:
                w = row[0]; w.t = lost.pop(0); w.x1 = row[-1].x1; w.line = -1; self.words.append(w); continue
            if not now and letters < 3 and self.n > 15: self.log.append(("nothing here", self.n, round(row[0].mid), round(row[0].x0), " ".join(w.t for w in row)))
            if self.n < 16 or letters < 3 or now and (letters < 9 and self.n < NOTES or like(now, row) > .8): continue
            ok = share(row) > (.6 if now else .3) and share(row) > share(now) - .05
            self.log.append(("old line" if ok else "bad line?", self.n, " ".join(w.t for w in sorted(now, key=lambda w: w.x0)), " ".join(w.t for w in row)))
            if ok:
                for w in row: w.t = w.t.replace("''", '"').replace("^", ""); w.old = True; w.line = -1
                self.words = [w for w in self.words if w not in now] + row

    def corrections(self):
        page = printed(self.n) - OFFSET
        if self.n in SCRAPS:
            scrap = {w.line for w in self.words if w.t == SCRAPS[self.n]}; self.words = [w for w in self.words if w.line not in scrap]
            if len(scrap) != 1: self.log.append(("scrap", self.n, len(scrap)))
        for w in self.words:
            if page == 64 and w.t.startswith("areas\u1ea1"): w.t = "areas."; w.mark = "?"; self.words.append(new := copy(w)); new.t, new.mark, new.x0 = "In", None, w.x1 + 1
            if page == 64 and w.mark and w.t[:1] == "a" and len(w.t) < 5: w.mark = None; w.t = "a"
            if page == 77 and w.t.startswith("language"): w.t = "language. . . ."; self.words = [x for x in self.words if not (near(x.mid, w.mid, 5) and x.x0 > w.x0 + 5)]; w.mark = "?"
            if w.mark and any(w.said == f or len(f) > 1 and w.said.lstrip('"').startswith(f) for f in FALSE.get(page, ())): w.mark = None; w.t = latin(w.said); w.it = False
            if w.mark and page in STARS and w.t.startswith(STARS[page]): w.mark = "*"
            if page == 167 and w.t.startswith("it\u1ea1"): w.t = "it."
        if page in MISSED:
            hits = [w for w in self.words if w.t == MISSED[page] or w.t.rstrip("*°'\"") == MISSED[page].rstrip('"') and not w.mark]
            if len(hits) != 1: self.log.append(("missed mark", page, MISSED[page], len(hits)))
            for w in hits[-1:]:
                after = [x for x in self.words if near(x.mid, w.mid, 4) and x.x0 > w.x0 + 3 and not re.search(r"[A-Za-z]", x.t) and x.x0 - w.x1 < 45]
                if page in TRAILING or any(re.fullmatch(r"\d+", x.t) for x in after): self.words = [x for x in self.words if x not in after]
                w.t = MISSED[page] + (' . . ."' if page in TRAILING else ""); w.mark = "?"

    def known(self, t): return self.count[re.sub(r"\W", "", t).lower()]

    def rescue(self):
        """The pictures have lost slivers near the binding. The old layer was read before that, so take the missing words from it."""
        for t, x, y, x0, x1 in self.others[1]:
            if not re.search(r"[A-Za-z]{2}|^[aAI]$", t) or self.known(t) < 3: continue
            line = [w for w in self.words if near(w.mid, y, 5) and (w.x0 > self.half) == (x0 > self.half)]
            if not line or any(min(w.x1, x1) - max(w.x0, x0) > .25 * (x1 - x0) for w in line) or any(near((w.x0 + w.x1) / 2, x, 3) for w in line): continue
            w = min(line, key=lambda w: abs(w.x0 - x0)); new = Word([t, x0, w.y0, x1, w.y1, w.slant]); self.words.append(new); self.log.append(("rescued", self.n, t, w.t))

    def said(self, w, k):
        """What another reading has in the same place."""
        return "".join(o[0] for o in sorted((o for y in range(int(w.mid // 10) - 1, int(w.mid // 10) + 2) for o in self.near[k].get(y, ()) if w.x0 - 1 < o[1] < w.x1 + 1 and near(o[2], w.mid, 5)), key=lambda o: o[3]))

    def marks(self):
        """Group the raised digits, and find the word each number follows. Raised quotation marks are narrower."""
        groups = []
        for u in sorted((u for u in self.ups if 2.3 < u[3] < 7 and 1.2 < u[2] < 4.6 and u[1] - u[0] < 8), key=lambda u: (u[4], u[0])):
            g = groups[-1] if groups else None
            if g and g["y0"] == u[4] and -.6 < u[0] - g["x1"] < 1.3: g["x1"] = u[1]; g["n"] += 1
            else: groups.append({"x0": u[0], "x1": u[1], "y0": u[4], "y1": u[5], "n": 1})
        self.quotes = [g for g in groups if g["n"] == 2 and 2.9 < g["x1"] - g["x0"] < 4.25]
        for g in groups if 15 < self.n < NOTES else ():
            wide = g["x1"] - g["x0"]
            if not (g["n"] == 1 and 1.8 <= wide <= 2.7 or g["n"] > 1 and 4.25 < wide < 9): continue
            line = [w for w in self.words if g["y0"] - 1.5 < w.mid < g["y1"] + 1.5]
            before = [w for w in line if w.x0 < g["x0"] - 3]
            if not before: continue
            w = max(before, key=lambda w: w.x0); at = (g["x0"] + g["x1"]) / 2
            if w.x1 - g["x1"] > 5 and not (re.search(r"[^\x00-\x7f]", w.t) or re.search(r"[.,;:?!][^A-Za-z]*[A-Z]", w.t)): continue      # a letter's own mark, inside a word
            old = self.said(w, 1)
            if not re.search(r"[^A-Za-z0-9(-]", w.t[1:] + old[1:]) and at < w.x1: continue
            w.beside = [m[0] for x in line if x is not w and abs((x.x0 + x.x1) / 2 - at) < 4 for t in (x.t, self.said(x, 0)) if (m := re.fullmatch(r"\d{1,2}", t))]
            for x in [x for x in line if x is not w and abs((x.x0 + x.x1) / 2 - at) < 4 and x.x1 - x.x0 < 12 and not re.fullmatch(r"[a-z]{2,}|[AI]", x.t)]: self.words.remove(x)
            w.quoted = any(near(q["y0"], g["y0"], .1) and -1 < g["x0"] - q["x1"] < 4.5 for q in self.quotes)
            w.mark = "?"; w.at = at; w.span = (g["x0"], g["x1"]); self.close(w, g)

        # Some marks touch a letter or lie on a sloping line. The other readings still show something after the full stop.
        for w in self.words if 15 < self.n < NOTES else ():
            if w.mark or not re.search(r"[A-Za-z]{2}|\d", w.t): continue
            old = self.said(w, 1)
            if re.search(r"""[.,;:?!)]["']*[*^°®©][^A-Za-z]*$""", old) or re.search(r"""[A-Za-z][.,;:?!]["']*(\d{1,2}|[*°®©]|[^\x00-\x7f—–’”]+)$""", w.t):
                self.log.append(("mark from the readings", self.n, w.said, old))
                after = [x for x in self.words if near(x.mid, w.mid, 4) and 0 < x.x0 - w.x1 + 3 < 12 and re.fullmatch(r"\d{1,2}|[^A-Za-z\d.,—–-]{1,2}", x.t)]
                w.beside = [x.t for x in after if x.t.isdigit()]
                for x in after: self.words.remove(x)
                w.quoted = '"' in w.t or any(near((q["y0"] + q["y1"]) / 2, w.mid, 4) and w.x1 - 14 < q["x0"] < w.x1 + 1 for q in self.quotes)
                w.mark = "?"; w.at = w.x1; self.close(w, {"x1": w.x1})

    def close(self, w, g):
        """The word a note's number follows, without what the readings made of the number."""
        a, b, c = w.t, self.said(w, 0), self.said(w, 1)
        w.seen = w.beside + [m[1] for t in (a, b) if (m := re.search(r"(\d{1,2})$", t))]
        def core(t):
            if m := re.match(r"(.*?)([a-zA-Z]?)[^\x00-\x7féèêç]", t): t = m[1] + (m[2] if self.known(m[1] + m[2]) > self.known(m[1]) else "")      # "destroyediẠi"
            t = re.sub(r"(?<=[.,;:?!)\]])[^A-Za-z.,;:?!)\]]*[a-z]?$", "", t)
            if m := re.match(r"(.*[A-Za-z0-9%)\]][.,;:?!)\]]+)(?=[^A-Za-z]*$)", t): return m[1]
            return re.sub(r"[^A-Za-z]+$", "", t) or t
        if w.x1 - g["x1"] > 5:                              # the space after the number was lost, so two words are one
            m = re.search(r"([A-Z][A-Za-z'-]*[,.;:]?)$", a)
            if m and m.start():
                x = Word([m[1], g["x1"] + 2, w.y0, w.x1, w.y1, w.slant]); self.words.append(x)
                a = a[:m.start()]; b = re.sub(re.escape(m[1]) + "$", "", b); c = re.sub(re.escape(m[1]) + "$", "", c); w.x1 = g["x1"]
        ca, cb, cc = core(a), core(b), core(c)
        whole = [x for x in (ca, cb, cc) if x[-1:] and x[-1] in ".,;:?!)]" and (self.known(x) or re.search(r"\d", x))]
        w.mark = "?" + (w.seen[0] if w.seen else "")
        w.t = max(whole, key=lambda x: (whole.count(x), self.known(x))) if whole else ca if ca in (cb, cc) else cb
        if w.t not in (cb, cc): self.log.append(("word before a note", self.n, w.said, b, c, w.t))
        if w.quoted: w.t += '"'
        elif w.t[-1:].isalnum(): self.log.append(("no stop before a note", self.n, w.said, b, c, w.t))

    def settle(self, w):
        if w.mark: return
        a, b, c = w.t, self.said(w, 0), self.said(w, 1)
        if b and c and same(b, c) and not same(a, b): w.t = b
        elif not re.search(r"\d", a) and self.known(a) < 4:
            for x in (b, c):
                if len(x) > 2 and abs(len(x) - len(a)) < 3 and self.known(x) > 9 + 5 * self.known(a) and re.fullmatch(r"[\"'(\[]*[A-Za-z'-]+[.,;:?!)\"'\]-]*", x) and re.search(r"[A-Za-z]", a) and SequenceMatcher(None, a.lower(), x.lower()).ratio() > .5:
                    self.log.append(("spelling", self.n, a, x)); w.t = x; break
        elif c and a.lower() != c.lower() and self.known(c) > 40 * max(1, self.known(a)) and len(a) < 4 and w.x0 < 35: self.log.append(("spelling", self.n, a, c)); w.t = c
        if re.search(r"\d.*\d|\do'|[iIl]\d", w.t) and not re.search(r"[A-Za-z]{3}", w.t):
            w.t = re.sub(r"(?<=[\diIl])[oO](?=[\do'’]|$)", "0", w.t); w.t = re.sub(r"(?<![A-Za-z])[iIl](?=\d\d)|(?<=\d)[iIl](?=\d)", "1", w.t)
        if w.shape and re.search(r"\d", w.t): self.figures(w, b, c)
        for q in self.quotes:                               # Vision often reads a double quotation mark as a single one
            if near((q["y0"] + q["y1"]) / 2, w.mid, 3) and w.x0 - 2 < (q["x0"] + q["x1"]) / 2 < w.x1 + 2 and '"' not in w.t and "'" in w.t:
                at = 0 if q["x0"] - w.x0 < w.x1 - q["x1"] else len(w.t) - 1
                i = min((i for i, ch in enumerate(w.t) if ch == "'"), key=lambda i: abs(i - at))
                if abs(i - at) < 3: w.t = w.t[:i] + '"' + w.t[i + 1:].lstrip("'")
        if re.search(r"[^\x00-\x7f—–’‘“”éèêëáàâäöüçñóô£§½¼¾]", w.t): self.log.append(("odd", self.n, w.t, b, c))
        elif re.search(r"\d", w.t) and not (same(w.t, b) or same(w.t, c)): self.log.append(("digits", self.n, w.t, b, c))
        for d in self.long:
            if d[2] - 1.5 < w.mid < d[3] + 1.5 and w.x0 - 1 < (d[0] + d[1]) / 2 < w.x1 + 1 and "-" in w.t:
                want = ((d[0] + d[1]) / 2 - w.x0) / (w.x1 - w.x0) * len(w.t)
                i = min((i for i, ch in enumerate(w.t) if ch == "-"), key=lambda i: abs(i - want)); w.t = w.t[:i] + "—" + w.t[i + 1:]
        if c and "—" in c and "—" not in w.t and "-" in w.t and re.sub(r"\W", "", c) == re.sub(r"\W", "", w.t):
            i = c.index("—"); j = min((k for k, ch in enumerate(w.t) if ch == "-"), key=lambda k: abs(k - i)); w.t = w.t[:j] + "—" + w.t[j + 1:]
        w.t = re.sub(r"(?<=\d)-(?=\d)", "–", w.t)

    def figures(self, w, *others):
        """Check a number against the shapes of its digits, which tell 1891 from 1801. If they don't fit, find the number that does."""
        def paired(t):
            """Each digit with its shape, counting the punctuation in or leaving it out, whichever comes out even."""
            whole = t.replace('"', "''"); tall = [f for f in w.shape if f[2] - f[1] > 2.45]
            for chars, shapes in ((whole, w.shape), (re.sub(r"[.\-–—']", "", t), tall), (re.sub(r"[^A-Za-z0-9$]", "", t), tall), (re.sub(r"[^A-Za-z0-9$()\[\]]", "", t), tall), (whole, w.shape[1:]), (whole, w.shape[:-1])):
                if len(chars) == len(shapes):
                    both = [(c, f) for c, f in zip(chars, shapes) if c.isdigit()]
                    if all(2.6 < f[2] - f[1] < 7.5 and f[0] < 5.6 for _, f in both): return both
        def fits(t):
            both = paired(t)
            if not both or len(re.findall(r"[A-Za-z]", t)) > 1: return None
            t, shapes = zip(*both)
            of = {k: [f for ch, f in zip(t, shapes) if ch in v] for k, v in {"low": "012", "hang": "34579", "rise": "68"}.items()}
            stand = [f[2] for k in ("low", "rise") for f in of[k]]; short = [f[1] for k in ("low", "hang") for f in of[k]]
            if any(max(x) - min(x) > 1.1 for x in (stand, short, [f[2] for f in of["hang"]], [f[1] for f in of["rise"]]) if x): return False
            return not (stand and of["hang"] and min(f[2] for f in of["hang"]) - max(stand) < .8 or short and of["rise"] and min(short) - max(f[1] for f in of["rise"]) < .8)
        good = fits(w.t)
        if good: w.checked = good; return
        for x in others:
            if fits(x): self.log.append(("figures", self.n, w.t, x)); w.t = x; return
        for x in others:                                    # 0 for 9 is Vision's one habit; the old layer seldom does it
            if len(x) == len(w.t) and x != w.t and all(a == b or a == "0" and b in "689" or {a, b} == {",", "."} or a == "-" for a, b in zip(w.t, x)): self.log.append(("figures", self.n, w.t, x)); w.t = x; return
        if good is None:
            if re.search(r"\d\d", w.t): self.log.append(("unchecked", self.n, w.t, *others))
            return
        swaps = {"0": "96", "9": "0", "6": "0", "8": "3", "3": "8", "5": "6", "1": "7", "7": "1"}
        found = [w.t[:i] + n + w.t[i + 1:] for i, ch in enumerate(w.t) for n in swaps.get(ch, "")]
        found = [x for x in found if fits(x)]
        self.log.append(("figures" if len(found) == 1 else "figures?", self.n, w.t, *(found or others)))
        if len(found) == 1: w.t = found[0]

    def rows(self, columns=1):
        """The page's lines, top to bottom and column by column, without the running head or the page number."""
        for w in self.words: w.it = w.slant in ITALIC
        for a in [self.words]:                              # a short word is too small to judge alone, so ask its neighbors
            for i, w in enumerate(a):
                near_ = [x for x in a[max(0, i - 1):i + 2] if x is not w and near(x.mid, w.mid, 4)]
                if len(re.sub(r"\W", "", w.t)) < 3 and near_ and len({x.it for x in near_}) == 1: w.it = near_[0].it
        rows = sorted((Row(r) for r in gather(self.words, BOX)), key=lambda r: r.y)
        def number(w): return re.search(r"\d", w.t) and not re.search(r"[A-Za-z]{2}", w.t)
        for r in rows:                                      # figures don't slant enough to tell, so they follow the words: a year inside a title
            for i, w in enumerate(r.w):
                if number(w):
                    after = next((x for x in r.w[i + 1:] if not number(x)), None)
                    w.it = bool(self.n < INDEX and i and r.w[i - 1].it and w.it and after and (after.it or after.t.startswith("(")) and not re.search(r"[;)]", w.t))
        if columns == 1: return rows
        half = self.half
        out = [[], []]
        for r in rows:
            for side in (0, 1):
                ws = [w for w in r.w if (w.x0 > half) == bool(side)]
                if ws: out[side].append(Row(ws))
        return out

def settled(n, raw, count):
    log = []; return Page(n, raw, log, count).rows(2 if n >= INDEX else 1), log


def words_in(raw):
    """How often the readings of the whole book have each word, to tell a word from a misreading."""
    return Counter(w for p in raw.values() for l in p["lines"] for w in re.sub(r"[^\w\s]", "", l["t"]).lower().split())


def curl(chars):
    chars = [("–", m) if c == "—" and 0 < i < len(chars) - 1 and chars[i - 1][0].isdigit() and chars[i + 1][0].isdigit() else (c, m) for i, (c, m) in enumerate(chars)]
    out = []
    for i, (c, m) in enumerate(chars):
        if c in "\"'":
            before = chars[i - 1][0] if i else " "; after = chars[i + 1][0] if i + 1 < len(chars) else " "
            opens = (before in " ([—\n" or before in "\"'" and out[-1][0] in "“‘") and after not in " .,;"
            if c == "'" and after.isdigit(): opens = False
            c = ("“" if opens else "”") if c == '"' else ("‘" if opens else "’")
        out.append((c, m))
    return out


def swap(chars, a, b):
    """Put `b` for `a`, keeping the marks (italics, note numbers) of what stood there."""
    t = "".join(c if len(c) == 1 else "\0" for c, _ in chars); i = t.find(a)       # a note number is one item
    if i < 0: return None
    m = chars[i][1]
    return chars[:i] + [(c, m) for c in b] + [x for x in chars[i:i + len(a)] if x[1] == ("note",)] + chars[i + len(a):]


MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
HABITS = [(r"\0 ?(?:es|se|so|zo|oz|54)(?= [A-Z]|$|—)", "\0"), (r" +\0", "\0"), (r"\bI (?=h(?:is|e|ey|us|ese|en|ere|at|ose)\b)", "T"), (r"(?<=\bp\. )[Il]\b", "1"),
    *((rf"(?<=\b{m} )[Il](?=[,;])", "1") for m in MONTHS.split("|")), (r"\bP\. (?=\d)", "p. "), (r"\bP[pP]\. (?=\d)", "pp. "), (r"\b[ri]oo(?= per cent)", "100"), (r"\b1 (?=wenty|ribune|ranscript|here Amer)", "T"), (r"(?<=\d)- (?=\d)", "–"), (r"(?<=\d)-$", "."), (r"(?<=\d)o(?=[' .,]|$)", "0"), (r", ,", ","), (r"\bI (?=Sess)", "1 ")]


def habits(chars):
    """Mend what Vision often gets wrong: a T or an old-style 1 read as I, a number range split at the line's end."""
    for find, put in HABITS:
        t = "".join("\0" if m == ("note",) else c for c, m in chars)
        for m in reversed(list(re.finditer(find, t))):
            a, b = m.span(); new = [(chars[a + m[0].index("\0")] if c == "\0" else (c, chars[a][1])) for c in put]; chars = chars[:a] + new + chars[b:]
    return chars


def tidy(chars):
    """Space the dots of an ellipsis as the book does, and drop specks read as stops."""
    t = "".join("\0" if m == ("note",) else c for c, m in chars); out, at = [], 0
    for m in re.finditer(r"(\s*)(\.(?:\s*\.)+)( *)|(?<=[\w,]) [.,](?= )|(?<=\w)\"(?=\w)", t):
        a, b = m.span(); mark = chars[a][1]; before = t[a - 1:a]; new = None
        if m[2]:
            n = m[2].count("."); end = t[b:b + 1] if not re.match(r"\"\w", t[b:]) else "-"
            if n == 2: new = ". " if m[3] else "."
            else:
                new = (". " if n > 3 else "" if not before or before in "\"'([\n" else " ") + ". . ."
                new += "" if not end or end in "\"')]\0,;?!" else " "
        elif t[a] == " ": new = ""
        else: new = ' "'
        out += chars[at:a] + [(c, mark) for c in new]; at = b
    return out + chars[at:]


def isnote(m): return m[:1] in (("note",), ("sup",))


def pair(chars):
    """Give a quotation the closing mark Vision dropped, or read as a single mark or an opening one."""
    out = list(chars); start = None; i = 0
    def close(a, b):
        t = "".join("\0" if isnote(m) else c for c, m in out[a:b])
        single = None if "‘" in t else re.search(r"(?<=[A-Za-z][,.?!])’(?=[ \0]|$)|(?<=[a-rt-z])’(?= )", t)
        if single: out[a + single.start()] = ("”", out[a + single.start()][1]); return 0
        if note := re.search(r"(?<=[\w.,?!’])\0", t): out.insert(a + note.start(), ("”", ())); return 1
    while i < len(out):
        c = out[i][0]; after = out[i + 1] if i + 1 < len(out) else (" ", ())
        if c == "“" and (isnote(after[1]) or i + 1 == len(out)): c = "”"; out[i] = (c, out[i][1])
        if c == "“":
            if start is not None: i += close(start, i) or 0
            start = i
        elif c == "”":
            if start is None and i and (after[0].isalpha() or after[0] == "."): out[i:i + 1] = [("“", out[i][1])] if out[i - 1][0] == " " else [(" ", ()), ("“", out[i][1])]; start = i
            elif start is None and isnote(after[1]) and i: del out[i]; continue        # it was part of the number
            else: start = None
        i += 1
    if start is not None: close(start, len(out))
    return out


def titled(s):
    small = {"a", "an", "and", "of", "in", "on", "the", "to", "for"}
    return " ".join("Anti-Semitism" if w.lower() == "anti-semitism" else w.capitalize() if i == 0 or w.lower() not in small else w.lower() for i, w in enumerate(s.split()))


def draw_cover(path):
    """The scan of the cover is stained and cut close, so draw it again: the flag, the key and the title, without the price."""
    black, red, blue, paper = (.07, .07, .07), (.84, .13, .12), (.13, .17, .5), (.945, .92, .85)
    d = pymupdf.open(); p = d.new_page(width=666, height=1120); s = p.new_shape()
    def fill(color): s.finish(fill=color, color=None, even_odd=True)
    s.draw_rect(p.rect); fill(paper)
    s.draw_rect((24, 127, 140, 305)); fill(blue)
    for y in range(6):
        for x in range(4):
            c = pymupdf.Point(46 + 25.5 * x, 151 + 26 * y); tip = c - (0, 8.5)
            s.draw_polyline([c + (tip - c) * pymupdf.Matrix(36 * k) * (1 if k % 2 == 0 else .39) for k in range(11)])
    fill((1, 1, 1))
    for y in (331, 382, 433): s.draw_rect((24, y, 160, y + 27))
    fill(red)
    s.draw_circle((167, 114), 17); fill(black)
    s.draw_polyline([(135, 118), (238, 118), (238, 181), (216, 181), (216, 208), (238, 208), (238, 228), (216, 228), (216, 254), (238, 254), (238, 314), (184, 314), (184, 783), (197, 783), (197, 886), (135, 886), (135, 783), (149, 783), (149, 314), (135, 314), (135, 118)]); fill(black)
    s.draw_oval((34, 879, 298, 1079)); s.draw_oval((68, 908, 262, 1050)); fill(black)
    s.commit()
    bodoni = Path("/System/Library/Fonts/Supplemental/Bodoni 72.ttc")
    font = pymupdf.Font(fontfile=str(bodoni)) if bodoni.exists() else pymupdf.Font("tiro")
    cap = .7 if bodoni.exists() else .66          # the height of a capital letter
    for text, x, right, top, base in [("STRANGERS", 250, 598, 130, 206), ("IN THE LAND", 250, 636, 230, 306), ("PATTERNS OF AMERICAN", 194, 598, 332, 359), ("NATIVISM 1860\u20131925", 194, 538, 383, 410), ("BY JOHN HIGHAM", 194, 484, 434, 461)]:
        size = (base - top) / cap; at = pymupdf.Point(x, base); w = pymupdf.TextWriter(p.rect); w.append(at, text, font, size)
        w.write_text(p, color=black, morph=(at, pymupdf.Matrix((right - x) / font.text_length(text, size), 1)))
    p.get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5), clip=(0, 34, 666, 1120)).save(path)


class Importer(Joiner):
    def __init__(self, src, out):
        self.src, self.out = src, Path(out); (self.out / "fig").mkdir(parents=True, exist_ok=True)
        self.chapters, self.log, self.foot, self.stars, self.at, self.notes, self.titles = [], [], None, {}, {}, {}, []

    def run(self):
        self.doc = pymupdf.open(self.src)
        raw = scan(self.src, range(len(self.doc)), self.out / "scan")
        count = words_in(raw)
        with Pool(4) as pool: made = pool.starmap(settled, [(n, raw[n], count) for n in range(5, END)], chunksize=8)
        self.lines = {n: rows for n, (rows, _) in enumerate(made, 5)}
        for _, log in made: self.log += log
        self.learn(r.text for rows in self.lines.values() for r in (rows if rows and isinstance(rows[0], Row) else [x for c in rows for x in c]))
        self.front()
        for k, n in FIRST.items():
            end = FIRST.get(k + 1, NOTES)
            self.chapter(k, [i for i in range(n, end) if i not in PLATES])
        self.plates(); self.read_notes(); self.bibliography(); self.index(); self.finish()
        return self.book

    def join(self, chars, row): return super().join(chars, row) if chars else list(row.chars)

    # ---- building -------------------------------------------------------
    def open(self, title, page, part=None, label="", cid=None, extra=False):
        self.chapters.append({"id": cid or f"c{len(self.chapters) + 1}", "label": label, "title": title, "part": part, "epigraph": None, "sections": []})
        self.extra = {"extra": 1} if extra else {}; self.section(title, page)

    def section(self, title, page):
        c = self.chapters[-1]
        c["sections"].append({"id": f"{c['id']}.{len(c['sections']) + 1}", "title": text_of(curl([(x, ()) for x in title])), "page": page, "blocks": [], **self.extra}); self.on = None

    def put(self, t, chars, page, **more):
        s = self.chapters[-1]["sections"][-1]
        if self.foot and t == "p" and not more.get("fn"):
            (foot, at), self.foot = self.foot, None
            self.put("p", [("*", ()), (" ", ()), *foot], at, fn=1); self.stars[at] = foot
        b = {"t": t, "id": f"{s['id']}.{len(s['blocks']) + 1}", "page": page, **({"c": chars} if chars is not None else {}), **more}
        s["blocks"].append(b); self.on = b; self.place = f"{s['id']}/{b['id']}"
        self.at.setdefault(page, self.place)
        return b

    def more(self, row, page):
        self.on["c"] = self.join(self.on["c"], row); self.at.setdefault(page, self.place)

    def body(self, n, first=False):
        """A page's rows without its head and foot, and where its left edge is."""
        rows = self.lines[n]
        if first: rows = [r for r in rows if not (re.fullmatch(r"\d+", r.text) and r.x0 > 120)]
        else:
            top = rows[0].y; head = [r for r in rows if r.y < top + 7]; rows = [r for r in rows if r not in head]
            said = " ".join(r.text for r in head)
            if not re.search(r"[A-Z]{3}|[Pp]reface", said): self.log.append(("head?", n, said))
        self.edge = statistics.median(sorted(r.x0 for r in rows)[:max(1, len(rows) // 3)])
        self.right = statistics.median(sorted(r.x1 for r in rows)[-max(1, len(rows) // 2):])
        return rows

    def prose(self, rows, page, heads=True):
        """Paragraphs. Each opens indented; where several lines in a row are indented, they are a quotation."""
        foot = next((i for i, r in enumerate(rows) if page - OFFSET in STARS and r.text.startswith("*")), None)
        if foot is not None:
            chars = []
            for r in rows[foot:]: chars = self.join(chars, r)
            self.foot = (chars[1:] if chars[1][0] != " " else chars[2:], page); rows = rows[:foot]
        gaps = [b.y - a.y for a, b in zip(rows, rows[1:])]; line = statistics.median(gaps) if gaps else 11
        def deep(r): return r.x0 - self.edge
        def heading(r):
            letters = [w for w in r.w if re.search(r"[a-zA-Z]{2}", w.t)]
            return heads and deep(r) > 18 and near((r.x0 + r.x1) / 2, (self.edge + self.right) / 2, 14) and letters and sum(len(w.t) for w in letters if w.slant in range(8, 23)) > .75 * sum(len(w.t) for w in letters)
        kind = ["h" if heading(r) else "v" if deep(r) > 30 else "q" if deep(r) > 5 else "" for r in rows]
        i = 0
        while i < len(rows):                                # which indented lines are quotations, and which open a paragraph
            if kind[i] != "q": i += 1; continue
            j = i
            while j < len(rows) and kind[j] == "q": j += 1
            opens = j < len(rows) and kind[j] == "" or j == len(rows) and (j - i == 1 or gaps[j - 2] > 1.3 * line)
            if opens: kind[j - 1] = "p"
            if j - i - opens == 1 and not (i and gaps[i - 1] > 1.3 * line): kind[i] = "p"
            i = j
        edge = min((deep(r) for r, k in zip(rows, kind) if k == "q"), default=0)
        for i, r in enumerate(rows):
            gap = gaps[i - 1] / line if i else 1
            if kind[i] == "h":
                s = self.chapters[-1]["sections"][-1]
                if self.on is None and not s["blocks"] and len(self.chapters[-1]["sections"]) > 1: s["title"] += " " + r.text
                else: self.section(r.text, page)
                self.titles.append((page - OFFSET, r.text))
            elif kind[i] == "v":
                if self.on and self.on.get("verse"): self.on["c"] += [("\n", ()), *r.chars]
                else: self.log.append(("verse", page - OFFSET, round(deep(r), 1), r.text[:60])); self.put("p", r.chars, page, verse=1, **{"in": 1})
            elif kind[i] == "q":
                if self.on and self.on.get("in") and not self.on.get("verse") and gap < 1.2 and deep(r) - edge < 5: self.more(r, page)
                else: self.log.append(("quotation", page - OFFSET, round(gap, 2), round(deep(r), 1), r.text[:60])); self.put("p", r.chars, page, **{"in": 1})
            elif kind[i] == "p" or self.on is None: self.put("p", r.chars, page)
            else:
                if self.on.get("in"): self.log.append(("after a quotation", page - OFFSET, r.text[:60])); self.put("p", r.chars, page)
                else: self.more(r, page)

    def front(self):
        self.open("Opening pages", printed(5), extra=True)
        words = [r for r in self.lines[5] if r.y > 330]
        self.picture(5, (0, 60, 263, 351)); self.put("cap", [c for c in Row([w for r in words for w in r.w if w.y0 > 355]).chars], printed(5)) if any(w.y0 > 355 for r in words for w in r.w) else None
        rows = [r for r in self.lines[7] if r.y < 160]
        chars = []
        for r in rows: chars += ([("\n", ())] if chars else []) + [(c, ()) for c in (titled(r.text) if r.text.isupper() else r.text)]
        self.put("p", chars, printed(7), verse=1, **{"in": 1})
        chars = []
        rows = self.lines[OPENING]
        for r in rows[:-1]: chars = self.join(chars, r)
        self.put("p", chars, printed(OPENING), **{"in": 1}); self.put("attrib", rows[-1].chars, printed(OPENING))
        self.open("Preface to the Second Edition", printed(8))
        for n in PREFACE:
            rows = self.body(n, n == 8)
            if n == 8: rows = [r for r in rows if "reface" not in r.text]
            self.prose(rows, printed(n), heads=False)

    def chapter(self, k, pages):
        n = pages[0]; rows = self.body(n, True)
        i = next(i for i, r in enumerate(rows) if re.match("Chapter", r.text)) + 1
        big = [r for r in rows[i:i + 3] if r.h > 15]; title = " ".join(r.text for r in big); i += len(big)
        self.open(title, printed(n), "Chapters", f"Chapter {k}")
        quotes, q = [], []
        while rows[i].x0 - self.edge > 25:
            r = rows[i]; i += 1
            if re.match("[—-]", r.text): quotes.append({"q": q, "by": r.chars}); q = []
            elif not q and quotes and r.x0 - self.edge > 90: quotes[-1]["by"] = self.join(quotes[-1]["by"], r)
            elif k == 2 and q: q = [*q, ("\n", ()), *r.chars]                       # four lines of verse
            else: q = self.join(q, r)
        if q: self.log.append(("epigraph?", k, text_of(q)))
        self.chapters[-1]["epigraph"] = quotes or None
        self.prose(rows[i:], printed(n))
        for n in pages[1:]: self.prose(self.body(n), printed(n))

    def picture(self, n, box, turn=0, photo=True):
        r = pymupdf.Rect(box); name = f"p{n}-{round(r.y0)}.png"
        page = self.doc[n]; page.set_rotation(turn)
        pix = page.get_pixmap(clip=(r * page.rotation_matrix).normalize() if turn else r, dpi=220, colorspace=pymupdf.csGRAY); page.set_rotation(0)
        # The paper has yellowed: make it white again.
        tones = sorted(pix.samples[::97]); lo, hi = tones[len(tones) // 200], tones[-len(tones) // 20]
        table = bytes(max(0, min(255, round((v - lo) * 250 / max(1, hi - lo)))) for v in range(256))
        pymupdf.Pixmap(pymupdf.csGRAY, pix.width, pix.height, pix.samples.translate(table), False).save(self.out / "fig" / name)
        w = pix.width * 72 / 220; h = pix.height * 72 / 220
        self.put("fig", None, printed(n) if n < 15 else self.shown, src=name, w=round(w), h=round(h), ex=False, alt="", photo=1)
        return self.on

    def plates(self):
        self.shown = 330 + OFFSET
        self.open("Illustrations", self.shown, "Back matter", extra=True)
        for n, items in PICTURES.items():
            rows = self.lines[n]
            for kind, box, *turn in items:
                if kind == "pic": fig = self.picture(n, box, *turn); continue
                chars = []
                for r in rows:
                    ws = [w for w in r.w if box[0] <= w.x0 and w.x1 <= box[2] and box[1] <= w.mid <= box[3]]
                    if ws: chars = self.join(chars, Row(ws))
                fig["alt"] = fig["alt"] or text_of(curl(chars)); self.put("cap", chars, self.shown)

    def read_notes(self):
        self.open("Notes", printed(NOTES), "Back matter", extra=True); k = 0
        for n in range(NOTES, BIBLIOGRAPHY):
            for r in self.body(n, n == NOTES):
                if r.text == "Notes": continue
                if m := re.match(r"Notes to Chapter (\w+)", r.text, re.I):
                    k = WORDS.index(m[1].capitalize()) + 1; num = 0; title = f"Notes to Chapter {WORDS[k - 1]}"
                    if k == 1: self.chapters[-1]["sections"][0]["title"] = title
                    else: self.section(title, printed(n))
                    continue
                for first, number in (x[n] for x in (SMUDGED, SMUDGED2) if n in x):
                    if r.text.startswith(first) and number == num + 1: r.number(number, first != "Brinley,", self.edge)
                m = re.match(r"([\dIlo!]{1,3})[.,] ?|(\d{1,3}) (?=[A-Z])", r.text); at = m and (m[1] or m[2]); want = str(num + 1)
                if m and r.x0 - self.edge < 7:
                    said = int(at) if at.isdigit() else 0; column = abs(r.x0 - self.edge) < 5
                    if said in (num + 2, num + 3) and column: self.log.append(("missed notes", printed(n) - OFFSET, k, num + 1, said, r.text[:40])); num = said - 1
                    elif at != want and not (column and len(at) == len(want) and sum(x != y for x, y in zip(at, want)) == 1): m = None
                    elif at != want: self.log.append(("note number", printed(n) - OFFSET, k, num + 1, r.text[:50]))
                else: m = None
                if m:
                    num += 1
                    chars = r.chars[m.end():]; self.put("p", chars, printed(n), hang=1); self.notes[k, num] = [self.on]; self.on["key"] = (k, num)
                elif r.x0 - self.edge > 19 and self.on["key"]:
                    self.log.append(("note's paragraph", printed(n) - OFFSET, k, num, round(r.x0 - self.edge, 1), r.text[:50]))
                    b = self.put("p", r.chars, printed(n), **{"in": 1}); b["key"] = None; self.notes[k, num].append(b); b["key"] = (k, 0)
                else: self.more(r, printed(n))

    def bibliography(self):
        self.open("Bibliographical Note", printed(BIBLIOGRAPHY), "Back matter", extra=True)
        for n in range(BIBLIOGRAPHY, INDEX - 1):
            for r in self.body(n, n == BIBLIOGRAPHY):
                if r.text == "Bibliographical Note": continue
                if r.text.isupper() and len(r.text) > 5:
                    if self.on is None and len(self.chapters[-1]["sections"]) > 1: self.chapters[-1]["sections"][-1]["title"] += " " + titled(r.text).lower()
                    else: self.section(titled(r.text), printed(n))
                    self.titles.append((printed(n) - OFFSET, r.text)); continue
                self.prose([r], printed(n), heads=False)

    def index(self):
        self.open("Index", printed(INDEX), "Back matter", cid="index", extra=True)
        for n in range(INDEX, END):
            for col in self.lines[n]:
                col = [r for r in col if not (r.y < min(x.y for c in self.lines[n] for x in c) + 7 if n > INDEX else r.h > 14 or r.text.lower() == "index" or re.fullmatch(r"\d+", r.text) and r.y > 440 and r.text == "413")]
                if n == END - 1: col = [r for r in col if r.y < 130]                # below it, a line about the author
                if not col: continue
                edge = statistics.median(sorted(r.x0 for r in col)[:max(1, len(col) // 4)])
                for r in col:
                    if r.x0 - edge > 4 and self.on: self.more(r, printed(n))
                    else: self.put("p", r.chars, printed(n), hang=1)

    # ---- finishing ------------------------------------------------------
    def finish(self):
        used = Counter()
        def mend(chars):
            for a, z in SLIPS:
                turns = 0
                while turns < (1 if a in z else 20) and (got := swap(chars, a, z)) is not None: chars = got; used[a] += 1; turns += 1
            return habits(tidy(chars))
        for c in self.chapters:
            for e in c["epigraph"] or []: e["q"], e["by"] = mend(e["q"]), mend(e["by"])
            for x in c["sections"]:
                for b in x["blocks"]:
                    if "c" not in b: continue
                    b["c"] = mend(b["c"])
                for a, b in reversed(list(zip(x["blocks"], x["blocks"][1:]))):       # a sentence broken by a faint line
                    if a["t"] == b["t"] == "p" and all("c" in q and not q.get("in") and not q.get("fn") for q in (a, b)) and re.search(r"[a-z,-]$", text_of(a["c"])) and re.match("[a-z]", text_of(b["c"])) and a["page"] - OFFSET < 331:
                        a["c"] += ([] if text_of(a["c"]).endswith("-") else [(" ", ())]) + b["c"]; x["blocks"].remove(b); self.at = {p: f"{x['id']}/{a['id']}" if at == f"{x['id']}/{b['id']}" else at for p, at in self.at.items()}; self.log.append(("joined", a["page"] - OFFSET, text_of(b["c"])[:40]))
        self.log += [("slip not found", a) for a, _ in SLIPS if not used[a]]
        links = 0
        for c in self.chapters:
            k = int(c["label"].split()[1]) if c["label"] else 0; num = 0
            for s in c["sections"]:
                for b in s["blocks"]:
                    if "c" not in b: continue
                    if k:
                        out = []; i = 0
                        while i < len(b["c"]):
                            ch, m = b["c"][i]
                            if m == ("note",) and ch == "*": out.append(("*", ("sup", f"term:star{min(p for p in STARS if p >= b['page'] - OFFSET)}")))
                            elif m == ("note",):
                                num += 1; out += [(d, ("sup", f"term:n{k}-{num}")) for d in str(num)]; self.log.append(("call", k, num, b["page"] - OFFSET, text_of(b["c"][max(0, i - 25):i]), ch))
                                if (k, num) in self.notes: self.notes[k, num][0]["back"] = f"to:{s['id']}/{b['id']}"
                            else: out.append((ch, m))
                            i += 1
                        b["c"] = out
                    b["c"] = pair(curl(b["c"]))
                    if c["id"] == "index":
                        t = text_of(b["c"])
                        for m in re.finditer(r"(?<=[,;] )(\d{1,3})(?:–\d+)?(?=[,;.]|$| \()", t):
                            to = self.at.get(int(m[1]) + OFFSET)
                            if not to or int(m[1]) > 434: self.log.append(("index", t[:40], m[0])); continue
                            b["c"][m.start():m.end()] = [(ch, (*x, f"to:{to}")) for ch, x in b["c"][m.start():m.end()]]; links += 1
            if k and num != sum(1 for a, _ in self.notes if a == k): self.log.append(("count", k, num, sum(1 for a, _ in self.notes if a == k)))
        terms = {f"n{k}-{i}": {"term": str(i), "def": squash([x for j, b in enumerate(bs) for x in ([(" ", ())] if j else []) + b["c"]])} for (k, i), bs in self.notes.items()}
        terms |= {f"star{at - OFFSET}": {"term": "*", "def": squash(curl(chars))} for at, chars in self.stars.items()}
        for c in self.chapters:
            for e in c["epigraph"] or []: e["q"], e["by"] = squash(curl(e["q"])), squash(curl(e["by"]))
            for s in c["sections"]:
                for b in s["blocks"]:
                    key = b.pop("key", None); back = b.pop("back", None)
                    if key and key[1]: b["c"] = [(ch, (back,) if back else ()) for ch in str(key[1])] + [(".", ()), (" ", ())] + b["c"]
                    if "c" in b: b["r"] = squash(b.pop("c"))
        draw_cover(self.out / "fig/cover.png")
        self.links = links
        self.book = {"id": self.out.name, "title": "Strangers in the Land: Patterns of American Nativism, 1860–1925", "author": "John Higham", "edition": "Second edition, Atheneum, 1977 printing", "linked": True, "answers": {}, "answersIntro": [],
                     "terms": terms, "chapters": self.chapters, "pageOffset": OFFSET, "start": next(c for c in self.chapters if c["label"])["sections"][0]["id"]}
        (self.out / "book.json").write_text(json.dumps(self.book, ensure_ascii=False, separators=(",", ":")))
