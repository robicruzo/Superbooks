# /// script
# requires-python = ">=3.11"
# dependencies = ["pymupdf", "pyobjc-framework-Vision; sys_platform == 'darwin'"]
# ///
"""Convert the 3rd edition PDF of Cowen and Tabarrok's "Modern Principles of Economics" into book.json.

This PDF hides its text in three ways. Every letter is stored under a stand-in code. Each typeface is cut
into dozens of nameless fonts, so bold and italic are recognized by how wide the letters are. And many
signs, and some whole lines, are small pictures: signs are looked up by their pixels, lines are read by
the Mac's own text recognition.
"""
import itertools, json, os, re
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
import pymupdf
from common import Joiner, near, squash

pymupdf.TOOLS.mupdf_display_errors(False)
FIRST, LAST = 53, 914            # chapter 1 to the end of the glossary
OFFSET = 52                      # printed page = PDF page - 52
ORANGE, TEAL, BLUE, SLATE = 0xf37053, 0x6ba7ae, 0x007392, 0x77787b

# The width of each letter in each typeface, in thousandths of the type size.
WIDTHS = {
    "serif": "$457 %718 &728 (301 )301 *509 ,259 -395 .259 /457 0489 1489 2489 3489 4489 5489 6489 7489 8489 9489 :259 ?353 A676 B634 C728 D759 E593 F530 G739 H791 I332 J301 K697 L551 M916 N812 O822 P562 Q822 R801 S489 T676 U791 V687 W1000 X750 Y707 Z676 a395 b500 c426 d500 e437 f270 g468 h520 i259 j250 k500 l239 m791 n520 o520 p500 q500 r332 s301 t291 u520 v478 w739 x489 y468 z405 ’259 “478 ”478",
    "sans": "$555 %832 &703 (259 )259 *443 ,277 -332 .277 /369 0555 1555 2555 3555 4555 5555 6555 7555 8555 9555 :277 ?481 A685 B629 C703 D740 E592 F555 G777 H721 I263 J481 K629 L500 M889 N777 O833 P573 Q833 R592 S555 T573 U685 V610 W943 X629 Y573 Z555 a518 b610 c481 d610 e555 f295 g610 h555 i239 j239 k481 l239 m851 n555 o592 p610 q610 r331 s425 t331 u555 v481 w721 x481 y481 z425 ’259 “518 ”518",
    "heavy": "$591 %906 (295 )295 ,295 -314 .295 /388 0591 1591 2591 3591 4591 5591 6591 7591 8591 9591 :295 ?518 A721 B647 C684 D758 E610 F573 G777 H740 I277 J500 K684 L518 M925 N795 O832 P610 Q851 R629 S573 T573 U721 V666 W980 X684 Y629 Z610 a536 b629 c481 d629 e573 f351 g629 h573 i259 j259 k536 l259 m869 n573 o609 p629 q629 r388 s443 t388 u573 v518 w795 x536 y518 z481 ’295 “518 ”518",
    "medium": "$555 %851 &721 (277 )277 ,277 -315 .277 /388 0555 1555 2555 3555 4555 5555 6555 7555 8555 9555 :277 ?500 A703 B629 C703 D740 E610 F573 G777 H740 I277 J481 K647 L518 M905 N795 O831 P592 Q831 R610 S555 T573 U703 V629 W961 X647 Y611 Z592 a518 b610 c481 d610 e555 f332 g610 h555 i239 j239 k518 l239 m851 n555 o593 p610 q610 r369 s443 t369 u555 v500 w758 x518 y500 z462 ’277 “518 ”518",
    "light": ",259 -332 .259 0519 1519 2519 3519 4519 5519 6519 7519 8519 9519 :259 A684 B629 C703 D740 E592 F555 G777 H721 I259 L500 M888 N777 O833 P573 Q833 R592 S555 T573 U683 V592 W943 X610 Y573 a518 b610 c480 d610 e555 f295 g610 h555 i239 k480 l239 m851 n555 o593 p610 q610 r332 s425 t332 u555 v462 w703 x480 y462 z425",
    "italic": "$458 &707 (280 )280 ,291 -332 .291 /457 0509 1509 2509 4509 5509 6509 7509 8509 9509 :291 ?395 A697 B614 C728 D759 E625 F562 G780 H759 I322 J301 K707 L582 M853 N770 O791 P562 Q791 R697 S530 T655 U728 V697 W957 X687 Y625 Z687 a405 b405 c270 d437 e343 f228 g375 h457 i239 j239 k457 l228 m676 n468 o395 p437 q416 r270 s301 t259 u468 v405 w603 x489 y437 z500 ’291 “500 ”500",
    "black": "&758 (313 )313 ,295 -295 .295 /406 0591 1591 2591 3591 4591 5591 6591 7591 8591 9591 :295 ?555 A740 B647 C684 D758 E629 F592 G777 H758 I295 J500 K721 L536 M943 N814 O831 P629 Q851 R647 S573 T573 U740 V703 W1000 X721 Y647 Z629 a536 b629 c481 d629 e573 f369 g629 h573 i259 j259 k555 l259 m869 n573 o609 p629 q629 r406 s462 t406 u573 v555 w832 x555 y555 z500 ’295 “519 ”519",
    "book": "$555 %832 &721 (277 )277 ,277 -332 .277 /369 0555 1555 2555 3555 4555 5555 6555 7555 8555 9555 :277 ?481 A703 B629 C703 D740 E592 F555 G777 H721 I259 J481 K629 L500 M906 N777 O833 P592 Q833 R610 S555 T573 U703 V610 W962 X629 Y593 Z573 a518 b610 c481 d610 e555 f314 g610 h555 i239 j239 k500 l239 m851 n555 o593 p610 q610 r351 s425 t351 u555 v481 w740 x500 y481 z443 ’277 “518 ”518",
    "serifbold": "%895 (353 )353 ,312 -416 .312 /530 0500 1500 2500 3500 4500 5500 6500 7500 8500 9500 :312 A739 B697 C739 D822 E645 F593 G780 H832 I364 J343 K739 L603 M926 N812 O843 P645 Q843 R770 S562 T728 U770 V750 W1000 X801 Y750 Z750 a478 b572 c489 d572 e478 f322 g551 h562 i291 j280 k541 l270 m926 n572 o572 p572 q572 r395 s375 t343 u572 v520 w780 x530 y520 z509 ’312",
    "semibold": "(350 )350 ,288 -387 .288 /476 :288 A710 B648 C738 D783 F549 G738 H809 I342 L576 M927 N819 P557 R792 S522 T683 U801 a441 b530 c450 d530 e468 f305 g513 h540 i260 j260 k530 l270 m819 n540 o540 p522 q530 r359 s350 t315 u540 v522 w774 x540 y485 z468 ’288",
    "label": ".330 0772 1772 2772 3772 4772 5772 6772 7772 8772 9772 A770 B793 C800 E754 F670 G854 H879 I383 L682 N868 R801 S808 T625 U845",
    "arial": "$556 %889 &667 (333 )333 *389 ,278 -333 .278 /278 0556 1556 2556 3556 4556 5556 6556 7556 8556 9556 :278 ?556 A667 B667 C722 D722 E667 F611 G778 H722 I278 J500 K667 L556 M833 N722 O778 P667 Q778 R722 S667 T611 U722 V667 W944 X667 Y667 Z611 a556 b556 c500 d556 e556 f278 g556 h556 i222 k500 l222 m833 n556 o556 p556 r333 s500 t278 u556 w722 y500 “333",
    "bolditalic": ".322 0468 5468 6468 A718 B655 C728 D801 E655 G801 H801 I375 J353 M895 N770 O822 P634 Q822 R687 S520 T697 U750 W1062 X759 Y666 a457 b447 c332 d447 e375 g437 h500 i291 k500 l270 m750 n509 o447 p489 r332 s343 t301 u500 v426 w666 x500 y457 ’322",
    "bolditalic2": "B621 C747 E621 F579 G783 H783 L584 M873 R720 T710 V720 a441 b414 c315 d441 e359 f267 g396 h476 i251 k476 l251 m710 n485 o414 p458 r305 s350 t260 u485 v450 w639 y450 ’278",
    "star": "*500",
    "helv": "A647 C721 D703 E610 F573 G758 I258 L555 N721 O759 P647 R684 S647 T573 X610 Y647 a536 c536 e536 f295 h555 i221 l221 m852 n555 o573 p592 r332 s500 t314",
}
WIDTHS = {f: {w[0]: int(w[1:]) for w in t.split()} for f, t in WIDTHS.items()}

