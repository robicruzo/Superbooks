"""A Critical Introduction to Knowledge-How by J. Adam Carter and Ted Poston, from Bloomsbury's EPUB.

A note opens where its number stands, and the notes are also a chapter at the back. The study questions that close
each chapter have room for answers; the book gives none of its own. The index says "here" for every page, so the
page numbers are put back. Three tables are pictures in the EPUB, and are typed out below.
"""
import json, re, zipfile
from pathlib import Path, PurePosixPath
import pymupdf
from html.parser import HTMLParser
from common import squash
from import_dostoyevsky import text_of, trim
from import_overy import Importer as Overy, plain

ISBN = "9781472509871"
# The EPUB breaks lines in the middle of words. After these words, though, the break is a space.
WHOLE = {"to", "hesitate", "amnestic", "intending", "involved", "how", "wet", "conduct", "that", "in", "under"}
MEND = {'Cf<span class="italic">.</span>Stanley': "Cf. Stanley", '<span class="italic">pace</span>Poston': '<span class="italic">pace</span> Poston', 'chicago visitor<span class="italic">or</span>': 'chicago visitor <span class="italic">or</span>',
        'or<span class="italic"> Laws.</span>': 'or <span class="italic">Laws.</span>', "Nor-mativity": "Normativity", "knowledge.<br/>So,.": "knowledge. So,", "2011a )": "2011a)",
        "2015 )": "2015)", "( 1999)": "(1999)", "(1‘)": "(1ʹ)", ")*\t": ")\t*", "594–8211.": "594–626.", "5.3.2 ’The": "5.3.2 ‘The"}
A, B = "Knowing how to <i>φ</i>", "Knowing how one <i>φ</i>s"
TABLES = {
    "tab1.jpg": [(A, "Engaged"), (B, "Detached"), ("Pat (who is a skier)", "Engaged"), ("Albert (who is not a skier)", "Detached"), ("Pat", A), ("Albert", B)],
    "tab2.jpg": [(A, "Engaged"), (B, "Detached"), ("Kamil (who can do the jumps)", "Engaged"), ("Pat (who cannot do the jumps)", "Detached"), ("Kamil", A), ("Pat", B)],
    "tab3.jpg": [("Beat 1", "R arm straight out, in front of you, palm down."), ("Beat 2", "L arm straight out, in front of you, palm down."), ("Beat 3", "R arm straight out, in front of you, palm up."),
                 ("Beat 4", "L arm straight out, in front of you, palm up."), ("Beat 5", "R hand grasps inside of the L arm, at the elbow."), ("Beat 6", "L hand grasps inside of the R arm, at the elbow."),
                 ("Beat 7", "R hand behind R back of neck."), ("…", "…"), ("Beat 16", "Clap and turn 90 degree to the right!")]}
FIGURES = {"fig1.jpg": "The language faculty: a lexicon, combinatorial procedures, construction lists, and expressions, each joined to the next",
           "fig2.jpg": "A tree of questions. Is the performance successful vis-à-vis its aim? If yes, is it skilful? If yes, is it successful because skilful? If yes, it is an achievement."}
MARK = re.compile(r"(•|\(\d+[aʹ’]?\)|\([ivx]+\)|\([a-hA-C]\)|\d)(?:\s|(?=\*))")


