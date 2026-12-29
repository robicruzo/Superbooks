"""War and Peace (Penguin, tr. Anthony Briggs), Hayek's The Road to Serfdom (the Collected Works edition), Raymond Aron's
The Opium of the Intellectuals (as Google Books made it) and John Lewis Gaddis's The Landscape of History.

A note opens where its number stands, and is listed at the end of its section.
"""
import re, zipfile
from html.parser import HTMLParser
from pathlib import Path
import pymupdf
from import_dostoyevsky import text_of, trim
from import_novels import Novel, plain
from openings import Openings
from orwell_capitals import titled

VOID = {"br", "img", "image", "link", "meta", "hr", "col"}
BLOCKS = {"p", "h2", "h3", "h4", "h5", "blockquote", "li", "td"}


class Reader(HTMLParser):
    """One file as blocks. A link is kept as a mark: "@id". Each letter of Aron also carries its page, "#n"."""
    MARKS = {"em": "i", "i": "i", "strong": "b", "b": "b", "sup": "sup", "sub": "sub"}
    def __init__(self, paged=False): super().__init__(); self.out, self.on, self.stack, self.ids, self.paged, self.page = [], None, [], [], paged, "0"

    def handle_starttag(self, tag, attrs):
        a = dict(attrs); k = a.get("class", "")
        if tag in BLOCKS:
            self.on = {"tag": tag, "k": k, "c": [], "ids": self.ids, "quoted": tag == "blockquote" or any(t == "blockquote" for t, *_ in self.stack), "n": a.get("value"), "wrap": sum(t == "div" and "stanzawrap" in x for t, x, _ in self.stack) and self.wrap}; self.ids = []
            if tag == "td": self.out[-1]["cells"].append(self.on["c"])
            else: self.out.append(self.on)
        if tag == "tr": self.out.append({"tag": "tr", "k": "", "cells": [], "ids": []})
        if "stanzawrap" in k: self.wrap = self.getpos()
        if a.get("id"): (self.on["ids"] if self.on else self.ids).append(a["id"])
        if tag == "br" and self.on: self.on["c"].append(("\n", ()))
        if tag == "img" and a.get("alt") == "L'Etre": self.on["c"] += plain("L'Être", "i")
        elif tag == "img": self.out.append({"tag": "img", "k": k, "src": a["src"], "ids": []})
        if tag in VOID: return
        page = re.match(r"para\.(\d+)\.", a.get("id", ""))
        mark = "@" + a["href"].partition("#")[2] if tag == "a" and "#" in a.get("href", "") else "i" if tag == "span" and (k == "italic" or "italic" in a.get("style", "")) else self.MARKS.get(tag)
        self.stack.append((tag, k, [mark, page and self.paged and f"#{page[1]}", "sc" if tag == "small" and "calibre5" not in k or k == "calibre2" and tag == "span" else None]))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID: self.handle_endtag(tag)

    def handle_endtag(self, tag):
        while self.stack and self.stack.pop()[0] != tag: pass
        if self.on and tag == self.on["tag"]: self.on = None

    def handle_data(self, data):
        if self.on is None: return
        marks = [m for *_, ms in self.stack for m in ms if m]; pages = [m for m in marks if m[0] == "#"]
        self.on["c"] += [(ch, (*dict.fromkeys(m for m in marks if m[0] != "#"), *pages[-1:])) for ch in re.sub(r"[ \t\r\n\xa0]+", " ", data)]


strip = lambda chars, *gone: [(c, tuple(m for m in ms if m not in gone)) for c, ms in chars]
bare = lambda chars: [(c, tuple(m for m in ms if m[0] not in "@#")) for c, ms in chars]


def swap(chars, pattern, new):
    """Replace what the pattern finds. The new text takes the marks of what it replaces."""
    t = text_of(chars); out, at = [], 0
    for m in re.finditer(pattern, t):
        out += chars[at:m.start()]; at = m.end(); marks = chars[m.start()][1]
        out += [(c, marks) for c in (new(m) if callable(new) else m.expand(new))]
    return out + chars[at:]


