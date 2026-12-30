"""Simple covers for books that come without one, or with one that isn't wanted. The designs and the colors are those of the covers
that were drawn by hand for the shelf. The same design, color, title and author always give the same picture.

    covers.py <design-color> <width> <title> <author>    writes a PNG to standard output"""
import random, re, sys, zlib
from functools import lru_cache
from math import sin
from PIL import Image, ImageDraw, ImageFont

COLORS = {"red": (133, 61, 66), "brown": (107, 82, 61), "ochre": (158, 122, 61), "moss": (92, 110, 82), "green": (51, 92, 84), "teal": (69, 112, 128),
          "blue": (61, 84, 117), "indigo": (61, 74, 110), "plum": (97, 77, 102), "wine": (74, 26, 40), "umber": (74, 64, 56), "night": (31, 38, 48)}
PAPER, INK, GOLD, LAMP = (245, 237, 217), (33, 28, 26), (194, 158, 84), (252, 236, 200)
FACES = {"book": "Baskerville.ttc", "fine": "Didot.ttc", "fat": "Georgia Bold.ttf", "plain": "Georgia.ttf", "slanted": "Georgia Italic.ttf"}
FOLDERS = ("/System/Library/Fonts/Supplemental/", "/System/Library/Fonts/", "/Library/Fonts/", "")

def mix(a, b, part): return tuple(round(x + (y - x) * part) for x, y in zip(a, b))
def split(title): return ([x.strip() for x in title.split(":", 1)] + [""])[:2] if re.match(r"[^:]+:\s", title) else [title.strip(), ""]


@lru_cache(None)
def font(face, script, size):
    names = {"ethiopic": ["KefaIII.ttf", "Kefa.ttc", "NotoSansEthiopic-Regular.ttf"], "other": ["Arial Unicode.ttf"]}.get(script, []) + [FACES[face], "Georgia.ttf", "DejaVuSerif.ttf"]
    for name in names:
        for folder in FOLDERS:
            try: return ImageFont.truetype(folder + name, size)
            except OSError: pass
    return ImageFont.load_default(size)


class Sheet:
    """A page of 400 by 600. It's drawn at twice its size, so that edges are smooth."""
    def __init__(self, width, ground):
        self.k = width / 200; self.width = width
        self.im = Image.new("RGB", (round(400 * self.k), round(600 * self.k)), ground); self.d = ImageDraw.Draw(self.im)

    def at(self, *ns): return [n * self.k for n in ns]
    def box(self, x0, y0, x1, y1, fill): self.d.rectangle(self.at(x0, y0, x1, y1), fill=fill)
    def frame(self, x0, y0, x1, y1, color, width): self.d.rectangle(self.at(x0, y0, x1, y1), outline=color, width=max(1, round(width * self.k)))
    def rule(self, x0, x1, y, color, width): self.box(x0, y - width / 2, x1, y + width / 2, color)
    def disc(self, x, y, r, fill): self.d.ellipse(self.at(x - r, y - r, x + r, y + r), fill=fill)

    def words(self, text, face, size, color, top, high, x=200, wide=320, middle=False, lead=1.18):
        """Sets words in a space, as large as they fit, and says where they end. Lines come out about as long as each other."""
        if not text: return top
        script = "ethiopic" if re.search(r"[\u1200-\u139f\u2d80-\u2ddf]", text) else "other" if re.search(r"[\u0590-\u11ff\u13a0-\u1dff\u2e80-\ud7ff\uf900-\ufeff]", text) else ""
        def lines(size, wide):
            f, out = font(face, script, max(1, round(size * self.k))), [""]
            for w in text.split():
                more = f"{out[-1]} {w}".strip()
                if out[-1] and f.getlength(more) > wide * self.k: out.append(w)
                else: out[-1] = more
            return f, out, max(f.getlength(l) for l in out) / self.k
        while True:
            f, out, long = lines(size, wide)
            if long <= wide and len(out) * size * lead <= high or size <= 7: break
            size -= .5
        # A little smaller is better than another line.
        if len(out) > 1:
            g, less, long = lines(size * .8, wide)
            if long <= wide and len(less) < len(out): f, out, size = g, less, size * .8
        if len(out) * size * lead > high: out = out[:max(1, int(high / size / lead))]; out[-1] += "…"
        elif len(out) > 1:
            narrow = wide
            while narrow > wide / 3:
                _, less, long = lines(size, narrow - 6)
                if len(less) > len(out) or long > narrow - 6: break
                narrow -= 6; out = less
        y = top + (high - len(out) * size * lead) / 2 if middle else top
        for l in out: self.d.text((x * self.k, (y + size * lead * .78) * self.k), l, font=f, fill=color, anchor="ms"); y += size * lead
        return y

    def done(self): return self.im.resize((self.width, round(self.width * 1.5)), Image.LANCZOS)


# ---- the designs

def label(width, color, title, author, seed):
    """Paper boards with a cloth spine and a printed label."""
    p = Sheet(width, color); p.box(0, 0, 46, 600, mix(color, (0, 0, 0), .38)); p.box(48, 0, 50, 600, mix(color, (0, 0, 0), .2))
    p.box(86, 90, 364, 372, PAPER); p.frame(94, 98, 356, 364, INK, 1.6); p.frame(98, 102, 352, 360, INK, .6)
    high = 150 if author else 220
    p.words(title.upper(), "book", 42, INK, 122, high, 225, 224, True)
    if author: p.rule(190, 260, 288, INK, 1.2); p.words(author, "slanted", 19, INK, 300, 48, 225, 224, True)
    return p

