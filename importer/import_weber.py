"""Max Weber, Politics as a Vocation, from the Internet Archive's EPUB of Gerth and Mills's translation.

The Archive's scan reads "th" as "di" and joins the words at the end of every line. weber_words.txt says what each
damaged word should be, and FIX mends the places where that depends on the sentence. The notes open from their numbers.
The file's cover is a bare title page, so this one is drawn.
"""
import html, random, re, zipfile
from pathlib import Path
import pymupdf
from import_econbooks import Book, plain
from import_kafka import page, words
from orwell_covers import font

HERE = Path(__file__).parent; FILE = "EPUB/chap_0001.xhtml"
WORD = r"[^\W\d_]+(?:['’-][^\W\d_]+)*"
FIX = {                                                                 # after the words are mended
    "THIS lecture": "This lecture", "such abroad": "such a broad", "to he a": "to be a", "said to he": "said to be", "to he sure": "to be sure", "could he made": "could be made", "must he ": "must be ", "only he solved": "only be solved",
    "he cause": "because", "his work.\"": "his work.'¹", "'estates' The": "'estates.' The", "'off politics": "'off' politics", "holds,' thou": "holds, 'thou",
    "Rate von Hans aus": "Räte von Haus aus", "part}'": "party", "analog}'": "analogy", "demagogy}'": "demagogy", "ever}'": "every", "obligatory}?": "obligatory,", "lit tie": "little", "juristic drinking": "juristic thinking", "(drinking": "(thinking",
    "—ha et": "—ira et", "election light": "election fight", "out of the light": "out of the fight", "air understanding": "an understanding", "air affair": "an affair", "Air electoral": "An electoral", "air achievement": "an achievement",
    "presidency-men": "presidency—men", "the world-has": "the world—has", "and law-expert": "and law—expert", "great apart": "great a part", "here with the problem": "herewith the problem", "politics— the": "politics—the", "executive— this": "executive—this", "propositions— either": "propositions—either",
    "Rat,1 in": "Rat,² in", "Dezernent*": "Dezernent³", "Vertrauensmänner However": "Vertrauensmänner.⁴ However", "ethics.5 ": "ethics.⁵ ", "Bundesrat will": "Bundesrat⁶ will", "bureau,7": "bureau,⁷", "association,8": "association,⁸",
}
SIGNS = "¹²³⁴⁵⁶⁷⁸"


class Weber(Book):
    id, title, author, shelf, offset, begins = "weber", "Politics as a Vocation", "Max Weber", None, 0, "Politics as a Vocation"
    edition = "Translated by H. H. Gerth and C. Wright Mills. From Max Weber: Essays in Sociology, Oxford University Press, 1946"; chapterlinks = False

    def mended_text(self, t):
        t = re.sub(r"([.,;:!?)\]])(?=[A-Za-z(])", r"\1 ", t); t = re.sub(r"(?<=\w)([(\[])", r" \1", t)
        t = re.sub(WORD, lambda m: self.words.get(m[0], m[0]), t)
        t = re.sub(r"\b([A-Z])\. (?=[A-Z]\.)|\b(i)\. (?=e\.)", lambda m: f"{m[1] or m[2]}.", t); t = re.sub(r"([.,;:!?]')(?=\w)", r"\1 ", t); t = re.sub(r"\b(to|year)(?=\d)", r"\1 ", t)
        for a, b in FIX.items():
            t, n = re.subn((r"\b" if a[0].isalpha() else "") + re.escape(a), lambda m: b, t)
            if n: self.used.add(a)
        t = re.sub(r"\b(of|with|its|and|as|the|a|in)'(?=\w)", r"\1 '", t)
        t = re.sub(r"(^|[\s(\[—])'", r"\1‘", t).replace("'", "’")
        return re.sub(r'"', "”", t)

    def build(self):
        self.words = dict(l.split("=", 1) for l in (HERE / "weber_words.txt").read_text().splitlines()); self.used = set()
        s = self.z.read(FILE).decode(); raw = [html.unescape(m) for m in re.findall(r"<p[^>]*>(.*?)</p>", s[s.find("THIS lecture") - 40:], re.S)]
        cut = raw.index("NOTES"); body, notes = raw[:cut], raw[cut + 1:]
        self.chapter("Politics as a Vocation", None, "", {"file": "w", "ids": [], "page": 3})
        self.put({"ids": [], "page": 3}, "p", plain("‘Politik als Beruf,’ Gesammelte Politische Schriften (München, 1921), pp. 396–450. Originally a speech at Munich University, 1918, published in 1919 by Duncker & Humblot, Munich.", "i"), mid=1)
        # A number alone is the foot of a page. Two feet were lost, where a paragraph starts in mid-sentence.
        n = 3; paras = []; broken = False
        for t in body:
            t = " ".join(t.split())
            if t.isdigit(): n = int(t) + 1; broken = True; continue
            if t == "POLITICS AS A VOCATION": continue
            if t[0].islower() and not broken: n += 1
            if paras and (t[0].islower() or paras[-1][1][-1] not in ".!?'’:)"): a = paras[-1][1]; paras[-1][1] = a[:-1] + t if a[-1] == "-" else f"{a} {t}"
            else: paras.append([n, t])
            broken = False
        for n, t in paras:
            p = {"ids": [], "page": n}
            t = self.mended_text(t); verse = t.startswith("Our love was new"); c = []
            if verse: t = re.sub(r", (?=When|As|And)|; (?=As)", lambda m: m[0][0] + "\n", t)
            for ch in t:
                if ch in SIGNS: k = SIGNS.index(ch) + 1; p["ids"].append(f"w#call{k}"); c.append((str(k), (f"@w#note{k}",)))
                else: c.append((ch, ()))
            self.put(p, "p", c, **({"verse": 1, "in": 1} if verse else {}))
        self.section("Notes", {"ids": [], "page": 48}, extra=1)
        t = re.sub(r"(?<=ministry\.)4", "\n4 ", "\n".join(notes)).replace("\ns", "\n5 ").replace("\n^", "\n6 ").replace("\n'1 ", "\n7 ")
        for line in t.split("\n"):
            if m := re.match(r"(\d) *(\D.*)", line): self.note({"ids": [f"w#note{m[1]}"], "page": 48}, m[1], plain(self.mended_text(m[2])), f"@w#call{m[1]}")
        self.problems += [("not found", a) for a in FIX if a not in self.used]

    def cover(self): draw(self.out / "fig/cover.png")


