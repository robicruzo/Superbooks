"""Natsume Sōseki's Botchan (Penguin Classics, tr. J. Cohn), Daniel Keyes's Flowers for Algernon, Tolstoy's The Death of Ivan
Ilyich and Other Stories (Penguin Classics) and The Portable Edgar Allan Poe (ed. J. Gerald Kennedy), each from its EPUB.

A note opens where its number stands, and is listed at the end of its section.
"""
import re, zipfile
from html.parser import HTMLParser
from pathlib import Path
import pymupdf
from common import squash
from import_dostoyevsky import text_of, trim
from import_ideas import bare, strip, swap
from import_novels import Novel, plain
from orwell_capitals import titled
from orwell_covers import font

VOID = {"br", "img", "image", "link", "meta", "hr", "col"}
BLOCKS = {"p", "div", "blockquote", "h1", "h2", "h3", "h4", "h5"}


class Reader(HTMLParser):
    """One file as blocks, whether they are paragraphs or nested divs. A link is kept as a mark: "@id". An empty line is a "gap"."""
    MARKS = {"em": "i", "i": "i", "strong": "b", "b": "b", "sup": "sup", "sub": "sub"}
    def __init__(self, inset): super().__init__(); self.out, self.stack, self.ids, self.inset = [], [], [], inset

    def open(self, tag, k): self.out.append({"tag": tag, "k": k, "c": [], "ids": self.ids, "in": any(self.inset(t, x) for t, x, _ in self.stack)}); self.ids = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs); k = a.get("class", "")
        if tag == "br" and self.out: self.out[-1]["c"].append(("\n", ()))
        if tag == "img": self.out.append({"tag": "img", "k": k, "src": a["src"], "ids": []}); self.again()
        if tag in VOID: return
        mark = "@" + a["href"].partition("#")[2] if tag == "a" and "#" in a.get("href", "") else self.MARKS.get(tag)
        marks = [mark, *(("i" if "italic" in k.split() else None, "b" if "bold" in k.split() else None, "s" if "sgc-1" in k.split() else None) if tag == "span" else ())]
        self.stack.append((tag, k, [m for m in marks if m]))
        if tag in BLOCKS: self.open(tag, k)
        if a.get("id"): (self.out[-1]["ids"] if self.out else self.ids).append(a["id"])

    def again(self):
        """What follows a block inside another belongs to the outer one."""
        if (up := next(((t, k) for t, k, _ in reversed(self.stack) if t in BLOCKS), None)): self.open(*up)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID: self.handle_endtag(tag)

    def handle_endtag(self, tag):
        while self.stack and self.stack.pop()[0] != tag: pass
        if tag in BLOCKS: self.again()

    def handle_data(self, data):
        if not self.out: return
        marks = tuple(dict.fromkeys(m for *_, ms in self.stack for m in ms))
        self.out[-1]["c"] += [(ch, marks) for ch in re.sub(r"[ \t\r\n\xa0]+", " ", data)]


class Stories(Novel):
    """What the four share."""
    inset = staticmethod(lambda tag, k: tag == "blockquote" or k in ("atx1", "afmtx1", "StanzaWrap"))

    def tidy(self, chars): return chars

    def read(self, name):
        t = self.z.read(name).decode(); t = re.sub(r"\s+", " ", t[t.find("<body"):])
        for a, b in self.mend:
            if a in t: self.mended.add(a); t = t.replace(a, b)
        r = Reader(self.inset); r.feed(t); r.close(); out = []
        for p in r.out:
            if p["tag"] == "img": out.append(p); continue
            if not text_of(p["c"]).strip():
                if "\n" in text_of(p["c"]): out.append({"tag": "gap", "k": "", "c": [], "ids": []})
                continue
            p["c"] = self.tidy(trim(p["c"])); out.append(p)
        return out

    def alone(self, title, part=None, extra=1): self.chapter(title, part); self.section(title, **({"extra": 1} if extra else {}))

    def here(self): return self.chapters[-1]["sections"][-1]["blocks"]

    def para(self, p, gap=False, **more):
        """A paragraph, or a passage set off from the text. A break counts only between two paragraphs of the text."""
        last = self.here()[-1] if self.here() else None; inside = {"in": 1} if p["in"] else {}
        if gap and last and last["t"] == "p" and not (inside or more or last.get("in") or last.get("eq") or last.get("verse")): more["gap"] = 1
        self.put("p", p["c"], **({"verse": 1} if "\n" in text_of(p["c"]) else {}), **inside, **more)


