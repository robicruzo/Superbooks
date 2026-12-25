"""George Orwell, from Delphi Classics' EPUB of the complete works: eleven books in a folder of their own.

The EPUB's text goes back to plain-text editions. Italics were typed in capitals there, each line of verse became
a paragraph, and the notes stand in brackets among the paragraphs, so all of that is put right here. Three essays
lost their headings and ran on from the essay before; each is a chapter again.
"""
import json, re, zipfile
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
import pymupdf
from common import squash

FOLDER = "George Orwell"
EDITION = "Delphi Classics, 2013"
ESSAYS, POEMS = range(246, 294), range(230, 242)

# files: (first, last) of the chapters. parts: the file a part begins at. about: the publisher's introduction and pictures.
BOOKS = [
    dict(id="orwell-burmese", title="Burmese Days", year=1934, files=(15, 39), about=[10, 11, 12, 14]),
    dict(id="orwell-clergyman", title="A Clergyman’s Daughter", year=1935, files=(44, 48), about=[40, 41, 43]),
    dict(id="orwell-aspidistra", title="Keep the Aspidistra Flying", year=1936, files=(53, 64), about=[49, 50, 52]),
    dict(id="orwell-air", title="Coming Up for Air", year=1939, files=(70, 95), about=[65, 66, 68], parts={70: "Part One", 75: "Part Two", 86: "Part Three", 90: "Part Four"}),
    dict(id="orwell-farm", title="Animal Farm", year=1945, files=(102, 111), about=[96, 97, 98, 100, 101]),
    dict(id="orwell-1984", title="Nineteen Eighty-Four", year=1949, files=(118, 144), about=[112, 113, 115, 116], parts={118: "Part One", 127: "Part Two", 138: "Part Three", 144: "Appendix"}),
    dict(id="orwell-down", title="Down and Out in Paris and London", year=1933, files=(150, 187), about=[146, 147, 149]),
    dict(id="orwell-wigan", title="The Road to Wigan Pier", year=1937, files=(193, 206), about=[188, 189, 191], parts={193: "Part One", 201: "Part Two"}),
    dict(id="orwell-catalonia", title="Homage to Catalonia", year=1938, files=(212, 225), about=[207, 211, 208, 209]),
    dict(id="orwell-poems", title="Poems", year=None, files=(230, 241), about=[227, 228, 226], parts={230: "The poems"}),
    dict(id="orwell-essays", title="Essays", year=None, files=(246, 300), about=[243, 244, 242], parts={246: "Essays", 296: "Book reviews", 300: "Autobiography"}),
]
SKIP = {74, 85, 89, 126, 137, 200, 294, 295}            # part titles and lists of contents
LIFE = [7, 8, 9, 145, 295, 302, 303]                    # pictures of his life, which go with the autobiographical note
HIDDEN = {"CHARLES DICKENS (1940)", "INSIDE THE WHALE (1940)", "LOOKING BACK ON THE SPANISH WAR (1942)"}
TITLES = {"BOYS’ WEEKLIES AND FRANK RICHARDS’S REPLY (1940)": "Boys’ Weeklies (1940)",                # the reply isn't in the file
          "W B YEATS (1943)": "W. B. Yeats (1943)", "THE ART OF DONALD MCGILL (1941)": "The Art of Donald McGill (1941)",
          "Review of Landfall by by Nevil Shute; Nailcruncher by Albert Cohen, translated from the French by Vyvyan Holland": None,
          "DOWN THE MINE (1937) (FROM “THE ROAD TO WIGAN PIER”)": "Down the Mine (1937)", "NORTH AND SOUTH (FROM “THE ROAD TO WIGAN PIER”) (1937)": "North and South (1937)"}