class Ideas(Novel):
    paged = False; MARK = r"\s*[\d*]+\s*"                        # what a link to a note says

    def source(self, name): return self.z.read(name).decode()

    def read(self, name):
        t = self.source(name); t = t[t.find("<body"):]
        for a, b in self.mend:
            if a in t: self.mended.add(a); t = t.replace(a, b)
        r = Reader(self.paged); r.feed(t); r.close()
        for p in r.out:
            if "c" not in p: continue
            links = {}
            for c, ms in p["c"]:
                for m in ms:
                    if m[0] == "@": links[m] = links.get(m, "") + c
            p["c"] = self.tidy(trim(strip(p["c"], *(m for m, t in links.items() if not re.fullmatch(self.MARK, t)))))      # only links to notes count
        return [p for p in r.out if p.get("c") or p["tag"] in ("tr", "img")]

    def tidy(self, chars): return strip(chars, "sc")

    def picture(self, src, name, caption=None, most=560):
        pix = pymupdf.Pixmap(self.z.read(src)); pix = pymupdf.Pixmap(pix, 0) if pix.alpha else pix
        pix.save(self.out / "fig" / f"{name}.png"); w = min(pix.width, most)
        self.put("fig", src=f"{name}.png", w=round(w / 1.62), h=round(w * pix.height / pix.width / 1.62), alt=text_of(caption or []).replace("\n", " "), ex=False, photo=1)
        if caption: self.put("cap", caption)

    def alone(self, title, by="", part=None, extra=1):
        self.chapter(title, part, by=by); self.section(title, **({"extra": 1} if extra else {}))


class War(Ideas):
    id, title, author, cover, folder = "tolstoy-war", "War and Peace", "Leo Tolstoy", "cover.jpeg", "Russian Literature"
    edition = "First published in 1868–9. Translated by Anthony Briggs, with an afterword by Orlando Figes. Penguin Classics"
    MAPS = {396: "1. The 1805 Campaign", 397: "2. Austerlitz", 398: "3. The 1812 Campaign", 399: "4. Borodino"}
    mend = (("Lucca wer ", "Lucca were "), ("pseudo-scienc ", "pseudo-science "), ("Russian wor ", "Russian word "), ("consciouness", "consciousness"), ("strenghts", "strengths"), ("eveything", "everything"),
            ("instanity", "insanity"), ("inifinite", "infinite"), ("irrespressible", "irrepressible"), ("abitrate", "arbitrate"), ("everdazzling", "ever-dazzling"), ("repectability", "respectability"),
            ("muchrepeated", "much-repeated"), ("manoeuvered", "manoeuvred"))

    def tidy(self, chars):
        """Small capitals are names and greetings, which read as well in ordinary letters."""
        out = []
        for i, (c, ms) in enumerate(chars): out.append((c.lower() if "sc" in ms and i and (chars[i - 1][0].isalpha() or chars[i - 1][0] == "’" and "sc" in chars[i - 1][1]) else c, ms))
        out = swap(out, r"(?<!^)\b(To|Of|And|The|From|By)\b(?= )", lambda m: m[0].lower() if "sc" in out[m.start()][1] else m[0])
        return strip(out, "sc")

    def file(self, i): return self.read(f"text/part{i:04}.html")

    def build(self):
        for p in self.file(394) + self.file(405) + self.file(406):
            if p["tag"] != "p": continue
            m = re.match(r"(\d+|\*)\s*\.?\s*", text_of(p["c"])); c = bare(p["c"])
            if m: last = p["ids"]; self.note(last, m[1], [c[m.end():]])
            else: self.notes[last[0]]["ps"].append(c)
        summary = self.file(400); dates = [text_of(p["c"]) for p in summary if p["tag"] == "h4"]
        self.alone("Chronology"); self.body(self.file(4)[1:])
        self.alone("Translator’s Note", "Anthony Briggs"); self.body(self.file(5)[1:])
        self.alone("The Characters"); self.body(self.file(395)[1:])
        self.alone("Maps")
        for i, name in self.MAPS.items(): self.picture(next(p["src"] for p in self.file(i) if p["tag"] == "img").replace("../", ""), f"map{i - 395}", plain(name), 1100)
        volume, n = None, 0
        for i in range(7, 394):
            ps = self.file(i); t = text_of(ps[0]["c"]) if ps and "c" in ps[0] else ""
            if t.startswith(("VOLUME", "EPILOGUE")): volume = titled(t)
            elif t.startswith("PART"):
                n += 1; assert dates[n - 1].lower().startswith(t.lower() + " ") or dates[n - 1].lower() == t.lower(), (dates[n - 1], t); self.chapter(dates[n - 1], volume)
            elif t.startswith("CHAPTER"): self.section(titled(t)); self.body(ps[1:])
            elif t: self.problems.append(("odd file", i, t[:40]))
        self.alone("Afterword", "Orlando Figes", "Back matter"); self.body(self.file(401)[2:])
        self.alone("Summary of Chapters", part="Back matter"); self.body(summary[1:])
        self.alone("About the Author and Translator", part="Back matter"); self.body(self.file(3)[2:])

    def body(self, ps):
        for i, p in enumerate(ps):
            k = p["k"]; was = ps[i - 1] if i else {"tag": "", "k": "", "wrap": None}
            if p["tag"] == "tr":
                bs = self.chapters[-1]["sections"][-1]["blocks"]; row = [self.runs(trim(c)) for c in p["cells"]]
                if bs[-1]["t"] == "table": bs[-1]["rows"].append(row)
                else: self.put("table", rows=[row])
            elif p["tag"] == "img": self.problems.append(("picture", p["src"]))
            elif k == "poeminline":
                if was["k"] == k and was["wrap"] == p["wrap"]: self.verse += [("\n", ())] + p["c"]
                else: self.verse = list(p["c"])
                if i + 1 == len(ps) or ps[i + 1]["k"] != k or ps[i + 1]["wrap"] != p["wrap"]: self.put("p", self.verse, verse=1, **{"in": 1})
            elif k == "eb08extrafeaturehead": self.put("p", [(c, (*ms, "b")) for c, ms in p["c"]], mid=1, **{"in": 1})
            elif p["tag"] == "h4": self.put("h3" if self.chapters[-1]["title"].startswith("Summary") else "h2", plain(titled(text_of(p["c"])) if text_of(p["c"]).isupper() else text_of(p["c"])))
            elif p["tag"] == "h5": t = titled(text_of([c for c in p["c"] if "sup" not in c[1]])); self.put("h2", plain(t) + [c for c in p["c"] if "sup" in c[1]])
            elif k == "eb20extrafeaturelastright": self.lines(p["c"], "attrib")
            elif p["tag"] == "li": self.put("p", plain(f"{p['n']}. ") + p["c"], **{"in": 1})
            else: self.words(p, **({"in": 1} if p["quoted"] else {}), **({"gap": 1} if "linespace" in k else {}), **({"hang": 1} if "hanging" in k else {}))

    def runs(self, chars): return [[text_of(chars), ""]]


