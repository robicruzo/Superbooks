"""Read a scanned book with macOS's Vision framework: every line, with what the picture says about its words.

A line is {"t", "box", "w": [[word, x0, y0, x1, y1, slant]], "up": [[x0, x1, height, how far above the baseline]], "long": [[x0, x1]]}. "up" lists the marks
that stand clear above the line, which is where a note's number is, and its quotation marks. "long" lists the long dashes, which Vision reads as hyphens.
"""
import json, math, os, re
from difflib import SequenceMatcher
from multiprocessing import Pool
from pathlib import Path
import pymupdf

DPI = 300
K = DPI / 72
PLAIN = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "—": "-", "–": "-"})


def gather(words, box=lambda w: w[1:5]):
    """Words in rows. A scanned line may slope, so a word's height is compared with its nearest neighbor's."""
    def mid(w): b = box(w); return (b[1] + b[3]) / 2
    def level(row, w): return mid(min(row, key=lambda x: abs(box(x)[0] - box(w)[0])))
    rows = []
    for w in sorted(words, key=mid):
        hit = min((r for r in rows if abs(level(r, w) - mid(w)) < 4.5), key=lambda r: abs(level(r, w) - mid(w)), default=None)
        if hit: hit.append(w)
        else: rows.append([w])
    return [sorted(r, key=lambda w: box(w)[0]) for r in rows]


def patch(page, lines, old):
    """Vision drops a line of a full page now and then, or garbles it. The old layer shows where; read that strip again by itself."""
    def said(ws): return "".join(w[0] for w in ws).translate(PLAIN)
    def like(a, b): return SequenceMatcher(None, a, b, False).ratio()
    def around(ws, row):
        """The words beside this row, by height at the same place across the page."""
        out = []
        for w in ws:
            x = min(row, key=lambda x: abs((x[1] + x[3]) / 2 - (w[1] + w[3]) / 2))
            if abs((w[2] + w[4] - x[2] - x[4]) / 2) < 4.5: out.append(w)
        return out
    count = 0
    for row in gather(old):
        want = said(row)
        if len(want) < 9: continue
        now = [w for l in lines for w in l["w"]]; now = sorted(around(now, row), key=lambda w: w[1]); was = like(said(now), want)
        if was > .8: continue
        y0, y1 = min(w[2] for w in row), max(w[4] for w in row); best = None
        for pad, dpi in ((3, 400), (7, 300)):
            clip = pymupdf.Rect(0, max(0, y0 - pad), page.rect.width, min(page.rect.height, y1 + pad))
            got = ask(page.get_pixmap(dpi=dpi, clip=clip).tobytes("png"), clip)
            for l in got:
                l["box"][1::2] = [round(v + clip.y0, 1) for v in l["box"][1::2]]
                l["w"] = [[w[0], w[1], round(w[2] + clip.y0, 1), w[3], round(w[4] + clip.y0, 1)] for w in l["w"]]
            got = [{**l, "w": around(l["w"], row)} for l in got]; got = [l for l in got if l["w"]]
            score = like(said(sorted((w for l in got for w in l["w"]), key=lambda w: w[1])), want)
            if score > was + .08 and (best is None or score > best[0]): best = (score, got)
        if not best: continue
        count += 1
        for l in lines: l["w"] = [w for w in l["w"] if w not in now]
        lines[:] = [l for l in lines if l["w"]] + [{**l, "again": 1} for l in best[1]]
    return count


def ask(png, page, fix=True):
    import Vision
    from Foundation import NSData, NSMakeRange
    a = Vision.VNRecognizeTextRequest.alloc().init()
    a.setRecognitionLevel_(0); a.setUsesLanguageCorrection_(fix); a.setRecognitionLanguages_(["en-US"])
    Vision.VNImageRequestHandler.alloc().initWithData_options_(NSData.dataWithBytes_length_(png, len(png)), None).performRequests_error_([a], None)
    W, H = page.width, page.height
    def box(b): b = b.boundingBox(); return [round(v, 1) for v in (b.origin.x * W, (1 - b.origin.y - b.size.height) * H, (b.origin.x + b.size.width) * W, (1 - b.origin.y) * H)]
    out = []
    for o in a.results() or []:
        c = o.topCandidates_(1)[0]; t = str(c.string())
        words = [[m[0], *box(c.boundingBoxForRange_error_(NSMakeRange(m.start(), len(m[0])), None)[0])] for m in re.finditer(r"\S+", t)]
        out.append({"t": t, "box": box(o), "w": words})
    return out


def ink(pix):
    import numpy as np
    a = np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.stride)[:, :pix.w].astype(float)
    return np.clip(np.median(a) - 25 - a, 0, 80)


def slant(a, x0, y0, x1, y1):
    """The angle at which a word's strokes line up best: about 0 in roman, 15 in italic."""
    import numpy as np
    a = a[max(0, int(y0 * K)):int(y1 * K), max(0, int(x0 * K)):int(x1 * K)]
    ys, xs = np.nonzero(a > 15)
    if len(ys) < 20: return 0
    v = a[ys, xs]; h, w = a.shape; best = []
    for deg in range(-4, 25, 2):
        at = np.round(xs + (ys - h / 2) * math.tan(math.radians(deg)) + w + h).astype(int)
        best.append((float((np.diff(np.bincount(at, v, minlength=2 * (w + h))) ** 2).sum()), deg))
    return max(best)[1]


