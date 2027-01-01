"""Turns PowerPoint decks into pages of a course.

    slides.py read <deck.pptx> <folder>   writes deck.json, with what's on each slide, and fig/
    slides.py add <order.json>            puts decks that were read into a course, each in a folder of its own, or in place of an older version

A deck is someone else's file: nothing is unpacked by its own name, nothing is fetched or run, and only words and pictures are taken."""
import hashlib, io, json, posixpath, re, shutil, struct, sys, unicodedata, zipfile
from collections import Counter
from pathlib import Path
from lxml import etree as ET
from PIL import Image

sys.path.append(str(Path(__file__).resolve().parent))      # last, so nothing here is taken for what Python has
from import_primers import Primer

MB = 1 << 20
ENTRIES, UNPACKED, TEXT, PICTURE, SLIDES = 20_000, 1500 * MB, 30 * MB, 60_000_000, 2000
Image.MAX_IMAGE_PIXELS = PICTURE
A, P, R, M, MC = (f"{{http://schemas.openxmlformats.org/{x}}}" for x in ("drawingml/2006/main", "presentationml/2006/main", "officeDocument/2006/relationships", "officeDocument/2006/math", "markup-compatibility/2006"))
FOOT = {"sldNum", "dt", "ftr", "hdr"}
TYPED = re.compile(r"courier|consolas|mono|menlo|monaco|typewriter|lucida console|cmtt|source code|fira code|andale", re.I)
BULLET = re.compile(r"^\s*([-–•▪◦‣●·*])\s+(?=\S)")
# Titles that say what kind of slide it is, and not what it's about. They stay with the topic before them.
KIND = re.compile(r"^(in-?class )?(quiz|(another )?examples?|your turn|(correct )?answers?|solutions?|exercises?|practice( (problems?|questions?))?|learn by doing|(quick )?review|recap|questions?|final results?|updated output|results?)\b", re.I)
AGAIN = re.compile(r"\s*(\(?\b(\d+\s*(/|of)\s*\d+|cont(inued|[’'.]*d|\.)?)\)?\.?|\((answers?|solutions?|optional)\)|…+\.*|\.{2,}|\b(I{1,3}|IV|V))\s*$", re.I)
SHORT = 45      # words on a slide that's too small to be a section
SIGNS = {"\uf0e0": "→", "\uf0df": "←", "\uf0f3": "↔", "\uf0e8": "→", "\uf0fc": "✓", "\uf0b7": "•"}      # letters of Wingdings and Symbol
TOPIC = 10      # slides on one topic, after which the next one with a title of its own starts another section


class Problem(Exception): pass


# ---- the file

def check(path):
    """Refuses what isn't a deck, can't be read, or would fill the memory."""
    with open(path, "rb") as f:
        if f.read(8) == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1": raise Problem("locked")      # how Office keeps a file with a password
    try: z = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError): raise Problem("kind")
    infos = z.infolist()
    if len(infos) > ENTRIES or sum(i.file_size for i in infos) > UNPACKED: raise Problem("size")
    for i in infos:
        if i.flag_bits & 1: raise Problem("locked")
        if i.filename.endswith((".xml", ".rels")) and i.file_size > TEXT or i.file_size > 20 * MB and i.file_size > 300 * max(1, i.compress_size): raise Problem("size")
    if "ppt/presentation.xml" not in z.namelist(): raise Problem("kind")
    return z


def xml(z, name):
    root = ET.fromstring(z.read(name), ET.XMLParser(resolve_entities=False, no_network=True, huge_tree=False))
    if root.getroottree().docinfo.doctype: raise Problem("kind")
    return root


