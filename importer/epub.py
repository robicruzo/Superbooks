"""Turns any EPUB into a book.json. The words, their order and their look come from the EPUB itself.
What a paragraph is (a heading, a note, a line of verse) comes from its markup, then from predictions that were made beforehand.

    epub.py check <epub>                                   says what's wrong with it, before anything else opens it
    epub.py make <epub> <folder> [rows.jsonl] [fixes.json]  writes book.json, source.json and fig/

An EPUB is someone else's file: nothing is unpacked by its own name, nothing is fetched, and no markup of its own gets through."""
import hashlib, io, json, posixpath, re, sys, zipfile
from collections import Counter
from pathlib import Path
from urllib.parse import unquote, urlsplit
from lxml import etree as ET
from PIL import Image

sys.path.append(str(Path(__file__).resolve().parent))      # last, so nothing here is taken for what Python has
import covers

MB = 1 << 20
ENTRIES, UNPACKED, TEXT, PICTURE = 20_000, 1500 * MB, 30 * MB, 60_000_000
Image.MAX_IMAGE_PIXELS = PICTURE
HEADS = {f"h{n}": n for n in range(1, 7)}
BLOCKS = {"p", "div", "section", "article", "header", "footer", "main", "aside", "nav", "blockquote", "figure", "figcaption", "ul", "ol", "li", "dl", "dt", "dd",
          "table", "caption", "thead", "tbody", "tfoot", "tr", "td", "th", "hr", "pre", "center", "address", "form", "fieldset", "details", "summary", "body", *HEADS}
SKIP = {"script", "style", "template", "iframe", "object", "embed", "noscript", "head", "title", "link", "meta", "audio", "video", "source", "track"}
# What isn't something to read through and tick off.
MATTER = re.compile(r"^(cover|(half.?)?title( ?page)?|copyright.*|contents|table of contents|dedication|epigraph|(foot|end)?notes?|index|(select(ed)? )?bibliography|references|works cited|further reading|acknowledge?ments?|about the (author|publisher|translator)s?|also by .*|by the same author|praise .*|credits|colophon|imprint|list of .*|glossary|permissions|illustrations|front matter|.*newsletter.*|follow penguin|(extra )?copyright)( page)?$", re.I)
PART = re.compile(r"^(part|book|volume|ክፍል)\b", re.I)
CHAPTER = re.compile(r"^(chapter|ምዕራፍ|\d+\b)", re.I)
CAPTION = re.compile(r"^(fig(ure|\.)|table|chart|map|plate|box|illustration|exhibit|ሥዕል|ስዕል|ሠንጠረዥ|ሰንጠረዥ)\b", re.I)
TOKEN = re.compile(r"^[\s\[(]*(\d{1,4}|[*†‡§¶]{1,4}|[ivxlc]{1,6}|[a-z])[\s\]).:]*$", re.I)
NUMBER = re.compile(r"[\[(]?(\d{1,4}(?=[a-c]?\b)|[ivxlc]{1,8})[a-c]?[\]).]*", re.I)
POEM = re.compile(r"(?<![a-z])(poem|poetry|verses?|stanza)(?![a-z])")
COUNT = "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
LABEL = re.compile(rf"((?:part|book|volume|chapter|appendix|lesson|essay|ክፍል|ምዕራፍ) (?:\d+|[ivxlc]+|[a-h]|{'|'.join(COUNT)}))(?:\s*[:.–—]\s*|(?<=\d)\s+)(\S.*)", re.I)
MARK = re.compile(r"^\s*([•▪◦‣●·–—-]|\(?(?:\d{1,3}|[a-z]|[ivx]{1,5})[.)])\s+", re.I)


class Problem(Exception): pass


# ---- the file

def check(path):
    """Refuses what isn't an EPUB, can't be read, or would fill the memory."""
    try: z = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError): raise Problem("kind")
    infos = z.infolist()
    if len(infos) > ENTRIES or sum(i.file_size for i in infos) > UNPACKED: raise Problem("size")
    for i in infos:
        if i.flag_bits & 1: raise Problem("locked")
        if i.file_size > 100 * MB or re.search(r"\.(x?html?|xml|css|opf|ncx)$", i.filename, re.I) and i.file_size > TEXT: raise Problem("size")
        if i.file_size > 20 * MB and i.file_size > 300 * max(1, i.compress_size): raise Problem("size")
    if sum(i.file_size for i in infos if re.search(r"\.(x?html?|xml)$", i.filename, re.I)) > 60 * MB: raise Problem("size")
    names = set(z.namelist())
    if "META-INF/container.xml" not in names: raise Problem("kind")
    if "META-INF/encryption.xml" in names:
        # Scrambled fonts are common and don't matter here. Anything else is copy protection.
        for m in xml(z, "META-INF/encryption.xml").iter("{*}EncryptionMethod"):
            if not re.search(r"idpf\.org/2008/embedding|ns\.adobe\.com/pdf/enc#RC", m.get("Algorithm", "")): raise Problem("locked")
    return z


def xml(z, name):
    return ET.fromstring(z.read(name), ET.XMLParser(resolve_entities=False, no_network=True, recover=True))


def html(z, name):
    """Parsed the way the predictions were made, so that an element has the same path in both."""
    try: return ET.HTML(z.read(name), parser=ET.HTMLParser(encoding="utf-8", no_network=True, recover=True))
    except (KeyError, ET.XMLSyntaxError, zipfile.BadZipFile): return None


def beside(name, href):
    """The file an address leads to, and the place in it. None if it's not in the EPUB."""
    try: u = urlsplit(href or "")
    except ValueError: return None
    if u.scheme or u.netloc: return None
    return (posixpath.normpath(posixpath.join(posixpath.dirname(name), unquote(u.path))) if u.path else name, unquote(u.fragment))


words = lambda t: re.sub(r"\s+", " ", t or "").strip()
norm = lambda t: "".join(re.findall(r"[^\W_]+", (t or "").casefold()))
letters = lambda t: re.sub(r"\s+", "", (t or "").replace("\xad", ""))


def equation(el):
    """The signs of an equation. The same can be there twice, once more as the source it was made from."""
    return words("".join(t for t in el.xpath('.//text()[not(ancestor::*[starts-with(local-name(), "annotation")])]')))


# ---- looks

def sheet(css):
    """Only plain selectors: a tag, a class, or both."""
    rules = {}
    head, *rest = css[:2 * MB].split("/*")
    for rule in (head + "".join(x.partition("*/")[2] for x in rest)).split("}"):
        sel, _, body = rule.rpartition("{"); sel, said = sel.rpartition("{")[2], declared(body)
        for s in sel.split(","):
            if re.fullmatch(r"\w*(\.[\w-]+)?", s := s.strip()) and s: rules.setdefault(s, {}).update(said)
    return rules


def declared(body):
    return {k.strip().lower(): v.replace("!important", "").strip().lower() for k, _, v in (d.partition(":") for d in body.split(";")) if v}