# Misreadings of the scans behind the text, as (file or None for all, what it says, what it should say).
MEND = [
    (None, r"\bmodem\b", "modern"), (None, r"\barc\b(?!-)", "are"), (None, r"\b(\w+)- (?!and\b|or\b|to\b|nor\b)(?=[a-z])", r"\1-"),
    (None, r"\b(by|and|the) \1\b", r"\1"), (28, "cidadas", "cicadas"), (36, "subabdar", "subahdar"), (38, "plaintain", "plantain"), (109, "beingdone", "being done"), (92, "yourself \\.", "yourself."),
    (176, "stufiy", "stuffy"), (194, "thehefore", "therefore"), (195, "1 34d", "1¾d"), (195, "Colliery Tear Book", "Colliery Year Book"), (195, "Yew Book end", "Year Book and"),
    (198, "raeor", "razor"), (198, "L1 12", "£1 12"), (201, "snufftin", "snuff-tin"), (202, "driyel", "drivel"), (204, "Seeker & W", "Secker & W"), (205, "indinerentism", "indifferentism"),
    (196, r"asked him\. when", "asked him when"), (196, r"two\. peas", "two peas"), (195, "average and’", "average and"),
    (216, "haveyoy", "have you"), (223, "economicszones", "economic zones"), (223, "agth", "29th"), (223, "to it gready", "to it greatly"),
    (254, "peroid", "period"), (255, "But quite Suddenly", "But quite suddenly"), (255, "In fields Where", "In fields where"), (255, "Millers outlook", "Miller’s outlook"),
    (259, "overriden", "overridden"), (261, "untelligibility", "unintelligibility"), (264, "asthetically", "aesthetically"), (267, "prosecutued", "prosecuted"), (267, r"government\.\.", "government."),
    (272, "proleteriat", "proletariat"), (272, "En example is", "An example is"), (281, "protruberance", "protuberance"), (265, "STIUGAREE", "STINGAREE"),
    (255, "AU BEUT DE", "AU BOUT DE"), (None, "MAN CHER MONSIEUR", "MON CHER MONSIEUR"), (None, "MAN P’TIT", "MON P’TIT"), (None, "GUARCON", "GARCON"), (None, "DEUX AUFS", "DEUX OEUFS"), (None, "LA GNEULE", "LA GUEULE"),
    (None, "M’EN FOILS", "M’EN FOUS"), (None, "MESSIEURS ET DAFFIES", "MESSIEURS ET DAMES"), (None, "LES PRAISES ET", "LES FRAISES ET"), (None, "EGATITE", "EGALITE"),
    (221, r"\(MI every", "(on every"), (255, "A SENSE OBLIGATION", "A SENSE OF OBLIGATION"), (263, r"SCUM\. OF", "SCUM OF"), (269, "PINK ‘UN", "Pink ’Un"),
    (259, "Law–Lord God", "Law–\nLord God"), (259, "word–Thy mercy", "word–\nThy mercy"), (259, "wedding–Give them", "wedding–\nGive them"),
    (197, "receiving wider", "receiving under"), (205, "ever beard of", "ever heard of"), (282, r"lived\. \[Author’s footnote\.\]\]", "lived. (Author’s footnote.)]"),
    (103, "were lust coming", "were just coming"), (284, r"I\.E\., E\.G\.", "i.e., e.g."),
    (15, "Deputy Commissioner s office", "Deputy Commissioner’s office"),
]


# Words that Wigan Pier and Catalonia still break where a printed line ended, and a letter pair their scans mixed up.
BROKEN = r"\b(pass-ably|can-not|some-times|wide-spread|through-out|consider-ably|un-expectedly|gentle-manly|par-lour|mat-tresses|need-less|Liver-pool|cup-boards|in-creased|un-conscious|sup-plied|English-man|child-hood|un-healthy|" \
    r"exception-ally|miser-able|South-er|sup-pressed|some-how|to-wards|under-stand|cause-way|tear-fully|snob-bishness|every-one|other-wise|disagree-able|any-thing|un-thinking|every-thing|wilder-nesses|super-natural|" \
    r"aero-planes|conscious-ness|in-separably|accept-able|hum-bug|un-censored|ter-ribly|with-out|out-weigh)\b"