class Deck:
    def __init__(self, z, out):
        self.z, self.names, self.out, self.figs, self.kept = z, set(z.namelist()), Path(out), {}, {}
        top = self.xml("ppt/presentation.xml"); rels = self.rels("ppt/presentation.xml")
        size = top.find(P + "sldSz")
        self.w, self.h = (int(size.get("cx")), int(size.get("cy"))) if size is not None else (12192000, 6858000)
        parts = [rels[s.get(R + "id")][1] for s in top.iter(P + "sldId") if s.get(R + "id") in rels]
        if len(parts) > SLIDES: raise Problem("size")
        self.slides = [self.slide(n, part) for n, part in enumerate((p for p in parts if p in self.names), 1)]
        if not self.slides: raise Problem("empty")
        # The deck's own sections, if it has them.
        ids = [s.get("id") for s in top.iter(P + "sldId")]
        for sec in top.iter("{*}section"):
            first = next((x.get("id") for x in sec.iter("{*}sldId")), None)
            if first in ids and len(ids) == len(self.slides) and (name := sec.get("name", "").strip()) and name != "Default Section": self.slides[ids.index(first)]["starts"] = name
        self.finish()

    def xml(self, name):
        if name not in self.kept: self.kept[name] = xml(self.z, name)
        return self.kept[name]

    def rels(self, part):
        """What a part refers to: {id: (kind, the part, or an address outside)}."""
        name = posixpath.join(posixpath.dirname(part), "_rels", posixpath.basename(part) + ".rels")
        if name not in self.names: return {}
        out = {}
        for r in self.xml(name):
            to = r.get("Target", "")
            if r.get("TargetMode") != "External": to = posixpath.normpath(posixpath.join("/" + posixpath.dirname(part), to)).lstrip("/")
            out[r.get("Id")] = (r.get("Type", "").split("/")[-1], to)
        return out

    def beside(self, part, kind):
        to = next((v for k, v in self.rels(part).values() if k == kind), None)
        return to if to in self.names else None

    # -- one slide

    def slide(self, n, part):
        root, self.rel = self.xml(part), self.rels(part)
        layout = self.beside(part, "slideLayout"); master = layout and self.beside(layout, "slideMaster")
        self.over = [self.xml(p) for p in (layout, master) if p]
        it = {"n": n, "hidden": root.get("show") in ("0", "false"), "title": "", "items": []}
        if layout and self.xml(layout).get("type") == "secHead": it["head"] = True
        tree = root.find(f"{P}cSld/{P}spTree")
        for s in [] if tree is None else self.shapes(tree):
            if item := self.item(*s): it["items"].append(item)
        title = next((i for i in it["items"] if i["is"] == "title" and i["ps"]), None)
        it["items"] = ordered([i for i in it["items"] if i is not title])
        if title:
            # The rest of a long one, such as who made the slides, goes under it.
            first, *rest = [p for p in title["ps"] if plain(p["r"]).strip()] or [None]
            if rest and sum(len(plain(p["r"])) for p in title["ps"]) > 70: it["items"].insert(0, {"is": "body", "at": None, "deep": 0, "ps": [{**p, "ln": False, "r": squash([(t, without(m, "b")) for t, m in p["r"]])} for p in rest]}); rest = []
            it["title"] = " ".join(plain(p["r"]) for p in [first, *rest] if p)
        notes = self.beside(part, "notesSlide")
        it["notes"] = []
        if notes:
            self.rel, self.over = self.rels(notes), []
            for s, _, _ in self.shapes(self.xml(notes).find(f"{P}cSld/{P}spTree")):
                ph = s.find(f"{P}nvSpPr/{P}nvPr/{P}ph")
                if ph is not None and ph.get("type") == "body": it["notes"] += self.paragraphs(s.find(P + "txBody"), [])
        # The slide without what differs between two copies of it.
        it["same"] = hashlib.sha256(re.sub(rb'\b(id|name)="[^"]*"|creationId[^>]*|modId[^>]*|<p:timing.*</p:timing>', b"", ET.tostring(tree), flags=re.S)).hexdigest() if tree is not None else ""
        for name in (part, posixpath.join(posixpath.dirname(part), "_rels", posixpath.basename(part) + ".rels")): self.kept.pop(name, None)
        return it

    def shapes(self, tree, deep=0, at=None):
        """Every shape, with how many groups it's in, and where it is or the outermost group is."""
        for s in tree:
            if s.tag == MC + "AlternateContent":
                if (c := s.find(MC + "Choice")) is not None: yield from self.shapes(c, deep, at)
            elif s.tag == P + "grpSp": yield from self.shapes(s, deep + 1, at or self.place(s, f"{P}grpSpPr/{A}xfrm"))
            elif s.tag in (P + "sp", P + "pic", P + "graphicFrame", P + "cxnSp"): yield s, deep, at
            if deep > 20: return

    def place(self, s, path):
        x = s.find(path); off, ext = (x.find(A + "off"), x.find(A + "ext")) if x is not None else (None, None)
        if off is None or ext is None: return None
        return [int(off.get("x")), int(off.get("y")), int(ext.get("cx")), int(ext.get("cy"))]

    def same_place(self, ph):
        """The places on the layout and its master that this one takes after."""
        kind, idx = ph.get("type", "obj"), ph.get("idx"); found = []
        for n, over in enumerate(self.over):
            all_ = [(s, s.find(f"{P}nvSpPr/{P}nvPr/{P}ph")) for s in over.iter(P + "sp")]
            all_ = [(s, p) for s, p in all_ if p is not None]
            hit = n == 0 and idx and next((x for x in all_ if x[1].get("idx") == idx), None) or None
            if not hit:
                like = {"ctrTitle": "title", "obj": "body", "subTitle": "body"}.get(kind, kind)
                hit = next((x for x in all_ if x[1].get("type", "obj") == kind), None) or next((x for x in all_ if x[1].get("type", "body") == like), None)
            if hit: found.append(hit[0])
        return found

    def item(self, s, deep, at):
        kind, ph = s.tag[len(P):], None
        name = s.find(f".//{P}cNvPr")
        if name is not None and name.get("hidden") in ("1", "true"): return None
        alt = (name.get("descr") or "").strip()[:1000] if name is not None else ""
        if kind == "cxnSp": return {"is": "line", "ps": [], "at": at, "deep": deep}
        for path in (f"{P}nvSpPr/{P}nvPr/{P}ph", f"{P}nvPicPr/{P}nvPr/{P}ph", f"{P}nvGraphicFramePr/{P}nvPr/{P}ph"):
            if (x := s.find(path)) is not None: ph = x
        if ph is not None and ph.get("type") in FOOT: return None
        likes = self.same_place(ph) if ph is not None else []
        at = at or self.place(s, f"{P}xfrm" if kind == "graphicFrame" else f"{P}spPr/{A}xfrm") or next((x for l in likes if (x := self.place(l, f"{P}spPr/{A}xfrm"))), None)
        it = {"ps": [], "at": at, "deep": deep}
        if kind == "pic" or kind == "graphicFrame" and s.find(f".//{A}tbl") is None:
            uri = "" if kind == "pic" else s.find(f".//{A}graphicData").get("uri", "") if s.find(f".//{A}graphicData") is not None else ""
            blip = next(iter(s.iter(A + "blip")), None)
            to = self.rel.get(blip.get(R + "embed"), ("", ""))[1] if blip is not None else ""
            crop = s.find(f".//{A}srcRect")
            edges = tuple(max(0, int(crop.get(k, "0"))) / 100_000 for k in "ltrb") if crop is not None and all(re.fullmatch(r"-?\d+", crop.get(k, "0")) for k in "ltrb") else (0, 0, 0, 0)
            if uri.endswith("/diagram"): return {**it, "is": "chart", "ps": self.smart(s)}
            return {**it, "is": "pic" if to else "chart", "src": self.picture(to, edges) if to else None, "alt": "" if re.match(r"\S+$", alt) else re.sub(r"\s*(Description automatically generated|AI-generated content may be incorrect\.?)\s*|^(A|An) (picture|image) containing .*$", "", alt, flags=re.S)}
        if kind == "graphicFrame":
            tbl = s.find(f".//{A}tbl"); pr = tbl.find(A + "tblPr")
            rows = [[self.cell(c) for c in r.findall(A + "tc")] for r in tbl.findall(A + "tr")]
            for m in ("b", "code"):
                if even([c for r in rows for c in r], m): rows = [[squash([(t, without(x, m)) for t, x in c]) for c in r] for r in rows]
            return {**it, "is": "table", "rows": rows, "hd": 1 if pr is not None and pr.get("firstRow") in ("1", "true") and len(rows) > 1 else 0}
        body = s.find(P + "txBody")
        what = "title" if ph is not None and ph.get("type") in ("title", "ctrTitle") else "body" if ph is not None else "box" if s.find(f"{P}nvSpPr/{P}cNvSpPr") is not None and s.find(f"{P}nvSpPr/{P}cNvSpPr").get("txBox") else "shape"
        styles = [x for l in likes if (x := l.find(f"{P}txBody/{A}lstStyle")) is not None]
        if ph is not None and self.over and (tx := self.over[-1].find(P + "txStyles")) is not None and (x := tx.find(P + ("titleStyle" if what == "title" else "bodyStyle"))) is not None: styles.append(x)
        it["ps"] = self.paragraphs(body, styles)
        for p in it["ps"]: p["r"] = p["r"] if not even([x["r"] for x in it["ps"]], "b") else squash([(t, without(m, "b")) for t, m in p["r"]])
        if not it["ps"] and what in ("title", "body", "box"): return None
        return {**it, "is": what}

    def cell(self, c):
        if c.get("hMerge") or c.get("vMerge"): return []
        out = []
        for p in self.paragraphs(c.find(A + "txBody"), []):
            if out: out.append([" ", ""])
            out += p["r"]
        return out

    def smart(self, s):
        """The words of a SmartArt drawing, which are in a part of their own."""
        ids = next((x for x in s.iter("{*}relIds")), None)
        part = self.rel.get(ids.get(R + "dm"), ("", ""))[1] if ids is not None else ""
        if part not in self.names: return []
        return [p for t in self.xml(part).iter("{http://schemas.openxmlformats.org/drawingml/2006/diagram}t") for p in self.paragraphs(t, [])]

    # -- words

    def paragraphs(self, body, styles):
        if body is None: return []
        own = body.find(A + "lstStyle"); styles = [*([own] if own is not None else []), *styles]
        out, counts = [], Counter()
        colors = Counter()
        for r in body.iter(A + "r"): colors[tint(r)] += len(r.findtext(A + "t") or "")
        usual = colors.most_common(1)[0][0] if colors else None
        for p in body.findall(A + "p"):
            pr = p.find(A + "pPr")
            lvl = int(pr.get("lvl", "0")) if pr is not None and pr.get("lvl", "0").isdigit() else 0
            looks = [x for x in [pr, *(s.find(f"{A}lvl{lvl + 1}pPr") for s in styles)] if x is not None]
            face = next((f.get("typeface", "") for l in looks if (f := l.find(f"{A}defRPr/{A}latin")) is not None), "")
            lines = [[]]
            for text, marks, typed in self.runs(p, face, usual):
                if text == "\n": lines.append([])
                else: lines[-1].append([text, marks, typed])
            bu = next((x for l in looks for x in l if x.tag in (A + "buNone", A + "buChar", A + "buAutoNum", A + "buBlip")), None)
            mk = None
            if bu is not None and bu.tag != A + "buNone":
                mk = "•"
                if bu.tag == A + "buAutoNum":
                    for k in [k for k in counts if k > lvl]: del counts[k]
                    counts[lvl] = counts[lvl] + 1 if lvl in counts else int(bu.get("startAt", "1"))
                    mk = number(counts[lvl], bu.get("type", ""))
            words = "".join(t for l in lines for t, _, _ in l)
            if mk and bu.tag != A + "buAutoNum" and words.strip(): counts.clear()
            typed = bool(words.strip()) and sum(len(t) for l in lines for t, _, y in l if y) >= .9 * len(words)
            for k, l in enumerate(lines):
                r = squash([(t, m) for t, m, _ in l])
                out.append({"r": r, "lvl": lvl, "mk": mk if k == 0 else None, "ln": k > 0, "typed": typed})
        while out and not plain(out[-1]["r"]).strip(): out.pop()
        while out and not plain(out[0]["r"]).strip(): out.pop(0)
        return out

    def runs(self, p, face, usual):
        for e in p:
            if e.tag == A + "br": yield "\n", "", False
            elif e.tag in (A + "r", A + "fld"):
                pr = e.find(A + "rPr"); text = (e.findtext(A + "t") or "").replace("\v", "\n").replace("\xa0", " ").replace("_x000D_", "")
                text = re.sub("[\ue000-\uf8ff]", lambda m: SIGNS.get(m[0], ""), text)
                f = pr.find(A + "latin") if pr is not None else None
                typed = bool(TYPED.search(f.get("typeface", "") if f is not None else face))
                marks = []
                if pr is not None:
                    if pr.get("b") in ("1", "true") or e.tag == A + "r" and tint(e) not in (None, usual): marks.append("b")
                    if pr.get("i") in ("1", "true"): marks.append("i")
                    if (up := pr.get("baseline", "0")) not in ("0", "0%"): marks.append("sub" if up.startswith("-") else "sup")
                    link = pr.find(A + "hlinkClick")
                    if link is not None and (to := self.rel.get(link.get(R + "id"), ("", ""))[1]) and re.match(r"https?://[^\s\"<>]+$", to): marks.append(f"out:{to}")
                if typed: marks.append("code")
                for k, part in enumerate(text.split("\n")):
                    if k: yield "\n", "", False
                    if part: yield part, " ".join(marks), typed
            elif e.tag == MC + "AlternateContent" and (c := e.find(MC + "Choice")) is not None: yield from self.runs(c, face, usual)
            elif isinstance(e.tag, str) and (e.tag.startswith(M) or e.tag.endswith("}m")):
                for t, m in math(e): yield t, m, False

    # -- pictures

    def picture(self, part, crop=(0, 0, 0, 0)):
        """Keeps a picture under a name made from what's in it. [name, width, height, photo], or None if it can't be read."""
        if (part, crop) in self.figs: return self.figs[part, crop]
        self.figs[part, crop] = None
        if part not in self.names: return None
        try:
            data = self.z.read(part)
            im = Image.open(io.BytesIO(bitmap(data) or data)); w, h = im.size
            if w * h > PICTURE or w < 3 or h < 3: return None
            kind = im.format; im.load()
            if any(crop) and crop[0] + crop[2] < .98 and crop[1] + crop[3] < .98:
                im = im.crop((round(w * crop[0]), round(h * crop[1]), round(w * (1 - crop[2])), round(h * (1 - crop[3])))); w, h = im.size; kind = None
            if max(w, h) > 2400: im.thumbnail((2400, 2400)); w, h = im.size; kind = None
            if kind not in ("PNG", "JPEG", "GIF"):
                to = io.BytesIO(); im = im.convert("RGBA" if im.mode in ("P", "LA", "PA", "RGBA") else "RGB"); im.save(to, "PNG"); data, kind = to.getvalue(), "PNG"
            name = f"s{hashlib.sha256(data).hexdigest()[:16]}.{ {'PNG': 'png', 'JPEG': 'jpg', 'GIF': 'gif'}[kind]}"
            (self.out / "fig").mkdir(parents=True, exist_ok=True); (self.out / "fig" / name).write_bytes(data)
            self.figs[part, crop] = [name, w, h, photo(im)]
        except (OSError, ValueError, KeyError, struct.error, Image.DecompressionBombError, SyntaxError): pass
        return self.figs[part, crop]

    # -- what a slide comes to

    def finish(self):
        many = len(self.slides)
        # A logo on every slide says nothing about any of them.
        seen = Counter(k for s in self.slides for k in {i["src"][0] for i in s["items"] if i.get("src")})
        for s in self.slides: s["items"] = [i for i in s["items"] if not (i.get("src") and (seen[i["src"][0]] >= max(4, many * .4) or max(i["src"][1:3]) < 24))]
        # Without titles, the line that comes back on slide after slide says what they're about.
        if sum(bool(s["title"]) for s in self.slides) < many * .3:
            top = lambda i: i["is"] in ("box", "shape", "body") and len(i["ps"]) == 1 and 3 < len(plain(i["ps"][0]["r"])) <= 90 and i["at"] and i["at"][1] < self.h * .25
            heads = Counter(t for s in self.slides for t in {plain(i["ps"][0]["r"]).strip() for i in s["items"] if top(i)})
            for s in self.slides:
                mine = [i for i in s["items"] if top(i) and heads[plain(i["ps"][0]["r"]).strip()] >= 3]
                if mine:
                    it = max(mine, key=lambda i: heads[plain(i["ps"][0]["r"]).strip()])
                    s["about"] = plain(it["ps"][0]["r"]).strip(); s["items"].remove(it)
        for s in self.slides:
            items = s.pop("items")
            small = sum(i["is"] in ("line", "shape") or i["is"] == "box" and len(words(i)) < 25 for i in items)
            s["drawn"] = small >= 5 or sum(i["is"] == "table" for i in items) >= 3
            s["lacks"] = s["drawn"] or any(i["is"] == "chart" or i["is"] == "pic" and not i["src"] for i in items)
            s["blocks"] = self.blocks(items, s["drawn"])
            s["notes"] = [b for b in lines(s["notes"]) if b["t"] != "p" or plain(b["r"]).strip()]
            if not s["title"]:
                # A short first line over something longer is a title in all but name.
                b = s["blocks"]
                if b and b[0]["t"] == "p" and not b[0].get("mk") and not b[0].get("label") and 2 < len(t := plain(b[0]["r"]).strip()) <= 70 and len(t.split()) <= 9 and t[-1] not in ".,;:?" and not (len(b) > 1 and b[1]["t"] != "fig" and (b[1].get("ln") or b[1]["t"] == "p" and len(plain(b[1]["r"])) < len(t) and not b[1].get("mk"))):
                    s["title"] = t; s["given"] = True; b.pop(0)
            s["title"] = re.sub(r"\s+", " ", s["title"]).strip()[:300]
            text = " ".join([s["title"], *(Primer.words(raised(b)) for b in s["blocks"] if b["t"] != "fig")]); figs = [b["src"] for b in s["blocks"] if b["t"] == "fig"]
            text = gist(text)
            s["key"] = hashlib.sha256(json.dumps([text, figs]).encode()).hexdigest()[:24] if len(text) >= 30 or figs else ""
            s["text"] = re.sub(r"\s+", " ", " ".join(Primer.words(b) for b in s["blocks"] if b["t"] != "fig")).strip()[:220]
        self.slides = [s for s in self.slides if s["title"] or s["blocks"] or s["notes"] or s["lacks"]]
        if not self.slides: raise Problem("empty")
        for name, slides in sections(self.slides):
            for s in slides: s["part"] = name

    def blocks(self, items, drawn):
        out, labels = [], []
        for i in items:
            if i["is"] == "pic" and i["src"]:
                name, w, h, ph = i["src"]
                wide = min(660, w, max(160, i["at"][2] / self.w * 1000) if i["at"] else 660)
                out.append({"t": "fig", "src": name, "w": round(wide / 1.62, 1), "h": round(wide * h / w / 1.62, 1), "alt": i["alt"], "ex": False, **({"photo": 1} if ph else {})})
            elif i["is"] == "table":
                rows = [r for r in i["rows"] if r]
                if wide := max(map(len, rows), default=0): out.append({"t": "table", "rows": [r + [[]] * (wide - len(r)) for r in rows], "lay": "l" * wide, **({"hd": 1} if i["hd"] else {})})
            elif i["is"] in ("box", "shape", "chart") and (drawn or i["deep"]) and len(words(i)) < 40:
                if words(i): labels.append(words(i))
            else: out += lines(i["ps"])
        if labels: out.append({"t": "p", "r": [[" · ".join(labels), ""]], "label": 1})
        return out