class Botchan(Stories):
    id, title, author, cover = "soseki-botchan", "Botchan", "Natsume Sōseki", "OEBPS/Images/image00134.jpeg"
    edition = "First published in 1906. Translated by J. Cohn. Penguin Classics, 2012"; opens = "Chapter 1"
    mend = (("neighborhood of &#333;mori", "neighborhood of &#332;mori"),)

    def build(self):
        for i in range(3, 16):
            ps = self.read(f"OEBPS/Text/part{i:04}.xhtml"); verse = []
            if i == 3: self.alone("About the Author and the Translator"); ps = ps[2:]
            elif i == 4: self.alone("Introduction"); ps = ps[1:]
            else: self.alone(f"Chapter {i - 4}", extra=0); assert text_of(ps.pop(0)["c"]) == str(i - 4)
            for p, after in zip(ps, [*ps[1:], None]):
                if p["k"] == "EB18EpigraphSource": self.put("attrib", p["c"])
                elif p["k"] == "poemInlineindent":
                    verse += [("\n", ()), *p["c"]] if verse else p["c"]
                    if not after or after["k"] != p["k"]: self.para({"c": verse, "in": 1})
                else: self.para(p, p["k"] == "EB01BodyTextLineSpace")


class Algernon(Stories):
    id, title, author, cover = "keyes-algernon", "Flowers for Algernon", "Daniel Keyes", "OEBPS/Images/cover.jpeg"
    edition = "First published in 1966. Mariner Books"; opens = "Progris riport 1 martch 3"
    # Words the scan left divided at the ends of lines. The rest of the spelling is Charlie's.
    mend = (("re-membir", "remembir"), ("Beek-man", "Beekman"), ("evry-thing", "evrything"), ("bee-ing", "beeing"), ("hap-pins", "happins"), ("hap-pining", "happining"), ("occasion-ally", "occasionally"),
            ("Wel-berg", "Welberg"), ("Went-worth", "Wentworth"), ("fer-got", "fergot"), ("ri-ports", "riports"), ('exten</span> <span class="italic">sion', "extension"))

    def build(self):
        for i in (0, *range(3, 20)):
            ps = self.read(f"OEBPS/Text/Flowers_For_Algernon_split_{i:03}.html"); gap = False
            if i == 0:
                self.alone("Dedication"); ps = [p for p in ps if p["tag"] != "gap"][2:]
                for p in ps: self.put("attrib", p["c"][1:]) if text_of(p["c"])[0] == "—" else self.para(p)
                continue
            head = text_of(ps.pop(0)["c"]).replace("\n", " ")
            self.alone(re.sub(r"^(Progress Report \d+) (?=\w)", r"\1, ", titled(head)) if head.isupper() else head, extra=0)
            for p in ps:
                if p["tag"] == "gap" or text_of(p["c"]) == "***": gap = True; continue
                self.para(p, gap); gap = False


class Penguin(Stories):
    """Penguin USA's EPUBs, which are made of divs."""
    prefix = ""; ROMAN = {"I": "1"}

    def file(self, name, end="html"): return self.read(f"OEBPS/{self.prefix}_{name}.{end}")

    def tidy(self, chars):
        chars = [(self.ROMAN.get(c, c), tuple(m for m in ms if m not in ("i", "b"))) if any(m[0] == "@" for m in ms) else (c, ms) for c, ms in chars]
        return swap(chars, r" +(?=[,;:!?.](?:\s|$|[”’]))(?<!\.\. )", "")

    def endnotes(self, ps):
        """Notes begin with a number that links back."""
        for p in ps:
            if p["k"] != "end": continue
            n = next(i for i, (c, ms) in enumerate(p["c"]) if not any(m.startswith("@Ref") for m in ms)); mark = text_of(p["c"][:n]).strip()
            self.note([i for i in p["ids"] if i.startswith("en")], mark, [trim(bare(p["c"][n:]))])


