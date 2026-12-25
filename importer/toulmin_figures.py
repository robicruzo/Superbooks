"""The diagrams in The Uses of Argument, drawn from the words the EPUB kept of them."""
import pymupdf

SIZE, LINE = 11.5, 14.5
FONT, ITALIC = pymupdf.Font("tiro"), pymupdf.Font("tiit")
wide = lambda s: FONT.text_length(s, SIZE)


class Sheet:
    def __init__(self, w, h): self.d = pymupdf.open(); self.p = self.d.new_page(width=w, height=h); self.w, self.h = w, h
    def text(self, x, y, lines, center=False):
        for i, s in enumerate(lines.split("\n")): t = pymupdf.TextWriter(self.p.rect); t.append((x - wide(s) / 2 if center else x, y + i * LINE), s, font=FONT, fontsize=SIZE); t.write_text(self.p)
    def mixed(self, x, y, line):
        """A line with its italics between underscores."""
        for i, part in enumerate(line.split("_")):
            t = pymupdf.TextWriter(self.p.rect); f = ITALIC if i % 2 else FONT; t.append((x, y), part, font=f, fontsize=SIZE); t.write_text(self.p); x += f.text_length(part, SIZE)
    def line(self, *ps): self.p.draw_polyline(ps, width=.9, color=0)
    def arrow(self, x, y, to): self.line((x, y), (to, y)); self.p.draw_polyline([(to, y), (to - 6, y - 3), (to - 6, y + 3)], fill=0, color=None, closePath=True)
    def save(self, path): self.p.get_pixmap(matrix=pymupdf.Matrix(3.4, 3.4), colorspace=pymupdf.csGRAY).save(path); return self.w, self.h


def argument(path, data, claim, warrant=None, q="", so="So, ", rebuttal=None, backing=None, account="On account of", since="Since"):
    """Data, an arrow to the claim, the warrant under the arrow, its backing under that, and the rebuttal under the qualifier."""
    many = lambda s: s.count("\n") + 1; block = lambda s: max(wide(x) for x in s.split("\n"))
    left = block(data); half = max(block(warrant or ""), block(backing or ""), wide(account) if backing else 0) / 2
    stem = max(left + 34, half + 4); word = so + q; at = stem + 30; claimx = at + wide(word) + (5 if q else 0)
    under = at + wide(so) + max(wide(q.strip(" ,")), 6) / 2 if rebuttal else 0
    if rebuttal: 
        gap = stem + half + 16 + block(rebuttal) / 2 - under
        if gap > 0: at += gap; claimx += gap; under += gap
    tall = max(many(data), many(claim)); y = 14 + (tall - 1) * LINE / 2; mid = y - 4
    w = max(claimx + block(claim), under + block(rebuttal or "") / 2) + 6
    foot = y + (tall - 1) * LINE / 2 + 8; low = foot + 22; end = low + LINE * many(warrant or "") if warrant else foot
    h = max(end + (30 + LINE * (many(backing) + 1) if backing else LINE), low + LINE * (many(rebuttal) + 1) if rebuttal else 0) + 4
    s = Sheet(w, h); s.text(2, y - (many(data) - 1) * LINE / 2, data); s.arrow(left + 9, mid, at - 5); s.text(at, y, word); s.text(claimx, y - (many(claim) - 1) * LINE / 2, claim)
    if warrant:
        s.line((stem, mid), (stem, low - 10)); s.text(stem, low + 1, since, True) if since else None; s.text(stem, low + (LINE if since else 0) + 1, warrant, True)
        if backing: top = low + LINE * (many(warrant) + (1 if since else 0)) - 8; s.line((stem, top), (stem, top + 15)); s.text(stem, top + 27, f"{account}\n{backing}" if account else backing, True)
    if rebuttal: s.line((under, y + 5), (under, low - 10)); s.text(under, low + 1, f"Unless\n{rebuttal}", True)
    return s.save(path)


def tree(path, seats, heats, semis, final):
    """A draw for a knock-out competition: eight places, four heats, two semi-finals and a final."""
    a = max(wide(x) for x in seats) + 8; b = a + 27 + max(map(wide, heats)); c = b + 27 + max(wide(x) for t in semis for x in t.split("\n")); s = Sheet(c + 26 + wide(final), 8 * 21 + 4); ys = [16 + i * 21 for i in range(8)]
    for y, t in zip(ys, seats): s.text(2, y, t)
    def join(x, y1, y2, words):
        s.line((x, y1), (x + 10, y1), (x + 10, y2), (x, y2)); m = (y1 + y2) / 2; s.line((x + 10, m), (x + 18, m)); n = words.count("\n"); s.text(x + 22, m + 4 - n * LINE / 2, words); return m
    m = [join(a, ys[2 * i] - 4, ys[2 * i + 1] - 4, heats[i]) for i in range(4)]; n = [join(b, m[2 * i], m[2 * i + 1], semis[i]) for i in range(2)]; join(c, *n, final)
    return s.save(path)