def draw(path):
    """An auger halfway into a thick board: "a strong and slow boring of hard boards"."""
    r = random.Random(7); d, p = page((.93, .90, .83)); thin = font("Didot.ttc", "tiro"); ink, iron, wood = (.14, .12, .11), (.25, .27, .29), (.60, .37, .20)
    words(p, "MAX WEBER", 200, 70, 19, thin, ink, True); words(p, "Politics", 200, 126, 52, thin, ink, True); words(p, "as a Vocation", 200, 170, 36, thin, ink, True)
    p.draw_rect((0, 430, 400, 600), fill=wood, color=None); p.draw_rect((0, 430, 400, 437), fill=(.72, .48, .28), color=None)
    for i in range(15):                                                 # the grain
        y = 448 + i * 10.5; a, b = r.uniform(-4, 4), r.uniform(-4, 4); p.draw_bezier((-5, y), (130, y + a), (270, y + b), (405, y + r.uniform(-2, 2)), color=(.47, .27, .14), width=r.uniform(.5, 1.5))
    p.draw_rect((187, 430, 213, 528), fill=(.20, .11, .06), color=None)                                                   # the hole
    p.draw_rect((196, 262, 204, 420), fill=iron, color=None)
    p.draw_rect((118, 244, 282, 264), fill=(.45, .25, .13), color=None, radius=.5); p.draw_rect((190, 238, 210, 272), fill=iron, color=None, radius=.2)
    for i in range(9):                                                  # the twist
        y = 372 + i * 16; p.draw_polyline([(188, y + 13), (188, y + 7), (212, y - 4), (212, y + 2)], fill=(.56, .59, .61) if y > 424 else iron, color=None, closePath=True)
    p.draw_rect((197, 420, 203, 508), fill=(.56, .59, .61), color=None); p.draw_polyline([(190, 508), (210, 508), (200, 526)], fill=(.56, .59, .61), color=None, closePath=True)
    for i in range(34):                                                 # shavings
        x = 200 + r.choice((-1, 1)) * r.uniform(16, 62); h = max(0, 1 - abs(x - 200) / 66) * 16; y = 428 - r.uniform(0, h); s = r.uniform(3, 6)
        p.draw_bezier((x - s, y), (x - s, y - s * 1.5), (x + s, y - s * 1.5), (x + s * .6, y), color=r.choice(((.76, .52, .31), (.66, .42, .23), (.84, .62, .40))), width=1.7)
    p.get_pixmap(matrix=pymupdf.Matrix(2, 2)).save(path)


def find(path):
    if Path(path).suffix.lower() != ".epub": return False
    try: return b"Weber, Max, 1864-1920" in (s := zipfile.ZipFile(path).read(FILE)) and b"Politik als Beruf" in s
    except Exception: return False