class Reader(HTMLParser):
    """One file as paragraphs: {"k": class, "c": [(character, marks)]}."""
    STYLE = {"t3": ("b", "i"), "t4": ("b",), "t8": ("i",), "t9": ("i",), "t22": ("sup",)}
    def __init__(self): super().__init__(); self.out, self.on, self.stack, self.img = [], None, [], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs); k = a.get("class", "")
        if tag in ("p", "h1", "h2"): self.on = {"k": k, "tag": tag, "c": []}; self.out.append(self.on)
        elif tag == "span": self.stack.append(self.STYLE.get(k, ()))
        elif tag == "br" and self.on: self.on["c"] += [("\n", ())] * (2 if "b" in self.marks() else 1)       # a bold line break ends a stanza
        elif tag == "img": self.img.append((a["src"], int(a.get("width") or 0), int(a.get("height") or 0)))

    def marks(self): return tuple(dict.fromkeys(m for s in self.stack for m in s))
    def handle_endtag(self, tag):
        if tag == "span" and self.stack: self.stack.pop()
        if tag in ("p", "h1", "h2"): self.on = None
    def handle_data(self, data):
        if self.on is not None: self.on["c"] += [(ch, self.marks()) for ch in re.sub(r"[ \t\r\n\xa0]+", " ", data)]


def text_of(chars): return "".join(c for c, _ in chars)

def trim(chars):
    out = []
    for c in chars:
        if c[0] == " " and (not out or out[-1][0] in " \n"): continue
        if c[0] == "\n":
            while out and out[-1][0] == " ": out.pop()
        out.append(c)
    while out and out[-1][0] in " \n": out.pop()
    return out

def plain(s, *marks): return [(ch, marks) for ch in s]

def swap(chars, a, b, new):
    """Put new text in place of chars[a:b], in the style that stood there."""
    if isinstance(new, str): new = plain(new, *(chars[a][1] if a < len(chars) else ()))
    return chars[:a] + new + chars[b:]


from orwell_capitals import Capitals, titled
from orwell_covers import draw_cover
from orwell_layout import LISTS, SIGNS, TABLES, VERSE