class Looks:
    def __init__(self, sheets): self.sheets, self.known = sheets, {}

    def of(self, el):
        key = (el.tag, el.get("class", ""), el.get("style", ""))
        if key not in self.known:
            out = {}
            for s in self.sheets:
                for k in [el.tag, *(p + "." + c for p in ("", el.tag) for c in key[1].split())]: out.update(s.get(k, {}))
            out.update(declared(key[2])); self.known[key] = out
        return self.known[key]

    def marks(self, el, had, block=False):
        """The marks inside an element, given the ones around it."""
        s, tag, on = self.of(el), el.tag, set(had)
        put = lambda m, yes: on.add(m) if yes else on.discard(m)
        if tag in ("i", "em", "cite", "dfn", "var"): on.add("i")
        if tag in ("b", "strong"): on.add("b")
        if tag in ("sup", "sub", "u"): on.add(tag)
        if tag in ("s", "del", "strike"): on.add("s")
        if tag in ("code", "kbd", "samp", "tt"): on.add("mono")
        if v := s.get("font-style"): put("i", v in ("italic", "oblique"))
        if (v := s.get("font-weight")) and not block: put("b", v in ("bold", "bolder", "600", "700", "800", "900"))
        if v := s.get("font-variant") or s.get("font-variant-caps"): put("sc", "small-caps" in v)
        if (v := s.get("vertical-align")) and not block and v in ("super", "sub", "text-top", "baseline"): put("sup", v in ("super", "text-top")); put("sub", v == "sub")
        if "underline" in s.get("text-decoration", "") and tag != "a" and not block: on.add("u")
        return tuple(m for m in ("i", "b", "sc", "sup", "sub", "u", "s", "mono") if m in on)


def size(v):
    m = re.match(r"([\d.]+)(em|rem|%|px|pt)", v or "")
    return {"em": 1, "rem": 1, "%": .01, "px": 1 / 16, "pt": 1 / 12}[m[2]] * float(m[1]) if m else {"large": 1.2, "x-large": 1.5, "xx-large": 2, "small": .85, "x-small": .7}.get(v, 1)


# ---- reading the pages

class Item:
    """One paragraph, picture or table, in the order of the book."""
    def __init__(self, what, page, path="", chars=None, **more):
        self.what, self.page, self.path, self.chars = what, page, path, chars or []
        self.ids, self.sig, self.kind, self.level, self.quote, self.into, self.mk = [], "", "body", 9, 0, 0, None
        self.note = self.head = self.hang = self.center = self.right = self.gap = self.explicit = self.more = False
        self.size, self.box, self.key = 1, None, None
        self.__dict__.update(more)

    @property
    def text(self): return "".join(t for t, _ in self.chars)