class Hayek(Ideas):
    id, title, author, cover, folder = "hayek-serfdom", "The Road to Serfdom", "F. A. Hayek", "cover.jpeg", "Economics"
    edition = "First published in 1944. The Definitive Edition, edited by Bruce Caldwell: The Collected Works of F. A. Hayek, volume II. University of Chicago Press, 2007"
    mend = ()
    # Words the print broke at the end of a line, which the file kept broken.
    BROKEN = ("in-appropriate", "Methoden-streit", "Sozialwis-senschaft", "Duck-worth")

    def tidy(self, chars):
        chars = swap(strip(chars, "sc"), r"(?<=\w)— (?=\w)|(?<=\w) (?=\))", lambda m: m[0].strip())
        for w in self.BROKEN: chars = swap(chars, re.escape(w), w.replace("-", ""))
        return chars

    def file(self, i): return self.read(f"index_split_{i:03}.html")

    def split(self, ps):
        """The text, and then the notes: from the first note on, a paragraph without a number goes on with the note before it."""
        text, last = [], None
        for p in ps:
            m = re.match(r"(\d+|\*)\s*", text_of(p["c"])) if p["k"] == "calibre_22" and p["c"][0][1][:1] == ("sup",) else None
            if m: last = [i for i in p["ids"] if i in self.called]; self.note(last, m[1], [bare(p["c"])[m.end():]])
            elif last: self.notes[last[0]]["ps"].append(bare(p["c"]))
            else: text.append(p)
        return text

    def build(self):
        self.called = set(re.findall(r'<a id="\w+" href="[^"#]*#(\w+)">(?:<sup[^>]*>)?[\d*]', "".join(self.z.read(n).decode() for n in self.z.namelist() if n.endswith(".html"))))
        self.alone("Editorial Foreword", "Bruce Caldwell"); self.body(self.split(self.file(7))[1:])
        self.alone("Editor’s Introduction", "Bruce Caldwell"); self.body(self.split(self.file(8))[1:])
        self.alone("Epigraphs"); 
        for p in self.file(9)[1:]:
            t = trim(p["c"]); at = max(i for i, c in enumerate(t) if c[0] == "—"); self.put("p", trim(t[:at]), **{"in": 1}); self.put("attrib", t[at:])
        self.put("p", plain("To the socialists of all parties", "i"), mid=1, gap=1)
        for i, title in ((11, "Preface to the Original Editions"), (12, "Foreword to the 1956 American Paperback Edition"), (13, "Preface to the 1976 Edition")):
            ps = self.split(self.file(i)); self.alone(title); self.call(ps[0]); self.body(ps[1:])
        part = "The Road to Serfdom"
        self.alone("Introduction", part=part, extra=0); self.body(self.split(self.file(14))[1:])
        for i in range(15, 31):
            ps = self.split(self.file(i)); t = titled(text_of([c for c in ps[1]["c"] if "sup" not in c[1]]).replace("\n", " ")); self.alone(f"{i - 14}. {t}", part=part, extra=0); self.call(ps[1]); self.body(ps[2:])
        self.alone("Bibliographical Note", part=part); self.body(self.split(self.file(31))[1:])
        first, *rest = self.file(33); self.split(rest)
        self.chapter("Related Documents", "Appendix")
        for p in self.file(32)[2:] + [first]:
            if p["k"] == "calibre_9" and all("i" in m or "sup" in m or c.isspace() for c, m in p["c"]): self.section(text_of([c for c in p["c"] if "sup" not in c[1]]).replace("\n", " ").strip(), extra=1); self.call(p)
            else: self.body([p])
        self.alone("Acknowledgments", "Bruce Caldwell", "Appendix"); self.body(self.split(self.file(34))[1:])

    def call(self, p):
        """A note to a title is listed with the section's other notes."""
        self.marks([c for c in p["c"] if "sup" in c[1]])

    def body(self, ps):
        for p in ps:
            k = p["k"]
            if p["tag"] == "img": self.problems.append(("picture", p["src"]))
            elif k == "calibre_9" and self.chapters[-1]["title"] != "Related Documents": self.put("h2", bare(strip(p["c"], "b", "i")))
            elif k in ("calibre_19", "calibre_26"): self.lines(p["c"], "attrib")
            elif k == "calibre_9": self.lines(p["c"])
            elif k == "calibre_27": self.put("p", p["c"], hang=1)
            else: self.words(p, **({"in": 1} if p["quoted"] or k == "calibre_24" else {}))