class Ivan(Penguin):
    id, title, author, cover, folder = "tolstoy-ivan", "The Death of Ivan Ilyich and Other Stories", "Leo Tolstoy", None, "Russian Literature"
    edition = "First published between 1853 and 1911. Translated by Anthony Briggs, David McDuff and Ronald Wilks. Penguin Classics, 2008"
    prefix = "tols_9781101160602_oeb"; opens = "The Raid: A Volunteer’s Story"
    mend = (('small stream</div> <div class="tx1">- the halfway', "small stream — the halfway"), ("Where’s ithurt", "Where’s it hurt"), ("ilfaut", "il faut"), ("a tradesmari", "a tradesman"),
            ("No-thing.", "Nothing."), ("was afriad", "was afraid"), ("asked for rurn", "asked for rum"), ("muzbik", "muzhik"), ("protested.‘", "protested. ‘"), ("Friday at I p.m.", "Friday at 1 p.m."),
            ("1978to", "1978 to"), ("<i>War and</i> Peace", "<i>War and Peace</i>"), ("My <i>Childhood,My Apprenticeship</i>", "<i>My Childhood</i>, <i>My Apprenticeship</i>"), ("Sources to</i> 1978", "Sources to 1978</i>"),
            ("A Hero <i>of", "<i>A Hero of"), ("Works on A <i>", "Works on <i>A "), ("Must We</i> Do?", "Must We Do?</i>"), ("Leo Tolstoy: <i>An", "<i>Leo Tolstoy: An"), ("Tolstoy: <i>A Coll", "<i>Tolstoy: A Coll"),
            ("in I vol.", "in 1 vol."), ("Virgin, I October", "Virgin, 1 October"), ("183os", "1830s"), ("His ’Glauber", "His ‘Glauber"), ("Scbarmer", "Scharmer"), ("plus c‘est", "plus c’est"), ("in May, ’Seva", "in May’, ‘Seva"),
            ("Turgenev’s Smoke Visits", "Turgenev’s <i>Smoke</i>. Visits"), ("<i>a la Capoul", "<i>à la Capoul"), ("1880</i>(", "1880</i> ("), ("Tolstoy, Slavica Bergensia</i> 4(", "Tolstoy</i>, Slavica Bergensia 4 ("),
            ("-whereupon", "- whereupon"), ("coeur,</i>his", "coeur,</i> his"), ("began, ’ —", "began, ‘ —"), ("</a> . <i>Cons", "</a> <i>Cons"), ("in duel Death", "in duel. Death"), ("in July, <i>[", "in July. <i>["),
            ("Hall, 1986). Wilson,", 'Hall, 1986).</div> <div class="fmtx1">Wilson,'))

    def tidy(self, chars):
        """A dash is a short one between spaces, as Penguin prints it. The scan has three kinds."""
        chars = super().tidy(chars)
        chars = swap(chars, r"\b([NKB]) — ?(?=s\b|[.,;:])", r"\1—"); chars = swap(chars, r"\b([NKB]) — (?=\w)", r"\1— ")
        chars = swap(chars, r"(?<=\d) ?[—-] ?(?=\d)", "–")
        return swap(chars, r"(?<=\S)(?<!\b[NKB]) [—-](?= )", " –")

    def build(self):
        self.endnotes(self.file("nts_r1", "xhtml"))
        self.alone("About the Author, the Editor and the Translators"); self.front("fm1_r1")
        intro = self.file("itr_r1", "xhtml"); self.endnotes(intro)
        self.chapter("Introduction"); self.front("itr_r1", extra=True)
        self.alone("Chronology"); self.front("fm2_r1")
        self.alone("Further Reading"); self.front("fm3_r1", hang=1)
        for i in range(1, 8):
            ps = self.file(f"c{i:02}_r1", "xhtml"); name = titled(text_of(ps.pop(0)["c"])); gap = False
            if ps[0]["k"] == "cst": name += ": " + text_of(ps.pop(0)["c"])
            if i < 7: self.chapter(name)
            if i == 6: self.section(name)
            for p in ps:
                if p["tag"] in ("gap", "img"): gap = True; continue      # the one picture is an ornament
                t = text_of(p["c"])
                if p["k"] == "ctag1" and t.startswith("Part "): self.chapter(f"{name}: {t}")
                elif p["tag"] == "h1": self.section(t.replace("I", "1"))
                elif p["k"] == "lsl1": m = re.match(r"(\(\d\)|[a-z]\.) *", t); self.put("p", p["c"][m.end():], mk=m[1], **{"in": 1} if m[1][0] != "(" else {})
                else: self.para(p, gap)
                gap = False

    def front(self, name, extra=False, **more):
        for p in self.file(name, "xhtml"):
            if p["tag"] in ("gap", "img") or p["k"] in ("fmhT", "bmhT", "end"): continue
            t = text_of(p["c"])
            if p["tag"] == "h1":
                if t.upper() == "NOTES": continue
                self.section(titled(t), extra=1)
            elif p["k"] == "eps": self.put("attrib", p["c"])
            else:
                if not self.chapters[-1]["sections"]: self.section("Introduction", extra=1)
                if p["k"] == "epiv": p["in"] = 1
                if (m := re.match(r"(\d{4}(?:–\d+)?) (?=\S)", t)) and "Chronology" == self.chapters[-1]["title"]: p["c"] = [*strip(plain(m[1], "b")), *p["c"][m.end() - 1:]]
                self.para(p, **more)

    def draw(self):
        """The file has no cover. This one is after the end of the title story: "In place of death there was light"."""
        d = pymupdf.open(); p = d.new_page(width=400, height=600); paper = (.95, .92, .85)
        p.draw_rect(p.rect, fill=(.07, .07, .08), color=None)
        for r, shade in ((96, .11), (74, .17), (54, .27)): p.draw_circle((200, 178), r, fill=(shade * 1.06, shade, shade * .92), color=None)
        p.draw_circle((200, 178), 35, fill=(.98, .93, .8), color=None)
        serif, slant = font("Georgia.ttf", "tiro"), font("Georgia Italic.ttf", "tiit")
        def line(t, y, size, f, color=paper):
            w = pymupdf.TextWriter(p.rect); w.append((200 - f.text_length(t, size) / 2, y), t, font=f, fontsize=size); w.write_text(p, color=color)
        line("The Death of", 366, 34, serif); line("Ivan Ilyich", 412, 46, serif); line("and Other Stories", 448, 21, slant, (.75, .72, .66))
        p.draw_line((170, 486), (230, 486), color=(.75, .72, .66), width=.8); line("LEO TOLSTOY", 532, 20, serif)
        return p.get_pixmap(matrix=pymupdf.Matrix(2, 2)).tobytes("png")

    def run(self):
        z, cover = self.z, self.draw()
        class With:                                                 # the drawn cover, as if it were in the file
            read = staticmethod(lambda name: cover if name is None else z.read(name)); namelist = staticmethod(z.namelist)
        self.z = With
        return super().run()