class Pages:
    def __init__(self, z, rows):
        self.z, self.names, self.rows = z, set(z.namelist()), rows
        self.items, self.ids, self.starts, self.said, self.css = [], {}, {}, [], {}
        roots = xml(z, "META-INF/container.xml").xpath('//*[local-name()="rootfile"]/@full-path')
        if not roots or roots[0] not in self.names: raise Problem("kind")
        self.opf_at = roots[0]; self.opf = xml(z, self.opf_at)
        self.manifest = {i.get("id"): (at[0], i) for i in self.opf.iter("{*}item") if (at := beside(self.opf_at, i.get("href")))}
        self.types = {name: i.get("media-type", "") for name, i in self.manifest.values()}
        self.spine = [self.manifest.get(r.get("idref"), (None, None))[0] for r in self.opf.iter("{*}itemref")]
        self.nav = next((n for n, i in self.manifest.values() if "nav" in i.get("properties", "").split()), None)
        self.pending, self.gap = [], False
        self.unread = self.moved = 0
        for n, name in enumerate(self.spine):
            if name and (name in self.starts or name == self.nav): continue
            if name in self.names: self.page(n, name)
            else: self.unread += 1

    def page(self, n, name):
        tree = html(self.z, name); self.starts[name] = len(self.items); self.pending = []
        body = tree.find("body") if tree is not None else None
        if body is None: self.unread += 1; return
        sheets = []
        for a in tree.iter("link", "style"):
            if a.tag == "style": sheets.append(sheet(a.text or "")); continue
            at = beside(name, a.get("href"))
            if at and at[0] in self.names and at[0].lower().endswith(".css"):
                if at[0] not in self.css: self.css[at[0]] = sheet(self.z.read(at[0]).decode("utf8", "ignore"))
                sheets.append(self.css[at[0]])
        self.n, self.name, self.looks, self.root = n, name, Looks(sheets), tree.getroottree()
        self.leading = self.gap = False
        self.said.append(self.whole(body))
        self.flow(body, {"marks": (), "quote": 0, "lists": [], "note": False, "align": "", "biblio": False, "sig": "", "table": False})
        # Places at the very end lead to the last thing on the page.
        for i in self.pending: self.ids.setdefault((name, i), max(0, len(self.items) - 1))

    def hidden(self, el): return self.looks.of(el).get("display") == "none"

    def whole(self, el):
        """Every word on the page, read without any of what follows, to compare with."""
        out = []
        def walk(e):
            if not isinstance(e.tag, str) or e.tag in SKIP or e.tag == "svg" or self.hidden(e): return
            if e.tag == "math": out.append(equation(e)); return
            out.append(e.text or "")
            for c in e: walk(c); out.append(c.tail or "")
        walk(el)
        return "".join(out)

    def add(self, item):
        item.ids = self.pending; self.pending = []
        for i in item.ids: self.ids.setdefault((self.name, i), len(self.items))
        item.n = len(self.items); item.gap = self.gap and item.what == "text"; self.gap = False
        self.items.append(item); return item

    def named(self, el): self.pending += [i for i in (el.get("id"), el.get("name") if el.tag == "a" else None) if i]

    # -- blocks

    def flow(self, el, c):
        """Goes through a block. Words that stand between its blocks are paragraphs too."""
        self.named(el)
        role = f"{el.get('role', '')} {el.get('epub:type', '')} {el.get('{http://www.idpf.org/2007/ops}type', '')}".lower()
        look = self.looks.of(el)
        c = {**c, "sig": (c["sig"].split(" > ")[-2:] and " > ".join([*c["sig"].split(" > ")[-2:], f"{el.tag}.{el.get('class', '')}"])).strip(" >"), "marks": self.looks.marks(el, c["marks"], True)}
        if el.tag == "blockquote": c["quote"] += 1
        if re.search(r"footnote|endnote|rearnote", role) and "noteref" not in role: c["note"] = True
        if re.search(r"bibliography|biblioentry|doc-index", role): c["biblio"] = True
        if v := look.get("text-align"): c["align"] = v
        if el.tag == "center" or el.get("align") == "center": c["align"] = "center"
        elif el.get("align") == "right": c["align"] = "right"
        if el.tag in ("ul", "ol"): c["lists"] = [*c["lists"], [el, self.first(el), look.get("list-style-type") or look.get("list-style", "")]]
        if el.tag == "li" and c["lists"]:
            top = c["lists"][-1]
            try: top[1] = int(el.get("value", top[1]))
            except ValueError: pass
            c["item"] = {"mk": self.bullet(top, look), "used": False}
            top[1] += 1
        if el.tag == "hr": self.gap = True; return
        if el.tag == "table": self.table(el, c); return
        box = el if el.tag in ("li", "aside", "div", "section") else None
        chars, first = [], len(self.items)
        def close():
            nonlocal chars
            self.paragraph(el, chars, c, role); chars = []
        for ch, inside in self.children(el):
            if inside is not None:
                close(); self.flow(inside, c)
            else: chars += self.inline(ch, c["marks"], ())
        close()
        # The words of a note can be in several paragraphs of one box.
        if box is not None and len(self.items) - first < 60:
            for i in self.items[first:]: i.box = i.box or self.root.getpath(el)

    def children(self, el):
        """A block's text, and what's in it. Something inline that holds blocks is taken as a block."""
        if el.text: yield el.text, None
        for ch in el:
            if isinstance(ch.tag, str) and ch.tag not in SKIP and not self.hidden(ch):
                if ch.tag in BLOCKS or any(True for _ in ch.iter(*(BLOCKS - {"body"}))): yield None, ch
                else: yield ch, None
            if ch.tail: yield ch.tail, None

    def inline(self, el, marks, link):
        if isinstance(el, str): return [(re.sub(r"[ \t\r\n\f\xa0]+", " ", el).replace("\xad", ""), marks, link)]
        if not isinstance(el.tag, str) or el.tag in SKIP or self.hidden(el): return []
        ids = [i for i in (el.get("id"), el.get("name") if el.tag == "a" else None) if i]
        out = [(None, "id", i) for i in ids]
        if el.tag == "br": return [*out, ("\n", marks, link)]
        if el.tag == "math": return [*out, (equation(el), marks, link)]
        if el.tag in ("img", "image", "svg"): return [*out, (None, "pic", el)]
        inner = self.looks.marks(el, marks)
        if el.tag == "a" and el.get("href"): link = (el.get("href"), "noteref" in f"{el.get('role', '')} {el.get('epub:type', '')}")
        if el.text: out += self.inline(el.text, inner, link)
        for ch in el:
            out += self.inline(ch, inner, link)
            if ch.tail: out += self.inline(ch.tail, inner, link)
        return out

    def paragraph(self, el, got, c, role):
        pics = [x[2] for x in got if x[0] is None and x[1] == "pic"]
        self.pending += [x[2] for x in got if x[0] is None and x[1] == "id"]
        chars = tidy([x for x in got if x[0] is not None])
        if not chars and not pics:
            if el.tag == "p" and not len(self.items) == self.starts[self.name]: self.gap = True
            return
        path = self.root.getpath(el); look = self.looks.of(el)
        # Pictures go below the words, so one that has words after it moves.
        words_at = max((n for n, x in enumerate(got) if x[0] and x[0].strip()), default=-1)
        self.moved += sum(1 for n, x in enumerate(got) if x[0] is None and x[1] == "pic" and n < words_at)
        if chars:
            tag, row = el.tag, self.rows.get((self.n, path), {})
            i = self.add(Item("text", self.n, path, chars, sig=c["sig"], quote=c["quote"], into=max(0, len(c["lists"]) - 1), size=size(look.get("font-size"))))
            i.center, i.right = c["align"] == "center", c["align"] == "right"
            i.hang = look.get("text-indent", "").startswith("-") or bool(row.get("hanging_indent"))
            i.note = c["note"] or bool(row.get("semantic_note")); i.explicit = c["note"]
            i.said, i.cues = row.get("label"), f"{c['sig']} {role}".lower()
            if tag in HEADS or "heading" in role: i.kind, i.level = "heading", HEADS.get(tag, 7)
            elif tag in ("figcaption", "caption") or "caption" in role: i.kind = "caption"
            elif c["biblio"]: i.kind = "reference"
            elif i.said == "heading" and len(i.text) < 200: i.kind = "heading"
            elif i.note: i.kind = "note"
            elif c["lists"] and i.said != "hanging": i.kind = "list"
            elif i.said in ("attribution", "caption", "verse", "list") : i.kind = i.said
            elif i.said == "footnote": i.kind = "note"
            elif i.said == "hanging" or i.hang and not i.said: i.kind = "reference"
            elif c["quote"] or re.search(r"\b(block-?quote|quotation|extract|pullquote|epigraph)", i.cues): i.kind = "quote"
            if c["quote"] and i.kind == "body": i.kind = "quote"
            if c.get("item"):
                i.more = c["item"]["used"]; i.mk = None if i.more else c["item"]["mk"]; c["item"]["used"] = True
        for p in pics: self.picture(p, path)

    def picture(self, el, path):
        images = [el] if el.tag != "svg" else list(el.iter("{*}image", "image"))
        for im in images:
            src = im.get("src") or im.get("href") or im.get("xlink:href") or im.get("{http://www.w3.org/1999/xlink}href") or ""
            at = beside(self.name, src)
            self.add(Item("pic", self.n, path, src=at[0] if at and at[0] in self.names else None, alt=words(im.get("alt") or el.get("alt"))[:1000]))
        if el.tag == "svg" and not images: self.add(Item("pic", self.n, path, src=None, svg=ET.tostring(el), alt=words(el.get("aria-label"))))

    def first(self, el):
        try: return int(el.get("start", "1"))
        except ValueError: return 1

    def bullet(self, top, look):
        el, n, style = top; style = look.get("list-style-type") or style
        if "none" in style: return None
        kind = el.get("type") or ("a" if "lower-alpha" in style or "lower-latin" in style else "A" if "upper-alpha" in style or "upper-latin" in style else "i" if "lower-roman" in style else "I" if "upper-roman" in style else "1")
        if el.tag == "ul" or not 0 < n < 4000: return "•"
        if kind in "aA" and n <= 26: s = "abcdefghijklmnopqrstuvwxyz"[n - 1]
        elif kind in "iI": s = roman(n)
        else: s = str(n)
        return (s.upper() if kind in "AI" else s) + "."

    # -- tables

    def table(self, el, c):
        rows = [r for r in el.iter("tr") if next(a for a in r.iterancestors("table")) is el]
        cells = [[d for d in r if d.tag in ("td", "th")] for r in rows]
        wide = max((len(r) for r in cells), default=0)
        rich = any(d.find(".//table") is not None or d.find(".//img") is not None or d.find(".//svg") is not None or sum(1 for _ in d.iter("p", "li")) > 12 for r in cells for d in r)
        across = max((sum(self.span(d, "colspan") for d in r) for r in cells), default=0)
        if wide < 2 or rich or across > 60 or across * len(rows) > 50_000:
            # Only there to place things on the page.
            for x in el:
                if not isinstance(x.tag, str): continue
                if x.tag == "caption": self.flow(x, c)
                for r in ([x] if x.tag == "tr" else x.iter("tr") if x.tag != "caption" else ()):
                    if next(a for a in r.iterancestors("table")) is not el: continue
                    self.named(r)
                    for d in r:
                        if isinstance(d.tag, str): self.flow(d, {**c, "table": True})
            return
        for x in el.iter("caption"): self.flow(x, c)
        out, covers, heads, sides = [], {}, 0, Counter()
        for r, (tr, line) in enumerate(zip(rows, cells)):
            self.named(tr); row, k = [], 0
            for d in line:
                while (r, k) in covers: row.append([]); k += 1
                across, down = self.span(d, "colspan"), self.span(d, "rowspan")
                row.append(self.cell(d, c)); side = self.looks.of(d).get("text-align") or d.get("align") or ""
                if d.tag == "td" and side: sides[k, side[:1]] += 1
                for a in range(across):
                    for b in range(min(down, len(rows) - r)):
                        if a or b: covers[r + b, k + a] = True
                    if a: row.append([])
                k += across
            out.append(row)
            if heads == r and (all(d.tag == "th" for d in line) or tr.getparent().tag == "thead") and line: heads += 1
        # Rows with nothing in them only held the others apart.
        full = [n for n, r in enumerate(out) if any(t.strip() for c_ in r for t, _ in c_)]
        out, heads = [out[n] for n in full] or out[:1], sum(n < heads for n in full)
        wide = max(len(r) for r in out)
        for r in out: r += [[] for _ in range(wide - len(r))]
        lay = "".join("r" if sides[k, "r"] > len(out) / 3 else "c" if sides[k, "c"] > len(out) / 3 else "l" for k in range(wide))
        self.add(Item("table", self.n, self.root.getpath(el), rows=out, hd=heads if heads < len(out) else 0, lay=lay))

    def span(self, d, k):
        try: return min(40, max(1, int(d.get(k, "1"))))
        except ValueError: return 1

    def cell(self, d, c):
        out = []
        def walk(el, marks):
            nonlocal out
            self.named(el)
            for ch, inside in self.children(el):
                if inside is None: out += self.inline(ch, marks, ())
                else:
                    out.append(("\n", (), ())); walk(inside, self.looks.marks(inside, marks, True)); out.append(("\n", (), ()))
        walk(d, self.looks.marks(d, (), True))
        self.pending += [x[2] for x in out if x[0] is None and x[1] == "id"]
        return tidy([x for x in out if x[0] is not None], True)