class Aron(Ideas):
    id, title, author, cover, paged = "aron-opium", "The Opium of the Intellectuals", "Raymond Aron", "OEBPS/OEBPS/cover.jpg", True
    edition = "First published in French in 1955. Translated by Terence Kilmartin, 1957; with an introduction by Harvey C. Mansfield. Transaction Publishers, 2001"
    # A misread quotation mark; and two signs whose notes the file has lost.
    mend = (("'American Left*", "'American Left'"), ("attempt to nationalise*", "attempt to nationalise"), ("system inspired*", "system inspired"),
            ("analagous", "analogous"), ("apocalytic", "apocalyptic"), ("artistocracy", "aristocracy"), ("beween", "between"), ("collectivisaation", "collectivisation"), ("fasic", "basic"), ("happy-golucky", "happy-go-lucky"), ("hestitate", "hesitate"), ("hierachy", "hierarchy"), ("kamikhaze", "kamikaze"), ("opposiion", "opposition"), ("sacrified", "sacrificed"), ("sentitive", "sensitive"), ("superstitition", "superstition"), ("idolators", "idolaters"), ("St.Germain", "St. Germain"), ("of,the", "of the"), ("that of of the", "that of the"), ("off from he or", "off from her or"),
            (">'one </span>", '>"one </span>'), ('other: "Watch', "other: 'Watch"), ("proletarian State</p>", "proletarian State.</p>"))

    def tidy(self, chars):
        """Straight quotation marks, as curly ones."""
        chars = swap(chars, r"— (?=\w)|(?<=\w) —(?=\w)", "—"); t = text_of(chars); out = []
        for i, (c, ms) in enumerate(chars):
            before, after = t[i - 1] if i else " ", t[i + 1] if i + 1 < len(t) else " "
            if c in "\"'":
                opens = (before in " \n([—-“‘\"'" or before == "—") and after not in " \n.,;:!?)"
                if c == "'" and (re.match(r"'(thirties|twenties|forties|fifties|tis|twas|em)\b", t[i:]) or re.match(r"'\d\d\b", t[i:])): opens = False
                c = ("“" if opens else "”") if c == '"' else "‘" if opens else "’"
            if c == "✝": c, ms = "†", tuple(dict.fromkeys((*ms, "sup")))
            if c == "‡": ms = tuple(dict.fromkeys((*ms, "sup")))
            out.append((c, tuple(m for m in ms if m not in ("b", "sc"))))
        return out

    def file(self, i): return self.read(f"OEBPS/content/content-{i:04}.xml")

    def build(self):
        texts = [text_of(p["c"]) for i in (*range(5, 7), *range(8, 23), 26) for p in self.file(i) if "c" in p]
        self.openings = Openings(texts, self.NAMES)
        self.alone("Epigraphs"); self.epigraphs(self.file(3))
        for i, title, by in ((4, "Foreword to the Transaction Edition", "Daniel J. Mahoney and Brian C. Anderson"), (5, "Introduction to the Transaction Edition", "Harvey C. Mansfield"), (6, "Foreword", "")): self.alone(title, by); self.text(self.file(i))
        part, n = None, 0
        for i in range(7, 23):
            ps = self.file(i); heads = [text_of(p["c"]).strip() for p in ps if "gtxt_heading" in p["k"]]
            if i in (7, 12, 17): part = f"Part {('One', 'Two', 'Three')[(i - 7) // 5]}: {titled(heads[1] if len(heads) > 1 else heads[0].split(chr(10))[-1])}"; continue
            chapter = heads[0].startswith("CHAPTER"); n += chapter
            if heads[0] == "CONCLUSION": part = "Conclusion"
            t = titled(" ".join(heads[1:] if chapter or heads[0] == "CONCLUSION" else heads)); self.alone(f"{n}. {t}" if chapter else t, part=part, extra=0); self.text(ps)
        self.alone("Fanaticism, Prudence, and Faith", part="Appendix"); self.text(self.file(26))

    def epigraphs(self, ps):
        ps = [p for p in ps if "c" in p]; at = next(i for i, p in enumerate(ps) if text_of(p["c"]).startswith("Religion is the sigh"))
        for p in ps[at:]:
            t = text_of(p["c"])
            if t.isupper(): self.put("attrib", plain(titled(t)))
            else: self.put("p", bare(p["c"]), **{"in": 1})

    def text(self, ps):
        """A note is called by the sign it has on its page."""
        notes = {}; first = True
        for p in ps:
            if "gtxt_footnote" not in p["k"]: continue
            c = p["c"]; m = re.match(r"\s*([*†‡])\s*", text_of(c)); page = next(m[1:] for m in c[0][1] if m[0] == "#")
            if not m: self.notes[key]["ps"].append(bare(c)); continue           # one note is a long quotation
            key = f"p{page}{m[1]}"; self.note([key], m[1], [bare(c[m.end():])])
        at = next((i for i, p in enumerate(ps) if "h1_heading" in p["k"] and text_of(p["c"]).strip() == "Notes"), None)
        if at is not None:                                                                  # the appendix has numbered notes, at its end
            for p in ps[at + 1:]: c = bare(p["c"]); self.note([f"end{c[0][0]}"], c[0][0], [trim(c[2:])])
            ps = ps[:at]
            for p in ps: p["c"] = [(c, (*(m for m in ms if m != "sup"), f"@end{c}")) if c.isdigit() and i and re.match(r"[a-z.”,?]\d( |$)", text_of(p["c"][i - 1:i + 2])) else (c, ms) for i, (c, ms) in enumerate(p["c"])]
        for p in ps:
            k = p["k"]
            if "gtxt_footnote" in k or p["tag"] == "img": continue
            c = []
            for ch, ms in p["c"]:
                page = next((m[1:] for m in ms if m[0] == "#"), "0"); ms = tuple(m for m in ms if m[0] != "#")
                c.append((ch, (*(m for m in ms if m != "sup"), f"@p{page}{ch}") if ch in "*†‡" else ms))
            if "gtxt_heading" in k:
                if any(m[0] == "@" for _, ms in c for m in ms): self.marks([x for x in c if x[0] in "*†‡"])
                continue
            if "h1_heading" in k: self.section(text_of([x for x in c if x[0] not in "*†‡"]).strip()); self.marks([x for x in c if x[0] in "*†‡"]); continue
            if first: c = self.openings(c); first = False
            self.put("p", c, **({"in": 1} if "quote" in k or "lineated" in k else {}), **({"hang": 1} if "list" in k else {}))
    NAMES = "Marxism France"