# Signs the book stores as pictures: each sign, and the first digits of its pictures' fingerprints.
SIGNS = {
    '=': "b9990766 ad832f35 1d3e2e8e c50e74bb 2490a938 a999cc5d e12f9107 b9cf0c2b 49472dbd 386c1269 68c2118c 289c2673 66861f3c f375dc29 227a771d d3bcc3c8 d8815c02 4032ab91 7ed329d7 42c23ac2 a6a25b1b 58171c56 e37353d9 faebc9f3 7af64428 b0db0567 3ae125a4 48fcbb50 cf8758b5 d8c3474b 2e20fb02 2e8eb9b3 97bb75a6 925bd652 66794966 e7ad5830 dea7bdc3 891de985 443eddf7 ac1b4fb2 5b17d041 1349c5d0 6cf29d1e 5d68ebb6 00589e37 13a72bcc cc3d7ccf 3059db4d 1dd054d0 f329bc54 c52a9536",
    '×': "bdac4aaf 4f973f10 d346cbf9 ba4c4b9c cd49f44f 0a7e9900 e6092fc3 21423792 af9d47ac 4849fcb3 4b4726a2 9abd6110 b49e3834 5eaeac41 3c76ae56 895afa02 b2229dbb 0809bf93 6e504474 84a75e90 01e2d151 2d87f696 9e92599b 8aa366ee b0e7f2a2 4cef1f8f 13ff9d68 62182571 78c96ab3 677fb6cb e71c7c5a 1706b8b7 cb99a190 e51a2eb7 3e8befb8",
    "\u20d7": "5a5c0edc 5840def6 9d4bec7c b64854b6 dedb7500 49687e43 a2e68de1 8ee63210 b2c73f6c 26a1f13d 718e23d2 1bb24247 63611996 e9621eb3 e1794099 6117259f abdd270b 0a71ef17 02313b2a c52c0ed0 6c8b7f48 a1cf89d4 a69d0f44 16ec2963 e5cf7e57 ea375025 fefdc35e 9ff56f39 87ec483e 871e1195 a0dce46e 178812cf c0d88e82 cf0625ce d46de176 599b6eff 020241da 368a6405 a7cbdfde 339a2683 d124796c 84d205fb ef36b14e 42b0ab27 3678a5d7 845fa0cf 31fd818f d3c698be cd9bca8e",
    '−': "75d159e6 1663aee6 f50c345a cc23ff80 1175cd87 6d786af0 6a77b115 f1c3f476 b3bdfd62 cbabfe42 908fcdfb 35f4f9b6 6ba888d7 9e1e906c 2534a449 5c5ef6a0 8823a742 6104adb7 e0d9ab91 bb91fe8e 0ef827f0 85eb48bb 1c075fea c2973cdc 25a6a180 c5136858 a313e94c bc731e52 bb4262e5 b2381c98 cdf2492b f25ae50b 95d750a9 3576ed2d 67b2714c 8a5c6eb0 4ea0cc5f 18c85aa8 d475efac",
    '+': "abcfe3ae 1ee1bce3 1af930c3 324ff626 f683a273 fd5d99bc 382c2737 3893adad d60b202a f0461933 809267cc 5a0d27c6 503eb147 b3c8edc3 3dcae542 ac40d94c e08a7172 78cfeb55 b7c8c4b8 660692b3 768f1855 e92d8fda 0357b226 f97bcc08 49e94b38 3e7dd32b 086e7a08 109d76dc 9c97f818 f90f3bb6 57ad45a2 28bc2015 0d504be2 3221c54c 1f5508b2",
    '>': "173b28b7 ce462472 28c0f0ae 3b4b24c6 7541aa7a 2661900c 8a908d6d 9e0b6a36 64cd8e79 55e435d7 4ea24062 fd32d3e0 7fa5f3ec 8ceed4b5",
    'Δ': "32c31d84 51a5ed8e beb07c35 bf945636 2890a6bf 7a1dcfca d30641da c98bbd1a 6061b049 2a710618 745ad110 2c2bf009 220aad27 bc593605 d3a34e00 a52db8f1 89163de4",
    '<': "9a7d542e ac93de78 0868c697 5d579ee7 54974362 7775ec07 513e6305 02cf5aeb 35900744 d0abcd92",
    'π': "6cc36a72 01359bef 1cd4ef07 396c52e0 df77d712 84249f8e 73387951 a908b0a8 60ba1459 caa9e3f7 57e7196d 09f699fd 30019374 7fc5ddd9 cc7b4906 31b6a2a5 0d672376",
    '': "2fcc06a0 fa8f9f3b c0a457f6 0f335892 b6baaefa 9f248585 d1675e5c dbf6ee69 fb0cf4f7 3a055071 7f88a2f5 d0ce3e49 aaf83161 5e8d403a 6628152c 17dcfc6b 23573c32 19122e34 5bf82473 3afad134 10867a76 5aa1a56b b0f7a67d 286e2824 3a50fec0 1460bf4d 0f71b060 c23af5fa 2c708125 4ab3b240 ae75efcc 54183060 3d1d265b c5e74a0b 49032d9e 32e7daa6",
    'γ': "da0ede3c ffc4d526 b44b89ab ecaa720b 77c36f10 1f2ee765 ea87aeed",
    '↑': "f06d44c3 e45d75fd b5ef79c1 db68df14",
    '√': "46200a1d 646dafcb ac6a84ae aa6b8636 cb4487a8 bae73246 3bda0fb5 7205d279 2c823987 6a17e037 175572ee 875f3f01 1dee8226 9b1521cc c8a87872",
    '|': "febfbfcd 7bfddaf5",
    '¯': "f4607cc1 08a578e5 c309fca3 c088108e fe924cef bfc6c812 195cc3de 06fca4a8 449a277f c9dcc1aa fac0f551 99f993f0 9510ddc1 72831e07 a0fa0118 cc070354",
    '/': "456afed8 9cfc1784",
    'δ': "b19fdf94 d92944a9 3e35f964 32b4da06 934e7714 5da92075",
    '↓': "d0be98c7",
    '″': "a4e26d18 389a0999 f3428c2d",
    '≠': "71c0641a 846f377c",
    '≥': "854d398f a3358787",
    '′': "29719309 cabc7d97",
    '☺': "d909e131",
    '≡': "f280ecad",
    '≈': "d7c9b162 ccd5192d",
    '€': "b57f53da c3751c81 3ae4b436",
    '÷': "e86d11b0",
}
SIGNS = {k: c for c, t in SIGNS.items() for k in t.split()}


for c, keys in {'−': '4375c087 a9005fa2 de7ec3d4', '×': 'f31d9e71 4b663683 b5cd0c91', '>': '63732a8a 5b5a0a05', '<': '2abd0476 e29eda8f', '=': '7a7317c8 3832da98 0c2f243d a9fc76e4 a4551fa8 abb21f47 e81bbf12 4bada709 093c9f2f c98bbd1a', '′': '4e40a600', '√': '7a3edf4c 41a6d164', '¯': 'f2437ae5', '+': '611ae493 96fd9462 19332571 367fa8ba', '−Δ': 'a313e94c', '\u20d7': '41650b1e 9428498e 4642ccff 05d742c2 127d55c8 9f19f745 b24aca6a 05dc71c7 de230b05 5c0651c1 63a1a8da 9d56c9f6 98e4fd2e 64654313 88cde972 40f97e8e 8aae4d38', '': '05972dd2 3eef65f9 6288d970 e93289c2 bd645ff7 fb0ad57c 583738e2 c228440f bb9d6534 b40ce7fa 388fb243 9408a1a2 216197f1'}.items():          # in captions and beside the Check Yourself boxes
    for k in keys.split(): SIGNS[k] = c


def decode(c):
    n = ord(c)
    if n == 0xf020: return " "
    if 0xf021 <= n <= 0xf0ff: return bytes([(0x120 - (n - 0xf000)) & 255]).decode("cp1252", "replace")
    return c


def start(path):
    global DOC
    DOC = pymupdf.open(path)


def read(n):
    """Everything on a page as plain data: lines of letters, filled and stroked shapes, and pictures."""
    pg = DOC[n - 1]
    lines, widths = [], defaultdict(dict)
    for b in pg.get_text("rawdict", flags=pymupdf.TEXT_PRESERVE_WHITESPACE)["blocks"]:
        for l in b.get("lines", []):
            gl = []
            for s in l["spans"]:
                for ch in s["chars"]:
                    c, (x0, y0, x1, y1) = decode(ch["c"]), ch["bbox"]
                    if l["dir"][0] > .99: widths[s["font"]].setdefault(c, round((x1 - x0) / s["size"] * 1000))
                    gl.append((c, x0, x1, ch["origin"][1], s["size"], s["font"], s["color"]))
            if any(g[0].strip() for g in gl): lines.append((l["dir"][0] > .99, tuple(l["bbox"]), gl))
    shapes = []
    for g in pg.get_drawings():
        r = g["rect"]
        shapes.append((g["type"], (r.x0, r.y0, r.x1, r.y1), tuple(round(c, 2) for c in g["fill"] or ()), tuple(round(c, 2) for c in g.get("color") or ()),
                       len(g["items"]), "".join(i[0] for i in g["items"][:4]), (g.get("dashes") or "[]")[:4] not in ("[]", "[] 0")))
    pics = [(tuple(i["bbox"]), i["digest"].hex()[:8], i["width"], i["height"]) for i in pg.get_image_info(hashes=True)]
    return {"n": n, "lines": lines, "widths": dict(widths), "shapes": shapes, "pics": pics}


def read_all(path, pages):
    with ProcessPoolExecutor(min(6, os.cpu_count() or 2), initializer=start, initargs=(path,)) as pool:
        return list(pool.map(read, pages, chunksize=12))


def name_fonts(raw):
    """Which typeface each nameless font is a piece of."""
    seen = defaultdict(dict)
    for p in raw:
        for f, w in p["widths"].items():
            for c, v in w.items(): seen[f].setdefault(c, v)
    out = {}
    for f, w in seen.items():
        best = None
        for face, ref in WIDTHS.items():
            known = [c for c in w if c in ref]
            if not known: continue
            off = sum(abs(w[c] - ref[c]) > 5 for c in known)
            score = (off / len(known), -len(known))
            if best is None or score < best[0]: best = (score, face)
        out[f] = best[1] if best and best[0][0] < .2 else "?"
    return out


SERIF = {"serif", "italic", "serifbold", "semibold", "bolditalic", "bolditalic2", "star"}
BOLD = {"heavy", "medium", "black", "serifbold", "semibold", "bolditalic", "bolditalic2", "label"}
SMALL = set("a an and as by for from in into of on or the to versus vs. with".split())
TERMINAL = re.compile(r"[.?!:;…][”’\"')\]]*[*†‡]*$")
FIG, TAB, WIO, BAR, CHECK = {(1.0, .91, .79)}, {(.8, .86, .89), (.8, .9, .77)}, {(.85, .89, .91)}, {(.53, .65, .52)}, {(.22, .47, .74)}


def text_of(chars): return "".join(c for c, _ in chars)
def clean(t): return re.sub(r"\s+", " ", t).strip()
def inside(b, r, slack=2): return r[0] - slack < (b[0] + b[2]) / 2 < r[2] + slack and r[1] - slack < (b[1] + b[3]) / 2 < r[3] + slack
def meets(a, b, x=1.5, y=1.5): return a[0] < b[2] + x and b[0] < a[2] + x and a[1] < b[3] + y and b[1] < a[3] + y
def union(rs): return [min(r[0] for r in rs), min(r[1] for r in rs), max(r[2] for r in rs), max(r[3] for r in rs)]


def clump(rects, x=1.5, y=1.5):
    """Join rectangles that touch."""
    out = []
    for r in rects:
        r, rest = list(r), []
        for o in out:
            if meets(r, o, x, y): r = union([r, o])
            else: rest.append(o)
        out = rest + [r]
    again = len(out) < len(rects)
    return clump(out, x, y) if again and len(out) > 1 else out


class Seg:
    """Letters printed side by side: c, x0, x1, baseline, size, face, color."""
    def __init__(self, gl):
        self.g = sorted(gl, key=lambda g: g[1])
        real = [g for g in self.g if g[0].strip()] or self.g
        self.x0, self.x1 = min(g[1] for g in real), max(g[2] for g in real)
        self.size = max(g[4] for g in [g for g in real if g[0] not in '()[]{}'] or real)     # brackets can be tall
        big = [g for g in real if g[4] > self.size * .9]
        self.y = Counter(round(g[3], 1) for g in big).most_common(1)[0][0]
        self.face = Counter(g[5] for g in big).most_common(1)[0][0]
        self.color = Counter(g[6] for g in big).most_common(1)[0][0]
        self.box = (self.x0, self.y - self.size * .75, self.x1, self.y + self.size * .22)
        self.lead = next((g for g in self.g if g[0].strip()), self.g[0])
        self.stack()
        self._chars = None

    def stack(self):
        """Where a letter is printed under a raised word, read the lower one first."""
        small = lambda g: g[4] < self.size * .9 and g[0].strip()
        for i, g in enumerate(self.g):
            if not small(g) or not g[3] > self.y + .8: continue
            j = next((k for k in range(max(0, i - 2), i) if small(self.g[k]) and self.g[k][3] < self.y - 1.2 and g[1] < self.g[k][2]), None)
            if j is None: continue
            k = i + 1
            while k < len(self.g) and small(self.g[k]) and self.g[k][3] > self.y + .8: k += 1
            self.g[j:k] = self.g[i:k] + self.g[j:i]

    @property
    def text(self): return clean(text_of(self.chars()))

    def chars(self):
        if self._chars is None:
            out, prev = [], None
            for i, g in enumerate(self.g):
                c, m = g[0], []
                if not c.strip() and prev and prev[0].isalpha():           # a space that takes no room: the word goes on
                    on = next((q for q in self.g[i + 1:] if q[0].strip()), None)
                    if on and (on[0].islower() or on[4] < self.size * .9 and abs(on[3] - self.y) > .8) and on[1] - prev[2] < self.size * (.22 if on[4] < self.size * .9 and abs(on[3] - self.y) > .8 else .08): continue
                if g[5] in BOLD: m.append("b")
                if g[5] in ("italic", "bolditalic", "bolditalic2"): m.append("i")
                if g[4] < self.size * .9 and c.strip():
                    if g[3] < self.y - 1.2: m.append("sup")
                    elif g[3] > self.y + .8: m.append("sub")
                elif c.isalnum() and prev and prev[0].isalnum() and 1.8 < g[3] - self.y < 4.5 and g[1] - prev[2] < 1.2: m.append("sub")
                if len(g) > 7: m = [g[7]]
                if not c.strip(): m = [k for k in (out[-1][1] if out else ()) if k in ("b", "i")]; c = " "
                elif prev and prev[0].strip() and g[1] - prev[2] > self.size * .17: out.append((" ", ()))
                if c == "\u20d7" or c.strip() or not out or out[-1][0] != " ": out.append((c, tuple(m)))
                prev = g
            while out and out[0][0] == " ": out.pop(0)
            while out and out[-1][0] == " ": out.pop()
            self._chars = out
        return self._chars