def ordered(items):
    """Reading order: from top to bottom, and from left to right for what stands side by side. What overlaps stays in the order of the file."""
    def before(a, b):
        if not a["at"] or not b["at"]: return False
        (ax, ay, aw, ah), (bx, by, bw, bh) = a["at"], b["at"]
        slack = min(ah, bh) * .25
        if ay + ah <= by + slack: return ax < bx + bw and bx < ax + aw or by > ay + ah * .9
        return ax + aw <= bx + min(aw, bw) * .1 and not by + bh <= ay + slack
    if len(items) > 200: return items
    left, out = list(items), []
    while left:
        now = next((x for x in left if not any(y is not x and before(y, x) for y in left)), left[0])
        left.remove(now); out.append(now)
    return out


def lines(ps):
    """Paragraphs as blocks: code together, columns made with tabs as a table, and the rest one by one."""
    out, k = [], 0
    while k < len(ps):
        p = ps[k]
        after = next((x for x in ps[k + 1:] if plain(x["r"]).strip()), None)
        if p["typed"] and (not p["mk"] or after and after["typed"] and not after["mk"]):
            end = k
            for j in range(k + 1, len(ps)):
                if ps[j]["typed"] and not ps[j]["mk"]: end = j
                elif plain(ps[j]["r"]).strip(): break
            text = "\n".join("  " * x["lvl"] + plain(x["r"]).rstrip() for x in ps[k:end + 1])
            out.append({"t": "code", "r": [[text.expandtabs(4), ""]], "lang": ""}); k = end + 1; continue
        cells = [[c.strip() for c in re.split(r"\t+", plain(x["r"]).strip())] for x in ps[k:]]
        n = next((j for j, c in enumerate(cells) if len(c) != len(cells[0])), len(cells))
        if len(cells[0]) > 1 and n >= 3: out.append({"t": "table", "rows": [[[[c, ""]] if c else [] for c in r] for r in cells[:n]], "lay": "l" * len(cells[0])}); k += n; continue
        r = squash([(re.sub(r"\s+", " ", t), m) for t, m in p["r"]])
        k += 1
        if not plain(r).strip(): continue
        r[0][0] = r[0][0].lstrip(); r[-1][0] = r[-1][0].rstrip(); r = [x for x in r if x[0]]
        b = {"t": "p", "r": r}
        mk, deep = p["mk"], p["lvl"]
        if m := BULLET.match(r[0][0]): r[0][0] = r[0][0][m.end():]; mk = mk or "•"
        if mk: b["mk"] = mk
        elif p["ln"] and out and out[-1]["t"] == "p": b["ln"] = 1
        if deep: b["in"] = deep
        # A line that was broken to fit the slide.
        was = out[-1] if out else None
        if was and was["t"] == "p" and not mk and plain(r)[0].islower() and len(plain(was["r"])) > 24 and plain(was["r"])[-1] not in ".:;!?" and was.get("in", 0) == (deep or was.get("in", 0)):
            was["r"] = squash([*was["r"], [" ", ""], *r]); continue
        out.append(b)
    return out


