"""Covers for Orwell's books. Where the EPUB pictures a first edition flat, that's the cover. The others are drawn after
the first editions, which it shows only at an angle; the poems and the essays never had one, so theirs follow Gollancz's."""
from pathlib import Path
import pymupdf

PICTURES = {"orwell-air": "img21.jpg", "orwell-farm": "img24.png", "orwell-1984": "img29.jpg", "orwell-catalonia": "img42.jpg", "orwell-burmese": "img11.jpg"}
FONTS = Path("/System/Library/Fonts/Supplemental")
INK, RED, YELLOW = (.09, .08, .08), (.62, .09, .28), (1, .9, .25)

def font(name, spare): return pymupdf.Font(fontfile=str(FONTS / name)) if (FONTS / name).exists() else pymupdf.Font(spare)

def draw_cover(plan, path, z):
    name = plan["id"]
    if name in PICTURES:
        pix = pymupdf.Pixmap(z.read(f"Ops/images/{PICTURES[name]}"))
        if pix.alpha: pix = pymupdf.Pixmap(pix, 0)
        return pix.save(path)
    d = pymupdf.open(); p = d.new_page(width=400, height=600)
    book, script = font("Georgia.ttf", spare="tiro"), font("Georgia Italic.ttf", spare="tiit")
    fat = font("Georgia Bold.ttf", spare="tibo"); gill = font("Trebuchet MS.ttf", spare="helv")
    def ground(color): p.draw_rect(p.rect, fill=color, color=None)
    def line(t, y, size, f, color=INK, wide=330):
        size = min(size, size * wide / f.text_length(t, size)); w = pymupdf.TextWriter(p.rect)
        w.append((200 - f.text_length(t, size) / 2, y), t, font=f, fontsize=size); w.write_text(p, color=color)
    def rule(y, width=2, inset=35, color=INK): p.draw_line((inset, y), (400 - inset, y), color=color, width=width)
    def gollancz(paper, lines, kind, foot):
        ground(paper); p.draw_rect((0, 0, 400, 92), fill=RED, color=None)
        line(kind, 58, 26, script, paper)
        y = 178
        for t in lines: line(t, y, 50, fat); y += 60
        rule(y - 22, 4); rule(y - 15, 1); line("by", y + 28, 21, script); line("GEORGE ORWELL", y + 68, 31, book)
        if foot: rule(540, 1); line(foot, 568, 14, book)
    if name == "orwell-clergyman": gollancz(YELLOW, ["A CLERGYMAN’S", "DAUGHTER"], "a novel", "GOLLANCZ")
    elif name == "orwell-aspidistra": gollancz((.93, .87, .7), ["KEEP THE", "ASPIDISTRA", "FLYING"], "a novel", "GOLLANCZ")
    elif name == "orwell-essays": gollancz((.96, .94, .89), ["ESSAYS"], "1931–1948", "AND BOOK REVIEWS")
    elif name == "orwell-poems": gollancz((.8, .87, .84), ["POEMS"], "twelve", "")
    elif name == "orwell-wigan":
        ground((.96, .42, .14))
        for t, y, size in (("THE", 82, 28), ("ROAD TO WIGAN PIER", 122, 33), ("by", 158, 20), ("GEORGE ORWELL", 192, 26), ("LEFT BOOK CLUB EDITION", 530, 19), ("NOT FOR SALE TO THE PUBLIC", 554, 15)): line(t, y, size, gill)
    elif name == "orwell-down":
        ground((.6, .68, .42)); rule(536, 2)
        for t, y, size, f in (("DOWN", 132, 84, fat), ("and", 176, 38, script), ("OUT", 254, 84, fat), ("IN PARIS", 336, 50, fat), ("and", 374, 32, script), ("LONDON", 430, 50, fat), ("by GEORGE ORWELL", 502, 25, book)): line(t, y, size, f)
    p.get_pixmap(matrix=pymupdf.Matrix(2, 2)).save(path)