class Poe(Penguin):
    id, title, author, cover = "poe-portable", "The Portable Edgar Allan Poe", "Edgar Allan Poe", "iTunesArtwork"
    edition = "Edited by J. Gerald Kennedy. Penguin Classics, 2006"; prefix = "poee_9780143039914_oeb"; opens = "MS. Found in a Bottle"
    mend = (("persever- ing", "persevering"), ("Rout-ledge", "Routledge"), ("musically To a lute’s", "musically<br/>To a lute’s"), ("Un dessein si funeste, S’il", "Un dessein si funeste,<br/>S’il"), ("ibis</i>.<sup>1</sup>", 'ibis</i>.<a href="#CRITICAL PRINCIPLES1"><sup>1</sup></a>'),
            ("Oxford University Press; 1989. Bloom,", 'Oxford University Press, 1989.</div> <div class="bmtx1">Bloom,'), ("by that God we both adore, Tell", "by that God we both adore,<br/>Tell"),
            ("or devil! By that heaven", "or devil!<br/>By that heaven"), ("Aidenn, It shall", "Aidenn,<br/>It shall"), ("Lenore—Clasp a rare and radiant maiden whom the angels name Lenore.”</div> <div class=\"ctag1\">", "Lenore—<br/>Clasp a rare and radiant maiden whom the angels name Lenore.”<br/>"),
            ("into smiling By the", "into smiling<br/>By the"), ("it wore</i>, “Though", "it wore</i>,<br/>“Though"), ("no craven,</div> <div class=\"tx1\">Ghastly", "no craven,<br/>Ghastly"), ("nightly shore—Tell me what thy lordly name is on the Night’s Plutonian shore!” Quoth", "nightly shore—<br/>Tell me what thy lordly name is on the Night’s Plutonian shore!”<br/>Quoth"),
            ("chamber door,</i> With such", "chamber door,</i><br/>With such"), ("MUMMY<sup>1</sup>", 'MUMMY<a href="#mummy1"><sup>1</sup></a>'))
    DATES = "March 1827|December 1828|January 1831|April 1833|April 1835|August 1835|September 1839|June 1840|April 1841|June 1841|February 1842|September 1842|March 1843|March 1844|April 1844|July 1844|November 1845|June 1846|August 1846|December 1846|January 1847|January 1848|February 1848|October 1848|November 1848|February 1849|July 1849|September 1849".split("|")
    # Two tables that the file has as pictures.
    COUNTS = [("Of the character", "there are")] + [tuple(r.split()) for r in ["; 26.", "4 19.", "‡) 16.", "* 13.", "5 12.", "6 11.", "†1 8.", "0 6.", "92 5.", ":3 4.", "? 3.", "¶ 2.", "]—. 1."]]
    KEY = [(a, "represents", b) for a, b in zip("5†8346*‡(;", "adeghinort")]

    # Ends of long lines of verse that the page turned over.
    TURNED = r"(?<=.{52})\n(?=(?:pride;|died:—|bride—|riven—|Heaven:—|Earth!—|weary,|door;—|fearing,|before;|“Lenore!”(?:—)?|no craven,|before—|door;|censer|floor[;.]|hath sent thee|adore—|Lenore.”|upstarting—|door!”|Chichester\.\]|erected upon)(?:\n|$| the site))"

    def tidy(self, chars):
        return swap(super().tidy(chars), self.TURNED, " ")

    def name(self, c):
        t = titled(text_of([x for x in c if not any(m[0] == "@" for m in x[1])]).strip().replace("\n", " "))
        t = re.sub(r"—([a-z])", lambda m: "—" + m[1].upper(), t)
        return t.replace("Ms. Found", "MS. Found").replace("Descent Into", "Descent into")

    def build(self):
        self.all_notes()
        self.alone("About the Author and the Editor"); self.body(self.file("ata_r1"))
        self.chapter("Introduction"); self.body(self.file("itr_r1"), extra=1)
        self.alone("Chronology"); self.body(self.file("fm1_r1")); self.alone("A Note on Texts"); self.body(self.file("fm2_r1"))
        for i in range(1, 7):
            ps = self.file(f"c{i:02}_r1") + (self.file("c05_r1_b") if i == 5 else []); group = titled(text_of(ps[0]["c"]))
            self.alone(group, "Tales" if i == 1 else f"Tales: {group}"); self.body(ps, part="Tales" if i == 1 else f"Tales: {group}")
        for i in range(7, 11):
            ps = self.file(f"c{i:02}_r1"); group = titled(text_of(ps[0]["c"])); self.dates = iter(self.DATES) if i == 8 else None
            self.chapter(group, group); self.section("About the " + group if i < 9 else "Introduction"); self.body(ps, poems=i == 7)
        self.chapter("Selected Bibliography", "Back matter"); self.body(self.file("bib_r1"), extra=1)

    def file(self, name):
        """The notes to one tale are numbered in it, but not linked."""
        ps = super().file(name)
        if name == "c06_r1":
            for p in ps:
                if p.get("c") and not any(m[0] == "@" for _, ms in p["c"] for m in ms) and (n := text_of([x for x in p["c"] if "sup" in x[1]])): p["c"] = [(c, ("@mummy" + n,) if "sup" in ms else ms) for c, ms in p["c"]]
        return ps

    def all_notes(self):
        ps = self.file("nts_r1"); self.endnotes(ps); head = ""
        for p in ps:
            if p["k"] == "ctag1": head = text_of(p["c"])
            if p["k"] == "bmtx1" and (m := re.match(r"(\d+)\. *", text_of(p["c"]))): self.note([f"{'mummy' if 'Mummy' in head else head}{m[1]}"], m[1], [p["c"][m.end():]])
        mark = None
        for p in self.file("ftn_r1"):
            if p["k"] == "fn" and (ids := [i for i in p["ids"] if i.startswith("FTN")]): mark = (ids, text_of(p["c"]).strip()[:1]); continue
            c = [x for x in p["c"] if not any(m[0] == "@" for m in x[1])]; more = {m[1:] for _, ms in p["c"] for m in ms if m.startswith("@en")}
            self.note(*mark, [trim(c), *(q for i in more for q in self.notes[i]["ps"])])      # the editor's note on Poe's
            for i in more: self.used.add(self.notes[i]["key"])

    def starred(self, ps):
        """Poe's own notes stand in the text, often in the middle of a sentence. They become notes, and the sentence is whole again."""
        out = []
        for p in ps:
            t = text_of(p.get("c", []))
            if t.startswith("*") and "[Poe’s note]" in t:
                end = t.index("[Poe’s note]") + 12; k = f"star{len(self.notes)}"; self.note([k], "*", [p["c"][1:end]]); rest = trim(p["c"][end:])
                while out[-1]["tag"] == "gap": out.pop()
                self.cut = out[-1] if not re.search(r"[.!?”’*]$", text_of([x for x in out[-1]["c"] if not any(m[0] == "@" for m in x[1])])) else None
                for q in reversed(out[-6:]):
                    if q.get("c") and "*" in text_of(q["c"]):
                        n = text_of(q["c"]).rindex("*"); q["c"][n] = ("*", ("@" + k,)); break
                else: self.problems.append(("no star for", t[:40]))
                if rest: self.cut["c"] += plain(" ") + rest; self.cut = None
                continue
            if getattr(self, "cut", None) and p.get("c"): self.cut["c"] += plain(" ") + p["c"]; self.cut = None; continue
            out.append(p)
        return out

    def body(self, ps, part=None, poems=False, extra=0):
        gap = fresh = False; stanza = head = None; ps = self.starred(ps); start = len(self.chapters)
        for n, p in enumerate(ps):
            k = p["k"]
            if p["tag"] == "gap": gap = True; continue
            if p["tag"] == "img":
                if p["src"].endswith(("008_r1.gif", "009_r1.gif")): self.put("table", rows=[[[[c, ""]] for c in r] for r in (self.COUNTS[1:] if "008" in p["src"] else self.KEY)])
                gap = True; continue
            if k in ("ct", "fmhT", "bmhT"): continue
            if k == "tx1" and text_of(p["c"]).startswith(("A Georgia physician", "Poe refers to the biographical", "No Indian prince")): p["in"] = 1
            t = text_of(p["c"]); links = [x for x in p["c"] if any(m[0] == "@" for m in x[1])]
            if p["tag"] == "h1":
                title = self.name(p["c"])
                if part: self.alone(title, part, extra=0)
                else:
                    if self.chapters[-1]["title"] == "Letters": title = re.sub("^Edgar Allan Poe to", "To", title) + ", " + next(self.dates)
                    self.section(title, **({"extra": 1} if extra else {}))
                self.pending = links; fresh = True; gap = False; continue
            if not self.chapters[-1]["sections"]: self.section(self.chapters[-1]["title"], **({"extra": 1} if extra else {}))
            if links_ := getattr(self, "pending", None):              # a note on the title opens from the first line
                p["c"] = p["c"] + links_ if "\n" not in t else p["c"][:t.index("\n")] + links_ + p["c"][t.index("\n"):]; self.pending = None
            if p["tag"] == "h2": self.put("h3", p["c"])
            elif k == "cepiv" or k == "ctag1" and fresh and self.chapters[-1]["part"] and part and not t.startswith("A Tale"): p["in"] = 1; self.para(p); continue
            elif k == "ceps": self.put("attrib", p["c"][1:] if t[0] == "—" else p["c"]); continue
            elif k == "ctag1" and fresh: self.para(p); gap = fresh = False; head = self.here()[-1]; continue
            elif k == "ctag1" and p["in"] and re.fullmatch(r"[IV1]+\.", t): self.para(p); stanza = None
            elif k == "ctag1" and p["in"] and "\n" in t and self.here()[-1].get("in") and "Usher" in self.chapters[-1]["title"]:
                if stanza is None: stanza = {**p, "c": []}
                stanza["c"] += ([("\n", ())] if stanza["c"] else []) + p["c"]
                if not (ps[n + 1]["k"] == "ctag1" and "\n" in text_of(ps[n + 1]["c"])): self.para(stanza); stanza = None
            elif k == "ctag1" and p["in"]: self.para(p)
            elif k == "ctag1": self.put("p", p["c"], eq=1, mid=1)
            elif k == "lsl1" and (m := re.match(r"(\d+\.) *—?", t)): self.put("p", p["c"][m.end():], mk=m[1])
            elif k == "bmtx": self.here()[-1]["r"] += squash(plain(" ") + p["c"])
            elif k == "bmtx1": self.put("p", p["c"], hang=1)
            else: self.para(p, gap and not poems and self.here()[-1:] != [head] and not t.startswith(("J. GERALD", "“How was it possible,”")))
            gap = fresh = False


BOOKS = {"part0015.xhtml": Botchan, "Flowers_For_Algernon_split_019.html": Algernon, "tols_9781101160602_oeb_c07_r1.xhtml": Ivan, "poee_9780143039914_oeb_c10_r1.html": Poe}

def find(path):
    if Path(path).suffix.lower() != ".epub": return None
    with zipfile.ZipFile(path) as z:
        names = {n.rsplit("/", 1)[-1] for n in z.namelist()}
        book = next((b for n, b in BOOKS.items() if n in names), None)
        return None if book is Botchan and "Botchan" not in z.read("OEBPS/Text/part0004.xhtml").decode()[:600] else book