def rows_of(segs, reach=60):
    """Segments on one baseline become one row."""
    out = []
    for s in sorted(segs, key=lambda s: (s.y, s.x0)):
        for r in reversed(out[-6:]):
            if near(r.y, s.y, 2.6) and (0 <= s.x0 - r.x1 + 6 < reach or 0 <= r.x0 - s.x1 + 6 < reach):
                out[out.index(r)] = Seg(r.g + s.g); break
        else: out.append(s)
    return sorted(out, key=lambda r: r.y)


class Page:
    def __init__(self, raw, fonts, signs, problems):
        self.n = n = raw["n"]
        self.left = 61.4 if n % 2 else 208.6
        self.right = self.left + 345.4
        self.problems = problems
        self.shapes = raw["shapes"]
        fill = lambda keys, w=20, h=5: [s[1] for s in raw["shapes"] if "f" in s[0] and s[2] in keys and s[1][2] - s[1][0] > w and s[1][3] - s[1][1] > h]
        self.opener = any(s[2] == (.94, .96, .98) and s[1][3] > 300 for s in raw["shapes"])
        self.figs = clump(fill(FIG, 60, 30))
        self.tabs = clump([r for r in fill(TAB, 60, 8) if not any(inside(r, f) for f in self.figs)], 1.5, 3)
        self.wio = clump(fill(WIO, 120, 40))
        self.bars = clump(fill(BAR, 100, 5)) if not self.opener else []
        self.checks = clump(fill(CHECK, 60, 8))
        self.split = [s[1] for s in raw["shapes"] if s[0] == "s" and near(s[1][0], s[1][2], 1) and 300 < s[1][0] < 312 and s[1][3] - s[1][1] > 40 and not any(f[1] - 2 < s[1][1] and s[1][3] < f[3] + 2 for f in self.figs)]
        boxed = self.figs + self.tabs
        phones = [r for t, r, f, *_ in raw["shapes"] if f == (0.0, 0.0, 0.0) and 40 < r[2] - r[0] < 56 and 70 < r[3] - r[1] < 90]
        self.phones = phones
        # Photographs are often stored in slices.
        photo = [p[0] for p in raw["pics"] if p[0][1] > 52 and p[0][2] - p[0][0] > 24 and p[0][3] - p[0][1] > 2.5 and not (p[2] < 760 and p[0][3] - p[0][1] < 16.5 and p[0][1] > 0 and p[1] and p[0][3] - p[0][1] > 5)]
        self.photos = [r for r in clump([r for r in photo if not any(inside(r, f, 4) for f in boxed + phones)], 1, 1) if r[2] - r[0] > 40 and r[3] - r[1] > 30]
        self.art = self.find_art(boxed)
        self.head, self.signs, self.strips = [], [], []
        segs = []
        for flat, box, gl in raw["lines"]:
            g = [(c, x0, x1, y, z, fonts.get(f, "?"), col) for c, x0, x1, y, z, f, col in gl]
            if box[1] < 52 and not self.opener: self.head.append(Seg(g)); continue
            if not flat: continue
            segs.append(Seg(g))
        panels = [s[1] for s in raw["shapes"] if "f" in s[0] and s[2] == (1.0, 1.0, 1.0) and any(inside(s[1], f, 1) for f in self.figs) and s[1][2] - s[1][0] > 60 and s[1][3] - s[1][1] > 40]
        for box, key, w, h in raw["pics"]:
            W, H = box[2] - box[0], box[3] - box[1]
            if box[1] < 52 or H > 19 or any(inside(box, r, 3) for r in self.photos + panels + phones + self.art): continue
            if any(inside(box, f, 3) for f in self.figs) and signs.get(key, "-" if W > 24 and H > 5 else "") == "": continue
            if any(k == key and near(b[0], box[0], 1.5) and near(b[1], box[1], 5) for b, k in self.signs): continue        # an equals sign in two halves
            if signs.get(key) == "": continue
            (self.strips if W > 24 and H > 5 else self.signs).append((box, key))
        self.segs = segs
        self.signed(signs)

    def find_art(self, boxed):
        """Drawings that aren't in a frame: clumps of shapes that are more than rules."""
        out = []
        known = boxed + self.bars + self.phones + self.photos + self.checks + ([(0, 0, 612, 335), (360, 290, 612, 500), (420, 0, 612, 800)] if self.opener else [])
        loose = [s[1] for s in self.shapes if s[1][1] > 55 and not any(inside(s[1], k, 3) for k in known) and (s[3] == (0, 0, 0) or not any(inside(s[1], k, 3) for k in self.wio)) and max(s[1][2] - s[1][0], s[1][3] - s[1][1]) > 2 and s[1][2] - s[1][0] < 400
                 and not (s[0] == "s" and s[4] == 1 and near(s[1][1], s[1][3], 1)) and s[1] not in self.split and not (near(s[1][0], s[1][2], 1) and s[3] and s[3] != (0.0, 0.0, 0.0))]
        for r in clump(loose, 8, 8):
            if r[2] - r[0] > 45 and r[3] - r[1] > 30: out.append(r)
        return out

    def signed(self, signs):
        """Put each pictured sign back into the line it belongs to."""
        for box, key in self.signs:
            c = signs.get(key)
            if c == "": continue
            x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
            if c is None: self.problems.append(f"p. {self.n}: unknown sign {key} at {[round(v) for v in box]}"); continue
            best = None
            for s in self.segs:
                up = 14 if c in "\u20d7¯" else 10
                if not s.y - up - 4 < y < s.y + 8 or s.size > 20 or not s.x0 - 26 < x < s.x1 + 26: continue
                for g in s.g:
                    if not g[0].strip() or not g[3] - up < y < g[3] + 3.5: continue
                    d = max(g[1] - x, x - g[2], 0)
                    k = d + 5 * abs(g[3] - (9 if c in "\u20d7¯" else g[4] * .26) - y)
                    if d < 26 and (best is None or k < best[0]): best = (k, s, g)
            face = "serif" if not best or best[1].face in SERIF else best[1].face
            if best:
                s = best[1]
                if c == "¯":                         # the bar of a root: bracket what it covers
                    under = [i for i, g in enumerate(s.g) if box[0] - 1 < (g[1] + g[2]) / 2 < box[2] + 1 and g[0].strip() and g[0] != "√"]
                    if len(under) > 1 and not all(s.g[i][0].isdigit() for i in under):
                        a, b = s.g[under[0]], s.g[under[-1]]
                        self.segs[self.segs.index(s)] = Seg(s.g + [("(", a[1] - .02, a[1] - .01, s.y, s.size, "serif", 0), (")", b[2] + .01, b[2] + .02, s.y, s.size, "serif", 0)])
                    continue
                if c == "\u20d7":
                    under = min((g for g in s.g if g[0].strip() and (g[4] > s.size * .9 or c != "\u20d7")), key=lambda g: abs((g[1] + g[2]) / 2 - x))
                    if box[3] - box[1] < 1.5 and any(g[0] == "√" and 0 < under[1] - g[1] < 12 for g in s.g): continue        # the bar of a root
                    glyph = (c, under[1] + .01, under[2], under[3], under[4], under[5], under[6])
                else: glyph = (c, box[0], box[2], best[2][3], best[2][4], face if face not in BOLD else "serif", 0)
                self.segs[self.segs.index(s)] = Seg(s.g + [glyph])
            else: self.segs.append(Seg([(c, box[0], box[2], box[3], 11, "serif", 0)]))


def recognize(png):
    """Read a picture of one line of text with macOS's Vision framework."""
    import Vision
    from Foundation import NSData
    ask = Vision.VNRecognizeTextRequest.alloc().init()
    ask.setRecognitionLevel_(0); ask.setUsesLanguageCorrection_(True); ask.setRecognitionLanguages_(["en-US"])
    Vision.VNImageRequestHandler.alloc().initWithData_options_(NSData.dataWithBytes_length_(png, len(png)), None).performRequests_error_([ask], None)
    found = sorted(ask.results() or [], key=lambda o: o.boundingBox().origin.x)
    return " ".join(o.topCandidates_(1)[0].string() for o in found)


SLIPS = {"stock of tish": "stock of fish", "protit": "profit", "tirst": "first", "tollowing": "following", "ofthe": "of the", "Figure A 14": "Figure A14", "'luxury goods,": "“luxury” goods,",
         "\"Equal to button": "“Equal to” button", "B2ồi": "B2”.", "Excelồạ": "Excel “=", " - ": " − ", "(-9": "(−9", "to -$": "to −$", "of -1.": "of −1."}


def read_strip(job):
    n, box = job
    r = pymupdf.Rect(box)
    pg = pymupdf.open().new_page(width=r.width + 40, height=r.height + 30)
    pg.insert_image(pymupdf.Rect(20, 15, 20 + r.width, 15 + r.height), stream=DOC[n - 1].get_pixmap(clip=r, dpi=400).tobytes("png"))
    t = recognize(pg.get_pixmap(dpi=300).tobytes("png"))
    for a, b in SLIPS.items(): t = t.replace(a, b)
    t = re.sub(r"^[-−:/,.7] ?(?=[A-Z(]?[a-z]{2})", "", t)
    t = re.sub(r"(recognize that|ation model,)\.$", r"\1", t)
    t = re.sub(r'(^|[\s(])"', r"\1“", t).replace('"', "”").replace("'", "’")
    return n, box, t


def read_strips(path, jobs):
    with ProcessPoolExecutor(min(6, os.cpu_count() or 2), initializer=start, initargs=(path,)) as pool:
        return list(pool.map(read_strip, jobs))


HEADS = {"FACTS AND TOOLS": "Facts and Tools", "THINKING AND PROBLEM SOLVING": "Thinking and Problem Solving", "CHALLENGES": "Challenges", "KEY CONCEPTS": "Key Concepts", "APPENDIX QUESTIONS": "Appendix Questions"}
ALIASES = {"insolvency": "insolvent bank", "bunch or cluster in time": "time bunching"}      # names the chapters use, and the glossary's
MARKER = re.compile(r"^\*?(\d{1,2}[a-z]?\.|[a-z]\.|[ivx]+\.|>|•|\([a-z]\))\s*")