class Reader(HTMLParser):
    """One file of the EPUB as paragraphs, pictures and tables, with every link kept as a mark: "@file#id"."""
    def __init__(self, file):
        super().__init__(); self.file, self.out, self.on, self.stack, self.page, self.ids, self.table = file, [], None, [], None, [], None

    def add(self, tag, k, **more):
        p = {"tag": tag, "k": k, "c": [], "ids": self.ids, "page": self.page, **more}; self.ids = []; self.out.append(p)
        return p

    def handle_starttag(self, tag, attrs):
        a = dict(attrs); k = a.get("class", "")
        if tag == "img": self.add("img", k, src=PurePosixPath(a["src"]).name)
        if tag == "table": self.table = self.add("table", k, rows=[])
        if tag == "tr": self.table["rows"].append([])
        if tag == "td": self.on = {"c": [], "ids": []}; self.table["rows"][-1].append(self.on)
        elif tag == "p" and self.table is None and k != "image-fig": self.on = self.add(tag, k)
        if a.get("id"):
            if m := re.match(r"page_(\d+)$", a["id"]):
                self.page = int(m[1])
                if self.on and "page" in self.on and not text_of(self.on["c"]).strip(): self.on["page"] = self.page
            (self.on if self.on else {"ids": self.ids})["ids"].append(f"{self.file}#{a['id']}")
        mark = "i" if tag == "i" or "italic" in k.lower() else "b" if tag == "b" or k == "bold" else tag if tag in ("sup", "sub") else "sc" if "Smallcaps" in k else None
        if tag == "a" and "#" in a.get("href", "") and "contents." not in a["href"]: mark = "@" + a["href"].replace(".xhtml", "")
        if tag not in ("img", "br", "link", "meta"): self.stack.append((tag, mark))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in ("img", "br", "link", "meta"): self.handle_endtag(tag)

    def handle_endtag(self, tag):
        while self.stack and self.stack.pop()[0] != tag: pass
        if tag == "table": self.table = None
        if tag == "td" or tag == "p" and self.table is None: self.on = None

    def handle_data(self, data):
        if self.on is None: return
        marks = tuple(dict.fromkeys(m for _, m in self.stack if m))
        if any(m.startswith("@notes") for m in marks): marks = tuple(m for m in marks if m[0] == "@")
        elif "sup" in marks and not data.strip(): return            # the EPUB's own layout, not a space
        data = re.sub(r"([A-Za-z]+)\n(?=[a-z])", lambda m: m[1] + (" " if m[1] in WHOLE else ""), data).replace("\xad", "")
        self.on["c"] += [(ch, marks) for ch in re.sub(r"\s+", " ", data)]


def raised(m): return "sup" in m or any(x.startswith("@notes") for x in m)

def tidy(chars):
    """No space before a raised character, or before punctuation."""
    out = []
    for i, (ch, m) in enumerate(chars):
        if ch == " ":
            after = next(((c, n) for c, n in chars[i + 1:] if c != " "), None)
            if after and raised(after[1]) or out and "sup" in out[-1][1] and after and after[0] in ":,.;)": continue
            if after and out and (after[0] in ",;:)" or after[0] == "." and not text_of(chars[i + 1:]).lstrip()[1:2] in (".", " .")) and out[-1][0] not in "…=.": continue
        out.append((ch, m))
    return trim(out)