def band(width, color, title, author, seed):
    """A band of color over plain paper, and heavy type."""
    p = Sheet(width, mix(PAPER, color, .1)); main, under = split(title); p.box(0, 0, 400, 92, color)
    p.words(under, "slanted", 21, PAPER, 14, 64, middle=True, wide=340)
    y = p.words(main.upper(), "fat", 48, INK, 128, 270, wide=330)
    p.rule(35, 365, y + 16, INK, 4); p.rule(35, 365, y + 23, INK, 1)
    p.words(author.upper(), "plain", 28, INK, y + 48, 90, wide=330)
    p.rule(35, 365, 556, INK, 1)
    return p

def block(width, color, title, author, seed):
    """The author on a block of color, the title under it, and gold lines between."""
    p = Sheet(width, PAPER); p.box(0, 0, 400, 234, color)
    main, under = split(title)
    p.words((author or main).upper(), "fat", 54, PAPER, 30, 174, wide=336, middle=True)
    for y in (250, 259, 268, 277): p.rule(0, 400, y, GOLD, 2)
    if author: p.words(main.upper(), "fat", 50, mix(color, INK, .15), 306, 160, wide=336, middle=True)
    p.words(under, "slanted", 20, INK, 476, 60, wide=330, middle=True)
    p.rule(150, 250, 560, GOLD, 2)
    return p

def lamp(width, color, title, author, seed):
    """One light in the dark."""
    dark = mix((15, 15, 17), color, .3); p = Sheet(width, dark)
    for r, part in ((98, .1), (74, .2), (54, .36)): p.disc(200, 180, r, mix(dark, mix(color, LAMP, .5), part))
    p.disc(200, 180, 35, LAMP)
    main, under = split(title)
    y = p.words(main, "fine", 42, LAMP, 322, 128, wide=330)
    y = p.words(under, "slanted", 17, mix(dark, LAMP, .65), y + 6, 44, wide=310)
    if author: p.rule(170, 230, max(y + 18, 484), mix(dark, LAMP, .4), 1)
    p.words(author.upper(), "plain", 19, LAMP, max(y + 32, 498), 56, wide=320)
    return p

def hills(width, color, title, author, seed):
    """Hills behind hills. Each book has its own."""
    sky = mix(PAPER, color, .16); p = Sheet(width, sky); r = random.Random(seed)
    main, _ = split(title)
    y = p.words(author.upper(), "fine", 17, mix(color, INK, .55), 48, 44, wide=320)
    p.words(main, "fine", 44, mix(color, INK, .7), y + 12, 150, wide=330)
    p.disc(r.randint(90, 310), r.randint(312, 336), 34, mix(GOLD, sky, .12))
    for n in range(4):
        base, tall, a, b, turn = 366 + n * 54, 34 - n * 4, r.uniform(.8, 1.5), r.uniform(1.9, 3.1), r.uniform(0, 6.3)
        edge = [(x, base - tall * (sin(a * x / 64 + turn) * .7 + sin(b * x / 64 + turn * 2) * .3)) for x in range(-4, 409, 2)]
        p.d.polygon([v * p.k for at in [(-4, 610), *edge, (408, 610)] for v in at], fill=mix(sky, mix(color, INK, .25), (.3, .52, .76, 1)[n]))
    return p

def arch(width, color, title, author, seed):
    """A doorway in deep color, lettered in gold."""
    deep = mix(color, (0, 0, 0), .3); p = Sheet(width, deep); gold = mix(GOLD, LAMP, .2)
    main, _ = split(title)
    p.words(main.upper(), "book", 44, gold, 46, 172, wide=326, middle=True)
    for n in range(5):
        half, top = 84 - n * 15, 246 + n * 20; fill = gold if n == 4 else mix(deep, mix(color, LAMP, .45), .16 + n * .2)
        p.disc(200, top + half, half, fill); p.box(200 - half, top + half, 200 + half, 500, fill)
    p.rule(90, 310, 501, gold, 2)
    p.words(author.upper(), "book", 21, gold, 520, 54, wide=320, middle=True)
    return p


DESIGNS = {"label": label, "band": band, "block": block, "lamp": lamp, "hills": hills, "arch": arch}

def usual(title):
    """The design and color a book gets if nobody chooses."""
    n = zlib.crc32(title.encode()); return f"{list(DESIGNS)[n % len(DESIGNS)]}-{list(COLORS)[n // 7 % len(COLORS)]}"

def draw(look, title, author, width=800):
    design, color = look.split("-"); clean = lambda s: re.sub(r"[\x00-\x1f\x7f]+", " ", s).strip()
    return DESIGNS[design](width, COLORS[color], clean(title) or "Untitled", clean(author), zlib.crc32(title.encode())).done()


if __name__ == "__main__": draw(sys.argv[1], sys.argv[3], sys.argv[4], int(sys.argv[2])).save(sys.stdout.buffer, "PNG")