def choice(path, before, options, after):
    """A sentence with a choice of words in the middle, in braces."""
    plain = lambda t: t.replace("_", ""); say, before, tail, after = before, plain(before), after, plain(after)
    n = len(options); h = n * LINE + 10; y = h / 2 + 4; a = wide(before) + 8; b = a + 12; c = b + max(map(wide, options)) + 6; s = Sheet(c + 14 + wide(after) + 4, h); s.mixed(2, y, say)
    for i, t in enumerate(options): s.text(b, y + (i - (n - 1) / 2) * LINE, t)
    for x, k in ((a, 1), (c + 7, -1)): m = h / 2; s.p.draw_bezier((x + 7 * k, 3), (x, 3), (x + 7 * k, m), (x, m), width=.9); s.p.draw_bezier((x, m), (x + 7 * k, m), (x, h - 3), (x + 7 * k, h - 3), width=.9)
    s.mixed(c + 14, y, tail); return s.save(path)


BORN = "Harry was born\nin Bermuda"; BRITISH = "Harry is a\nBritish subject"; RULE = "A man born in\nBermuda will\ngenerally be a\nBritish subject"; ALIENS = "Both his parents were\naliens/he has become a\nnaturalised American/…"
FIGURES = {
    "warrant": (argument, dict(data="D", claim="C", so="So ", warrant="W"), "D, an arrow, so C; under the arrow: since W"),
    "harry1": (argument, dict(data=BORN, claim=BRITISH, so="So ", warrant="A man born in Bermuda\nwill be a British subject"), "Harry was born in Bermuda, so Harry is a British subject; since a man born in Bermuda will be a British subject"),
    "rebuttal": (argument, dict(data="D", q="Q, ", claim="C", warrant="W", rebuttal="R"), "D, so, Q, C; since W; unless R"),
    "harry2": (argument, dict(data=BORN, q="presumably, ", claim=BRITISH, warrant=RULE, rebuttal=ALIENS), "Harry was born in Bermuda, so, presumably, Harry is a British subject; since a man born in Bermuda will generally be a British subject; unless both his parents were aliens or he has become a naturalised American"),
    "backing": (argument, dict(data="D", q="Q, ", claim="C", warrant="W", rebuttal="R", backing="B"), "D, so, Q, C; since W, on account of B; unless R"),
    "harry3": (argument, dict(data=BORN, q="presumably, ", claim=BRITISH, warrant=RULE, rebuttal=ALIENS, backing="The following statutes\nand other legal provisions:"), "The argument about Harry, with the warrant’s backing: on account of the following statutes and other legal provisions"),
    "petersen": (argument, dict(data="D (Petersen is\na Swede)", so="So ", claim="Q (almost    C (Petersen is not a\ncertainly)        Roman Catholic)", warrant="W\n(A Swede can be taken to be\nalmost certainly not a\nRoman Catholic)", backing="B\n(The proportion of Roman\nCatholic Swedes is less\nthan 2%)", account="Because"), "Petersen is a Swede, so, almost certainly, Petersen is not a Roman Catholic; since a Swede can be taken to be almost certainly not a Roman Catholic; because the proportion of Roman Catholic Swedes is less than 2%"),
    "anne": (argument, dict(data="Anne is one of\nJack’s sisters", q="presumably, ", claim="Anne now has\nred hair", warrant="Any sister of Jack’s\nmay be taken to have\nred hair", rebuttal="Anne has dyed/gone\nwhite/lost her hair…", backing="All his sisters have previously\nbeen observed to have red hair", account="On account of the fact that"), "Anne is one of Jack’s sisters, so, presumably, Anne now has red hair; since any sister of Jack’s may be taken to have red hair, on account of the fact that all his sisters have previously been observed to have red hair; unless Anne has dyed, gone white or lost her hair"),
    "bare": (argument, dict(data="D", claim="C", so="", warrant="W", since=""), "D, an arrow to C, with W under the arrow"),
    "eclipse": (argument, dict(data="D: observed positions\nof sun, moon and\nearth up to\n6 September 1956", claim="C: precise moment at\nwhich next eclipse\nof moon after\n6 September 1956\nbecomes total", so="", since="", warrant="W: current laws of\nplanetary dynamics", backing="B: totality of experience\non which the current laws\nare based up to\n6 September 1956", account=""), "From the observed positions of sun, moon and earth up to 6 September 1956 to the precise moment at which the next eclipse of the moon becomes total, by the current laws of planetary dynamics, based on the totality of experience up to that day"),
    "regatta": (tree, dict(seats=["King’s", "Lady Margaret", "Jesus", "Christ Church", "Oriel", "New College", "Corpus Christi", "Pembroke"], heats=[f"Heat {i}" for i in range(1, 5)], semis=["First\nsemi-final", "Second\nsemi-final"], final="Final"), "The draw: King’s and Lady Margaret meet in Heat 1, Jesus and Christ Church in Heat 2, Oriel and New College in Heat 3, Corpus Christi and Pembroke in Heat 4; the first two winners meet in the first semi-final, the others in the second"),
    "schema": (tree, dict(seats=["n = 1", *"2345678"], heats=["h = 1", *"234"], semis=["5", "6"], final="7"), "The draw as numbers: places n = 1 to 8, heats h = 1 to 4, semi-finals 5 and 6, final 7"),
    "know": (choice, dict(before="‘If you know that he", options=["has murdered", "is murdering", "is going to murder"], after="her, why don’t you _do_ something about it?’"), "If you know that he has murdered, is murdering, or is going to murder her, why don’t you do something about it?"),
    "wonk": (choice, dict(before="‘If you _know_ that he", options=["has murdered", "is murdering"], after="her,"), "If you know that he has murdered or is murdering her,"),
}


def draw(name, path):
    how, what, alt = FIGURES[name]; w, h = how(path, **what); return round(w), round(h), alt