class Importer:
    def __init__(self, pdf, out, raw=None, strips=None):
        self.pdf, self.out, self.doc = str(pdf), out, pymupdf.open(pdf)
        self.problems, self.jobs, self.quizzing, self.notes = [], [], False, []
        raw = raw or read_all(self.pdf, [*range(FIRST, LAST + 1), ])
        fonts = name_fonts(raw)
        self.pages = {r["n"]: Page(r, fonts, SIGNS, self.problems) for r in raw}
        jobs = [(p.n, b) for p in self.pages.values() for b, _ in p.strips if p.n <= LAST and b[0] < 560 and b[3] - b[1] < 11.4]
        self.strips = strips if strips is not None else read_strips(self.pdf, jobs)
        for n, b, t in self.strips:
            if not t.strip() or "intentionally blank" in t: continue
            p, w = self.pages[n], (b[2] - b[0]) / len(t)
            y = b[3] - (2.6 if b[3] - b[1] > 9.5 else 1.2)
            near_ = [s.y for s in p.segs if abs(s.y - y) < 3.5 and s.face in SERIF]
            p.segs.append(Seg([(c, b[0] + i * w, b[0] + (i + 1) * w, near_[0] if near_ else y, 11, "serif", 0) for i, c in enumerate(t)]))
        self.join = Join()
        self.join.learn([s.text for p in self.pages.values() for s in p.segs if s.face in SERIF])
        words = self.join.vocab                    # a break at the end of a line can pass for a hyphenated word
        for w in [w for w in self.join.hyphened if words[w.replace("-", "")] > 1 or w.count("-") == 1 and words[w.split("-")[0]] == 0 and w.replace("-", "") in self.join.dict]: del self.join.hyphened[w]
        self.terms, self.answers = {}, {}

    # ---- one page, as things in reading order
    def items(self, p):
        """[kind, payload, y] for every row, picture, table and box, column by column."""
        L, R = p.left, p.right
        # Review pages have two full-width columns and no margin; the first one can begin partway down.
        before = self.pages.get(p.n - 1)
        top = 0 if before and (before.split or before.bars or self.quizzing) and not p.opener else min([q[1] for q in p.split + p.bars], default=0) - 5
        headed = any(q.color in (ORANGE, SLATE) and q.size > 12 for q in p.segs)
        review = lambda y: bool(p.split or self.quizzing and not headed) and y > top
        out, small, flow = [], [], []
        crop = []
        for s in p.segs:                           # a run of letters can reach across the two columns
            k = next((i for i, (a, b) in enumerate(zip(s.g, s.g[1:]), 1) if a[2] - 1 < p.split[0][0] < b[1] + 1 and b[1] - a[2] > 7), 0) if p.split and review(s.y) and not any(inside(s.box, t, 1) for t in p.tabs + p.figs) else 0
            crop += [Seg(s.g[:k]), Seg(s.g[k:])] if k and any(g[0].strip() for g in s.g[:k]) and any(g[0].strip() for g in s.g[k:]) else [s]
        for f in p.figs: out.append(["fig", self.figure(p, f, [s for s in crop if inside(s.box, f, 1)]), f])
        for t in p.tabs: out.append(["table", self.table(p, t, [s for s in crop if inside(s.box, t, 1) and not any(inside(s.box, f, 1) for f in p.figs)]), t])
        rest = [s for s in crop if not any(inside(s.box, f, 1) for f in p.figs + p.tabs)]
        phones = []
        for a in p.phones:                        # a QR code to a video: keep its title and address
            card = (a[0] - 12, a[1] - 14, a[2] + 85, a[3] + 32)
            mine = [s for s in rest if inside(s.box, card, 1) and s.face not in SERIF]
            rest = [s for s in rest if s not in mine]
            url = next((s.text for s in mine if "qrs.ly" in s.text), "")
            title = clean(" ".join(s.text for s in rows_of([s for s in mine if "qrs.ly" not in s.text])))
            chars = [(c, ("b",)) for c in "Video: "] + [(c, ()) for c in (title + ", " if title else "") + url.replace("http://", "")]
            if url: phones.append([a, chars, bool(title)])
        art = [a for a in p.art if not any(meets(a, f, 0, 0) for f in p.phones)]
        for a in art:
            near_ = [s for s in rest if s.face not in SERIF and meets(s.box, a, 75, 24) and s.size < 12 or inside(s.box, a, 1) or p.split and s.face not in SERIF and s.color not in (ORANGE, TEAL, BLUE) and not s.text.isupper() and len(s.text) < 14 and a[0] < s.x0 < a[2] and 0 < a[1] - s.y < 36]
            for _ in range(2): near_ = [s for s in rest if inside(s.box, a, 1) or s.face not in SERIF and s.size < 12 and s.color not in (ORANGE, TEAL, BLUE) and (s in near_ or any(meets(s.box, q.box, 6, 6) for q in near_))]
            rest = [s for s in rest if s not in near_]
            box = union([a] + [s.box for s in near_])
            out.append(["fig", [self.picture(p, box, " ".join(s.text for s in near_))], box])
        for a in p.photos:
            words = [s for s in rest if inside(s.box, a, 1)]
            rest = [s for s in rest if s not in words]
            out.append(["fig", [self.picture(p, a, " ".join(s.text for s in rows_of(words)), photo=True)], a])
        # Check Yourself: a colored bar in the margin with questions under it.
        for c in p.checks:
            if any(inside(c, f, 2) for f in p.figs) or c[3] - c[1] > 40: continue
            under = sorted((s for s in rest if c[0] - 5 < s.x0 < c[2] + 45 and s.y > c[1] and s.face not in SERIF and s.color == 0 or inside(s.box, c, 3)), key=lambda s: (s.y, s.x0))
            mine, y = [], c[3]
            for r in under:
                if r.y - y > 20: break
                mine.append(r); y = r.y
            rest = [s for s in rest if s not in mine]
            asks = []
            for r in rows_of([s for s in mine if s.color == 0], 30):
                m = re.match(r"^>\s*", r.text)
                ch = r.chars()
                if m or not asks: asks.append(ch[len(m.group()) if m else 0:])
                else: asks[-1] = self.join.join(asks[-1], Line(ch))
            out.append(["check", asks, [c[0], c[1], c[2], y]])
        rest, eqs = self.equations(p, rest)
        if not p.split and not p.opener:           # formulas in the margin
            side = (R + 8, 54, 570, 760) if L < 100 else (50, 54, L - 8, 760)
            mine = [s for s in rest if inside(s.box, side, 1)]
            if mine:
                rest = [s for s in rest if s not in mine]
                mine, more = self.equations(p, mine, side); rest += mine        # the glossary has these formulas
        out += [["eq", e, b] for e, b in eqs]
        for s in rest:
            m = re.fullmatch(r"CHAPTER \d+ .*APPENDIX QUESTIONS?", s.text)
            if m: out.append(["bar", "APPENDIX QUESTIONS", list(s.box)]); continue
            head = s.color in (ORANGE, TEAL, BLUE, SLATE) and s.size > 10.8 and s.face not in SERIF
            if p.opener and (s.y < 335 or s.x0 > R + 8 or s.color == 0xffffff or s.x0 > 360 and s.y < 600 and s.face not in SERIF): continue
            if s.color == 0xffffff or s.face == "light" and s.size > 11 or s.size > 40: continue
            if near(s.size, 7.2, .3) and s.face in ("heavy", "medium", "black") and any(inside(s.box, w, 3) for w in p.wio): continue     # an advertisement for the publisher's site
            if not head and s.face in ("medium", "heavy", "black") and near(s.size, 10.5, .8) and near(s.x0, L, 2) and not any(q is not s and near(q.y, s.y, 2) and L < q.x0 < R for q in rest): flow.append(s); s.sub = 1
            elif head: flow.append(s)
            elif (s.x0 > R or s.x1 < L) and not review(s.y): small.append(s)
            elif s.size > 9.9 and any(g[5] in SERIF and g[4] > 9.9 and g[0].strip() for g in s.g) or (s.face in SERIF and s.size > 7 and s.x1 - s.x0 < 60 and any(near(s.y, q.y, 7) and s is not q and q.size > 10.4 and q.x0 - 30 < s.x0 < q.x1 + 30 for q in rest if q.face in SERIF)): flow.append(s)
            elif s.face == "black" and s.text.strip() == ">" or s.face in ("medium", "black", "heavy") and near(s.size, 10.5, .7) and L - 3 < s.x0 < R and any(near(q.y, s.y, 1.5) and q.face in SERIF for q in rest): flow.append(s)
            else: small.append(s)
        out += [["eq", e, b] for e, b in self.columns(p, flow)]
        # Small type outside the frames: captions, definitions in the margin, footnotes.
        blocks = []
        for r in rows_of(small, 14):
            for b in reversed(blocks):
                q = b[-1]
                if -2 < r.y - q.y < max(17.5 if b[0].text in ("Check the Math", "Key Equation") else 13.5, r.size * 1.45) and r.x0 < q.x1 + 4 and q.x0 < r.x1 + 4 and abs(r.x0 - b[0].x0) < 30: b.append(r); break
            else: blocks.append([r])
        for b in blocks:
            chars = []
            for r in b: chars = self.join.join(chars, Line(r.chars())) if chars else r.chars()
            t, box = text_of(chars).strip(), union([r.box for r in b])
            pics = [o for o in out if o[0] == "fig" and len(o[1]) == 1 and not o[1][0].get("cap")]
            by = min((o for o in pics if box[1] > o[2][3] - 12 and meets(o[2], box, 4, 26) or b[0].color == BLUE and meets(o[2], box, 40, 60)), key=lambda o: abs(o[2][3] - box[1]), default=None)
            if re.fullmatch(r"[A-Z]?-?\d+|[A-Z]-\d+|SEARCH ENGINE|", t) and len(t) < 8: continue
            if re.match(r"[*†‡]", t): out.append(["foot", chars, box])
            elif by: by[1].append({"t": "cap", "c": chars, "page": p.n}); by[2] = union([by[2], box])
            elif re.match(r"^SEARCH\s*ENGINE", t) or "qrs.ly" in t: out.append(["aside", chars, box])
            elif (box[0] > R + 5 or box[2] < L + 2) and not review(box[1]):
                boxed = re.match(r"(Check the Math|Key Equation) ", t)
                if t == "The Invisible Hand": pass       # the title of a video that isn't there
                elif boxed: out.append(["note", [{"t": "box", "kind": "point", "title": boxed.group(1), "page": p.n, "blocks": [{"t": "p", "c": chars[boxed.end():], "page": p.n}]}], box])
                elif any("b" in m for c, m in chars): out.append(["define", chars, box])
                elif len(t) > 12: out.append(["small", chars, box])
                elif t.strip(" ="): self.problems.append(f"p. {p.n}: margin scrap: {t}")
            else:
                out.append(["small", chars, box])
                if len(t) < 60: self.problems.append(f"p. {p.n}: small type I can't place: {t[:70]}")
        for a, chars, card in phones: out.append(["video", chars, list(a)])
        halves = [[s for s in flow if review(s.y) and p.split and s.x0 > p.split[0][0] - 2]]
        halves.append([s for s in flow if s not in halves[0]])
        for r in rows_of(halves[1]) + rows_of(halves[0]): out.append(["row", r, r.box])
        for b in p.bars:
            if not any(inside(b, f, 1) for f in p.figs): out.append(["bar", next((clean(s.text) for s in p.segs if s.color == 0xffffff and inside(s.box, b, 4)), "?"), b])
        for w in p.wio: out.append(["work", None, [w[0], w[1] - .5, w[2], w[1]]]); out.append(["workend", None, [w[0], w[3], w[2], w[3] + .5]])
        return self.order(p, out)

    def order(self, p, out):
        """Down the page, except where a dotted rule splits it in two columns."""
        for o in out: o.append((o[2][0] + o[2][2]) / 2)
        for w in p.wio:                            # a box across both columns is read on its own, columns and all
            if w[0] > 270 or w[2] < 342: continue
            mine = [o for o in out if inside(o[2], (w[0] - 3, w[1] - 3, w[2] + 3, w[3] + 3), 1)]
            rest, keep = [o for o in out if o not in mine], (p.split, p.wio)
            for o in out: o.pop()
            p.wio = []
            p.split = [q for q in keep[0] if inside(q, w, 4)]; mine = self.order(p, mine)
            p.split = [q for q in keep[0] if not inside(q, w, 4)]; rest = self.order(p, rest)
            p.split, p.wio = keep
            return [o for o in rest if o[2][1] < w[1]] + mine + [o for o in rest if o[2][1] >= w[1]]
        out.sort(key=lambda o: (o[2][1] if o[0] != "row" else o[1].y - 8, o[2][0]))
        for s in [union(p.split)] if p.split else []:
            within = [o for o in out if s[1] - 14 < (o[2][1] + min(o[2][3], o[2][1] + 12)) / 2 < s[3] + 10 and o[2][2] - o[2][0] < 300]
            if not within: continue
            at = out.index(within[0])
            left, right = [o for o in within if o[3] < s[0]], [o for o in within if o[3] >= s[0]]
            before = [o for o in out[:at] if o not in within]; after = [o for o in out[at:] if o not in within]
            out = before + left + right + after
        return out

    # ---- pictures and tables
    def picture(self, p, box, words, photo=False, dpi=230):
        clip = pymupdf.Rect(box) if photo else pymupdf.Rect(box) + (-2, -2, 2, 2)
        k = sum(1 for f in self.jobs if f[0] == p.n) + 1
        name = f"p{p.n}-{k}.png"
        self.jobs.append((p.n, tuple(clip), name, dpi))
        o = {"t": "fig", "page": p.n, "src": name, "w": round(clip.width), "h": round(clip.height), "alt": clean(words), "ex": False}
        if photo: o["photo"] = 1
        return o

    def figure(self, p, f, segs):
        """A framed graph: its picture, then its number, title and caption as text."""
        label = next((s for s in segs if s.face == "label"), None)
        panels = [s[1] for s in p.shapes if "f" in s[0] and s[2] == (1.0, 1.0, 1.0) and inside(s[1], f, 1) and s[1][2] - s[1][0] > 60 and s[1][3] - s[1][1] > 40]
        top = label.box[3] + 5 if label else f[1]
        words = [s for s in segs if s is not label and s.face not in SERIF or s is not label]
        body = union(panels) if panels else [f[0] + 5, top, f[2] - 5, f[3] - 5]
        cap = [s for s in words if s.y - s.size * .5 > body[3] - 1] if panels else []
        if not panels:
            first = min((s.y for s in words if s.color == BLUE and s.face == "black"), default=None)
            if first: cap = [s for s in words if s.y > first - 2]; body[3] = first - 10
        inner = [s for s in words if s not in cap]
        named = [] if cap else [s for s in inner if s.color == BLUE and s.face in ("black", "heavy") and s.size > 8]
        if named:                                  # a title beside the graph, with the caption under it
            side, y = [], min(s.y for s in named)
            x, z = min(s.x0 for s in named), max(s.size for s in named)
            for s in sorted((s for s in inner if s.x0 > x - 3 and s.y > y - 2 and not any(inside(s.box, q, 1) for q in panels)), key=lambda s: s.y):
                if s.y - y > z * 1.9: break
                side.append(s); y = s.y
            if set(named) <= set(side):
                cap, inner = side, [s for s in inner if s not in side]
                if not panels and all(s.x1 < x for s in inner): body[2] = x - 5
        if cap: cap = self.equations(p, cap, union([s.box for s in cap]))[0]
        alt = " ".join(s.text for s in rows_of(inner, 30))
        out = [self.picture(p, body, alt)]
        cols = []
        for s in sorted((s for s in cap if len(s.text) < 14), key=lambda s: s.x0):          # raised words stored on their own
            t = next((t for t in cap if t is not s and s.size < t.size * .9 and 2.5 < abs(t.y - s.y) < 6 and -6 < s.x0 - t.x1 < 4), None)
            if t: cap = [q for q in cap if q not in (s, t)] + [Seg(t.g + s.g)]
        for r in rows_of(cap, 12):
            for c in cols:
                if near(r.x0, c[0].x0, 12): c.append(r); break
            else: cols.append([r])
        num = re.sub(r"\s+", " ", label.text).title() if label else ""
        for i, c in enumerate(cols):
            paras, prev = [], None
            for r in c:
                note = re.match(r"(Note|Notes|Source|Sources|Data from)\b", r.text) and r.size < 8
                if paras and not note: paras[-1] = self.join.join(paras[-1], Line(r.chars()))
                else: paras.append(r.chars())
            for j, ch in enumerate(paras):
                if num and i == j == 0: ch = [(x, ("b",)) for x in num + " "] + ch
                out.append({"t": "cap", "c": ch, "page": p.n})
        if num and not cols:                       # the title and caption are part of the drawing
            ch = []
            for r in rows_of(named, 20): ch = self.join.join(ch, Line(r.chars())) if ch else r.chars()
            out.append({"t": "cap", "c": [(x, ("b",)) for x in num + " "] + ch, "page": p.n})
        return out

    def table(self, p, t, segs):
        """A shaded table: its title, then its lines at their printed places."""
        x0, y0, x1, y1 = t
        out, label = [], next((s for s in segs if s.face == "label"), None)
        if label:
            head = sorted((s for s in segs if s.y < label.y + 16 and (s.face in ("label", "heavy", "black") or near(s.y, label.y, 3)) and s.y > label.y - 6), key=lambda s: (round(s.y / 4), s.x0))
            chars = []
            for s in head: chars = self.join.join(chars, Line(s.chars())) if chars else s.chars()
            m = re.match(r"TABLE\s+(\S+)", text_of(chars))
            if m: chars = [(c, ("b",)) for c in "Table " + m.group(1)] + chars[m.end():]
            out.append({"t": "cap", "c": chars, "page": p.n})
            segs = [s for s in segs if s not in head]
            y0 = max(y0, max(s.y for s in head) + 5)
        lines = []
        segs = [s for s in segs if s.text]
        for r in rows_of(segs, 9):
            after = min((s.x0 for s in segs if near(s.y, r.y, 2.6) and s.x0 > r.x1), default=x1 - 2)
            lines.append({"x": round(r.x0 - x0, 1), "y": round(r.y - y0, 1), "w": round(max(after - r.x0 - 3, (r.x1 - r.x0) * .9), 1), "r": squash(r.chars()), **({} if near(r.size, 9, .3) else {"z": round(r.size, 1)})})
        shapes = [s for s in p.shapes if inside(s[1], t, 1) and s[1][1] > y0 - 8]
        rel = lambda r: [round(max(0, r[0] - x0), 1), round(max(0, r[1] - y0), 1), round(min(r[2], x1) - x0, 1), round(min(r[3], y1) - y0, 1)]
        shades = [rel(s[1]) + [1 if s[2] in TAB and s[2] != (.8, .9, .77) else 0] for s in shapes if "f" in s[0] and s[2] in TAB and s[1][3] > y0 + 2]
        shades = [s for s in shades if s[4]]
        rules = [rel(s[1]) + [""] for s in p.shapes if s[0] == "s" and s[4] == 1 and s[5] == "l" and s[1][1] > y0 - 1 and s[1][3] < y1 + 1 and s[1][0] < x1 and s[1][2] > x0 and (s[1][3] - s[1][1] < 1 or s[1][2] - s[1][0] < 1)]
        o = {"t": "plate", "page": p.n, "w": round(x1 - x0, 1), "h": round(y1 - y0, 1), "lines": lines}
        if shades: o["shades"] = shades
        if rules: o["rules"] = rules
        if lines: out.append(o)
        return out

    def equations(self, p, flow, frame=None):
        """Fractions can't be set as plain text. One in a sentence becomes a small picture in the line; a displayed one, a picture of its own.
        A bar level with the letters' feet is a blank to fill in."""
        known = [] if frame else p.figs + p.tabs + p.photos + p.phones + p.checks + p.art
        bars = [s[1] for s in p.shapes if s[0] in ("s", "f") and s[1][3] - s[1][1] < 1.6 and 3.5 < s[1][2] - s[1][0] < 330 and s[1][1] > 55]
        clear = p.figs + p.tabs + p.photos + p.phones + p.checks + p.art if frame and frame[3] - frame[1] > 600 else []
        bars = [b for b in bars if not any(inside(b, k, 3) for k in clear) and (inside(b, frame, 1) if frame else (p.split or p.left - 8 < b[0] and b[2] < p.right + 8) and not any(inside(b, k, 3) for k in known))]
        cols = [(0, 306), (306, 612)] if p.split and not frame else [frame[::2]] if frame else [(p.left - 8, p.right + 8)]
        col = lambda x: next((c for c in cols if c[0] <= x <= c[1]), cols[0])
        def hit(b, lo, hi):
            """Letters over or under a bar. How far to look depends on the size of the line it sits in."""
            size = next((s.size for s in flow if near(s.y, b[1] + 2.5, 1.2) and s.x0 < b[2] + 60 and s.x1 > b[0] - 60), 11)
            k = .74 if size < 9 else 1
            return [(s, g) for s in flow for g in s.g if g[0].strip() and b[1] + lo * k < g[3] < b[1] + hi * k + (3 * k if hi > 9 and g[4] < size * .84 else 0) and b[0] - 2 < (g[1] + g[2]) / 2 < b[2] + 2]
        shown, taken = [], []
        blank = lambda b: b[2] - b[0] > 12 and not [g for s, g in hit(b, -9, 1.7) if b[0] + 1 < (g[1] + g[2]) / 2 < b[2] - 1]
        for b in bars:                             # letters over and under a bar, stored with the words beside it, come apart
            if blank(b) or not hit(b, -9, 1.7) or not hit(b, 3.4, 12.5): continue
            mine = {id(g) for lo, hi in ((-9, 1.7), (3.4, 12.5)) for _, g in hit(b, lo, hi)}
            for s in flow[:]:
                a, z = [g for g in s.g if id(g) in mine], [g for g in s.g if id(g) not in mine]
                if any(g[0].strip() for g in a) and any(g[0].strip() for g in z): i = flow.index(s); flow[i:i + 1] = [Seg(a), Seg(z)]
        for b in sorted(bars, key=lambda b: (round(b[1]), b[0])):
            if any(near(b[0], t[0], 1) and near(b[1], t[1], 1.6) for t in taken): continue
            taken.append(b)
            c = col((b[0] + b[2]) / 2)
            over, under = hit(b, -9, 1.7), hit(b, 3.4, 12.5)
            foot = [s for s in flow if b[1] - 3.2 < s.y < b[1] + .9 and c[0] <= s.x0 <= c[1]]
            if blank(b):
                host = min(foot, key=lambda s: max(s.x0 - b[2], b[0] - s.x1, 0), default=None)
                if host and max(host.x0 - b[2], b[0] - host.x1, 0) < 40: flow[flow.index(host)] = Seg(host.g + [("_____", b[0], b[2], host.y, host.size, "serif", 0)])
                elif not frame and p.split and b[2] - b[0] < 120: flow.append(Seg([("_____", b[0], b[2], b[1] - 1, 11, "serif", 0)]))
                continue
            line = [s for s in flow if near(s.y, b[1] + 2.7, 2.2) and c[0] <= s.x0 <= c[1]]
            over = [(s, g) for s, g in over if s not in line]; under = [(s, g) for s, g in under if s not in line]
            if not over or not under: continue
            if sum(len(re.findall(r"[a-z]{2,}", s.text)) for s in line) >= 3 and b[2] - b[0] < 70: self.inline(p, flow, b, line, over, under)
            else: shown.append(b)
        out = []
        for r in clump([(b[0] - 14, b[1] - 9, b[2] + 14, b[1] + 11) for b in shown], 60, 7):
            r, c = list(r), col((r[0] + r[2]) / 2)
            prose = lambda s: len(re.findall(r"[a-z]{2,}", s.text)) > 5 and s.x1 - s.x0 > 150
            for _ in range(3):
                mine = [s for s in flow if r[1] < s.y - 2 and s.y - s.size * .5 < r[3] and s.x0 < r[2] + 170 and s.x1 > r[0] - 170 and c[0] <= s.x0 <= c[1] and s.color == 0 and not prose(s)]
                r = union([r] + [s.box for s in mine]) if mine else r
            mine = [s for s in mine if inside(s.box, r, 1)]
            lead = next((s for s in mine if s.lead[5] in BOLD and MARKER.match(s.text)), None)
            if lead:                               # keep the item's number as text
                m = MARKER.match(lead.text); k = 0; got = ""
                while got.strip() != m.group(1): got += lead.g[k][0]; k += 1
                flow.append(Seg(lead.g[:k])); mine.append(Seg(lead.g[k:])) if [g for g in lead.g[k:] if g[0].strip()] else None
                r = union([s.box for s in mine if s is not lead] + [list(b) for b in shown if inside(b, r, 2)])
            flow[:] = [s for s in flow if s not in mine]
            out.append(([self.picture(p, r, " ".join(s.text for s in rows_of([s for s in mine if s is not lead])), dpi=260)], r))
        return flow, out

    def inline(self, p, flow, b, line, over, under):
        host = min(line, key=lambda s: max(s.x0 - b[2], b[0] - s.x1, 0))
        mine = {id(g) for _, g in over + under}
        for s in {id(s): s for s, _ in over + under}.values():
            rest = [g for g in s.g if id(g) not in mine]
            if any(g[0].strip() for g in rest): flow[flow.index(s)] = Seg(rest)
            else: flow.remove(s)
        r = union([list(b)] + [(g[1], g[3] - g[4] * .74, g[2], g[3] + g[4] * .22) for _, g in over + under])
        r = [r[0] - .5, r[1] - .3, r[2] + .5, r[3] + .3]
        name = f"p{p.n}-{sum(1 for f in self.jobs if f[0] == p.n) + 1}"
        self.jobs.append((p.n, tuple(r), name + ".png", 300))
        t = lambda gs: re.sub(r"\s", "", "".join(g[0] for _, g in sorted(gs, key=lambda q: q[1][1])))
        a, z = t(over), t(under)
        word = f"{a}/{z}" if len(a) < 3 and len(z) < 3 else f"({a})/({z})"
        k = 10 / host.size                         # for 10-point type, so it grows with the text
        glyph = (word, b[0] - .5, b[2] + .5, host.y, host.size, "serif", 0, f"pic:{name}:{(r[2] - r[0]) * k:.2f}x{(r[3] - r[1]) * k:.2f}:{(r[3] - host.y) * k:.2f}")
        flow[flow.index(host)] = Seg(host.g + [glyph])

    def columns(self, p, flow):
        """Lines set side by side inside a column of text, like a little table: a picture."""
        cols = [(0, 306), (306, 612)] if p.split else [(p.left - 5, p.right + 5)]
        wide = []
        for c in cols:
            segs = sorted((s for s in flow if c[0] <= s.x0 <= c[1] and s.color == 0), key=lambda s: (round(s.y), s.x0))
            for a, b in zip(segs, segs[1:]):
                if near(a.y, b.y, 1.5) and b.x0 - a.x1 > 17 and not MARKER.fullmatch(a.text) and not re.fullmatch(r"\(A?\d\w?\)|\.", b.text) and a.text != ">" and "____" not in a.text + b.text: wide.append(union([a.box, b.box]))
        out = []
        for r in clump(wide, 40, 22):
            mine = [s for s in flow if inside(s.box, r, 1.5)]
            if len({round(s.y) for s in mine}) < 2: continue
            flow[:] = [s for s in flow if s not in mine]
            out.append(([self.picture(p, r, " ".join(s.text for s in rows_of(mine, 200)), dpi=260)], r))
        return out