class Importer:
    def __init__(self, src, shelf, plan, capitals):
        self.z, self.plan, self.caps = zipfile.ZipFile(src), plan, capitals
        self.out = Path(shelf) / plan["id"]; (self.out / "fig").mkdir(parents=True, exist_ok=True)
        self.chapters, self.terms, self.problems = [], {}, []

    def read(self, n):
        r = Reader(); r.feed(self.z.read(f"Ops/{n:03}.html").decode().partition("<body")[2].partition(">")[2]); r.close()
        for p in r.out:
            p["c"] = trim(p["c"])
            for at, wrong, right in MEND:
                if at in (None, n):
                    for m in reversed(list(re.finditer(wrong, text_of(p["c"])))): p["c"] = swap(p["c"], m.start(), m.end(), m.expand(right))
            if 193 <= n <= 225:
                for m in reversed(list(re.finditer(BROKEN, text_of(p["c"])))): p["c"] = [x for i, x in enumerate(p["c"]) if not (m.start() <= i < m.end() and x[0] == "-")]
                for m in reversed(list(re.finditer(r"\bcomer\b", text_of(p["c"])))): p["c"] = swap(p["c"], m.start(), m.end(), "corner")
        return r.out, r.img

    # Building

    def chapter(self, title, part=None, by="", **extra):
        c = {"id": f"c{len(self.chapters) + 1}", "label": "", "title": title, "part": part, "epigraph": None, "sections": [], **({"by": by} if by else {})}
        self.chapters.append(c); self.section(title, **extra)

    def section(self, title, **extra):
        self.close(); c = self.chapters[-1]; self.feet = []
        c["sections"].append({"id": f"{c['id']}.{len(c['sections']) + 1}", "title": title, "page": 1, "blocks": [], **extra})

    def close(self):
        """Put the section's notes at its end."""
        for mark, chars in getattr(self, "feet", []): self.put("p", plain(mark, "sup") + plain(" ") + chars, fn=1)
        self.feet = []

    def put(self, t, chars=None, **more):
        s = next(c for c in reversed(self.chapters) if c["sections"])["sections"][-1]
        b = {"t": t, "id": f"{s['id']}.{len(s['blocks']) + 1}", "page": 1, **({"r": squash(chars)} if chars is not None else {}), **more}
        s["blocks"].append(b); return b

    def picture(self, n, caption=None):
        ps, imgs = self.read(n)
        for src, w, h in imgs:
            if h == 14: continue            # an ornament
            name = Path(src).stem + ".png"; pymupdf.Pixmap(self.z.read(f"Ops/{src}")).save(self.out / "fig" / name)
            words = next(text_of(p["c"]) for p in ps if p["k"] in ("p17", "p18", "p19") and p["c"])
            self.put("fig", src=name, w=round(w / 1.62), h=round(h / 1.62), alt=words, ex=False, photo=1); self.put("cap", plain(words))

    def note(self, chars):
        key = f"n{len(self.terms) + 1}"; mark = str(len(self.feet) + 1)
        text = text_of(chars); m = re.match(r"\s*(\[\s*)?(Note ?\d?:?\s*(1\. )?|\*\s*)?", text); chars = chars[m.end():]
        while chars and chars[-1][0] in "] ": chars.pop()
        for m in reversed(list(re.finditer(r"\s*\(?Author’s [Ff]ootnote,? ?(\d*)\.?\)?$", text_of(chars)))): chars = chars[:m.start()] + plain(f" (Author’s footnote{', ' + m[1] if m[1] else ''})")
        self.terms[key] = {"term": mark, "def": squash(chars)}; self.feet.append((mark, chars))
        return plain(mark, "sup", f"term:{key}")

    # Reading

    CALL = re.compile(r"\s*\[(?:See )?[Nn]ote(?: \d)?,? (?:below\.?|at end of paragraph)\]")

    def notes(self, n, ps):
        """Take the bracketed notes out from among the paragraphs, and number the places they belong to."""
        out, calls, held = [], [], None
        def settle(chars):
            if calls: p, at = calls.pop(0)
            else: p, at = out[-1], None
            star = re.search(r"\*", text_of(p["c"])) if at is None else None
            p.setdefault("notes", []).append((at if at is not None else star.start() if star else len(p["c"]), 1 if star else 0, chars))
        for p in ps:
            t = text_of(p["c"])
            if held is not None: held += plain("\n") + p["c"]
            elif re.match(r"\[(Note|\*)", t) and not t.startswith("[Note: This essay was originally") or t.startswith("[It is a curious but"): held = list(p["c"])
            if held is not None:
                if text_of(held).rstrip().endswith("]"): settle(held); held = None
                continue
            while m := self.CALL.search(text_of(p["c"])): p["c"] = swap(p["c"], m.start(), m.end(), []); calls.append((p, m.start()))
            out.append(p)
            if n in range(118, 145) or n in range(193, 207) or n in ESSAYS:                # a note inside its paragraph
                while m := re.search(r"\s*\[(?:(?=Note: (?!This essay))|(?!The Allies|Homage|He had|Ministry|ASSIGN|Note)(?=[A-Z]))[^\]]{36,}\]", text_of(p["c"])):
                    p.setdefault("notes", []).append((m.start(), 0, trim(p["c"][m.start():m.end()]))); p["c"] = swap(p["c"], m.start(), m.end(), [])
        if calls or held: self.problems.append(("a note without its place", n, len(calls), held))
        return out

    def body(self, n, ps, opening=True):
        ps = self.notes(n, ps); i = 0; first = opening
        verse, signs, lists = VERSE.get(n, []), SIGNS.get(n, []), LISTS.get(n, [])
        starts = lambda i, group: next((g for g in group if text_of(ps[i]["c"]).startswith(g[0])), None)
        def until(i, last):
            if isinstance(last, int): return i + last - 1
            j = i
            while not text_of(ps[j]["c"]).startswith(last):
                j += 1
                if j == len(ps) or j > i + 60: self.problems.append(("no such end", n, last)); return i
            return j
        while i < len(ps):
            p = ps[i]; t = text_of(p["c"])
            if not re.search(r"\w", t):
                if t == "* * *": self.put("p", plain("* * *"), mid=1)
                i += 1; continue
            if g := starts(i, verse) or starts(i, signs):
                j = until(i, g[1]); lines = []
                for k, q in enumerate(ps[i:j + 1]):
                    if lines: lines += plain("\n\n" if len(g) > 2 and k % g[2] == 0 else "\n")
                    lines += self.caps.fix(q["c"], n) if g in verse else q["c"]
                self.put("p", lines, verse=1, **{"in": 1}); (verse if g in verse else signs).remove(g); i = j + 1; first = False; continue
            if g := starts(i, TABLES.get(n, [])):
                j = until(i, g[1]); self.table([text_of(q["c"]) for q in ps[i:j + 1]]); TABLES[n].remove(g); i = j + 1; continue
            if g := starts(i, lists):
                j = until(i, g[1])
                for q in ps[i:j + 1]:
                    m = re.match(r"(\(?\w+[.)]) ?", text_of(q["c"])); self.put("p", self.caps.fix(q["c"][m.end():], n) if m else q["c"], **{"in": 1, **({"mk": m[1]} if m else {})})
                lists.remove(g); i = j + 1; continue
            chars = p["c"]
            if first:
                first = False
                if m := re.match(r"[A-Z]{2,}\b( I\b)?", t):
                    chars = swap(chars, 0, m.end(), m[0][0] + m[0][1:].lower().replace(" i", " I"))
            chars = self.caps.fix(chars, n, keep=[at for at, _, _ in p.get("notes", [])])
            for at, cut, words in sorted(p.get("notes", []), key=lambda x: x[0]): p.setdefault("called", []).append((at, cut, self.note(self.caps.fix(words, n))))
            for at, cut, mark in reversed(p.get("called", [])): chars = swap(chars, at, at + cut, mark)
            if p["k"] == "p23": self.put("p", chars, verse=1, **({} if n in POEMS else {"in": 1}))
            elif p["k"] in ("p7", "p18") or n in ESSAYS and t.isupper(): self.put("h2", plain(titled(t) if n in ESSAYS else text_of(chars)))
            else: self.put("p", chars)
            i += 1

    def table(self, lines):
        """A household budget: the last figures of each line are its columns."""
        rows = []
        lines = [re.sub(r"(^|\s)1/2\b", r"\1½", s) for s in lines if re.search(r"\w", s)]
        money = lines[0].split() if re.fullmatch(r"(£ )?s\. d\.", lines[0]) else None
        if money: rows.append(["", *money])
        elif lines[0] == "per week": rows.append(["", "per week"])
        for s in lines[1:] if rows else lines:
            if money:
                label, figures = re.match(r"(.*?)((?: £?\d+(?: ½)?)+)$", s).groups(); cells = re.sub(r" ½", "½", figures).split()
                rows.append([label, *[""] * (len(money) - len(cells[-len(money):])), *cells[-len(money):]])
                if len(cells) > len(money): rows[-1][1] = " ".join(cells[:len(cells) - len(money) + 1])
            else: rows.append(list(re.match(r"(.*?) ((?:\d+s\.(?: \d+d\.)?)|\d+)$", s).groups()))
        self.put("table", rows=[[[[c, "b" if r[0] == "Total" else ""]] if c else [] for c in r] for r in rows])

    def run(self):
        plan = self.plan; a, z = plan["files"]; part = None
        self.chapter("About this book" if plan["year"] else "About these " + plan["title"].lower(), by="The publisher’s introduction", extra=1)
        for n in plan["about"]:
            ps, _ = self.read(n)
            for p in ps:
                if p["k"] in ("p20", "p21") and p["c"]: self.put("p", p["c"])
        for n in plan["about"]: self.picture(n)
        for n in range(a, z + 1):
            part = plan.get("parts", {}).get(n, part)
            if n in SKIP: continue
            ps, _ = self.read(n); head = " ".join(text_of(p["c"]) for p in ps if p["tag"] != "p"); ps = [p for p in ps if p["tag"] == "p"]
            self.open(n, head, part)
            if n == 15:
                quote = ps[:3]; ps = ps[3:]
                self.chapters[-1]["epigraph"] = [{"q": [["This desert inaccessible\nUnder the shade of melancholy boughs", ""]], "by": [["As You Like It", "i"]]}]
                if text_of(quote[2]["c"]) != "As you like it.": self.problems.append(("epigraph", n))
            if n == 144: ps = ps[1:]                          # its title
            if n in ESSAYS or n in range(44, 49): self.divided(n, ps)
            else: self.body(n, ps)
            self.problems += [("not found", n, left) for places in (VERSE, SIGNS, LISTS, TABLES) for left in places.get(n, [])]
            if n == 300:
                for x in LIFE: self.picture(x)
        self.close()
        draw_cover(plan, self.out / "fig/cover.png", self.z)
        book = {"id": plan["id"], "title": plan["title"], "author": FOLDER, "edition": f"First published in {plan['year']}. {EDITION}" if plan["year"] else EDITION, "folder": FOLDER, "linked": True,
                "answers": {}, "answersIntro": [], "terms": self.terms, "chapters": self.chapters, "pageOffset": 0, "start": self.chapters[1]["sections"][0]["id"]}
        (self.out / "book.json").write_text(json.dumps(book, ensure_ascii=False, separators=(",", ":")))
        return {**book, "problems": self.problems}

    def open(self, n, head, part):
        if n == 144: return self.chapter("The Principles of Newspeak", part)
        if n in ESSAYS or n > 294:
            head = TITLES.get(head) or (titled(head) if head.isupper() or n in ESSAYS else head)
            m = re.fullmatch(r"(.*?) \((\d{4})\)", head)
            return self.chapter(m[1] if m else head, part, m[2] if m else "")
        self.chapter(f"Chapter {head}" if head.isdigit() else head.capitalize() if head.upper().startswith("CHAPTER") else head, part)

    def divided(self, n, ps):
        """A chapter in numbered sections, or an essay with another behind it."""
        run, opening = [], True
        def flush():
            nonlocal run, opening
            if run: self.body(n, run, opening); opening = False
            run = []
        i = 0; upper = ""; blank = False
        while i < len(ps):
            t = text_of(ps[i]["c"])
            if t in HIDDEN:
                flush(); self.open(n, t, "Essays"); opening = True
            elif n == 257 and (m := re.fullmatch(r"(?:Part|PART) (I+):? ?(.*)", t)):
                flush(); upper = f"Part {m[1]}"; name = m[2]
                if not name: i += 1; name = text_of(ps[i]["c"])
                upper += ": " + titled(name.upper()); self.name(upper)
            elif re.fullmatch(r"\d+\.?|[IVX]+\.?|[ivx]+\.?", t):
                flush(); t = t.rstrip("."); s = self.chapters[-1]["sections"][-1]
                if n == 257: self.name(f"{upper.split(':')[0]}, {t}") if t != "i" else None
                elif s["blocks"] or t not in ("1", "I"): self.name(t)
            else: run.append(ps[i])
            i += 1
        flush()

    def name(self, title):
        s = self.chapters[-1]["sections"][-1]
        if s["blocks"]: self.section(title)
        elif len(self.chapters[-1]["sections"]) == 1 and s["title"] == self.chapters[-1]["title"] or s["title"] != title: s["title"] = title


def find(path):
    if Path(path).suffix.lower() != ".epub": return False
    try: z = zipfile.ZipFile(path); opf = z.read("Ops/content.opf").decode()
    except Exception: return False
    return "Complete Works of George Orwell" in opf and "Delphi Classics" in opf and "Ops/303.html" in z.namelist()

def run(path, shelf):
    capitals = Capitals(zipfile.ZipFile(path))
    return [Importer(path, shelf, plan, capitals).run() for plan in BOOKS]