class Gaddis(Ideas):
    id, title, author, cover = "gaddis-landscape", "The Landscape of History", "John Lewis Gaddis", "images/cover.jpg"
    subtitle = "How Historians Map the Past"; edition = "Oxford University Press, 2002"
    mend = (("THE LAN DSCAPE", "THE LANDSCAPE"), ("uncomformities", "unconformities"))

    def tidy(self, chars): return swap(chars, r" — ?", "—")
    def file(self, i): return self.read(f"index_split_{i:03}.html")

    def build(self):
        self.title = f"{self.title}: {self.subtitle}"
        for p in self.file(17):
            note = p["tag"] == "blockquote" or p["k"] == "calibre_25"; m = re.match(r"(\d+)\s*", text_of(p.get("c", [])))
            if note and m: last = p["ids"][:1]; self.note(last, m[1], [bare(strip(p["c"], "sc"))[m.end():]])
            elif note: self.notes[last[0]]["ps"].append(bare(strip(p["c"], "sc")))
        self.openings = Openings([text_of(p["c"]) for i in range(9, 17) for p in self.file(i) if "c" in p], self.NAMES)
        self.alone("Preface"); self.body(self.file(6)[1:])
        for i in range(9, 17):
            head, *ps = self.file(i); t = " ".join(text_of(head["c"]).split("\n")[1:]); t = re.sub(r",(?=\S)", ", ", re.sub(r"\s+", " ", t))
            self.alone(f"{i - 8}. {titled(t)}", part="The Landscape of History", extra=0)
            if i == 9: self.body(self.file(8))
            self.body(ps)
    NAMES = "Historical Oxford University"

    def body(self, ps):
        fresh = True
        for i, p in enumerate(ps):
            k, t = p["k"], text_of(p.get("c", []))
            if p["tag"] == "img":
                cap = ps[i + 1]; assert cap["k"] in ("calibre_15", "calibre_7"), text_of(cap["c"]); self.picture(p["src"], Path(p["src"]).stem, swap(trim(strip(cap["c"], "sc")), r"^OXFORD IN (\d{4})\s*(?=[A-Z])", r"OXFORD IN \1. "))
            elif k in ("calibre_15", "calibre_7") and i and ps[i - 1]["tag"] == "img": continue
            elif k == "calibre_4" and re.fullmatch(r"[IVX]+\.", t):
                bs = self.chapters[-1]["sections"][-1]["blocks"]
                if t == "I." and all(b["t"] in ("fig", "cap") for b in bs): self.chapters[-1]["sections"][-1]["title"] = "I"
                else: self.section(t[:-1])
                fresh = False
            elif k in ("calibre_13", "calibre_14"): self.put("attrib", plain(titled(t)))
            else:
                c = self.openings(strip(p["c"], "sc")) if k == "calibre_10" else strip(p["c"], "sc")
                self.words({"c": c}, **({"in": 1} if p["quoted"] else {}))


def find(path):
    if Path(path).suffix.lower() != ".epub": return None
    try: z = zipfile.ZipFile(path); opf = " ".join(z.read(n).decode() for n in z.namelist() if n.endswith(".opf"))
    except Exception: return None
    if "9780141959801" in opf: return War
    if "Hayek" in opf and "index_split_034.html" in z.namelist() and "9780226320533_0004" in z.read("index_split_003.html").decode(): return Hayek
    if "MyuDSbzX3lYC" in opf: return Aron
    if "Gaddis" in opf and "Landscape of History" in opf: return Gaddis