class Join(Joiner):
    def join(self, chars, row):
        a, b = re.search(r"([a-z]+)–$", text_of(chars[-30:])), re.match(r"[a-z]+", row.text)       # a dash printed for a hyphen
        if a and b and a.group(1) not in self.dict and a.group(1) + b.group() in self.vocab: return chars[:-1] + row.chars
        return super().join(chars, row)


class Line:
    """What the Joiner needs of a row."""
    def __init__(self, chars): self.chars, self.text = chars, text_of(chars)


class Flow:
    """Builds paragraphs out of rows. Pictures and boxes wait until the paragraph they interrupt is finished."""
    def __init__(self, book, sink):
        self.b, self.sink, self.par, self.wait, self.item, self.quiz = book, sink, None, [], None, False

    def end(self):
        self.par = None
        self.sink += self.wait; self.wait = []

    def float(self, blocks, page):
        blocks = [dict(b) for b in blocks]
        if self.quiz and self.item is not None:
            for b in blocks: b["ln"] = 1
        if self.par and self.unfinished(): self.wait += blocks
        else: self.end(); self.sink += blocks

    def ended(self):
        """A paragraph that stops at the end of a sentence, note numbers aside."""
        t = [c for c, q in self.par["c"] if not ("sup" in q and (c.isdigit() or c == ","))]
        return bool(TERMINAL.search("".join(t).rstrip()))

    def unfinished(self): return not TERMINAL.search(text_of(self.par["c"])) or (not self.quiz and self.last[1] > self.right - 5)

    def head(self, kind, r, page):
        if self.par and self.par["t"] == kind and self.last[3] == page and r.y - self.last[2] < r.size * 1.5: self.par["c"] = self.b.join.join(self.par["c"], Line(r.chars()))
        else:
            self.end(); self.item = None
            self.par = {"t": kind, "c": r.chars(), "page": page}; self.sink.append(self.par)
        self.last = (r.x0, r.x1, r.y, page, r.size)

    def row(self, r, p, nxt):
        half = lambda x: bool(p.split) and x > p.split[0][0]
        self.edge = min((q.x0 for q in p.rows if half(q.x0) == half(r.x0) and re.match(r"\d{1,2}\.\s", q.text) and q.lead[5] in BOLD), default=r.x0)
        ch, size, page = r.chars(), r.size, p.n
        if not ch: return
        self.right = p.right
        t = text_of(ch)
        m = MARKER.match(t)
        bold = any(g[5] in BOLD for g in r.g if g[0].strip() and g[0] not in ".()" and g[1] < r.x0 + 7)
        if m and not (bold or m.group(1) in ">•"): m = None
        if m and t[m.end():] == "" and m.group(1) in ">•": return
        par, last = self.par, getattr(self, "last", None)
        same = par and par["t"] == "p" and last
        lead = size * 1.2
        fresh = not same or bool(m)
        if not fresh:
            jump = last[3] != page or r.y < last[2] - 20
            title = clean("".join(c for c, _ in itertools.takewhile(lambda q: "b" in q[1] or q[0] == " ", ch)))
            runin = not self.quiz and (r.lead[5] in ("medium", "heavy", "black") or all("b" in q for c, q in ch if c.strip())) and (near(r.x0, p.left, 3) or near(r.x0, last[0], 3)) and self.ended() and (
                not jump and r.y - last[2] > lead * 1.25 or len(title.split()) > 1 and all(w.strip("(“")[:1].isupper() or w in SMALL for w in title.split()))
            centered = not self.quiz and centered_line(r, p, t) and (r.y - last[2] > lead * 1.2 or nxt is not None and nxt.y - r.y > lead * 1.2)
            if (centered and last[0] < p.left + 28 or par.get("in") == 2) and not jump: fresh = True
            elif jump or r.y - last[2] > lead * (1.62 if not self.quiz else 1.45):
                fresh = not self.unfinished() and not t[0].islower()
            if self.quiz: pass
            elif runin: fresh = True; self.item = None
            elif self.item is not None and near(r.x0 - p.left, 12, 1.8) and size > 10.3 and nxt is not None and near(nxt.x0, p.left, 2) and last[1] < p.right - 12: fresh = True; self.item = None
            elif self.item is not None:
                back = r.x0 < self.item - 5 and not jump
                if back or near(r.x0, self.item, 3) and last[1] < p.right - 30 and TERMINAL.search(text_of(par["c"])): fresh = True
            else:
                ind = r.x0 - p.left
                step = nxt is not None and nxt.y - r.y < lead * 1.6 and 8 < r.x0 - nxt.x0 < 16
                if near(ind, 12, 1.8) and size > 10.3: fresh = True
                elif step and ind > 14 and size > 10.3: fresh = True
                quote = lambda z, i: z < 10.4 and i > 15
                if quote(size, ind) != bool(par.get("quote")) and not jump: fresh = True
                if par.get("quote") and quote(size, ind) and jump: fresh = False
        if fresh and par and not m and (t[0].islower() or t[0] == "(") and par["t"] == "p" and (self.quiz or par.get("in") != 2) and not TERMINAL.search(text_of(par["c"])) and not (not self.quiz and centered_line(r, p, t)): fresh = False
        if fresh:
            back = self.item is not None and r.x0 < self.item - 5
            self.end()
            b = {"t": "p", "c": ch, "page": page}
            if m:
                mk = m.group(1); b["c"] = ch[m.end():]
                sub = bool(re.match(r"[a-z]\.|\(|[ivx]", mk))
                deep = r.x0 - self.edge
                if self.quiz and mk[0].isdigit() and deep > 14: sub = True; b["ref"] = 1      # a list inside a question
                b["mk"] = "•" if mk == ">" else mk
                if bold: b["mb"] = 1
                if sub and self.quiz: b["in"] = 2 if deep > 26 else 1
                if sub and self.quiz and self.item is not None: b["ln"] = 1
                after = next((g for g in r.g if g[0].strip() and g[1] > r.x0 + 6 + 5 * (len(mk) > 2)), None)
                self.item = min(after[1], r.x0 + 24) if after else r.x0 + 18
                if self.quiz and not sub: self.numbered = True
            else:
                if self.quiz and self.item is not None: b["ln"] = 1
                elif not self.quiz: self.item = None
                if not self.quiz and size < 10.4 and r.x0 - p.left > 15: b["in"] = 1; b["quote"] = 1
                elif not self.quiz and centered_line(r, p, t) or not self.quiz and r.x0 - p.left > 34 and r.x1 < p.right - 25 and (nxt is None or nxt.y - r.y > lead * 1.25 or nxt.x0 < r.x0 - 15): b["in"] = 2
            self.par = b; self.sink.append(b)
        else: par["c"] = self.b.join.join(par["c"], Line(ch))
        self.last = (r.x0, r.x1, r.y, page, size)


