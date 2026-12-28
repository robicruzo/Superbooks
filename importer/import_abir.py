"""Mordechai Abir's Ethiopia: The Era of the Princes, from the Internet Archive's scan.

Vision reads each page three times (scan.py, and once more with French, for the archives' names), and the scan has a text of its own. The four are laid
side by side and vote on each word. The notes count from 1 again on every page, so a page's notes say how many raised numbers to look for above them.
"""
import json, os, re, statistics, unicodedata
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from multiprocessing import Pool
from pathlib import Path
import pymupdf
from common import squash
from import_dostoyevsky import text_of, trim
from import_novels import plain
from import_scans import Scan

PLAIN = str.maketrans({"’": "'", "‘": "'", "‚": "'", "“": '"', "”": '"', "—": "-", "–": "-", "`": "'", "\ufffe": "-", "\u00ad": "-"})
LIKE = str.maketrans({"I": "1", "l": "1", "!": "1", "|": "1", "ı": "1", "i": "1", "o": "0", "O": "0"})
JUNK = r"[\d*®°©£§^<>«»=~\"'!?¹²³⁴⁵⁶@&≥≤½$›•]"


def bare(s): return "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))
ROMAN = "- i ii iii iv v vi vii viii ix x xi xii xiii xiv xv xvi xvii xviii xix xx xxi xxii xxiii xxiv xxv xxvi".split()


def norm(s): return s.translate(PLAIN)
def loose(s): return re.sub(r"[^\w]", "", bare(norm(s)).translate(LIKE))


def cut(t):
    """A word, and what follows it that is no part of it: a note's number, well or badly read."""
    s = norm(t); m = re.match(rf"^(.*?(?:[a-zA-Z)][.,;:?!)]*['\"]?|\d{{4}}[.,;:)]+))({JUNK}{{1,3}}|(?<=[.,;:])[Il])$", s)
    if m and re.search(r"[A-Za-z)]{2}|\d{4}", m[1]) and not re.fullmatch(r"[A-Za-z]+[Il]", s) and not re.fullmatch(r"[\"'!?]", m[2]): return m[1], m[2]
    return s, ""


def french(job):
    """Read a page again with French and Italian allowed."""
    src, n, keep = job; import Vision
    from Foundation import NSData, NSMakeRange
    page = pymupdf.open(src)[n]; W, H = page.rect.width, page.rect.height; png = page.get_pixmap(dpi=420, colorspace=pymupdf.csGRAY).tobytes("png"); out = []
    a = Vision.VNRecognizeTextRequest.alloc().init(); a.setRecognitionLevel_(0); a.setUsesLanguageCorrection_(True); a.setRecognitionLanguages_(["fr-FR", "en-US", "it-IT"])
    Vision.VNImageRequestHandler.alloc().initWithData_options_(NSData.dataWithBytes_length_(png, len(png)), None).performRequests_error_([a], None)
    for o in a.results() or []:
        c = o.topCandidates_(1)[0]; t = str(c.string())
        for m in re.finditer(r"\S+", t):
            b = c.boundingBoxForRange_error_(NSMakeRange(m.start(), len(m[0])), None)[0].boundingBox()
            out.append([m[0]] + [round(v, 1) for v in (b.origin.x * W, (1 - b.origin.y - b.size.height) * H, (b.origin.x + b.size.width) * W, (1 - b.origin.y) * H)])
    (Path(keep) / f"french-{n}.json").write_text(json.dumps(out, ensure_ascii=False))


def merge(job):
    """A page's lines, each a list of words with what every reading has for them. A page lies a little askew, so its lines are leveled first."""
    page, fr, old = job; out = []
    lines = defaultdict(list)
    for x0, y0, x1, y1, t, block, line, _ in old: lines[block, line].append([t, x0, y0, x1, y1])
    lean = []
    for l in page["lines"]:
        ws = [w for w in l["w"] if re.search(r"\w{2}", w[0])]
        if len(ws) > 5 and l["box"][2] - l["box"][0] > 150: a, b = ws[:3], ws[-3:]; mid = lambda ws, i: sum(w[i] + w[i + 2] for w in ws) / 2 / len(ws); lean.append((mid(b, 2) - mid(a, 2)) / (mid(b, 1) - mid(a, 1)))
    lean = statistics.median(lean) if lean else 0
    def level(w): d = lean * ((w[1] + w[3]) / 2 - 195); e = lean * ((w[2] + w[4]) / 2 - 300); return [w[0], w[1] + e, w[2] - d, w[3] + e, w[4] - d, *w[5:]]
    read = {"ia": [level(w) for ws in lines.values() for w in ws], "v": [level(w) for l in page["lines"] for w in l["w"]], "ag": [level(w) for w in page["again"]], "fr": [level(w) for w in fr]}
    mid = lambda w: (w[2] + w[4]) / 2
    def runs(ws):
        """The words of a reading in the lines it read them in: a line ends where the next word stands further left, or well above or below."""
        out = []
        for w in ws:
            if not w[0].strip(): continue
            if out and w[1] > out[-1][-1][1] and abs(mid(w) - mid(out[-1][-1])) < 5: out[-1].append(w)
            else: out.append([w])
        return [(statistics.median(mid(w) for w in ws if len(w[0]) > 1 or len(ws) < 2) if any(len(w[0]) > 1 for w in ws) else mid(ws[0]), ws) for ws in out]
    read = {k: runs(ws) for k, ws in read.items()}; rows = []
    for m, size in sorted((m, len(ws)) for k in read for m, ws in read[k] if sum(len(w[0]) for w in ws) > 3):
        if rows and m - statistics.mean(rows[-1]) < 3.6: rows[-1].append(m)
        else: rows.append([m])
    rows = [statistics.median(r) for r in rows if len(r) > 1]
    for k in ("v", "ia"):                                       # a line only one reading saw
        rows += [m for m, ws in read[k] if sum(len(w[0]) for w in ws) > 14 and all(abs(m - r) > 4.8 for r in rows)]
    rows.sort(); T = [{k: [] for k in read} for _ in rows]
    for k, lines in read.items():
        for m, ws in lines:
            if not rows: continue
            i = min(range(len(rows)), key=lambda i: abs(rows[i] - m))
            if abs(rows[i] - m) < 5.5: T[i][k] += ws
    for y, T in zip(rows, T):
        T = {k: sorted(ws, key=lambda w: w[1]) for k, ws in T.items() if ws}; K = {k: [bare(cut(w[0])[0]) for w in ws] for k, ws in T.items()}
        if not K: continue
        def sim(a, b): return SequenceMatcher(None, " ".join(a), " ".join(b), False).ratio()
        base = max(K, key=lambda k: sum(sim(K[k], K[j]) for j in K if j != k and K[j]) + len(K[k]) / 1000 + (.02 if k == "ia" else 0))
        cells = [{"x": w[1:5], "v": {base: [w]}, "more": defaultdict(list)} for w in T[base]]
        for k in K:
            if k == base or not cells: continue
            for op, p, q, u, v in SequenceMatcher(None, K[base], K[k], False).get_opcodes():
                for j in range(u, v):
                    w = T[k][j]
                    if op == "equal": cells[p + j - u]["v"][k] = [w]
                    elif p == q: min(cells, key=lambda c: max(c["x"][0] - (w[1] + w[3]) / 2, (w[1] + w[3]) / 2 - c["x"][2]))["more"][k].append(w[0])
                    else: max(cells[p:q], key=lambda c: min(c["x"][2], w[3]) - max(c["x"][0], w[1]))["v"].setdefault(k, []).append(w)
        if cells: out.append((y, [[u[0] + lean * (y - 300), u[1], u[2]] for l in page["lines"] for u in l["up"] if u[1] - u[0] > 1.5 and 2.2 < u[3] < 3.6 and abs((l["box"][1] + l["box"][3]) / 2 - lean * ((l["box"][0] + l["box"][2]) / 2 - 195) - y) < 4.5], [{"x": c["x"], "say": {k: " ".join(w[0] for w in ws) for k, ws in c["v"].items()}, "slant": next((w[5] for w in c["v"].get("v", []) if len(w) > 5), None), "more": dict(c["more"])} for c in cells]))
    return out