def marks(a, x0, y0, x1, y1):
    """The marks that end well above a line's baseline, and its long dashes, found a stretch at a time because a scan tilts."""
    import numpy as np
    out, long = [], []; step = 45
    for i in range(max(1, round((x1 - x0) / step))):
        l = x0 + i * step; r = min(l + step, x1 + 8) if l + 1.5 * step < x1 else x1 + 8
        wide = a[max(0, int(y0 * K)):int((y1 + 1) * K), max(0, int((l - 30) * K)):int((r + 30) * K)].sum(axis=1)
        if len(wide) < 20: continue
        smooth = np.convolve(wide, np.ones(3), "same"); lo = len(wide) // 3
        base = max(0, int(y0 * K)) + lo + int(np.argmax(smooth[lo:-3] - smooth[lo + 3:])) + 1     # where the ink falls off most
        top = max(0, int(base - 8.6 * K)); left = max(0, int((l - 3) * K))
        band = a[top:base + 1, left:int((r + 3) * K)] > 25
        edges = np.flatnonzero(np.diff(np.concatenate([[0], band.any(axis=0).astype(int), [0]])))
        for s, e in zip(edges[::2], edges[1::2]):
            rows = np.flatnonzero(band[:, s:e].any(axis=1)); t, b = int(rows[0]), int(rows[-1])
            if t > 0 and e - s >= 3 and len(band) - 1 - b > 1.7 * K and b - t > 1.2 * K:
                m = [round((left + s) / K, 1), round((left + e) / K, 1), round((b - t) / K, 1), round((len(band) - 1 - b) / K, 1)]
                if not out or m[0] > out[-1][1] - .5: out.append(m)
            elif t > 0 and b - t < 1.3 * K and e - s > 3.2 * K and 1.2 * K < len(band) - 1 - b < 4 * K:
                m = [round((left + s) / K, 1), round((left + e) / K, 1)]
                if not long or m[0] > long[-1][1] - .5: long.append(m)
    return out, long


def figures(a, x0, y0, x1, y1):
    """The shapes in a word with digits, a letter each. Old-style figures stand apart: 0 1 2 are low (x), 3 4 5 7 9 hang (d), 6 8 rise (a)."""
    import numpy as np
    top = max(0, int(y0 * K)); part = a[top:int(y1 * K) + 1, max(0, int((x0 - .6) * K)):int((x1 + .6) * K)] > 30
    edges = np.flatnonzero(np.diff(np.concatenate([[0], part.any(axis=0).astype(int), [0]]))); runs = []
    for s, e in zip(edges[::2], edges[1::2]):
        rows = np.flatnonzero(part[:, s:e].any(axis=1))
        # Keep the glyph itself, not what the lines above and below push into the box.
        pieces = np.split(rows, np.flatnonzero(np.diff(rows) > 1) + 1); r = max(pieces, key=len)
        if e - s >= 3: runs.append((int(e - s), int(r[0]), int(r[-1])))
    return [[round(w / K, 1), round(t / K, 1), round(b / K, 1)] for w, t, b in runs]


def read(job):
    src, n, keep = job
    page = pymupdf.open(src)[n]; r = page.rect
    lines = ask(page.get_pixmap(dpi=DPI).tobytes("png"), r)
    again = ask(page.get_pixmap(dpi=400, colorspace=pymupdf.csGRAY).tobytes("png"), r, False)
    old = [[w[4], *(round(v, 1) for v in w[:4])] for w in page.get_text("words")]
    patch(page, lines, old)
    a = ink(page.get_pixmap(dpi=DPI, colorspace=pymupdf.csGRAY))
    for l in lines:
        for w in l["w"]: w[5:] = [slant(a, *w[1:5])]
        l["fig"] = {i: figures(a, *w[1:5]) for i, w in enumerate(l["w"]) if re.search(r"\d", w[0])}
        l["up"], l["long"] = marks(a, *l["box"])
    got = {"lines": lines, "again": [w for l in again for w in l["w"]], "old": old}
    part = Path(keep) / f"{n}.part"; part.write_text(json.dumps(got, ensure_ascii=False, separators=(",", ":"))); part.rename(part.with_suffix(".json"))


def scan(src, pages, keep):
    """Reading takes minutes, so each page's result is kept in a folder beside the book and used the next time."""
    keep = Path(keep); keep.mkdir(parents=True, exist_ok=True)
    todo = [(str(src), n, str(keep)) for n in pages if not (keep / f"{n}.json").exists()]
    if todo:
        print(f"Reading {len(todo)} scanned pages. This takes about five minutes.", flush=True)
        with Pool(min(8, os.cpu_count() or 4)) as pool: pool.map(read, todo, chunksize=1)
    return {n: json.loads((keep / f"{n}.json").read_text()) for n in pages}