def centered_line(r, p, t):
    if re.search(r"\(A?\d\w?\)$", t) and r.x1 > p.right - 12: return r.x0 - p.left > 30          # a numbered equation
    return r.x0 - p.left > 30 and r.x1 < p.right - 20 and abs((r.x0 + r.x1) / 2 - (p.left + p.right) / 2) < 28


def slug(t): return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")


def stem(t):
    """The same for a term's singular and plural."""
    words = re.sub(r"[^a-z0-9% -]", "", re.sub(r"trade-?offs?", "tradeoff", t.lower()).replace("–", "-")).replace("-", " ").split()
    return " ".join(re.sub(r"(?<=[a-z]{3})ies$", "y", w) if w.endswith("ies") else re.sub(r"(?<=[a-z]{2}[^s])s$", "", w) for w in words)


def build(self):
    """The whole book, chapter by chapter."""
    chapters, ch, sec, flow, part, appendix, box = [], None, None, None, None, None, None
    defined = []

    def section(title, page, **more):
        nonlocal sec, flow
        if flow: flow.end()
        sec = {"title": title, "page": page, "blocks": [], **more}
        ch["sections"].append(sec); flow = Flow(self, sec["blocks"])

    def quiz(title, ex, page):
        nonlocal box
        section(title, page)
        box = {"t": "box", "kind": "exercise", "title": title, "ex": ex, "page": page, "blocks": []}
        sec["blocks"].append(box); flow.sink = box["blocks"]; flow.quiz = True

    checks = Counter()
    for n in range(FIRST, 909):
        p = self.pages[n]
        for s in p.head:
            m = re.search(r"PART\s+[I\d]+\s*(.*)", s.text)
            if m and m.group(1): part = m.group(1).strip()
        head = " ".join(s.text for s in p.head)
        m = re.search(r"PART\s+[I\d]+\s+(.{4,}?)(?:\s+\d+)?$", head)
        if m: part = clean(m.group(1))
        if n == 881: break
        if p.opener:
            title = clean(" ".join(s.text for s in rows_of([s for s in p.segs if s.size > 20 and s.face == "sans" and s.y < 330])))
            num = next((s.text for s in p.segs if s.size > 60), "")
            if flow: flow.end()
            isapp = "ppendix" in num
            c = {"id": "appendix-a" if isapp else num, "label": "Appendix A" if isapp else f"Chapter {num}", "title": title, "part": None, "sections": [], "epigraph": None}
            chapters.append(c); ch = c; key = "a" if isapp else num
            section("Introduction", n)
            drop = [s for s in p.segs if 40 < s.size < 60 and s.y > 335]
        if ch is None or not p.segs: continue
        ch["_part"] = part if n > ch.get("_first", n) or not p.opener else None
        if part and not p.opener and ch["part"] is None and re.search(r"PART", head): ch["part"] = part
        self.quizzing = bool(flow and flow.quiz)
        items = self.items(p)
        p.rows = rows = [o[1] for o in items if o[0] == "row"]
        if p.opener and drop:
            rows = [r for r in rows if r.size < 40]
            items = [o for o in items if o[0] != "row" or o[1].size < 40]
            letters = [g for s in drop for g in s.g if g[0].strip()]
            body = [r for r in rows if r.size < 12 and r.color == 0]
            if body:
                foot = max(s.y for s in drop) + 2
                for r in body:
                    if r.y < foot: r.x0 = p.left
                body[0].chars()[:0] = [(g[0], ()) for g in letters]
        for i, o in enumerate(items):
            kind, x = o[0], o[1]
            if kind == "bar":
                name = re.sub(r"\s+", " ", x).strip()
                if name not in HEADS: self.problems.append(f"p. {n}: a green bar says {name!r}"); continue
                if name == "KEY CONCEPTS": section("Key Concepts", n); sec["concepts"] = []; flow.quiz = True
                else: quiz(HEADS[name], f"{slug(HEADS[name])}-{key}", n)
            elif kind == "work":
                if box and box["ex"] == f"work-it-out-{key}" and flow.quiz: continue
                quiz("Work It Out", f"work-it-out-{key}", n)
            elif kind == "workend": pass
            elif kind in ("fig", "table", "eq", "note"): flow.float(x, n)
            elif kind == "check":
                checks[n] += 1
                ex = f"check-{n - OFFSET if ch['id'] != 'appendix-a' else 'a'}" + ("" if checks[n] == 1 else "bcd"[checks[n] - 2])
                flow.float([{"t": "box", "kind": "exercise", "title": "Check Yourself", "ex": ex, "page": n, "blocks": [{"t": "p", "c": c, "mk": f"{k + 1}.", "page": n} for k, c in enumerate(x)]}], n)
            elif kind == "define":
                k = next((i for i, (_, m) in enumerate(x) if "b" in m), 0)
                while k < len(x) and ("b" in x[k][1] or x[k][0] == " "): k += 1
                rest, bold = text_of(x[k:]), text_of(x[:k])
                if rest and rest[0] != "." and not re.search(r"\(1[89]|take time", bold + rest[:12]): defined.append((n, x))
                else: flow.wait.append({"t": "p", "c": x, "page": n, "fn": 1}); self.notes.append((n, text_of(x)[:70]))
            elif kind in ("foot", "small"): flow.wait.append({"t": "p", "c": x, "page": n, **({"fn": 1} if kind == "foot" else {}), **({"ln": 1} if flow.quiz and flow.item is not None else {})})
            elif kind == "video":
                if o[1] and flow.quiz and flow.par: flow.par["c"] = flow.par["c"] + [(" ", ()), ("(", ())] + x + [(")", ())]
                else: flow.float([{"t": "p", "c": x, "page": n, "fn": 1}], n)
            elif kind == "aside":
                words = re.sub(r"^\W*SEARCH\s*ENGINE\s*", "", text_of(x))
                if words: flow.float([{"t": "p", "c": [(c, ("b",)) for c in "Search: "] + x[len(x) - len(words):], "page": n, "fn": 1}], n)
            elif kind == "row":
                r = x
                if r.color in (ORANGE, TEAL, BLUE, SLATE) and r.size > 10.8 and r.face not in SERIF:
                    if r.color == SLATE:
                        m = re.search(r"APPENDIX\s*(\d*)", r.text); appendix = f"Appendix {m.group(1)}".strip() if m else r.text; continue
                    if r.size > 14:
                        if flow.par is None and sec.get("_y") and sec["_y"][0] == n and r.y - sec["_y"][1] < 22 and not sec["blocks"]: sec["title"] = text_of(self.join.join([(c, ()) for c in sec["title"]], Line(r.chars())))
                        else:
                            section((f"{appendix}: " if appendix else "") + r.text, n); appendix = None
                        sec["_y"] = (n, r.y); continue
                    flow.head("h2", r, n); continue
                if r.face in ("medium", "heavy", "black") and r.color == 0 and near(r.size, 10.5, .8) and not flow.quiz and p.left - 3 < r.x0 < p.left + 3 and all(g[5] in ("medium", "heavy", "black") for g in r.g if g[0].strip()): flow.head("h3", r, n); continue
                if sec.get("concepts") is not None: sec["concepts"].append(r.text); continue
                nxt = next((q[1] for q in items[i + 1:] if q[0] == "row"), None)
                flow.row(r, p, nxt)
    if flow: flow.end()
    for c in chapters:                               # bulleted questions get numbers, so each has its own answer
        for x in c["sections"]:
            if x["title"] == "Appendix Questions":
                k = 0
                for b in x["blocks"][0]["blocks"]:
                    if b.get("mk") == "•": k += 1; b["mk"] = f"{k}."; b.pop("ln", None)
            for q in x["blocks"]:                    # a numbered list inside a question: only the question takes an answer
                at = 0
                for b in q.get("blocks", ()):
                    if b["t"] != "p" or b.get("ref") or not re.fullmatch(r"\d+\.", b.get("mk", "")): continue
                    k = int(b["mk"][:-1])
                    if k <= at: b["ref"] = b["in"] = b["ln"] = 1
                    else: at = k
    self.solutions(); self.glossary(defined, chapters)
    return chapters