class Word:
    def __init__(self, t, x, it): self.t, self.it = t, it; self.x0, self.y0, self.x1, self.y1 = x; self.note = 0; self.sure = 1; self.hint = 0


class Row:
    def __init__(self, w, y): self.w, self.y = w, y; self.x0, self.x1 = w[0].x0, w[-1].x1; self.dx = 0
    @property
    def text(self): return " ".join(w.t for w in self.w)
    @property
    def chars(self):
        out = []
        for i, w in enumerate(self.w):
            if i: out.append((" ", ("i",) if w.it and self.w[i - 1].it else ()))
            out += [(c, ("i",) if w.it else ()) for c in w.t] + ([(d, (f"@{w.key}",)) for d in str(w.note)] if w.note else [])
        return out


class Abir(Scan):
    id, title, author = "abir-princes", "Ethiopia – The Era of the Princes: The Challenge of Islam and the Re-unification of the Christian Empire, 1769–1855", "Mordechai Abir"
    edition = "Frederick A. Praeger, 1968"; opens = "Introduction"; KEEP = "scan-abir"; LINK = r"(?:(?<=above, )|(?<=below, )|(?<=above )|(?<=below )|(?<=on ))(?:pp?\.|page) \d+"
    OPEN = {10: "Acknowledgements", 20: "Introduction", 30: "The decline of the Muslim coast of Ethiopia", 56: "The growth of Galla power in northern Ethiopia", 75: "The revival of the highland trade", 108: "The emergence of the Galla of the south-west", 132: "Egypt and Galla-dominated Ethiopia",
        156: "The collapse of Galla predominance. Ethiopia and Egypt – second stage", 175: "Teodros", 181: "The rise of the Kingdom of Showa and the new Christian Empire", 220: "Conclusion"}
    PLATES = (68, 69, 86, 87, 104, 105, 122, 123); MAPS = (31, 57, 76, 182)
    # The maps and photographs: where each is on its page, whether it lies on its side, and what it shows
    PICTURES = {31: [((61, 54, 340, 512), 1, "Ethiopia and its coast")], 57: [((54, 46, 331, 505), 1, "Northern Ethiopia")], 76: [((16, 41, 294, 500), 0, "Main trade routes of Ethiopia in the nineteenth century")], 109: [((63, 46, 342, 289), 0, "The Galla monarchies of the south-west")], 182: [((24, 50, 303, 517), 1, "The Kingdom of Showa")],
        68: [((3, 51, 307, 261), 0, "Danakil girls tending camels at Batie market, Wollo"), ((3, 285, 307, 494), 0, "A market scene in Gurage")], 69: [((49, 51, 351, 495), 0, "A monk-hermit in Showa")], 86: [((10, 50, 312, 494), 1, "Priests singing during Epiphany celebrations")], 87: [((49, 55, 353, 497), 0, "One of the many Gondar castles built during the seventeenth and eighteenth centuries")],
        104: [((13, 50, 310, 492), 1, "The site of Jiren, the capital of Abba Jifar, King of Jimma")], 105: [((40, 51, 335, 493), 1, "The rocky mountains of Tigre dotting the plateau")], 122: [((14, 56, 312, 495), 1, "The town of Harar, seat of the Amirate of Harar")], 123: [((38, 53, 340, 493), 1, "The town of Gondar, the permanent seat of the Emperors of Ethiopia since the seventeenth century")]}
    # The note numbers a page's marks do not show (1), or that are none (0): the words they follow. And how many notes a chapter's title has.
    PLACES = {42: {"the town.": 1}, 43: {"in Showa.": 1}, 89: {"them northwards.": 1}, 99: {"mentioned above.": 1}, 100: {"Gulf area.": 1}, 107: {"it spread.": 1}, 136: {"the situation.": 1}, 144: {"Fazogli,": 0}, 152: {"On": 0, "the Sennar'.": 1}, 156: {"a Kaimakam.": 1},
        166: {"in Lasta.": 0}, 188: {"Yifat, Fatigar": 0}, 189: {"of Wossen": 0}, 193: {"me'. When": 0, "help me'.": 1}}; TITLED = {108: 1, 132: 2}
    # The quotations set off in smaller type: how each begins, or nothing where one goes on from the page before.
    SAID = {45: ["Zeila is"], 65: ["Alas!"], 89: ["Gur"], 92: ["The principals"], 93: [""], 94: [". . . Ex"], 111: ["It is only"], 115: ["This country"], 125: ["The most famous"], 135: ["In view of"], 150: ["Ses "], 151: ["If Moh", "aussi"], 170: ["On the first", "I heard"], 172: ["The forces"],
        188: ["Il comprit"], 191: ["fortunate", "The Shoan"], 192: ["", "to resume", "the influence"], 201: ["On comm"], 202: ["L'anc"], 205: ["These freq"], 206: ["entirely"], 215: ["It is we"]}
    # A dash read as a hyphen, words run together or left apart at a line's end, and what a speck did. The book's own misprints stay.
    DASHES = "Habasha-Histoire Galla-some Ethiopia-continued Literally-head export-gold slaves-came sons-Abbadie 1830's-Combes period-Ruppell help-Parkyns rebellion-A.E.B. offspring-Harris ancestors-to limits-and tenure-the world'-F.O."
    FIXES = {"thalers per year 3": "thalers per year.", "unseat the Amir,": "unseat the Amir.", **{w: re.sub("-(?=[A-Za-z,\\d]+[\\w.,]*$)", "—", w) for w in DASHES.replace("'", "’").split()}, **{a + b: a + "-" + b for a, b in (("much", "talked-about"), ("cattle", "breeders"), ("ex", "minister of"), ("father", "in-law"))},
        **{w: w.replace("-", "") for w in "adapt-ing chang-ing drown-ing per-formed reconquer-ing reoccupy-ing sign-ing Abby-sinian".split()}, **{w.replace(" ", ""): w for w in "a constantly|a master|a number|a shadow|a small|the region|the implementation|to all|were expended|were immense|he needed|Galla country|Ali and".split("|")},
        "governors- - Coul": "governors—Coul", "‘Hari’ -legal": "‘Hari’—legal", "afrochroyal": "afroch—royal", "R.:iThe": "R.: The", "distortec": "distorted", "gésture": "gesture", "Huntingtord": "Huntingford", "offce": "office", "fabarti": "jabarti", 
        "amolen": "amoleh", "Jimma-badı": "Jimma-Badi", "met on oth Feb": "met on 9th Feb", "Dogaqit": "Doqaqit", "C..M.R.": "C.M.R.", "L..G.": "L.G.", "Adams, . encl": "Adams, encl", "phalanx 1.": "phalanx ¾.", "Abissina fra Galla": "Abissinia e fra i Galla",
        "1 ‘The plateau": "1 The plateau", "of ‘Tajura, whose": "of Tajura, whose", "surprise. ‘": "surprise.", "AE., Corr": "A.E., Corr", "Corr Pol": "Corr. Pol", "P• 79": "p. 79", "pP. 251–2.": "", "interior’.? .": "interior’.", "by by-passing": "by by-passing", "15.12.1840 17.12": "15.12.1840, 17.12", "l’Egypte..": "l’Égypte.", "• Abba Jifar": "Abba Jifar", "Ethiopia. ≥": "Ethiopia.", "Vol. 1.,": "Vol. I,", "“Corr. Pol": "Corr. Pol", "qualities. •..": "qualities. . . .", "p. 239. * Abbadie": "p. 239. Abbadie", "Krapt": "Krapf", "Gallabat.in": "Gallabat in", "athiopischen": "äthiopischen", "Bibliothéque": "Bibliothèque", "conquéte": "conquête", "lui-méme": "lui-même", "prétres": "prêtres", "secrétes": "secrètes", "auprés": "auprès", "zéle": "zèle", "excés": "excès", "étrangéres": "étrangères", "‘Fe suis": "‘Je suis",
        "I’ Ethiopie": "l’Éthiopie", "d’ d’aucune": "d’aucune", "de l Acad": "de l’Acad", "de l Eth": "de l’Éth", "d’ Adel": "d’Adel", "d’ Abys": "d’Abys", "nell’ alta": "nell’alta", "a& des": "à des", "I.0.,": "I.O.,", "policy a were": "policy were"}; gaps = {}

    def __init__(self, src, shelf):
        super().__init__(src, shelf); keep = Path(src).parent / self.KEEP; pages = range(10, 246)
        if todo := [(str(src), n, str(keep)) for n in pages if not (keep / f"french-{n}.json").exists()]:
            with Pool(min(8, os.cpu_count() or 4)) as pool: pool.map(french, todo, chunksize=1)
        with Pool(min(8, os.cpu_count() or 4)) as pool: self.cells = dict(zip(pages, pool.map(merge, [(self.raw[n], json.loads((keep / f"french-{n}.json").read_text()), self.doc[n].get_text("words")) for n in pages])))
        self.seen = Counter(re.sub(r"\W", "", bare(norm(s))).lower() for rows in self.cells.values() for _, _, r in rows for c in r for s in c["say"].values()); self.told = []; self.starts = {}; self.turned = []; self.words_ = json.loads((keep / "front.json").read_text()) if (keep / "front.json").exists() else {}
        self.LINES = json.loads((keep / "lines.json").read_text()) if (keep / "lines.json").exists() else {}

    def good(self, s):
        w = re.sub(r"^\W+|\W+$", "", bare(s)).lower(); return bool(w) and (w in self.dict or self.seen[re.sub(r"\W", "", w)] > 7 or bool(re.fullmatch(r"[\d.,\-]+", w)))

    def choose(self, say):
        """The word most readings have. For an old-style 1, which looks like an I, the scan's own text is the one to trust."""
        ia = say.get("ia"); g = defaultdict(list)
        for k, s in say.items(): g[loose(cut(s)[0])].append(k)
        best = max(g.values(), key=lambda ks: (len(ks), "ia" in ks)); forms = [cut(say[k])[0] for k in best]
        if "ia" in best and len(best) > 1: t = cut(ia)[0]; sure = 1
        elif len(best) > 1: t = max(forms, key=lambda f: (self.good(f), forms.count(f))); sure = 1 if len(best) > 2 or self.good(t) else .5
        elif ia and self.good(cut(ia)[0]): t = cut(ia)[0]; sure = .5
        elif "v" in say: t = cut(say["v"])[0]; sure = .3
        else: t = forms[0]; sure = 0
        for f in forms:                                         # an accent is lost more often than made up
            if bare(f) == bare(t) and f != bare(f) and t == bare(t) and re.search("[éèêëàâîïôûùçÉ]", f): t = f
        sign = lambda f: re.sub(r"[^'.,;:?!()\-]", "", norm(f)); n = Counter(map(sign, forms)); most = max(n, key=lambda k: (n[k], k == sign(t)))
        if len(forms) > 2 and most != sign(t) and n[most] * 2 > len(forms):         # its signs too are those most have
            f = next(f for f in forms if sign(f) == most); a = re.findall(r"\w", t)
            if len(re.findall(r"\w", f)) == len(a): at = iter(a); t = re.sub(r"\w", lambda m: next(at), f)
        return t, sure

    def rows(self, n):
        """A page's lines, those of lines.json (by their height on the page) as they are given there: read by eye, where the readings failed."""
        out = []; given = {float(k.split(":")[1]): v for k, v in self.LINES.items() if k.split(":")[0] == str(n) and k.count(":") == 1 and "~" not in k}; words = [(*map(float, k.split(":")[1:]), v) for k, v in self.LINES.items() if k.split(":")[0] == str(n) and k.count(":") == 2]
        for y, ups, r in self.cells[n]:
            ws = []
            for c in r:
                t, sure = self.choose(c["say"]); w = Word(t, c["x"], c["slant"] is not None and 9 < c["slant"] < 21); w.sure = sure
                w.hint = sum(bool(cut(s)[1]) for s in c["say"].values()) + .8 * sum(bool(re.fullmatch(rf"{JUNK}{{1,3}}|[a-z]|\W{{1,3}}", norm(s))) for ss in c["more"].values() for s in ss)
                if ws and re.fullmatch(rf"{JUNK}{{1,2}}|[a-z]|[^\w\s—–\-.]{{1,2}}", t) and t not in ("a", "&") and not (t[0].isdigit() and re.search(r"[a-z]$", ws[-1].t)): ws[-1].hint += len(c["say"]) * .9; continue       # a number that stands by itself
                ws.append(w)
            if not ws: continue
            out.append(Row(ws, y)); out[-1].ups = ups; at = next((k for k in given if abs(k - y) < .15), None)
            for h, x, t in words:
                if abs(h - y) < .15: w = min(ws, key=lambda w: abs((w.x0 + w.x1) / 2 - x)); w.t, w.sure = t, 1
            for w in ws:
                if t := self.LINES.get(f"{n}:~{w.t}"): w.t = t
            if at is not None:
                if line := given.pop(at): self.set(out[-1], line)
                else: out.pop()
        for y, line in given.items():
            near = min((r for r in out if r.w), key=lambda r: abs(r.y - y)); r = Row(list(near.w), y); r.ups = []; r.x0 = near.x0; self.set(r, line, short=True); out.append(r)
        out.sort(key=lambda r: r.y)
        for r in out:
            for i, w in enumerate(r.w):
                by = [x for x in r.w[max(0, i - 1):i + 2] if x is not w and re.search(r"[A-Za-z]{3}", x.t)]
                if not getattr(r, "given", 0) and (len(re.sub(r"\W", "", w.t)) < 3 or not re.search("[a-z]", w.t)): w.it = bool(by) and all(x.it for x in by) and not re.fullmatch(r"\W*(pp?|Vol|No)\W*", w.t)
        return self.frame(n, out)

    def set(self, row, line, short=False):
        """The words of a line as printed, in the places of those read. *Stars* are italics, ^ begins a note."""
        row.given = True; row.new = line.startswith("^"); line = line.lstrip("^")
        x0, x1 = row.x0, row.x1; ws = []; at = 0; plain_ = re.sub(r"\*", "", line); it = False
        for t in line.split(" "):
            on = it or t.startswith("*"); it = on and not re.search(r"\*\W*$", t[1:] if t.startswith("*") else t); t = t.replace("*", "")
            w = Word(t, (x0 + (x1 - x0) * at / len(plain_), 0, x0 + (x1 - x0) * (at + len(t)) / len(plain_), 0), on); ws.append(w); at += len(t) + 1
        row.w = ws

    def frame(self, n, rows):
        """Without the running head and the page's number, and split where the notes begin: their lines stand closer together."""
        if rows and n not in self.OPEN and rows[0].y < 50 and len(rows[0].text) < 60: rows = rows[1:]
        while rows and rows[-1].y > 500 and not getattr(rows[-1], "given", 0) and len(re.sub(r"\W", "", rows[-1].text)) < 7 and (rows[-1].x0 - min(r.x0 for r in rows) > 25 or re.fullmatch(r"\W*([\dIVXlO]{1,3}\W+[\dIVXlOxvi]+|\w{1,2})\W*", rows[-1].text)) and (len(rows) < 2 or rows[-1].y - rows[-2].y > 9): rows.pop()
        gaps = [b.y - a.y for a, b in zip(rows, rows[1:])]; off = lambda g, want: min(abs(g - want), 3)
        k = min(range(1, len(rows) + 1), key=lambda k: sum(off(g, 11.95) for g in gaps[:k - 1]) + sum(off(g, 8.05) for g in gaps[k:]) + (9 if k == len(rows) - 1 and not (gaps[k - 1] > 12.4 and re.match(r"\W*[1I]?\W? ?[A-Z]", rows[k].text) and rows[k].x0 - min(r.x0 for r in rows) > 4) else 0 if k == len(rows) or gaps[k - 1] > 9 and re.search(r"[A-Za-z]{2}", rows[k].text) else 2)) if rows else 0
        k = min(k, next((i for i, r in enumerate(rows) if getattr(r, 'new', False)), k)); body, foot = rows[:k], rows[k:]; self.gaps[n] = [(round(g, 1), rows[i + 1].text[:50]) for i, g in enumerate(gaps) if i + 1 > k and g > 10.8 or g < 6]
        lean = [(b.x0 - a.x0) / (b.y - a.y) for i, a in enumerate(body) for b in body[i + 1:] if b.y - a.y > 60 and abs(b.x0 - a.x0) < 7]; lean = statistics.median(lean) if len(lean) > 20 else 0      # a page scanned at a slant
        edge = lambda r: r.x0 - lean * (r.y - body[0].y)
        xs = [edge(r) for r in body] or [0]; left = min((x for x in xs if sum(abs(x - y) < 3 for y in xs) > min(2, len(xs) - 1)), default=min(xs))
        xs = [r.x0 for r in foot if abs(r.x0 - left) < 5]; under = statistics.median(xs) if len(xs) > 2 else left
        for r in body: r.dx = edge(r) - left
        for r in foot: r.dx = r.x0 - under
        return body, foot

    MARK = re.compile(rf"^(?:{JUNK}|[-:\"]+(?=\s)|[a-zз°>_+]\b|P\.|PP[:.,;]|[a-z]\s){{1,3}}\s?(?=\S{{2}})")

    def under(self, n, foot, k):
        """The k notes of a page. One that began on the page before goes on without an indent."""
        out = []; sure = {}
        for i, r in enumerate(foot):
            given = getattr(r, "given", False); m = r.mark = None if given else self.MARK.match(r.text); high = any(u[2] >= 2.8 and u[0] < r.x0 + 6 for u in r.ups)
            sure[i] = (4.5 < r.dx < 16) + high + (1 if m and re.match(r"[^\w\s]|\d ?[A-Z]", m[0] + r.text[len(m[0]):][:1]) else .7 if m else 0) - (r.dx > 20) + .3 * (i == 0) + (5 if getattr(r, "new", False) else -5) * given
        first = sorted(sorted(sure, key=lambda i: -sure[i])[:k])
        if any(sure[i] < 1.3 for i in first) or any(sure[i] >= 1.9 for i in sure if i not in first) or len(first) < k: self.told.append((n, "where notes begin", k, [(round(sure[i], 1), foot[i].text[:22]) for i in sure if sure[i] > .6]))
        for i, r in enumerate(foot):
            new = i in first; chars = trim(r.chars[len(r.mark[0]):]) if new and r.mark else r.chars
            if new: out.append(chars)
            elif out: out[-1] = self.join(out[-1], Line(chars))
            elif self.last: self.last["ps"][-1] = self.join(self.last["ps"][-1], Line(chars)); self.told.append((n, "goes on from the page before", r.text[:50]))
            else: self.told.append((n, "a note without a beginning", r.text[:50]))
        return out

    def number(self, n, body):
        """A note's number stands well above the line and is taller than a quotation mark. It belongs to the last word that begins before it."""
        found = []
        for r in body:
            for x in sorted({round(u[0]) for u in r.ups if u[2] >= 3.9}):
                if not found or found[-1][0] is not r or x - found[-1][1] > 3: found.append((r, x, max((w for w in r.w if w.x0 < x - 1), key=lambda w: w.x0, default=r.w[0])))
        ws = [w for *_, w in found]
        for m, j in self.PLACES.get(n, {}).items():            # where a speck hides a number, or passes for one
            r, _, w = next(((r, 0, w) for r in body for i, w in enumerate(r.w) if " ".join(x.t for x in r.w[max(0, i - 1):i + 1]).rstrip("?®}*¢").endswith(m)), (0, 0, None))
            if w is None: self.told.append((n, "no such place", m)); continue
            if j: ws.append(w)
            elif w in ws: ws.remove(w)
        order = [w for r in body for w in r.w]; ws.sort(key=order.index)
        if over := [w.t for r in body for w in r.w if w.hint > 2.5 and w not in ws]: self.told.append((n, "a number missed?", over))
        for j, w in enumerate(ws, 1):
            self.count_ += 1; w.note, w.key = self.count_, f"{n}:{j}"
            w.t = re.sub(r"(?<=[\w.,;:'’)])[}¢+*#®»°\"&%§^>]+$|(?<=[.,;:'’)])[?!\d]$|(?<=\w)\?$|(?<=\D)\d$", "", w.t)
            if re.search(r"\w[!?]?$", w.t): self.told.append((n, "a number after a word", w.t))

    def polish(self, chars):
        t = text_of(chars); out = list(chars)
        for a, b in ((r"(?<=[a-z\d)]) - (?=[a-z])", " – "), (r"(?<=[\dxvil])-(?=[\dxvil]+\b)", "–"), (r"\. \. ?\.", ". . ."), (r"\bPp\.|\bPP\.", "pp."), (r"(?<=[;,] )P\.(?= \d)", "p."), (r"F\.0\.", "F.O."), (r" ([,;:])(?=[\s\d]|$)", None), (r"\. \. \. \.|\.\.\. \.", "...."), (r"(?<=\d)•", "."), (r"\b1bid", "Ibid"), (r"(?<=\d)[oO](?=\d|\b)", "0"), (r"(?<=Vol\. )1(?=[,;])", "I"), (r"(?<=Vol\. )(?:I1|1I|11|IT)(?=[,;])", "II"), (r"Egy\.", "Égy."), (r"Etrangéres|Etrangeres", "Étrangères"), (r"Ministére", "Ministère")):
            for m in reversed(list(re.finditer(a, t))):
                if a == r"\. \. ?\." and t[m.start() - 1:m.start()] == ".": continue
                out[m.start():m.end()] = [(c, out[m.start()][1]) for c in (b if b is not None else m[1])]
            t = text_of(out)
        for i, (c, m) in enumerate(out):                        # single quotation marks
            if c in "'’‘\"“”":
                before = t[i - 1:i]; after = t[i + 1:i + 2]; opens = (not before or before in " ([—–\n-") and after.strip() and not re.match(r"\d0", t[i + 1:])
                out[i] = (("“”" if c in '"“”' else "‘’")[0 if opens else 1], m)
        return self.amend(out, self.FIXES.items())

    def amend(self, out, pairs):
        """Put right what was misread, and keep the marks. A pair that ends with \\0 holds only at the end."""
        t = text_of(out) + "\0"
        for a, b in pairs:
            i = t.find(a)
            while i >= 0:
                new = []; a_ = a.rstrip("\0")
                for op, p, q, u, v in SequenceMatcher(None, a_, b, False).get_opcodes(): new += out[i + p:i + q] if op == "equal" else [(c, tuple(x for x in out[max(i, min(i + p - (p == q), len(out) - 1))][1] if x[0] != "@")) for c in b[u:v]]
                out = out[:i] + new + out[i + len(a_):]; t = text_of(out) + "\0"; self.fixed.add(a); i = t.find(a, i + len(b))
        return out

    def finish(self, chars): return self.polish(chars)
    def end(self):
        b = super().end()
        if b and self.turned:
            for n in self.turned: self.starts[n] = f"{self.here()['id']}/{b['id']}"
            self.turned = []
        for show in self.held: show()
        self.held = []

    def page(self, n):
        """A printed page: its notes, then its text in paragraphs, quotations and verse."""
        body, foot = self.rows(n); title = n in self.OPEN
        if n == 109: body = [r for r in body if r.y > 310]
        if title: k = max(i for i, (a, b) in enumerate(zip(body, body[1:])) if b.y - a.y > 26 and i < 5) + 1; body = body[k:]
        body = [r for r in body if len(r.w) > 1 or re.search(r"\w", r.text)]
        start = self.count_; self.number(n, body); on = self.TITLED.get(n, 0); notes = self.under(n, foot, self.count_ - start + on)
        for chars in notes[:on]: self.put("p", chars, **{"in": 1})     # a note to the chapter's title, which can hold no number
        notes = notes[on:]
        for j, chars in enumerate(notes, 1):
            self.note([f"{n}:{j}"], str(start + j), [chars]); self.last = self.notes[f"{n}:{j}"]
        gaps = [99] + [b.y - a.y for a, b in zip(body, body[1:])]; parts = []
        for r, g in zip(body, gaps):
            if g > 14.2 and parts and not title or not parts: parts.append([])
            elif g > 14.2: parts.append([])
            parts[-1].append((r, g))
        self.here_ = n
        for i, part in enumerate(parts):
            small = any(part[0][0].text.startswith(x) and (x or i == 0) for x in self.SAID.get(n, ()))
            for j, (r, g) in enumerate(part):
                if r.text.isupper() and len(re.sub("[^A-Z]", "", r.text)) > 4 and g > 12.5: self.end(); h = r.text.capitalize(); self.section(re.sub(r"\b(arkiko|massawa|harar|somali|afar|showa|galla|ethiopia|egypt|tajura|zeila|berbera|aussa)\b", lambda m: m[1].capitalize(), h)); self.fresh = True; continue
                first = i == 0 and j == 0
                if small and n in (65, 215):
                    if j == 0: self.new(r, verse=1, **{"in": 1})
                    else: self.add(r, line=True)
                elif small:
                    if first and self.now and self.now[2].get("in"): self.add(r)
                    elif j == 0: self.new(r, **{"in": 1}); self.told.append((n, "quotation", r.text[:60], part[-1][0].text[-40:]))
                    else: self.add(r)
                elif self.now is None or self.fresh or r.text.startswith("Note:") or r.dx > 5 or self.now[2].get("in") or title and j == 0 and i == 0: self.new(r)
                elif g > 14.2 and i and not first: self.told.append((n, "goes on after a gap", round(g), r.text[:60])); self.add(r)
                else: self.add(r)
                if n not in self.starts and n not in self.turned: self.turned.append(n)
                self.fresh = False

    held = (); last = None; fresh = False; count_ = 0

    def printed(self, n): return n - 29 - 2 * sum(p < n for p in self.PLATES[::2])

    def build(self):
        self.held = []; said = self.words_
        for n in (10, *range(20, 224)):
            if n in self.PLATES or n in self.MAPS: self.held.append(lambda n=n: self.picture_(n)); continue
            if n in self.OPEN:
                self.end(); k = list(self.OPEN).index(n); self.alone(self.OPEN[n], extra=n == 10); self.count_ = 0; self.last = None; self.fresh = True
                if 1 < k < 10: self.chapters[-1]["label"] = f"Chapter {k - 1}"
                if n == 20 and said: self.put("p", plain(said["epigraph"][0]), verse=1, **{"in": 1}); self.put("attrib", plain(said["epigraph"][1]))
            if n == 109: self.held.append(lambda: self.picture_(109))
            self.page(n)
        self.end(); self.close(); self.bibliography(); self.index()
        if said:
            self.alone("About the book", part="Back matter")
            for title, k in ((None, "blurb"), ("The author", "author"), ("The jacket", "jacket")):
                if title: self.put("h3", plain(title))
                for t in said[k]: self.put("p", plain(t))
        for n, to in self.starts.items():
            for k in ("p.", "pp.", "page"): self.targets[f"{k} {self.printed(n)}" if n > 29 else f"{k} {ROMAN[n - 3]}"] = to

    def columns(self, n, at):
        """The lines of a page set in two columns, split at a distance from the left margin."""
        rows = [[Word(self.choose(c["say"])[0], c["x"], c["slant"] is not None and 9 < c["slant"] < 21) for c in r] for y, _, r in self.cells[n] if y > 44 and y < 521]; ys = [y for y, *_ in self.cells[n] if y > 44 and y < 521]
        xs = [r[0].x0 for r in rows]; left = min(x for x in xs if sum(abs(x - z) < 3 for z in xs) > 2); given = {k: v for k, v in self.LINES.items() if k.startswith(f"{n}|")}; out = [[], []]
        for y, r in zip(ys, rows):
            for side in (0, 1):
                ws = [w for w in r if (w.x0 >= left + at) == bool(side) and re.search(r"[\w&]", w.t)]
                if not ws: continue
                for i, w in enumerate(ws):
                    by = [x for x in ws[max(0, i - 1):i + 2] if x is not w and re.search(r"[A-Za-z]{3}", x.t)]
                    if at > 160 and len(re.sub(r"\W", "", w.t)) < 3: w.it = bool(by) and all(x.it for x in by)
                row = Row(ws, y); row.dx = ws[0].x0 - left - (at + 4 if side and at < 160 else 0)
                if f"{n}|{side}|{round(y)}" in given: 
                    if not (t := given[f"{n}|{side}|{round(y)}"]): continue
                    self.set(row, t)
                last = out[side][-1] if out[side] else None
                if last and y - last.y < 6.5 and SequenceMatcher(None, last.text, row.text).ratio() > .5:         # one line, read at two heights
                    bad = lambda r: len(re.findall(r"\d[Iıl]|[Iıl]\d|\bII\d", r.text)) + (len(r.text) < len(last.text) - 6 or len(r.text) < len(row.text) - 6) * 3
                    if bad(row) < bad(last): out[side][-1] = row
                    continue
                out[side].append(row)
        if at < 160:
            for side in out:
                xs = [r.x0 for r in side]; left = min((x for x in xs if sum(abs(x - z) < 2.5 for z in xs) > 3), default=min(xs))
                for r in side: r.dx = r.x0 - left
        return out

    def bibliography(self):
        """Numbered works, and beside each what the notes call it."""
        self.alone("Bibliography", part="Back matter"); sets = []; table = None; k = 0; back = self.LINES.get("back", [])
        plain_ = lambda t: squash(plain(t))
        for n in range(224, 233):
            works, short = self.columns(n, 203); here = []
            for r in works:
                if re.fullmatch(r"[A-Z ,]{5,}(?: \(.*\))?", r.text): table = []; sets.append((r.text.capitalize(), table)); k = 0; continue
                if r.text == "Bibliography" or r.dx > 70: continue
                if r.dx < 14 and re.fullmatch(r"\W?[\dIlıoO]{1,3}[.,]?", r.w[0].t):
                    k += 1; seen = re.sub(r"\D", "", r.w[0].t.translate(LIKE)); r.w = r.w[1:]
                    if seen != str(k): self.told.append((n, "a work's number", seen, k, r.text[:40]))
                    table.append([k, r.chars, [], r.y]); here.append(table[-1])
                elif table: table[-1][1] = self.join(table[-1][1], r)
                else: self.told.append((n, "a line outside the table", r.text))
            for r in short:
                if r.y < 128 and n == 224: continue
                own = max((e for e in here if e[3] <= r.y + 6), key=lambda e: e[3], default=None)
                if own: own[2] = self.join(own[2], r) if own[2] else r.chars
                else: self.told.append((n, "an abbreviation without a work", r.text))
        for title, table in sets:
            self.put("h3", plain(title)); self.put("table", rows=[[plain_("No."), plain_("Work"), plain_("In this book abbreviated to")]] + [[plain_(str(a)), squash(self.title_(self.amend(self.polish(b), back))), squash(self.short_(self.amend(self.polish(c), back)))] for a, b, c, *_ in table])

    def title_(self, chars):
        """The names before a colon stand upright. A title in italics is so from its first word, and between its words."""
        t = text_of(chars); k = t.find(": ")
        if k < 0: return chars
        k += 2; out = [(c, ()) for c, _ in chars[:k]] + list(chars[k:]); runs = [(m.start() + k, m.end() + k) for m in re.finditer("i+", "".join("i" if "i" in m and c != " " else " " if c == " " else "-" for c, m in out[k:]).replace(" ", "i"))]
        runs = [(a, b) for a, b in runs if t[a:b].strip()]
        if not runs: return out
        a, b = runs[0]
        if t[k] not in "‘(“" and a - k < 28 and "," not in t[k:a]: a = k
        else: runs[0] = (a, b)
        ends = [(a, b), *runs[1:]]
        for (p, q), (u, v) in zip([(k, a), *ends], ends):
            if q == a and p == k: continue
            if u - q < 18 and not re.search(r"[,’(]|\d", t[q - 1:u]): ends.append((q, u))
        for p, q in ends:
            for i in range(p, q): out[i] = (out[i][0], ("i",))
        return out

    def short_(self, chars):
        """A name, and after a comma the title in italics."""
        t = text_of(chars); k = t.find(", ") + 2
        return [(c, ()) for c, _ in chars] if "/" in t else chars[:k] + [(c, ("i",)) for c, _ in chars[k:]] if k > 1 and ("Voyage" in t or any("i" in m for _, m in chars[k:])) else chars

    def index(self):
        """Pages lead to where they begin, and the notes' numbers after them open the notes."""
        self.alone("Index", part="Back matter"); entries = []; at = {**{str(self.printed(n)): n for n in self.starts if n > 29}, **{ROMAN[n - 3]: n for n in self.starts if 19 < n < 30}}
        self.put("p", plain("Footnotes are referred to in the index by 1, 2, etc., after the appropriate page reference, as the pages of the printed book number them. Ethiopian titles are italicized. Maps and illustrations are not included in the index."))
        for n in range(234, 246):
            for k, side in enumerate(self.columns(n, 148)):
                for r in side:
                    if n == 234 and r.y < 162 or r.text == "Index" or "contd" in r.text: continue
                    for w in r.w:
                        w.t = re.sub(r"(?<=\d)°", "0", w.t).replace("tr11", "111")
                        if re.fullmatch(r"[\dIlıoOіз]+(?:-[\dIlıoO]*)?\W*", w.t) and (re.search(r"\d", w.t) or w.t.rstrip(",.;") in ("I", "l") and w.it or w.t.rstrip(",.;") == "II" and not re.search(r"Ali|Menelik|Teodros|Iyasu", r.text)): w.t = w.t.translate(str.maketrans("Ilıoo", "11100")).replace("O", "0")
                        elif re.fullmatch(r"[XVI]{2,}(-[XVI]+)?\W*", w.t, re.I) and w.t not in ("II", "II,", "II;", "III", "III,", "IV"): w.t = w.t.lower()
                    if r.dx < 5 or not entries: entries.append([0, r.chars, n, k, r.y])
                    elif r.dx < 16 and not re.match(r"and \d", r.text) or re.search(r"[\dxvi]$", text_of(entries[-1][1])) and re.match(r"(?!and\b|see\b|[xvi]+\b)[A-Za-z]{2}", r.text): entries.append([1, r.chars, n, k, r.y])
                    else:
                        a = entries[-1][1]
                        entries[-1][1] = a + r.chars if re.search(r"[\dxvi]-$", text_of(a)) else self.join(a, r)
        letter = None
        for deep, chars, n, side, y in entries:
            deep = next((v for k, v in self.LINES.get("top", {}).items() if text_of(chars).startswith(k)), deep)
            chars = self.amend(self.polish(chars), self.LINES.get("back", [])); t = text_of(chars); page = None; was = -999
            for m in re.finditer(r"(?<![\w–])(\d+|[xvi]{2,})(?:–(?:\d+|[xvi]+))?(?!\w)", t):
                v = m[1]; num = int(v) if v.isdigit() else -300 + ROMAN.index(v) if v in ROMAN else None
                if num is None or num > 1000: continue
                if page and 0 < num < 10 and num < was:
                    if note := self.notes.get(f"{at[page]}:{v}") if page in at else None: mark = f"term:{note['key']}"
                    else: self.told.append((n, "index: no such note", side, round(y), page, v, t[:60])); continue
                else:
                    if num < was: self.told.append((n, "index: out of order", side, round(y), v, t[:90]))
                    page, was = v, num
                    if v not in at: self.told.append((n, "index: no such page", side, round(y), v, t[:90])); continue
                    mark = f"to:{self.starts[at[v]]}"
                for i in range(m.start(), m.end()): chars[i] = (chars[i][0], (*(x for x in chars[i][1] if x == "i" and mark[:2] == "te"), mark))
            first = bare(t.lstrip("‘“ "))[:1].upper(); new = not deep and letter and first != letter and first > letter; letter = letter if deep else first
            self.put("p", chars, hang=1, **({"in": 1} if deep else {}), **({"gap": 1} if new else {}))

    def close(self):
        for n in self.feet: n["ps"] = [self.polish(p) for p in n["ps"]]; self.terms[n["key"]]["def"] = squash([c for p in n["ps"] for c in p])
        super().close()

    def picture_(self, n):
        """A map in black on white, or a photograph, upright."""
        for i, (box, turn, title) in enumerate(self.PICTURES[n]):
            name = f"{'plate' if n in self.PLATES else 'map'}-{n}{'b' if i else ''}"; w, h = box[2] - box[0], box[3] - box[1]
            b = self.shot(n, box, name, ("Photograph: " if n in self.PLATES else "Map: ") + title, clean=n not in self.PLATES, **({"photo": 1} if n in self.PLATES else {}))
            if n in self.PLATES: pymupdf.Pixmap(pymupdf.csGRAY, pymupdf.Pixmap(str(self.out / "fig" / f"{name}.png"))).save(self.out / "fig" / f"{name}.png")
            if turn:
                pix = pymupdf.Pixmap(str(self.out / "fig" / f"{name}.png")); d = pymupdf.open(); p = d.new_page(width=pix.height, height=pix.width); p.insert_image(p.rect, pixmap=pix, rotate=-90); p.get_pixmap(colorspace=pymupdf.csGRAY).save(self.out / "fig" / f"{name}.png"); b["w"], b["h"] = b["h"], b["w"]
            self.put("cap", plain(title))
            if n not in self.PLATES: self.starts[n] = f"{self.here()['id']}/{b['id']}"

    def front(self):
        """The jacket, without the library's tape: the black beside it covers it."""
        import numpy as np
        pix = self.doc[0].get_pixmap(dpi=300); a = np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.stride)[:, :pix.w * 3].reshape(pix.h, pix.w, 3).copy(); k = pix.w / 597
        for x0, y0, x1, y1, dx in ((300, 0, 420, 78, 135), (296, 893, 412, 936, 130)):
            X0, Y0, X1, Y1, S = (int(v * k) for v in (x0, y0, x1, y1, dx)); Y1 = min(Y1, pix.h); a[Y0:Y1, X0:X1] = a[Y0:Y1, X0 + S:X1 + S].copy()
        return pymupdf.Pixmap(pymupdf.csRGB, pix.w, pix.h, a.tobytes(), False).tobytes("png")


class Line:
    """A line whose beginning was taken off."""
    def __init__(self, chars): self.chars = chars; self.text = text_of(chars); self.left = 1


def find(path):
    if Path(path).suffix.lower() != ".pdf": return None
    try: return Abir if "ethiopiaeraofpri0000mord" in (pymupdf.open(path).metadata.get("keywords") or "") else None
    except Exception: return None