def roman(n):
    out = ""
    for v, s in ((1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"), (90, "xc"), (50, "l"), (40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")):
        while n >= v: out += s; n -= v
    return out


def tidy(chars, one=False):
    """Words with their marks and link, with single spaces, and none beside a line's end."""
    out, end = [], "\n"        # end: the last character so far
    for t, m, l in chars:
        if t == "\n":
            while out and end == " ":
                out[-1][0] = out[-1][0][:-1]
                if not out[-1][0]: out.pop()
                end = out[-1][0][-1] if out else "\n"
            if not out or one and end == "\n": continue
        elif end in " \n": t = t.lstrip(" ")
        if not t: continue
        if out and out[-1][1][0] == m and out[-1][1][1] is l: out[-1][0] += t
        else: out.append([t, (m, l)])
        end = t[-1]
    while out and not (t := out[-1][0].rstrip(" \n")): out.pop()
    if out: out[-1][0] = t
    return [(t, x) for t, x in out]


def after(chars, n):
    """What's left without the first letters."""
    out = []
    for t, x in chars:
        if n < len(t): out.append((t[n:], x))
        n = max(0, n - len(t))
    return out


flat = lambda chars: [(t.replace("\n", " "), x) for t, x in chars]


# ---- putting the book together

KINDS = ("body", "heading", "subheading", "caption", "quote", "verse", "attribution", "list", "note", "reference")