def solutions(self):
    """Appendix B: answers to the Check Yourself questions, filed by the page they're on."""
    flow = None
    for n in range(881, 909):
        p = self.pages[n]
        items = self.items(p)
        p.rows = [o[1] for o in items if o[0] == "row"]
        for i, o in enumerate(items):
            if o[0] == "row":
                r = o[1]
                if r.color in (ORANGE, TEAL) and r.size > 10:
                    m = re.match(r"Page\s+(\d+)", r.text)
                    if m:
                        if flow: flow.end()
                        k = f"check-{m.group(1)}"
                        self.answers[k + "b" if k in self.answers else k] = got = []
                        flow = Flow(self, got); flow.quiz = True
                    elif not r.text.startswith("Chapter"): self.problems.append(f"p. {n}: heading {r.text!r} in the solutions")
                elif flow: flow.row(r, p, next((q[1] for q in items[i + 1:] if q[0] == "row"), None))
            elif flow and o[0] in ("fig", "table", "eq"): flow.float(o[1], n)
    if flow: flow.end()
    for a in self.answers.values():
        if a and not any(b.get("mk") and b["mk"][0].isdigit() for b in a):
            a[0]["mk"] = "1."; a[0].pop("ln", None)
            for b in a[1:]: b["ln"] = 1