class Importer(Overy):
    def __init__(self, src, shelf):
        super().__init__(src, shelf)
        self.out = Path(shelf) / "knowhow"; (self.out / "fig").mkdir(parents=True, exist_ok=True); self.numbers = {}

    def read(self, name):
        t = self.z.read(f"OEBPS/xhtml/{name}.xhtml").decode()
        for a, b in MEND.items():
            if a in t: self.mended.add(a); t = t.replace(a, b)
        if name == "chapter2": t = t.replace('id="page_124"', 'id="page_34"')       # misnumbered in the EPUB, where the index has it too
        if name == "index": t = t.replace("chapter2.xhtml#page_124", "chapter2.xhtml#page_34")
        r = Reader(name); r.page = self.page; r.feed(t); r.close(); self.page = r.page
        for p in r.out: p["c"] = tidy(p["c"])
        out, ids = [], []
        for p in r.out:
            if p["tag"] == "p" and not text_of(p["c"]): ids += p["ids"]; continue
            p["ids"] += ids; ids = []; out.append(p)
        return out

    def run(self):
        self.chapter("Acknowledgements"); head, *ps = self.read("ack"); self.section("Acknowledgements", head, extra=1)
        for p in ps: self.put(p, "p", p["c"])
        for n in range(1, 9): self.main(self.read(f"chapter{n}"))
        self.endnotes()
        self.page = 231; self.chapter("Bibliography", "Back matter"); head, *ps = self.read("bibliography"); self.section("Bibliography", head, extra=1)
        for p in ps: self.put(p, "p", p["c"], hang=1)
        self.index(); self.link()
        self.problems += [("not found", a) for a in MEND if a not in self.mended]
        pymupdf.Pixmap(self.z.read("OEBPS/images/cover.jpg")).save(self.out / "fig/cover.png")
        book = {"id": "knowhow", "title": "A Critical Introduction to Knowledge-How", "author": "J. Adam Carter and Ted Poston", "edition": "Bloomsbury Academic, 2018", "linked": True, "answers": {}, "answersIntro": [],
                "terms": self.terms, "chapters": self.chapters, "pageOffset": 0, "start": self.chapters[1]["sections"][0]["id"]}
        (self.out / "book.json").write_text(json.dumps(book, ensure_ascii=False, separators=(",", ":")))
        return {**book, "problems": self.problems}

    def main(self, ps):
        number, title = (text_of(p["c"]) for p in ps[:2])
        self.chapter(title, "Chapters", f"Chapter {number}"); c = self.chapters[-1]
        rest = ps[2:]; ids = ps[0]["ids"] + ps[1]["ids"]
        page = next(int(i.split("page_")[1]) for i in ids if "page_" in i)
        if rest[0]["k"] == "EPG":
            c["epigraph"] = [{"q": rest[0]["c"], "by": rest[1]["c"]}]; rest = rest[2:]
        if rest[0]["k"] == "H1": rest[0]["ids"] += ids
        else: self.section(title, {"page": page, "ids": ids})
        self.numbers[f"Chapter {number}"] = f"{c['id']}.1"; self.asked = None
        for i, p in enumerate(rest): self.block(p, rest[i - 1] if i else None)

    def block(self, p, before):
        k, s = p["k"], self.chapters[-1]["sections"][-1] if self.chapters[-1]["sections"] else None
        text = text_of(p["c"])
        if k in ("H1", "H2"):
            n, title = re.match(r"(?:([\d.]+) )?(.+)", text).groups(); n = n or ""
            deep = n.count(".") == 2                                # 5.2.1 is set as if it were 5.3
            if deep and not s["blocks"]:                            # nothing stands between 5.3 and 5.3.1, so they share a page
                self.numbers[f"Section {n}"] = (p, self.put(p, "h2", [(ch, ()) for ch in text])); return
            self.section(f"{n} {title}".strip(), p, **({"sub": 1} if deep else {})); self.numbers[f"Section {n}"] = self.chapters[-1]["sections"][-1]["id"]
            self.asked = None
            if title == "Study questions":
                s = self.chapters[-1]["sections"][-1]
                self.asked = {"t": "box", "kind": "exercise", "id": f"{s['id']}.1", "page": p["page"], "title": s["title"], "ex": n, "blocks": []}; s["blocks"].append(self.asked)
            return
        if self.asked:
            m = re.match(r"(\d+) ", text); b = {"t": "p", "id": f"{self.asked['id']}.{len(self.asked['blocks']) + 1}", "page": p["page"], "c": p["c"][m.end():], "mk": f"{m[1]}."}
            self.asked["blocks"].append(b); self.mark(p, f"{s['id']}/{b['id']}"); return
        if p["tag"] == "img":
            if p["src"] in TABLES:
                rows = [[self.typed(c) for c in r] for r in TABLES[p["src"]]]; self.put(p, "table", rows=rows); return
            pix = pymupdf.Pixmap(self.z.read(f"OEBPS/images/{p['src']}")); name = p["src"].replace(".jpg", ".png"); pix.save(self.out / "fig" / name)
            b = self.put(p, "fig", src=name, w=round(pix.width * .7), h=round(pix.height * .7), ex=False, alt=FIGURES[p["src"]])
            if before and before["k"] == "FC": s["blocks"][-2:] = [b, s["blocks"][-2]]; self.renumber()
            return
        if p["tag"] == "table":
            rows = [[tidy(c["c"]) for c in r] for r in p["rows"]]; rows[0] = [[(ch, ("b",)) for ch, _ in c] for c in rows[0]]
            self.put(p, "table", rows=rows); return
        if k in ("TT", "FC"):
            b = self.put(p, "cap", p["c"]); m = re.match(r"(Table|Figure) [\d.]*\d", text.replace("FIGURE", "Figure")); self.numbers[m[0]] = (p, b); return
        if k == "H3" or k == "TXT-con" and all("i" in m for ch, m in p["c"] if ch != " "): self.put(p, "h2", plain([(ch, tuple(x for x in m if x != "b")) for ch, m in p["c"]]) if k != "H3" else [(ch, tuple(x for x in m if x != "b")) for ch, m in p["c"]]); return
        if k.startswith("TX"): self.put(p, "p", p["c"]); return
        chars = p["c"]; m = MARK.match(text)
        if m: self.put(p, "p", chars[m.end():], mk=m[1], **({"in": 1} if k[0] == "E" or m[1][0] == "(" and m[1][1] in "bcdefgh" and before and re.match(r"(\d )?\([a-h]\) ", text_of(before["c"])) else {})); return
        if k[0] == "E" and (m := re.match(r"[a-z][a-z ]+?(?=[.:]| [A-Z])", text)):      # the name of a case, in small capitals
            chars = [(ch, (*ms, "sc")) for ch, ms in chars[:m.end()]] + chars[m.end():]
        self.put(p, "p", chars, **{"in": 1})

    def typed(self, s): return [(ch, ("i",) if i % 2 else ()) for i, part in enumerate(re.split(r"</?i>", s)) for ch in part]

    def endnotes(self):
        self.page = 215; self.chapter("Notes", "Back matter")
        for p in self.read("notes")[1:]:
            if p["k"] == "H1": self.section(text_of(p["c"]), p, extra=1); continue
            chars = p["c"]; m = re.match(r"(\d+) ", text_of(chars)); key = f"n{len(self.terms) + 1}"
            back = next(x for x in chars[0][1] if x[0] == "@"); rest = chars[m.end():]
            self.terms[key] = {"term": m[1], "def": rest}
            for i in p["ids"]: self.byid[i] = key
            self.put(p, "p", [(ch, (back,)) for ch in m[1]] + [(".", ()), (" ", ())] + rest, hang=1)

    def index(self):
        self.page = 243; self.chapter("Index", "Back matter"); head, *ps = self.read("index"); self.section("Index", head, extra=1)
        for p in ps:
            chars, i = [], 0
            while i < len(p["c"]):                                  # "here" becomes the page it leads to
                to = next((m for m in p["c"][i][1] if m[0] == "@"), None)
                if to and text_of(p["c"][i:i + 4]) == "here": chars += [(ch, p["c"][i][1]) for ch in to.split("page_")[1]]; i += 4
                else: chars.append(p["c"][i]); i += 1
            self.put(p, "p", chars, hang=1, **({"in": int(p["k"][4]) - 1} if p["k"][4] != "1" else {}), **({"gap": 1} if p["k"].endswith("F") else {}))

    def link(self):
        """A note's number in the text opens the note. Every other link leads to its place in the book."""
        where = {n: to if isinstance(to, str) else f"{to[1]['id'].rsplit('.', 1)[0]}/{to[1]['id']}" for n, to in self.numbers.items()}; called = {}
        def marks(ms):
            out = []
            for m in ms:
                if m[0] != "@": out.append(m)
                elif m.startswith("@notes#chapter"):
                    key = self.byid.get(m[1:])
                    if key: called[key] = 1; out += ["sup", f"term:{key}"]
                    else: self.problems.append(("no note", m))
                elif m[1:] in self.at: out.append(f"to:{self.at[m[1:]]}")
                else: self.problems.append(("nowhere", m))
            return tuple(out)
        def runs(chars, body=False):
            if body:                                                # but not "Chapter 2 of The Concept of Mind", or "his Chapter 3"
                for m in re.finditer(r"(?<!his )([Cc]hapter|Section|Table|Figure) (\d(?:\.\d+)*)(?! of [A-Z])", text_of(chars)):
                    to = where.get(f"{m[1].capitalize()} {m[2]}") or where.get(f"Section 4.{m[2]}")       # chapter 4 calls its section 4.3 "Section 3"
                    if to: chars[m.start():m.end()] = [(ch, (*ms, f"to:{to}")) for ch, ms in chars[m.start():m.end()]]
                    else: self.problems.append(("unlinked", text_of(chars)[max(0, m.start() - 30):m.end() + 30]))
            return squash([(ch, marks(ms)) for ch, ms in chars])
        for c in self.chapters:
            for e in c["epigraph"] or []: e["q"], e["by"] = runs(e["q"]), runs(e["by"])
            for s in c["sections"]:
                body = c["title"] not in ("Bibliography", "Index") and "Further reading" not in s["title"]
                for b in [x for b in s["blocks"] for x in (b["blocks"] if b["t"] == "box" else [b])]:
                    if "c" in b: b["r"] = runs(b.pop("c"), body and b["t"] != "cap")
                    if "rows" in b: b["rows"] = [[runs(cell) for cell in row] for row in b["rows"]]
        for t in self.terms.values(): t["def"] = runs(t["def"], True)
        self.problems += [("uncalled note", k, t["term"]) for k, t in self.terms.items() if k not in called]


def find(path):
    if Path(path).suffix.lower() != ".epub": return False
    try: return f"isbn:{ISBN}" in zipfile.ZipFile(path).read("OEBPS/content.opf").decode()
    except Exception: return False