def number(n, how):
    if how.startswith("alpha") and n <= 26: s = "abcdefghijklmnopqrstuvwxyz"[n - 1]; s = s.upper() if "Uc" in how else s
    elif how.startswith("roman") and n < 40: s = "x" * (n // 10) + ["", "i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix"][n % 10]; s = s.upper() if "Uc" in how else s
    else: s = str(n)
    return f"({s})" if how.endswith("ParenBoth") else f"{s})" if how.endswith("ParenR") else f"{s}."


def tint(r):
    """The color of some words, if they were given one that isn't black, white or gray."""
    f = r.find(f"{A}rPr/{A}solidFill")
    c = f[0] if f is not None and len(f) else None
    if c is None: return None
    v = c.get("val", "")
    if c.tag == A + "schemeClr": return v if v.startswith("accent") else None
    if not re.fullmatch(r"[0-9A-Fa-f]{6}", v): return None
    rgb = [int(v[k:k + 2], 16) for k in (0, 2, 4)]
    return v if max(rgb) - min(rgb) > 60 else None


def raised(b):
    """A block with "^" and "_" before what's raised or lowered, so that x² isn't x₂."""
    runs = lambda r: [[("_" if "sub" in m.split() else "^" if "sup" in m.split() else "") + t, m] for t, m in r]
    return {**b, **({"r": runs(b["r"])} if "r" in b else {}), **({"rows": [[runs(c) for c in row] for row in b["rows"]]} if "rows" in b else {}), **({"blocks": [raised(x) for x in b["blocks"]]} if "blocks" in b else {})}


def gist(text):
    """What a slide says, to tell whether another says the same. Commas and quotation marks don't matter, but x + y isn't x - y."""
    text = re.sub(r"[‐-―−]", "-", unicodedata.normalize("NFKC", text))
    text = "".join(c if c.isalnum() or unicodedata.category(c) in ("Sm", "Mn", "Mc") or c in "-*/^_%!&" else " " for c in text)
    return re.sub(r"\s+", " ", text).strip().lower()


def math(e):
    """An equation on one line, as [text, marks]."""
    if not isinstance(e.tag, str): return []
    tag, kids = e.tag.rsplit("}", 1)[-1], lambda name: [x for c in e.findall(M + name) for x in math(c)]
    char = lambda pr, name, usual: (c.get(M + "val", usual) if (c := e.find(f"{M}{pr}/{M}{name}")) is not None else usual)
    def held(x): t = plain(x); return x if len(t) < 2 or re.fullmatch(r"[\w.]+", t) else [["(", ""], *x, [")", ""]]
    if tag == "t": return [[unicodedata.normalize("NFKC", e.text or ""), "i" if re.search(r"[^\W\d_]", e.text or "") else ""]]
    if tag == "f": return [*held(kids("num")), ["/", ""], *held(kids("den"))]
    if tag in ("sSup", "sSub", "sSubSup"): return [*kids("e"), *([t, "sub"] for t, _ in kids("sub")), *([t, "sup"] for t, _ in kids("sup"))]
    if tag == "rad": return [*([t, "sup"] for t, _ in kids("deg")), ["√", ""], *held(kids("e"))]
    if tag == "nary": return [[char("naryPr", "chr", "∫"), ""], *([t, "sub"] for t, _ in kids("sub")), *([t, "sup"] for t, _ in kids("sup")), [" ", ""], *kids("e")]
    if tag == "d": return [[char("dPr", "begChr", "("), ""], *kids("e"), [char("dPr", "endChr", ")"), ""]]
    if tag.endswith("Pr"): return []
    return [x for c in e for x in math(c)]


def bitmap(data):
    """The picture inside a Windows metafile that is nothing but a picture, as a BMP."""
    if len(data) < 88 or struct.unpack_from("<I", data)[0] != 1 or data[40:44] != b" EMF": return None
    at, best = 0, b""
    while at + 8 <= len(data):
        kind, size = struct.unpack_from("<II", data, at)
        if size < 8 or at + size > len(data): break
        if kind == 81 and size > 80:
            head, n, bits, m = struct.unpack_from("<IIII", data, at + 48)
            if 40 <= n < 5000 and head + n <= size and bits + m <= size and m > len(best): best = struct.pack("<2sIHHI", b"BM", 14 + n + m, 0, 0, 14 + n) + data[at + head:at + head + n] + data[at + bits:at + bits + m]
        at += size
    return best or None


def photo(im):
    """Whether it's a picture with colors of its own, and not black on white, which is turned around in the dark."""
    small = im.convert("RGBA").resize((32, 32)); white = Image.new("RGBA", small.size, "white"); white.alpha_composite(small)
    px = white.convert("RGB").tobytes(); each = [px[k:k + 3] for k in range(0, len(px), 3)]
    return sum(max(p) - min(p) for p in each) / len(each) > 12 or sum(px) / len(px) < 170


def plain(runs): return "".join(t for t, _ in runs)
def words(i): return re.sub(r"\s+", " ", " ".join(plain(p["r"]) for p in i["ps"])).strip()


def without(marks, m): return " ".join(x for x in marks.split() if x != m)
def even(all_, m):
    """Whether nearly all of it has this mark, which then says nothing about any of it."""
    every = [(len(t.strip()), m in k.split()) for r in all_ for t, k in r]
    return sum(n for n, y in every if y) > .9 * max(1, sum(n for n, _ in every))


def squash(runs):
    out = []
    for t, m in runs:
        if out and out[-1][1] == m: out[-1][0] += t
        else: out.append([t, m])
    return out


# ---- topics

def base(title):
    """A title without what only says that it goes on: "(2/3)", "cont’d", "II"."""
    t, was = title.strip(), None
    while t != was: was, t = t, AGAIN.sub("", t).strip()
    return t or title.strip()


def sections(slides):
    """The slides by topic: [(title, slides)]."""
    out, own = [], sum("starts" in s for s in slides) > 1
    fold = lambda t: re.sub(r"\W+", " ", t).strip().casefold()
    for s in slides:
        title = base(s["title"]); last = out[-1] if out else None
        if own: new = s.get("starts")
        elif s.get("about"): new = s["about"] if not last or last["about"] != s["about"] else title if len(last["slides"]) >= TOPIC and " " in title and not KIND.match(title) else None
        elif s.get("head"): new = title
        elif not title or KIND.match(title): new = None
        elif s.get("given"): new = title if len(last["slides"] if last else []) >= TOPIC and " " in title else None
        else:
            a, b = fold(last["title"]) if last else "", fold(title)
            new = None if a and (b == a or b.startswith(a + " ") or len(a.split()) > 1 and a.startswith(b + " ")) else title
        if not last or new: out.append(last := {"title": new or title or s["title"], "about": s.get("about"), "slides": []})
        last["slides"].append(s)
    if not own:
        size, k = lambda s: len(s["text"].split()) + 30 * sum(b["t"] in ("fig", "code", "table") for b in s["blocks"]) + (99 if s.get("head") else 0), 1
        while k < len(out):
            a, b = out[k - 1], out[k]; one = len(a["slides"]) == 1 and size(a["slides"][0]) < SHORT
            # A slide that only announces what follows opens it.
            end = a["slides"][-1]
            if len(a["slides"]) > 1 and b["about"] and a["about"] != b["about"] and not end.get("about") and size(end) < SHORT: b["slides"].insert(0, a["slides"].pop())
            if one and a["about"] and b["about"] and fold(b["title"]).startswith(fold(a["title"])): out[k - 1:k + 1] = [{**b, "slides": a["slides"] + b["slides"]}]
            elif k > 1 and len(b["slides"]) == 1 and size(b["slides"][0]) < SHORT and len(a["slides"]) < 6 and a["about"] == b["about"]: a["slides"] += b["slides"]; del out[k]
            else: k += 1
    # One that's alone keeps all of its title.
    return [((x["slides"][0]["title"] if len(x["slides"]) == 1 and x["slides"][0]["title"] else x["title"]) or opening(x["slides"][0]), x["slides"]) for x in out]


def opening(s):
    """What to call a slide without a title: its first words."""
    t = next((plain(b["r"]) for b in s["blocks"] if b["t"] == "p"), "").split("\n")[0].strip()
    return t.rstrip(" :,") if 0 < len(t) <= 60 else "Opening"


# ---- the book

class Namer(Primer):
    """Gives paragraphs the names they had, the way a primer does."""
    wanders = True      # slides are put in another order more often than pages are
    def __init__(self, seq): self.seq, self.kept = seq, 0


slug = lambda s: re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", s).lower()).strip("-")[:50].strip("-")


def add(order):
    """order: {course: {code, term}, decks: [{id, home, dir, name, keep, sha, file, pages: {"3": "3.png"}}]}. Each is left beside its place, as book.json.new, and Superbooks puts them there when every one is made."""
    code, term, made = order["course"]["code"], order["course"]["term"], []
    for d in order["decks"]:
        home, at, keep = Path(d["home"]), Path(d["dir"]), set(d["keep"])
        old = json.loads((home / "book.json").read_text()) if (home / "book.json").exists() else {"chapters": [{"sections": []}], "seq": 0}
        fig = home / "fig"; fig.mkdir(parents=True, exist_ok=True)
        every = json.loads((at / "deck.json").read_text())["slides"]
        slides = [s for s in every if s["n"] in keep]
        if not slides: raise Problem("empty")
        drafts, name, before = [], Namer(old["seq"]), old["chapters"][0]["sections"]
        for title, group in sections(slides):
            blocks, was, whole = [], None, len({base(s["title"]) for s in group}) == 1
            for s in group:
                if s["title"] and s["title"] != was and not ((whole or s is group[0]) and base(s["title"]) in (title, base(title))): blocks.append({"t": "h2", "r": [[s["title"], ""]], "page": s["n"]})
                was = s["title"] or was
                blocks += [{**b, "page": s["n"]} for b in content(s, at, d["pages"].get(str(s["n"])), fig)]
            drafts.append({"title": title, "page": group[0]["n"], "blocks": blocks})
        # Paragraphs are named within the deck, so that they're the same ones when they come to stand in another section.
        name.name_blocks([b for s in drafts for b in s["blocks"]], [b for s in before for b in s["blocks"]], "deck.p")
        ids, used = {b["id"]: s["id"] for s in before for b in s["blocks"]}, set()
        for s in drafts:
            from_ = Counter(ids[b["id"]] for b in s["blocks"] if b["id"] in ids).most_common(1)
            sid = from_[0][0] if from_ and from_[0][0] not in used and from_[0][1] * 2 >= len(s["blocks"]) else None
            if not sid:
                stem = sid = f"deck.{slug(s['title']) or 'part'}"; n = 1
                while sid in used or sid in ids.values() or sid.endswith(".notes"): n += 1; sid = f"{stem}-{n}"
            used.add(sid); s["id"] = sid
        made.append((home, {"id": d["id"], "title": d["name"], "author": code, "edition": f"{code}, {term}", "course": {"code": code, "term": term}, "pageOffset": 0, "linked": True, "slides": True, "seq": name.seq,
            "chapters": [{"id": "deck", "label": "", "title": d["name"], "part": None, "epigraph": None, "deck": {"file": d["file"], "sha": d["sha"], "keys": [s["key"] for s in slides if s["key"]], "left": [s["key"] for s in every if s["key"] and s["n"] not in keep]}, "sections": drafts}],
            "answers": {}, "answersIntro": []}))
    for home, book in made: (home / "book.json.new").write_text(json.dumps(book, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def content(s, at, page, fig):
    """What a slide shows. With a picture of all of it, that comes first if it was drawn, and otherwise waits to be asked for."""
    out = [dict(b) for b in s["blocks"]]
    for b in out:
        # An empty table with a name is a drawing of one.
        said = [c for r in b["rows"] for c in r if plain(c).strip()] if b["t"] == "table" else []
        if len(said) == 1: b.pop("rows"); b.update(t="p", r=said[0])
    if page:
        data = (at / "pages" / page).read_bytes()
        with Image.open(io.BytesIO(data)) as im: im.load(); w, h = im.size
        name = f"s{hashlib.sha256(data).hexdigest()[:16]}{Path(page).suffix}"; (fig / name).write_bytes(data)
        whole = {"t": "fig", "src": name, "w": round(660 / 1.62, 1), "h": round(660 * h / w / 1.62, 1), "alt": re.sub(r"\s+", " ", f"{s['title']} {s['text']}").strip()[:300], "ex": False, "photo": 1, "slide": s["n"]}
        if s["lacks"]: out = [whole, *(b for b in out if not b.get("label") and b["t"] not in ("fig", "table"))]
        else: out.append({**whole, "shut": 1})
    elif s["lacks"]: out.append({"t": "cap", "r": [["The drawing on this slide isn’t here.", ""]]})
    for b in out:
        b.pop("label", None)
        if b["t"] == "fig" and "slide" not in b: shutil.copyfile(at / "fig" / b["src"], fig / b["src"])
    if s["notes"]: out.append({"t": "box", "kind": "note", "title": "Speaker notes", "blocks": [dict(b, page=s["n"]) for b in s["notes"]]})
    return out


def main(what, *args):
    try:
        if what == "read":
            z = check(args[0]); out = Path(args[1]); out.mkdir(parents=True, exist_ok=True)
            try: deck = Deck(z, out)
            except (ET.XMLSyntaxError, KeyError, zipfile.BadZipFile, NotImplementedError): raise Problem("broken")
            keep = ("n", "hidden", "title", "given", "head", "starts", "about", "drawn", "lacks", "blocks", "notes", "key", "same", "text", "part")
            (out / "deck.json").write_text(json.dumps({"slides": [{k: s[k] for k in keep if k in s} for s in deck.slides]}, ensure_ascii=False), encoding="utf-8")
        elif what == "add": add(json.loads(Path(args[0]).read_text()))
        print(json.dumps({"ok": True}))
    except Problem as e: print(json.dumps({"problem": str(e)}))


if __name__ == "__main__": main(*sys.argv[1:])