def glossary(self, defined, chapters):
    """Every key term's definition: from the glossary, or from the margin where it's first used."""
    entries = []
    for n in range(909, 915):
        p = self.pages[n]
        p.left, p.right = 0, 612
        segs = [s for s in p.segs if s.face in SERIF and s.size > 4]
        xs = Counter(round(s.x0) for s in segs if s.face == "serifbold" or s.lead[5] == "serifbold")
        cols = [min(c) for c in clump_nums(x for x, k in xs.items() if k > 1)]
        for j, c in enumerate(cols):
            end = cols[j + 1] if j + 1 < len(cols) else 612
            part = [[g for g in s.g if c - 6 < g[1] < end - 6] for s in segs]      # lines of neighboring columns can be one run
            flow, eqs = self.equations(p, [Seg(g) for g in part if any(x[0].strip() for x in g)], (c - 6, 54, end - 6, 770))
            rows = rows_of(flow, 40)
            mine = sorted([("row", r.y, r) for r in rows if c - 6 < r.x0 < end - 6] + [("eq", b[1], e) for e, b in eqs if c - 6 < b[0] < end - 6], key=lambda t: t[1])
            for kind, y, r in mine:
                if kind == "eq":
                    if entries: entries[-1]["c"] += [(" ", ())] + [(r[0]["alt"], (f"pic:{r[0]['src'][:-4]}:{r[0]['w']}x{r[0]['h']}:{r[0]['h'] / 2.6:.1f}",))]
                    continue
                lead = r.lead
                first = lead[5] == "serifbold" and near(r.x0, c, 3) and (not entries or not (entries[-1]["open"] and y - entries[-1]["y"] < 13.2))
                ch = r.chars()
                if first: entries.append({"c": ch, "page": n, "y": y})
                elif entries: entries[-1]["c"] = self.join.join(entries[-1]["c"], Line(ch))
                if entries: entries[-1]["y"] = y; entries[-1]["open"] = "b" in entries[-1]["c"][-1][1]
    self.gloss = []
    for e in entries:
        k = next((i for i, (c, m) in enumerate(e["c"]) if "b" not in m and c != " " and not re.match(r" ?or ", text_of(e["c"][max(0, i - 1):i + 4]))
                  and not (text_of(e["c"][max(0, i - 2):i + 2]).strip().startswith("or"))), len(e["c"]))
        term, words = clean(text_of(e["c"][:k])), e["c"][k:]
        while words and words[0][0] == " ": words = words[1:]
        self.gloss.append({"term": term, "def": words, "page": e["page"]})
        names = [term, *re.split(r"\s+or\s+", term), re.sub(r"\s*\(.*?\)", "", term), *re.findall(r"\(([A-Z]{2,})\)", term)]
        for name in names: self.terms.setdefault(stem(name), slug(term))
    for a, b in ALIASES.items(): self.terms.setdefault(stem(a), slug(b))
    self.book_terms = {slug(g["term"]): {"term": g["term"], "def": squash(g["def"])} for g in self.gloss}
    for n, t in self.notes:                          # "|Ed| < 1 = Inelastic"
        m = re.match(r"(\|.+?\| [<>=] 1) = (.+)$", t)
        if m: self.terms[stem(m.group(2))] = slug(m.group(2)); self.book_terms[slug(m.group(2))] = {"term": m.group(2), "def": [["|", ""], ["E", "i"], ["d", "sub"], ["|" + re.sub(r"^\|.+?\|", "", m.group(1)), ""]]}
    for n, c in defined:
        t = "".join(x for x, m in c if "b" in m).strip(" ,.:")
        bold = clean("".join(x if "b" in m else "|" for x, m in c)).split("|")
        first = clean(next((b for b in bold if len(b.strip(" ,.")) > 1), ""))
        if not first: self.problems.append(f"p. {n}: a margin note without a term: {text_of(c)[:60]}"); continue
        names = [clean(b).strip(" ,.:") for b in bold if len(b.strip(" ,.")) > 1]
        names += [q for b in names if (q := re.sub(r", ?[A-Z]{1,3}$|^[a-z], ", "", b)) != b]
        known = next((self.terms[stem(q)] for q in names if stem(q) in self.terms), None)
        for name in names:
            if known: self.terms.setdefault(stem(name), known)
            elif stem(name) not in self.terms:
                self.terms[stem(name)] = slug(names[0]); self.book_terms.setdefault(slug(names[0]), {"term": names[0].strip(" ,."), "def": squash([(x, tuple(k for k in m if k != "b")) for x, m in c])})


def clump_nums(xs, gap=12):
    out = []
    for x in sorted(xs):
        if out and x - out[-1][-1] < gap: out[-1].append(x)
        else: out.append([x])
    return out


Importer.build, Importer.solutions, Importer.glossary = build, solutions, glossary


NAMED = re.compile(r"(.+?),?\s*p\.?\s*(\d+)$")


def finish(self, chapters):
    """Tie the terms to the text, write the book, and draw the pictures."""
    tidy = lambda bs: [self.block(b) for b in bs]
    missing = []
    for c in chapters:
        c.pop("_part", None); c.pop("_first", None)
        for i, x in enumerate(c["sections"]):
            x["id"] = f"{c['id']}.{i + 1}"; x.pop("_y", None)
            if "concepts" in x:
                lines, x["cards"] = x.pop("concepts"), []
                text = ""
                for l in lines:
                    text = (text + " " + l).strip()
                    m = NAMED.match(text)
                    if not m: continue
                    k = self.terms.get(stem(m.group(1)))
                    if not k:
                        near_ = [q for q in self.terms if stem(m.group(1)) in q or q in stem(m.group(1))]
                        k = self.terms.get(max(near_, key=len)) if near_ else None
                    if k: x["cards"].append(k)
                    else: missing.append((c["label"], m.group(1)))
                    x["blocks"].append({"t": "p", "mk": "•", "c": [(ch, (f"term:{k}",) if k else ()) for ch in m.group(1)] + [(ch, ()) for ch in f", p. {m.group(2)}"], "page": x["page"]})
                    text = ""
                if text: self.problems.append(f"{c['label']}: key concept left over: {text}")
            x["blocks"] = tidy(x["blocks"])
    for l, t in missing: self.problems.append(f"{l}: no definition for the key concept {t!r}")
    gl = {"id": "glossary", "label": "Glossary", "title": "Glossary", "part": None, "epigraph": None, "sections": []}
    for g in self.gloss:
        a = g["term"][0].upper()
        if not gl["sections"] or gl["sections"][-1]["title"] != a: gl["sections"].append({"id": f"glossary.{len(gl['sections']) + 1}", "title": a, "page": g["page"], "blocks": []})
        gl["sections"][-1]["blocks"].append(self.block({"t": "p", "c": [(x, ("b",)) for x in g["term"]] + [(" ", ())] + g["def"], "page": g["page"]}))
    ess = {"id": "essentials", "label": "Essentials", "title": "Essentials", "part": None, "epigraph": None, "sections": []}
    for n in range(939, 945):
        words = decode_page(self.doc[n - 1])
        r = self.doc[n - 1].rect
        self.jobs.append((n, tuple(r), f"p{n}-1.png", 200))
        ess["sections"].append({"id": f"essentials.{n - 938}", "title": f"Sheet {n - 938}", "page": n, "blocks": [{"t": "fig", "page": n, "src": f"p{n}-1.png", "w": round(r.width), "h": round(r.height), "alt": words, "ex": False, "photo": 1}]})
    answers = {k: tidy(v) for k, v in self.answers.items()}
    return chapters + [gl, ess], answers


def decode_page(pg): return clean("".join(decode(c) if c != "\n" else " " for c in pg.get_text()))


def block(self, b):
    o = {k: v for k, v in b.items() if k not in ("c", "quote")}
    if b["t"] == "box": o["blocks"] = [self.block(x) for x in b["blocks"]]; return o
    if "c" not in b: return o
    c = list(b["c"])
    # Numbers of source notes, which aren't in this edition; powers stay.
    i = 0
    while i < len(c):
        if "sup" in c[i][1] and c[i][0].isdigit():
            j = i
            while j < len(c) and "sup" in c[j][1] and c[j][0] in "0123456789,–": j += 1
            before = text_of(c[max(0, i - 4):i])
            if re.search(r"[.,;:”’?!—][)”]?$|[a-z]{3}$|[.?!”]\)$|\d\.$", before): del c[i:j]; continue
            i = j
        else: i += 1
    c = [x for k, x in enumerate(c) if not (x[0] == " " and k + 1 < len(c) and (c[k + 1][0] in ",;" or k and c[k - 1][1] and c[k - 1][1][0].startswith("pic") and c[k + 1][0] in ".)"))]
    while c and c[-1][0] == " ": c.pop()
    while c and c[0][0] == " ": c.pop(0)
    if all(len(x) == 1 for x, _ in c):               # letters the book has for digits and the other way around
        t = text_of(c)
        for m in re.finditer(r"(?<=0\.)l\b|(?<=\()l(?= \+)|(?<=\( )l(?= \+)", t): c[m.start()] = ("1", ())
        for m in re.finditer(r"\bI(?=evel\b)", t): c[m.start()] = ("l", c[m.start()][1])
        for m in reversed([*re.finditer(r"(?<=√) (?=\d)", t)]): del c[m.start()]
    if b["t"] in ("h2", "h3"): c = [(x, tuple(k for k in m if k != "b")) for x, m in c]
    if b["t"] == "p":                                # a bold term in the text opens its definition
        i = 0
        while i < len(c):
            if "b" not in c[i][1]: i += 1; continue
            j = i
            while j < len(c) and "b" in c[j][1]: j += 1
            t = text_of(c[i:j]); k = self.terms.get(stem(t.strip(" ,.;:")))
            while k and c[j - 1][0] in " ,.;:": j -= 1
            if k: self.reached.add(k); c[i:j] = [(x, (*m, f"term:{k}")) for x, m in c[i:j]]
            i = j
    o["r"] = squash(c)
    return o


def draw(job):
    n, clip, name, dpi, out = job
    DOC[n - 1].get_pixmap(clip=pymupdf.Rect(clip), dpi=dpi).save(f"{out}/{name}")


def run(self):
    self.reached = set()
    chapters, answers = self.finish(self.build())
    fig = self.out / "fig"; fig.mkdir(parents=True, exist_ok=True)
    for f in fig.glob("*.png"): f.unlink()
    with ProcessPoolExecutor(min(6, os.cpu_count() or 2), initializer=start, initargs=(self.pdf,)) as pool: list(pool.map(draw, [(*j, str(fig)) for j in self.jobs], chunksize=12))
    for k, t in self.book_terms.items():
        if k not in self.reached and t["term"] not in {g["term"] for g in self.gloss}: self.problems.append(f"the definition of {t['term']!r} isn't reachable from a bold word")
    def name(blocks, id):
        for i, b in enumerate(blocks):
            b["id"] = f"{id}.{i + 1}"
            if b["t"] == "box": name(b["blocks"], b["id"])
    for k, v in answers.items(): name(v, f"key.{k}")
    for x in chapters:
        for q in x["sections"]:
            name(q["blocks"], q["id"])
            for b in q["blocks"]:
                if b["t"] == "box" and b.get("ex", "").startswith("check") and b["ex"] not in answers: self.problems.append(f"no answer for {b['ex']}")
    book = {"id": "economics", "title": "Modern Principles of Economics", "author": "Tyler Cowen and Alex Tabarrok", "edition": "Third edition", "pageOffset": OFFSET,
            "marking": True, "links": True, "graphs": True, "start": "1.1", "chapters": chapters, "answers": answers, "answersIntro": [], "terms": self.book_terms}
    self.doc[0].get_pixmap(dpi=140).save(fig / "cover.png")
    (self.out / "book.json").write_text(json.dumps(book, ensure_ascii=False, separators=(",", ":")).replace("sim-ilar", "similar"))
    return book


Importer.finish, Importer.block, Importer.run = finish, block, run