class Maker:
    def __init__(self, z, out, rows, fixes, given=None):
        self.given = given or {}      # what it's called in a catalogue, and its cover there
        self.z, self.out, self.pages = z, Path(out), Pages(z, rows)
        self.items, self.terms, self.lost, self.figs = self.pages.items, {}, [], {}
        (self.out / "fig").mkdir(parents=True, exist_ok=True)
        if not any(i.what == "text" for i in self.items): raise Problem("empty")
        self.fixed, self.cut, self.joins = {}, set(), []
        for f in fixes:
            # Sections that aren't wanted, by the places of what's in them. Those hold as long as the EPUB is read the same.
            if "cut" in f:
                if f["of"] == len(self.items): self.cut.update(range(*f["cut"]))
            # And sections that are to be one page.
            elif "join" in f:
                if f["of"] == len(self.items): self.joins.append(f["join"])
            elif f["kind"] in KINDS: self.fixed[f["spine"], f["path"]] = f["kind"]
        for i in self.items:
            if i.what != "text": continue
            # Only guessed to be a note: it has to begin like one, or go on from one.
            if i.note and not i.explicit and i.said != "footnote" and not opens(i) and not (i.n and (j := self.items[i.n - 1]).what == "text" and j.note and j.page == i.page):
                i.note = False
                if i.kind == "note": i.kind = "quote" if i.quote else "body"
            self.settle(i)
        for i in self.items:
            if i.what != "text" or (i.page, i.path) in self.fixed: continue
            near = self.items[max(0, i.n - 3):i.n + 4]
            # A caption belongs to something, and who said a thing isn't a heading.
            if i.kind == "caption" and i.said == "caption" and not CAPTION.match(i.text) and all(j.what == "text" for j in near): i.kind = "quote" if i.quote else "body"
            elif i.kind == "heading" and re.match(r"[—–―]\s*\w", i.text) and i.n and self.items[i.n - 1].kind in ("quote", "verse", "attribution"): i.kind, i.level = "attribution", 9
        self.alike(); self.notes(); self.outline(); self.write()

    def alike(self):
        """Paragraphs that belong together are the same kind, whatever was said of each."""
        free = lambda i: i.what == "text" and (i.page, i.path) not in self.fixed and not i.note and i.mk is None
        groups, leads = {}, {}
        for i in self.items:
            if i.what != "text": continue
            groups.setdefault((i.page, i.sig), []).append(i)
            to = {beside(self.pages.spine[i.page], l[0]) for l, _, _ in links(i.chars)}
            if len(to) == 1 and all(l or not t.strip() for t, (_, l) in i.chars): leads.setdefault(i.page, []).append(i)
        # In a box for a poem, a line is a line.
        for i in self.items:
            if free(i) and i.kind in ("body", "reference", "caption", "quote") and POEM.search(i.cues) and len(i.text) < 200 and re.search(r"\w", i.text): i.kind, i.hang = "verse", False
        # A few of many that look the same were misjudged.
        for g in groups.values():
            g = [i for i in g if free(i) and i.kind in ("body", "reference")]; n = sum(i.kind == "reference" for i in g)
            if len(g) > 4 and n and (n <= .2 * len(g) or n >= .8 * len(g)):
                for i in g: i.kind = "reference" if n > len(g) / 2 else "body"
        # A page of links to the chapters is a list of them, not a page of headings.
        for page, g in leads.items():
            if len(g) > 4 and len(g) > .6 * sum(i.what == "text" and i.page == page for i in self.items):
                for i in g:
                    if free(i) and i.kind == "heading" and i.said == "heading" and i.level == 9: i.kind, i.head = "body", False

    def settle(self, i):
        i.was = i.kind
        if i.kind == "heading": i.head = i.level < 9 or i.size >= 1.2
        if to := self.fixed.get((i.page, i.path)):
            i.kind = to; i.note = to == "note"; i.hang = to == "reference" or i.hang and to == "note"; i.level = {"heading": 1, "subheading": 6}.get(to, 9)
            if to in ("body", "quote", "verse"): i.right = i.center = False
        elif i.kind == "body" and i.right and len(i.text) < 200: i.kind = "attribution"

    # -- notes

    def notes(self):
        """A number that leads to a note opens it. The note is still where the EPUB has it."""
        self.key, starts = {}, {}
        for n, i in enumerate(self.items):
            for chars in ([i.chars] if i.what == "text" else [c for r in i.rows for c in r] if i.what == "table" else []):
                for link, text, marks in links(chars):
                    at = beside(self.pages.spine[i.page], link[0])
                    to = self.pages.ids.get(at) if at and at[1] else None
                    if to is None or to == n: continue
                    t = self.items[to]
                    if t.what != "text" or t.kind in ("heading", "subheading") and not t.explicit or not (link[1] or TOKEN.match(text)): continue
                    back = any(self.pages.ids.get(beside(self.pages.spine[t.page], l[0]) or ()) == n for l, _, _ in links(t.chars))
                    # A note's own number leads back to the text, and mustn't be taken for a call. Those come after what they lead to.
                    if i.note and not t.note or i.kind == "note" and to < n: continue
                    # A page number in an index can lead to a note, and isn't its number.
                    if not link[1] and "sup" not in marks and not starts_with(t, text) and norm(t.mk) != norm(text): continue
                    if link[1] or t.note or t.kind in ("note", "reference") and back or back and to > n and ("sup" in marks or starts_with(t, text)):
                        starts.setdefault(to, words(text)); self.key[n, link[0]] = to
        for to, mark in starts.items():
            first, ps = self.items[to], []
            first.key = f"n{len(self.terms) + 1}"
            for i in self.items[to:to + 40]:
                if i is not first and (i.what != "text" or i.page != first.page or i.n in starts or i.kind in ("heading", "subheading")): break
                if i is not first and not (first.box and i.box == first.box and not self.shared(first.box, first.page, starts)) and not (i.note and not opens(i)): break
                ps.append(i); i.note = True
                if i.kind not in ("verse", "quote", "list") or i is first: i.kind = "note" if (i.page, i.path) not in self.fixed else i.kind
            chars = [c for k, p in enumerate(ps) for c in ([(" ", ((), ()))] if k else []) + p.chars]
            m = re.match(r"\s*[\[(]?(\d{1,4}|[*†‡§¶]{1,4})[\]).:]*\s*", said := "".join(c for c, _ in chars))
            if m and norm(m[1]) == norm(mark) and m.end() < len(said): chars = after(chars, m.end())
            self.terms[first.key] = {"term": mark.strip("[]() .") or "Note", "def": squash([(c, m[0]) for c, m in chars])}

    def shared(self, box, page, starts):
        """Whether a box holds several notes, and so isn't one note's own."""
        if not hasattr(self, "boxes"): self.boxes = Counter((self.items[s].page, self.items[s].box) for s in starts)
        return self.boxes[page, box] > 1

    # -- chapters

    def contents(self):
        """The EPUB's own table of contents, as [title, place, entries under it]."""
        p, found = self.pages, []
        def place(name, href):
            at = beside(name, href)
            if not at or at[0] not in p.starts: return None
            return p.ids.get(at, p.starts[at[0]]) if at[1] else p.starts[at[0]]
        def keep(list_, title, at, under):
            if at is None and not under: return
            if at is None: at = min(u[1] for u in under)
            list_.append([title[:300] or "Untitled", at, under])
        if p.nav and (t := html(self.z, p.nav)) is not None:
            def ol(el, deep=0):
                out = []
                for li in el.findall("li") if deep < 8 else ():
                    a = next((x for x in li if x.tag in ("a", "span")), None)
                    under = [e for o in li.findall("ol") for e in ol(o, deep + 1)]
                    keep(out, words("".join(a.itertext())) if a is not None else "", place(p.nav, a.get("href")) if a is not None and a.get("href") else None, under)
                return out
            navs = list(t.iter("nav")); nav = next((n for n in navs if "toc" in n.get("epub:type", "")), navs[0] if navs else None)
            if nav is not None and (o := nav.find(".//ol")) is not None: found = ol(o)
        if not found:
            spine = next(p.opf.iter("{*}spine"), None); ncx = p.manifest.get(spine.get("toc") if spine is not None else None, (None,))[0] or next((n for n, t in p.types.items() if "ncx" in t), None)
            if ncx in p.names:
                def points(el, deep=0):
                    out = []
                    for np in el.findall("{*}navPoint") if deep < 8 else ():
                        src = np.find("{*}content"); label = np.find("{*}navLabel")
                        keep(out, words("".join(label.itertext())) if label is not None else "", place(ncx, src.get("src")) if src is not None else None, points(np, deep + 1))
                    return out
                m = next(xml(self.z, ncx).iter("{*}navMap"), None)
                found = points(m) if m is not None else []
        return found

    def outline(self):
        """Chapters and sections, each with where it begins."""
        toc, plan = self.contents(), []        # [place, "chapter" or "section", title, part, deeper]
        def flat(entries, deep=0):
            for t, at, under in entries: plan.append([at, "section", t, None, deep > 0]); flat(under, deep + 1)
        def go(entries, part):
            for t, at, under in entries:
                apart = len({self.items[min(u[1], len(self.items) - 1)].page for u in under} | {self.items[min(at, len(self.items) - 1)].page}) > len(under) * .6
                holds = under and (PART.match(t) or not CHAPTER.match(t) and (any(u[2] for u in under) or len(under) > 1 and apart))
                if holds:
                    # What a part says before its first chapter is kept, unless it's only its name.
                    if under[0][1] > at and not self.only(at, under[0][1], t): plan.append([at, "chapter", t, t, False])
                    elif under[0][1] > at: under[0][1] = at
                    go(under, t)
                else: plan.append([at, "chapter", t, part, False]); flat(under)
        go(toc, None)
        if len([p for p in plan if p[1] == "chapter"]) < 2 and not any(p[1] == "section" for p in plan): plan = self.guessed() or plan
        # In the order of the book, whatever the order of its contents. Two entries for one place are one.
        plan.sort(key=lambda p: (p[0], p[1] != "chapter")); seen, out = set(), []
        for p in plan:
            if p[0] in seen or p[0] >= len(self.items): continue
            seen.add(p[0]); out.append(p)
        # A file of notes that the contents don't mention is a chapter of its own.
        for name, at in self.pages.starts.items():
            end = min((s for s in self.pages.starts.values() if s > at), default=len(self.items))
            here = [i for i in self.items[at:end] if i.what == "text"]
            if at not in seen and here and sum(i.note for i in here) > .7 * len(here) and not any(at < s < end for s in seen):
                seen.add(at); out.append([at, "chapter", "Notes", None, False])
        out.sort(key=lambda p: p[0])
        # A part that's only a name in the contents names the chapters after it.
        for k in range(len(out) - 2, -1, -1):
            at, what, t, part, _ = out[k]
            if what == "chapter" and not part and PART.match(t) and out[k + 1][1] == "chapter" and not out[k + 1][3] and self.only(at, out[k + 1][0], t):
                for p in out[k + 1:]:
                    if p[1] == "chapter" and (p[3] or PART.match(p[2]) or MATTER.match(p[2])): break
                    p[3] = t
                out[k + 1][0] = at; del out[k]
        # Where the contents stop at the names of whole novels, their chapters are found by their headings.
        for k in range(len(out) - 1, -1, -1):
            at, end = out[k][0], out[k + 1][0] if k + 1 < len(out) else len(self.items)
            if MATTER.match(out[k][2]): continue
            deep = out[k][1] == "section"; here, more = self.numbered(at, end, deep), self.divided(at, end, deep) if end - at > 40 else []
            out[k + 1:k + 1] = here if len(here) > len(more) else more
        if not out or out[0][0] > 0: out.insert(0, [0, "chapter", "Front matter" if out else self.meta("title") or "Book", None, False])
        if out[0][1] != "chapter": out[0][1] = "chapter"
        # The cover, the title page and the like are one chapter, not five.
        n = next((k for k, p in enumerate(out) if p[1] == "chapter" and (p[3] or not MATTER.match(p[2]))), 0)
        if sum(p[1] == "chapter" for p in out[:n]) > 1:
            for p in out[:n]: p[1], p[4] = "section", p[1] == "section"
            if out[0][2] == "Front matter": out[0][1] = "chapter"
            else: out.insert(0, [out[0][0], "chapter", "Front matter", None, False])
        self.plan = out

    def numbered(self, a, b, deep):
        """Where a chapter is a run of numbered pieces, such as aphorisms, each is a section."""
        heads = [i for i in self.items[a:b] if i.what == "text" and i.kind == "heading" and not i.note]
        first = next((k for k, i in enumerate(heads) if NUMBER.fullmatch(i.text.strip())), None)
        if first is None: return []
        level = heads[first].level; heads = heads[first:]
        if any(i.level < level for i in heads): return []
        heads = [i for i in heads if i.level == level]; here = [i for i in heads if NUMBER.fullmatch(i.text.strip())]
        said = [NUMBER.fullmatch(i.text.strip())[1].casefold() for i in here]
        for count in (lambda t: int(t) if t.isdigit() else None, lambda t: next((n for n in range(1, 400) if roman(n) == t), None)):
            ns = [count(t) for t in said]
            if len(ns) > 2 and None not in ns and len(here) > .8 * len(heads) and all(0 <= y - x < 4 for x, y in zip(ns, ns[1:])):
                return [[i.n, "section", self.name(i), None, deep] for i in here if i.n > a]
        return []

    def divided(self, a, b, deep):
        pages = {s for s in self.pages.starts.values() if a < s < b}
        heads = [i for i in self.items[a + 1:b] if i.what == "text" and i.kind == "heading" and not i.note]
        here = [i for i in heads if i.n in pages]
        if len(here) < 2:
            if b - a < 200: return []
            top = min((i.level for i in heads), default=9); here = [i for i in heads if i.level == top]
            if top == 9 and here: biggest = max(i.size for i in here); here = [i for i in here if i.size == biggest]
        if len(here) < 2 or len(here) > (b - a) / 6: return []
        return [[i.n, "section", self.name(i), None, deep] for i in here]

    def name(self, i):
        """A heading's words, without the number of a note."""
        return words("".join(t for t, (_, l) in i.chars if not (l and (i.n, l[0]) in self.key)))[:200] or "Untitled"

    def only(self, a, b, title):
        """Whether there's nothing here but the title."""
        got = self.items[a:b]
        return all(i.what == "text" for i in got) and norm("".join(i.text for i in got)) in norm(title) + norm(title)

    def guessed(self):
        """With no contents to go by, headings of the highest level there is more than one of."""
        heads = [(n, i) for n, i in enumerate(self.items) if i.what == "text" and i.kind == "heading"]
        for level in range(1, 10):
            here = [(n, i) for n, i in heads if i.level == level]
            if len(here) > 1 and (level < 9 or len(self.pages.starts) > 1 and (here := [(n, i) for n, i in here if n in self.pages.starts.values()])):
                return [[n, "chapter", self.name(i), None, False] for n, i in here]
        return []

    # -- blocks

    def join(self):
        """Which entries of the plan go on in the page before them, and what a page that was joined is called."""
        within, called, spans = set(), {}, []
        for a, b in sorted(self.joins):
            if spans and a < spans[-1][1]: spans[-1][1] = max(b, spans[-1][1])
            else: spans.append([a, b])
        plan, ends = self.plan, [p[0] for p in self.plan[1:]] + [len(self.items)]
        live = lambda k: plan[k][0] < ends[k] and not self.cut.issuperset(range(plan[k][0], ends[k]))
        for a, b in spans:
            inside = [k for k, p in enumerate(plan) if a <= p[0] < b]
            if not any(live(k) for k in inside): continue
            top = next(k for k in range(inside[0], -1, -1) if plan[k][1] == "chapter")
            all_ = [k for k in range(top, next((k for k in range(top + 1, len(plan)) if plan[k][1] == "chapter"), len(plan))) if live(k)]
            if set(all_) <= set(inside):
                # A whole chapter keeps its name, and those of its sections stay in the text.
                lead = top if top in inside else inside[0]
                if lead != top: called[lead] = plan[top][2]
            else:
                bare = lambda k: self.title(plan[k][2], self.items[plan[k][0]:ends[k]], plan[k][3])[1] == ends[k] - plan[k][0]
                lead = next((k for k in inside if live(k) and not (k == top and bare(k))), inside[0])
                first, last = (plan[k][2].strip("[](). ") for k in (lead, [k for k in inside if live(k)][-1]))
                if first != last and NUMBER.fullmatch(first) and NUMBER.fullmatch(last): called[lead] = f"{first}–{last}"
            within.update(k for k in inside if k > lead)
        return within, called

    def write(self):
        chapters, self.where, self.source, self.dest, self.parts, counts = [], {}, {}, [], {}, Counter()
        self.styles = Counter(i.sig for i in self.items if i.what == "text")
        within, called = self.join()
        for k, (at, what, title, part, deep) in enumerate(self.plan):
            to = k + 1
            while k not in within and to in within: to += 1
            end = self.plan[to][0] if to < len(self.plan) else len(self.items)
            got = self.items[at:end]; title, skip = (called[k], 0) if k in called else self.title(title, got, part)
            if what == "chapter": chapters.append({"id": f"c{len(chapters) + 1}", "label": "", "title": title, "part": part, "epigraph": None, "sections": []})
            c = chapters[-1]
            # What's left keeps its address when a section before it goes.
            only = len(got) == skip and k + 1 < len(self.plan) and self.plan[k + 1][1] == "section"
            if k in within or at < end and self.cut.issuperset(range(at, end)):
                counts[c["id"]] += not only
                if k not in within:
                    for i in got: self.leave(i)
                continue
            # A chapter that opens with its first section, or an entry for a place with nothing in it.
            if only:
                if what == "section": self.plan[k + 1][2] = f"{title}: {self.plan[k + 1][2]}"
                self.dest += [i.text for i in got]
                nxt = f"{c['id']}.{counts[c['id']] + 1}"
                for n in range(at, end): self.where[n] = nxt
                self.titled(nxt, got); self.parts.setdefault(nxt, [at, end])
                continue
            counts[c["id"]] += 1
            s = {"id": f"{c['id']}.{counts[c['id']]}", "title": title, "page": 1, "blocks": [], **({"sub": 1} if deep else {}), **({"extra": 1} if MATTER.match(title) or MATTER.match(c["title"]) else {})}
            c["sections"].append(s); self.parts[s["id"]] = [self.parts.get(s["id"], [at])[0], end]
            for n in range(at, at + skip): self.where[n] = s["id"]
            self.titled(s["id"], got[:skip])
            self.dest += [i.text for i in got[:skip]]
            self.fill(s, at + skip, end)
            if s.get("extra") and len(s["blocks"]) > 300 and re.match("list of|illustrations|front", title, re.I): del s["extra"]
        chapters = [c for c in chapters if c["sections"]]
        if not chapters: raise Problem("empty")
        for c in chapters:
            if not any(s["blocks"] for s in c["sections"]): c["sections"][0]["blocks"].append({"t": "p", "id": f"{c['sections'][0]['id']}.1", "page": 1, "mid": 1, "r": [["—", ""]]})
        for c in chapters:
            for s in c["sections"]:
                for b in s["blocks"]:
                    if "r" in b: b["r"] = self.linked(b["r"])
                    elif b["t"] == "table": b["rows"] = [[self.linked(x) for x in row] for row in b["rows"]]
        # "Part One: The Free Spirit" is a label and a title.
        for c in chapters:
            if (m := LABEL.fullmatch(c["title"])) and c["title"] != c["part"] and not any(o["part"] == c["title"] for o in chapters):
                for s in c["sections"]:
                    if s["title"] == c["title"]: s["title"] = m[2]
                c["label"], c["title"] = " ".join(w if w.isdigit() or re.fullmatch("[IVXLC]+", w) else w.capitalize() for w in m[1].split()), m[2]
        start = next((c for c in chapters if not all(s.get("extra") for s in c["sections"]) and not (c["title"] == "Front matter")), chapters[0])["sections"][0]["id"]
        book = {"id": "book", "title": self.given.get("title") or self.meta("title") or "Untitled", "author": self.given.get("author") or self.authors(), "edition": self.edition(), "pageOffset": 0, "linked": True,
                "answers": {}, "answersIntro": [], **({"terms": self.terms} if self.terms else {}), "chapters": chapters, "start": start}
        cover = self.cover(book)
        (self.out / "book.json").write_text(json.dumps(book, ensure_ascii=False, separators=(",", ":")))
        (self.out / "source.json").write_text(json.dumps({"blocks": self.source, "text": self.compare(), "pictures": self.lost, "look": self.look(book), "parts": self.parts, "items": len(self.items), "unread": self.pages.unread, "moved": self.pages.moved, "cover": cover, "language": self.meta("language")}, ensure_ascii=False, separators=(",", ":")))

    def leave(self, i):
        """What was removed on purpose isn't missing."""
        if i.what == "text": self.dest.append(i.text)
        elif i.what == "table": self.dest += ["".join(ch for ch, _ in c) for r in i.rows for c in r]

    def titled(self, section, heads):
        """Where a section's title came from. It isn't a block, but it can be taken for one by mistake."""
        heads = [i for i in heads if i.what == "text"]
        if not heads: return
        i, old = heads[-1], self.source.get(section, {"at": []})
        self.source[section] = {"at": old["at"] + [[j.page, j.path] for j in heads], "kind": i.kind, "was": i.was, "said": i.said, "sig": i.sig}

    def title(self, title, got, part):
        """The headings that only say the title again are left to the title."""
        skip, said, best = 0, "", (0, title)
        # The name of its part is over it already.
        while part and skip < min(3, len(got)) and (i := got[skip]).what == "text" and i.kind == "heading" and norm(i.text) and norm(i.text) in norm(part) and norm(i.text) not in norm(title) and not links(i.chars): skip += 1; best = (skip, title)
        for i in got[skip:skip + 4]:
            if i.what != "text" or i.kind not in ("heading", "subheading") or i.note or any((i.n, l[0]) in self.key for l, _, _ in links(i.chars)): break
            skip += 1; said = words(said + " " + i.text)
            if (m := re.fullmatch(r"(?:chapter|ምዕራፍ) (\w+)", said, re.I)) and re.match(rf"{m[1]}\b", title, re.I): said = m[1]
            if norm(said) == norm(title): best = (skip, title); break
            if norm(said) in norm(title): best = (skip, title); continue
            if norm(title) and norm(said).endswith(norm(title)) and len(said) < 150:
                rest = words(said[:len(said) - len(title)]) if said.casefold().endswith(title.casefold()) else ""
                best = (skip, f"{rest.capitalize() if rest.isupper() else rest.rstrip('.:')}{': ' if re.search('[a-z]', rest, re.I) else '. '}{title}" if rest else title); break
            break
        return best[1][:300], best[0]

    def fill(self, s, a, b):
        levels = sorted({i.level for i in self.items[a:b] if i.what == "text" and i.kind in ("heading", "subheading")})
        n = a
        def put(t, n0, n1, **more):
            b = {"t": t, "id": f"{s['id']}.{len(s['blocks']) + 1}", "page": 1, **more}; s["blocks"].append(b)
            for k in range(n0, n1): self.where[k] = f"{s['id']}/{b['id']}"
            return b
        while n < b:
            i, to = self.items[n], n + 1
            if n in self.cut: self.leave(i); n = to; continue
            if i.what == "pic":
                if fig := self.figure(i): put("fig", n, to, **fig)
                else: self.where[n] = s["id"]
                n = to; continue
            if i.what == "table":
                put("table", n, to, rows=[[self.runs(c, n) for c in r] for r in i.rows], lay=i.lay, **({"hd": i.hd} if i.hd else {}))
                self.dest += ["".join(ch for ch, _ in c) for r in i.rows for c in r]; n = to; continue
            text, chars, more, t = i.text, i.chars, {}, "p"
            self.dest.append(text)
            kind = i.kind
            if kind in ("heading", "subheading"):
                t = "h2" if kind == "heading" and i.level == levels[0] else "h3"; chars = flat(chars)
            elif kind == "caption": t = "cap"; chars = flat(chars)
            elif kind == "attribution": t = "attrib"
            elif kind == "verse":
                # A poem with a paragraph to a line is one block, and a stanza of its own begins where its box does.
                while to < b and to not in self.cut and "\n" not in text and (j := self.items[to]).what == "text" and j.kind == "verse" and "\n" not in j.text and j.box == i.box and j.page == i.page and j.path.rpartition("/")[0] == i.path.rpartition("/")[0] and not j.gap and not j.key and bool(j.note) == bool(i.note) and to - n < 200:
                    chars = [*chars, ("\n", ((), ())), *j.chars]; self.dest.append(j.text); to += 1
                more["verse"] = 1
            if kind == "quote" or i.quote and kind in ("verse", "body", "attribution"): more["in"] = 1
            if kind == "list":
                mk, m = i.mk, MARK.match(text)
                if not mk and m and not i.more: mk = m[1]; chars = after(chars, m.end())
                elif mk and m and m.end() < len(text) and (norm(m[1]) == norm(mk) or m[1] in "•▪◦‣●"): chars = after(chars, m.end())
                if mk: more["mk"] = {"-": "–", "—": "–", "▪": "•", "●": "•", "·": "•"}.get(mk, mk)
                elif i.more: more["ln"] = 1
                if i.into or i.quote: more["in"] = i.into + i.quote
            if i.note or kind == "note":
                more["fn"] = 1
                if i.mk and not i.more and not opens(i) and i.mk != "•": more["mk"] = i.mk
            if (kind == "reference" or i.hang and kind == "note") and not more.get("mk"): more["hang"] = 1
            if i.center and kind == "body" and len(text) < 120: more["mid"] = 1
            if i.gap and t == "p" and kind in ("body", "verse", "quote"): more["gap"] = 1
            if t == "p" and "\n" in "".join(c for c, _ in chars):
                if (i.page, i.path) in self.fixed and kind != "verse": chars = flat(chars)
                else: more["verse"] = 1
            b_ = put(t, n, to, r=self.runs(chars, n), **more)
            self.source[b_["id"]] = {"at": [[j.page, j.path] for j in self.items[n:to]], "kind": kind, "was": i.was, "said": i.said, "sig": i.sig}
            n = to

    def runs(self, chars, n):
        """Characters and their marks as runs. Links are still as the EPUB wrote them."""
        out, own = [], self.pages.spine[self.items[n].page]
        for ch, (marks, link) in chars:
            m = list(marks)
            if link:
                if (n, link[0]) in self.key: m = [x for x in m if x != "sup"] + ["sup", f"term:{self.items[self.key[n, link[0]]].key}"]
                elif re.match(r"https?://", link[0], re.I):
                    url = "".join(c if 33 <= ord(c) < 127 and c not in "\"'<>`\\" else "".join(f"%{b:02X}" for b in c.encode()) for c in link[0].strip())
                    if len(url) < 2000 and not re.search(r"(math|go|file|term|to|pic|out):", url[6:]): m.append(f"out:{url}")
                elif at := beside(own, link[0]):
                    to = self.pages.ids.get(at) if at[1] else self.pages.starts.get(at[0])
                    if to is not None: m.append(f"@{to}")
            out.append((ch, tuple(m)))
        return squash(out)

    def linked(self, runs):
        """Now that everything has its place, links lead there."""
        out = []
        for text, marks in runs:
            new = []
            for m in marks.split():
                if m[0] != "@": new.append(m)
                elif to := self.where.get(int(m[1:])): new.append(f"to:{to}")
            if out and out[-1][1] == " ".join(new): out[-1][0] += text
            else: out.append([text, " ".join(new)])
        return out

    # -- pictures

    def figure(self, i):
        key = i.src or hashlib.sha256(getattr(i, "svg", b"")).hexdigest()
        if key not in self.figs: self.figs[key] = self.draw(i)
        if not (f := self.figs[key]):
            name = posixpath.basename(i.src or "") or "?"
            if all(l["name"] != name for l in self.lost): self.lost.append({"name": name, "alt": i.alt})
            return None
        name, w, h, photo = f; wide = min(w, 640)
        return {"src": name, "w": round(wide / 1.62, 1), "h": round(wide * h / w / 1.62, 1), "alt": i.alt, "ex": False, **({"photo": 1} if photo else {})}

    def draw(self, i):
        n = len(self.figs) + 1
        try:
            data = getattr(i, "svg", None) or (self.z.read(i.src) if i.src else None)
            if not data: return None
            if hasattr(i, "svg") or i.src.lower().endswith(".svg"):
                root = ET.fromstring(data, ET.XMLParser(resolve_entities=False, no_network=True, recover=True, huge_tree=False))
                if len(data) > 5 * MB or root is None: return None
                box = [float(x) for x in re.findall(r"[\d.]+", root.get("viewBox") or root.get("viewbox") or "")]
                w, h = (box[2], box[3]) if len(box) == 4 else (size(root.get("width")) * 16, size(root.get("height")) * 16)
                for e in list(root.iter()):
                    if not isinstance(e.tag, str) or ET.QName(e).localname.lower() in ("script", "foreignobject"): e.getparent() is not None and e.getparent().remove(e); continue
                    for k in list(e.attrib):
                        if ET.QName(k).localname.lower().startswith("on") or "href" in k and not e.get(k, "").startswith(("#", "data:image/")): del e.attrib[k]
                if not w or not h: return None
                body = ET.tostring(root)
                if b"http://www.w3.org/2000/svg" not in body: body = body.replace(b"<svg", b'<svg xmlns="http://www.w3.org/2000/svg"', 1)
                (self.out / "fig" / f"p{n}.svg").write_bytes(body); return f"p{n}.svg", w, h, False
            im = Image.open(io.BytesIO(data)); w, h = im.size
            if w * h > PICTURE or w < 3 or h < 3: return None
            kind = im.format; im.load()
            small = im.convert("RGBA").resize((32, 32)); white = Image.new("RGBA", small.size, "white"); white.alpha_composite(small)
            px = white.convert("RGB").tobytes(); each = [px[k:k + 3] for k in range(0, len(px), 3)]; photo = sum(max(p) - min(p) for p in each) / len(each) > 12 or sum(px) / len(px) < 170
            if kind in ("JPEG", "PNG", "GIF") and im.mode != "CMYK" and w <= 2400: name = f"p{n}.{ {'JPEG': 'jpg'}.get(kind, kind.lower()) }"; (self.out / "fig" / name).write_bytes(data)
            else:
                im = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB"); im.thumbnail((2400, 2400)); name = f"p{n}.png"; im.save(self.out / "fig" / name)
            return name, w, h, photo
        except Exception: return None      # a picture that can't be read is named in the preview

    def cover(self, book):
        p, ids = self.pages, p_ids(self.pages)
        first = next((i.src for i in self.items[:3] if i.what == "pic" and i.src), None)
        for name in [self.given.get("cover") and Path(self.given["cover"]), *ids, first]:
            if not name or isinstance(name, str) and name not in p.names: continue
            try: im = Image.open(name if isinstance(name, Path) else io.BytesIO(self.z.read(name))); im.load()
            except Exception: continue
            im = im.convert("RGB"); im.thumbnail((900, 1400)); im.save(self.out / "fig/cover.png"); return "own"
        look = covers.usual(book["title"]); covers.draw(look, book["title"], book["author"]).save(self.out / "fig/cover.png"); return look

    # -- what it says about itself

    def meta(self, k): return words(next((m.text for m in self.pages.opf.iter("{*}" + k) if m.text and isinstance(m.tag, str)), ""))[:300]

    def authors(self):
        opf, roles = self.pages.opf, {}
        for m in opf.iter("{*}meta"):
            if m.get("property") == "role": roles[m.get("refines", "")[1:]] = words(m.text)
        made = [(words(c.text), roles.get(c.get("id"), c.get("{http://www.idpf.org/2007/opf}role") or "aut")) for c in opf.iter("{*}creator") if words(c.text)]
        names = list(dict.fromkeys(n for n, r in made if r == "aut")) or [n for n, _ in made]
        # "Last, First, Last, First" in one line.
        if len(names) == 1 and len(ps := names[0].split(", ")) > 3 and not len(ps) % 2 and all(len(x.split()) == 1 for x in ps): names = [f"{a}, {b}" for a, b in zip(ps[::2], ps[1::2])]
        names = [f"{m[2]} {m[1]}" if (m := re.fullmatch(r"([^,&;]+), ([^,&;]+)", n)) else n for n in names]
        return (names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}" if names else "")[:300]

    def edition(self):
        year = re.match(r"\d{4}", next((words(d.text) for d in self.pages.opf.iter("{*}date") if d.text and "modif" not in str(d.attrib)), ""))
        return ", ".join(x for x in (self.meta("publisher"), year and year[0] != "0101" and year[0]) if x)

    # -- checks

    def compare(self):
        """Whether every word is still there, and in its order."""
        want, have = letters("".join(self.pages.said)).replace("\xa0", ""), letters("".join(self.dest))
        if want == have: return {"same": True, "missing": 0, "added": 0}
        a, b = (Counter(re.findall(r"\w+", " ".join(x))) for x in (self.pages.said, self.dest)); gone, more = a - b, b - a
        return {"same": False, "missing": sum(gone.values()), "added": sum(more.values()), "words": [w for w, _ in gone.most_common(12)]}

    def look(self, book):
        """The first of each thing that's easy to get wrong."""
        out, tests = [], {"note": lambda b, k: "r" in b and any("term:" in m for _, m in b["r"]), "table": lambda b, k: b["t"] == "table", "picture": lambda b, k: b["t"] == "cap", "list": lambda b, k: "mk" in b and not b.get("fn"),
                          "verse": lambda b, k: k == "verse", "quote": lambda b, k: k == "quote"}
        for c in book["chapters"]:
            for s in c["sections"]:
                if s.get("extra"): continue
                for b in s["blocks"]:
                    kind = self.source.get(b["id"], {}).get("kind")
                    for name in [n for n, t in tests.items() if t(b, kind)]: del tests[name]; out.append([name, f"{s['id']}/{b['id']}"])
        return out


def p_ids(p):
    """Where an EPUB may say what its cover is."""
    named = [m.get("content") for m in p.opf.iter("{*}meta") if m.get("name") == "cover"]
    return [n for n, i in p.manifest.values() if "cover-image" in i.get("properties", "")] + [p.manifest[x][0] for x in named if x in p.manifest] + [n for n in p.types if p.types[n].startswith("image/") and "cover" in posixpath.basename(n).lower()]


def links(chars):
    """Each link of a paragraph once: where it leads, its words, and its marks."""
    out = []
    for ch, (marks, link) in chars:
        if link and out and out[-1][0] is link: out[-1][1] += ch; out[-1][2].update(marks)
        elif link: out.append([link, ch, set(marks)])
    return out


def starts_with(i, text): return bool(norm(text) and norm(i.text).startswith(norm(text)) or text.strip() and i.text.lstrip("[( ").startswith(text.strip("[]() ")))
def opens(i): return bool(re.match(r"\s*[\[(]?(\d{1,4}\b|[*†‡§¶])", i.text))


def squash(chars):
    out = []
    for ch, m in chars:
        k = " ".join(m)
        if out and out[-1][1] == k: out[-1][0] += ch
        else: out.append([ch, k])
    return out


def main(what, path, *rest):
    try:
        z = check(path)
        if what == "make":
            out, rows, fixes, given = (*rest, None, None, None)[:4]; known = {}
            if rows:
                for line in open(rows): r = json.loads(line); known[r["spine"], r["path"]] = {k: sys.intern(v) if isinstance(v, str) else v for k in ("label", "semantic_note", "hanging_indent") if (v := r.get(k))}
            Maker(z, out, known, json.loads(Path(fixes).read_text()) if fixes else [], json.loads(Path(given).read_text()) if given else None)
        print(json.dumps({"ok": True}))
    except Problem as e: print(json.dumps({"problem": str(e)}))


if __name__ == "__main__": main(*sys.argv[1:])
