"""Albert O. Hirschman, from Harvard's EPUBs: Exit, Voice, and Loyalty and The Rhetoric of Reaction.

A note opens where its number stands. Footnotes are also listed under their section; the
numbered notes of The Rhetoric of Reaction are also a chapter at the back, as in the book.
"""
import json, re, zipfile
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
import pymupdf
from common import squash
from import_dostoyevsky import text_of, trim

FOLDER = "Albert O. Hirschman"
OFFSET = 20         # so that the preface, on pages in roman numerals, comes before page 1
BOOKS = {
    "0-674-27660-4": dict(id="hirschman-exit", title="Exit, Voice, and Loyalty: Responses to Decline in Firms, Organizations, and States", edition="Harvard University Press, 1970",
        root="OPS/xhtml/", cover="OPS/images/0674276604.jpg", files=[
            ("preface.html", None), *[(f"chapter0{n}.html", "Chapters") for n in range(1, 10)], *[(f"appendix{x}.html", "Appendixes") for x in "abcde"], ("index.html", "Back matter")],
        mend={'Om-<span class="superscript">v</span> idsman': "Ombudsman", "C. E. Lind-blom": "C. E. Lindblom", "messi-ness": "messiness", "lightheart-edly": "lightheartedly", "being<a id=\"page_2\"/> un-changed": "being <a id=\"page_2\"/>unchanged",
              "mis-behavior": "misbehavior", "Struc-ture": "Structure", "Re-publican": "Republican", "ideolo-gies": "ideologies", "An-nual": "Annual", "mar-ket": "market", "trans-portation": "transportation", "Mac-Bird!": "MacBird!",
              "ofGrowth": "of Growth", "ChicagoPress": "Chicago Press", "onDuopoly": "on Duopoly", "thestrengthening": "the strengthening", "hismodification": "his modification", "nontotal itarian": "nontotalitarian",
              "eZit": "eXit", "Neiv York": "New York", "II Canzoniere": "Il Canzoniere", "llln": '<a href="chapter08.html#page_111">111n</a>', "‘149": '<a href="appendixe.html#page_149">149</a>', "economy, 910": 'economy, <a href="chapter01.html#page_9">9–10</a>'}),
    "40203eec-a1c9-476a-9caa-d282ec26a141": dict(id="hirschman-rhetoric", title="The Rhetoric of Reaction: Perversity, Futility, Jeopardy", edition="Harvard University Press, 1991",
        root="text/", cover="cover.jpeg", files=[
            ("part0006.html", None), *[(f"part00{n:02}.html", "Chapters") for n in range(7, 14)], *[(f"part00{n}.html", "Back matter") for n in (15, 16, 17)]],
        mend={"con-spicuousness": "conspicuousness", "postrevo-lutionary": "postrevolutionary"}),
}
NUMBERS = ["ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN"]
NOTE = {"footnote", "footnote1", "fnote", "fnote-t", "endnote", "endnote1"}
MARK = re.compile(r"\s*(\d+(?=\.)|\*|[a-z](?= ))\.? *")
MORE = {"footnotea", "param", "find"}               # what follows the first paragraph of a note
VERSE = {"param", "para-inde"}
# The formulas printed inside a line, which the EPUB has as pictures: what each says
FORMULAS = {"f0134-01": "[p, ≧Qx; (1 − p), <Qx]", "f0134-02": "≧Qx", "f0134-03": "<Qx"}
ALT = {"f0064-01": "Discontent of A, of B, and in the aggregate", "f0090-01": "Quality against quantity bought", "f0121-01": "Table of organizations by exit and voice", "f0122-01": "Table of organizations by what decline arouses and what they respond to",
       "00001": "Table of the three theses by epoch, with their spokesmen"}


def number(page):
    if page.isdigit(): return int(page) + OFFSET
    v = [{"i": 1, "v": 5, "x": 10}[c] for c in page]
    return sum(-a if a < b else a for a, b in zip(v, v[1:] + [0]))


class Reader(HTMLParser):
    """One file of the EPUB as paragraphs, headings and tables, with every link kept as a mark: "@file#id"."""
    def __init__(self, file):
        super().__init__(); self.file, self.out, self.on, self.stack, self.page, self.ids, self.table = file, [], None, [], None, [], None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs); k = a.get("class", "")
        if a.get("id"):
            (self.on["ids"] if self.on else self.ids).append(a["id"])
            if m := re.match(r"page_(\d+|[ivx]+)$", a["id"]):
                self.page = number(m[1])
                if self.on and not text_of(self.on["c"]).strip(): self.on["page"] = self.page
        if tag == "table": self.table = {"tag": "table", "k": "", "rows": [], "ids": self.ids, "page": self.page}; self.ids = []; self.out.append(self.table)
        if tag == "tr": self.table["rows"].append([])
        if tag in ("p", "h2", "h3", "h4", "td"):
            self.on = {"tag": tag, "k": k, "c": [], "ids": self.ids + ([a["id"]] if a.get("id") and a["id"] not in self.ids else []), "page": self.page}; self.ids = []
            if tag == "td": self.table["rows"][-1].append(self.on["c"]); self.table["ids"] = self.on["ids"] = self.table["ids"] + self.on["ids"]
            else: self.out.append(self.on)
        if tag == "img" and self.on is not None:
            name = PurePosixPath(a["src"]).stem
            if name in FORMULAS: self.on["c"] += [(c, (f"pic:{name}",)) for c in FORMULAS[name]]
            else: self.on["img"] = a["src"]
        mark = {"em": "i", "i": "i", "strong": "b", "sup": "sup", "sub": "sub"}.get(tag)
        if tag == "a" and a.get("href"):
            to, _, at = a["href"].partition("#"); mark = f"@{to or self.file}#{at}"
        if tag == "br" and self.on: self.on["c"].append((" " if self.on["tag"] != "p" else "\n", ()))
        elif tag not in ("img", "link", "meta", "br"): self.stack.append((tag, mark))

    def handle_endtag(self, tag):
        while self.stack and self.stack.pop()[0] != tag: pass
        if tag in ("p", "h2", "h3", "h4", "td"): self.on = None

    def handle_data(self, data):
        if self.on is None: return
        marks = tuple(dict.fromkeys(m for _, m in self.stack if m))
        self.on["c"] += [(ch, marks) for ch in re.sub(r"[ \t\r\n\xa0]+", " ", data)]


class Importer:
    def __init__(self, src, shelf, plan):
        self.z, self.plan, self.out = zipfile.ZipFile(src), plan, Path(shelf) / plan["id"]
        (self.out / "fig").mkdir(parents=True, exist_ok=True)
        self.chapters, self.at, self.notes, self.problems, self.mended, self.count, self.titled = [], {}, {}, [], set(), 0, set()

    def run(self):
        files = []; page = None
        for f, part in self.plan["files"]:
            r = Reader(f); r.page = page; t = self.z.read(self.plan["root"] + f).decode()
            r.feed(self.mend(t)); r.close(); page = r.page
            for p in r.out: p["file"] = f; p["page"] = p["page"] or 7
            files.append((f, part, r.out))
        self.problems += [("not found", w) for w in self.plan["mend"] if w not in self.mended]
        for f, part, ps in files: self.chapter(f, part, ps)
        self.link()
        cover = pymupdf.Pixmap(self.z.read(self.plan["cover"])); cover.save(self.out / "fig/cover.png")
        book = {"id": self.plan["id"], "title": self.plan["title"], "author": FOLDER, "edition": self.plan["edition"], "folder": FOLDER, "linked": True, "answers": {}, "answersIntro": [],
                "terms": self.terms, "chapters": self.chapters, "pageOffset": OFFSET, "start": next(c for c in self.chapters if c["part"])["sections"][0]["id"]}
        (self.out / "book.json").write_text(json.dumps(book, ensure_ascii=False, separators=(",", ":")))
        return {**book, "problems": self.problems, "notes": self.count}

    def mend(self, t):
        """Repair what the EPUB broke: words split where a printed line or page ended, and a few misread."""
        for a, b in self.plan["mend"].items():
            if a in t: self.mended.add(a); t = t.replace(a, b)
        return re.sub(r'(?<![^\W\d_])(Com|devas|Dah|conser) (<a id="page_\d+"[^>]*></a>)(?=[a-z])', r"\2\1", t)

    def put(self, p, t, chars=None, **more):
        s = self.chapters[-1]["sections"][-1]
        b = {"t": t, "id": f"{s['id']}.{len(s['blocks']) + 1}", "page": p["page"], **({"c": chars} if chars is not None else {}), **more}
        s["blocks"].append(b); self.mark(p, f"{s['id']}/{b['id']}")
        return b

    def mark(self, p, to):
        for i in p["ids"]: self.at[f"{p['file']}#{i}"] = to

    def picture(self, p):
        name = PurePosixPath(p["img"]).stem
        path = str(PurePosixPath(self.plan["root"]).parent / "images" / PurePosixPath(p["img"]).name)
        pix = pymupdf.Pixmap(self.z.read(path)); pix.save(self.out / "fig" / f"{name}.png")
        return dict(src=f"{name}.png", w=round(pix.width / 1.62), h=round(pix.height / 1.62), ex=False, alt=ALT.get(name, ""))

    def chapter(self, f, part, ps):
        # Set the footnotes aside; each goes under the section that calls it.
        body, feet = [], []
        for p in ps:
            if f != "part0015.html" and (p["k"] in NOTE and MARK.match(text_of(p["c"])) or feet and (p["k"] in MORE or p["k"] in NOTE or p["k"] == "fimage")):
                if p["k"] in NOTE and MARK.match(text_of(p["c"])): feet.append([p])
                else: feet[-1].append(p)
            else: body.append(p)
        cid = f"c{len(self.chapters) + 1}" if f not in ("index.html", "part0017.html") else "index"
        c = {"id": cid, "label": "", "title": "", "part": part, "epigraph": None, "sections": []}; self.chapters.append(c)
        extra = {"extra": 1} if cid == "index" or f == "part0015.html" else {}
        def section(title, p): c["sections"].append({"id": f"{cid}.{len(c['sections']) + 1}", "title": title, "page": p["page"], "blocks": [], **extra}); self.mark(p, c["sections"][-1]["id"])
        called = {}; prev = ""
        def calls(p):
            for _, ms in p.get("c", []):
                for m in ms:
                    if m[0] == "@": called.setdefault(m[1:], c["sections"][-1])
        for p in body:
            if p["tag"] == "table":
                b = self.put(p, "table", rows=[[trim(cell) for cell in row] for row in p["rows"]]); continue
            k, chars = p["k"], trim(p["c"]); text = text_of(chars)
            if "img" in p: self.put(p, "fig", **self.picture(p)); continue
            if not text: continue
            plain = "".join(ch for ch, m in chars if "sup" not in m).strip()
            if p["tag"] == "h2":
                if k == "chnum": c["label"] = f"Chapter {NUMBERS.index(plain) + 1}"; held = p; continue
                if k == "h2a": c["label"] = f"Chapter {plain}" if plain.isdigit() else plain.strip("."); held = p; continue
                c["title"] = plain
                if c["label"]: p["page"] = held["page"]; p["ids"] += held["ids"]
                section(plain, p); self.at[f"{f}#"] = c["sections"][0]["id"]; calls(p)
                for i in [m[1:] for _, ms in chars for m in ms if m[0] == "@"]: called[i] = {"top": c["sections"][0]}
                continue
            if k in ("endnotea", "endnoteb"):
                if c["sections"][0]["blocks"]: section(plain, p)
                else: c["sections"][0]["title"] = plain
                continue
            if p["tag"] == "h3" and not f.startswith("appendix"):
                if c["sections"][-1]["blocks"]: section(plain, p)
                else: c["sections"][-1]["title"] = plain; self.mark(p, c["sections"][-1]["id"])
                for i in [m[1:] for _, ms in chars for m in ms if m[0] == "@"]: called[i] = {"top": c["sections"][-1]}
                continue
            calls(p)
            if p["tag"] in ("h3", "h4"): self.put(p, "h3" if k == "h4a" and f != "part0009.html" else "h2", [(ch, ()) for ch in plain]); prev = text; continue
            last = c["sections"][-1]["blocks"][-1:]
            more = {}
            if k in NOTE:                               # the notes at the back
                self.note(p, chars); continue
            if k in VERSE:
                if last and last[0].get("verse"): last[0]["c"] += [("\n", ()), *chars]; self.mark(p, f"{c['sections'][-1]['id']}/{last[0]['id']}")
                else: self.put(p, "p", chars, verse=1, **{"in": 1})
                prev = text; continue
            if k in ("block", "ind-block"): more["in"] = 1
            # Exit, Voice, and Loyalty sets off a quotation only by the space above it. One follows a colon, and Steuart's runs to a second paragraph.
            if f.startswith("chapter") and (k in ("para-indt", "para-t") and prev.endswith(":") or text.startswith("The power of a modern prince")): more["in"] = 1
            if k.startswith("primary"): more["hang"] = 1
            if k in ("list", "para-numa", "para-numa1") or f == "appendixe.html" and re.match(r"\d\. ", text):
                m = re.match(r"(\w\.) ", text); more["mk"] = m[1]; chars = chars[m.end():]
                if k == "para-numa1": more["in"] = 1
            self.put(p, "cap" if k == "fcaption" else "attrib" if k == "right" else "p", chars, **more); prev = text
        self.feet(c, feet, called)

    def note(self, p, chars, foot=False):
        """A note as a paragraph, and as what opens from its number in the text."""
        t = text_of(chars); m = MARK.match(t); self.count += 1
        key = f"n{self.count}"; body = chars[m.end():]
        back = next((x for x in chars[m.start(1)][1] if x[0] == "@"), None)
        b = self.put(p, "p", [(ch, (back,) if back else ()) for ch in m[1]] + [("." if not foot else " ", ())] + ([(" ", ())] if not foot else []) + body, **({"fn": 1} if foot else {"hang": 1}))
        if foot: b["c"] = [(ch, ("sup", *ms) if i < len(m[1]) else ms) for i, (ch, ms) in enumerate(b["c"])]
        n = {"key": key, "mark": m[1], "c": list(body)}
        for i in p["ids"]:
            if not i.startswith("page_"): self.notes[f"{p['file']}#{i}"] = n
        return n

    def feet(self, c, feet, called):
        """Each footnote under the section that calls it, and in order; one called by a title comes first."""
        tops = {}
        for ps in feet:
            p = ps[0]; hit = next((called[f"{p['file']}#{i}"] for i in p["ids"] if f"{p['file']}#{i}" in called), None)
            if hit is None: self.problems.append(("uncalled note", p["file"], text_of(p["c"])[:50])); hit = c["sections"][-1]
            s = hit.get("top", hit); start = len(s["blocks"])
            held, c["sections"] = c["sections"], [s]
            n = self.note(p, trim(p["c"]), True)
            if "top" in hit: self.titled.add(n["key"])
            for q in ps[1:]:
                chars = trim(q["c"])
                if "img" in q: self.put(q, "fig", **self.picture(q)); continue
                n["c"] += [("\n" if q["k"] in VERSE else " ", ()), *chars]
                last = s["blocks"][-1]
                if q["k"] in VERSE and last.get("verse"): last["c"] += [("\n", ()), *chars]
                else: self.put(q, "p", chars, fn=1, **({"verse": 1, "in": 1} if q["k"] in VERSE else {}))
            c["sections"] = held
            if "top" in hit: tops.setdefault(s["id"], []).extend(s["blocks"][start:]); del s["blocks"][start:]
        for s in c["sections"]:
            if s["id"] not in tops: continue
            s["blocks"][:0] = tops[s["id"]]
            new = {}
            for i, b in enumerate(s["blocks"], 1): new[f"{s['id']}/{b['id']}"] = f"{s['id']}/{s['id']}.{i}"; b["id"] = f"{s['id']}.{i}"
            self.at = {k: new.get(v, v) for k, v in self.at.items()}

    def link(self):
        """A note's number in the text opens the note. Every other link leads to its place in the book."""
        used = set(self.titled)
        def marks(ms):
            out = []
            for m in ms:
                if m.startswith("pic:"):
                    pix = pymupdf.Pixmap(self.z.read(f"OPS/images/{m[4:]}.jpg")); pix.save(self.out / "fig" / f"{m[4:]}.png")
                    out.append(f"{m}:{pix.width / 2.2:.1f}x{pix.height / 2.2:.1f}:{4 if pix.width > 99 else 3.2}")
                elif m[0] != "@": out.append(m)
                elif m[1:] in self.notes and "back" not in ms: used.add(self.notes[m[1:]]["key"]); out += ["sup"] * ("sup" not in ms) + [f"term:{self.notes[m[1:]]['key']}"]
                elif m[1:] in self.at: out.append(f"to:{self.at[m[1:]]}")
                elif not m[1:].startswith(("contents.html", "part0005.html")): self.problems.append(("nowhere", m))
            return tuple(dict.fromkeys(out))
        def elsewhere(chars):
            """In "(Chicago, 1964), ch. 6" the chapter is another book's, though the EPUB links it to this one's."""
            for m in re.finditer(r"\d{4}\), ((?:ch|p)\. \d+)(\. In ch\. \d+)?", text_of(chars)):
                chars[m.start(1):m.end()] = [(ch, tuple(x for x in ms if x[0] != "@")) for ch, ms in chars[m.start(1):m.end()]]
            return chars
        def runs(chars): return squash([(ch, marks(m)) for ch, m in elsewhere(chars)])
        for c in self.chapters:
            for s in c["sections"]:
                for b in s["blocks"]:
                    if "c" in b: b["r"] = runs(b.pop("c"))
                    if "rows" in b: b["rows"] = [[runs(cell) for cell in row] for row in b["rows"]]
        notes = {n["key"]: n for n in self.notes.values()}
        self.terms = {k: {"term": n["mark"], "def": runs(n["c"])} for k, n in notes.items()}
        self.problems += [("uncalled note", k, n["mark"], text_of(n["c"])[:50]) for k, n in notes.items() if k not in used]


def find(path):
    """The EPUBs at this path that are books this importer knows."""
    path = Path(path); found = {}
    for f in sorted(path.rglob("*.epub")) if path.is_dir() else [path] if path.suffix.lower() == ".epub" else []:
        try: z = zipfile.ZipFile(f); opf = " ".join(z.read(n).decode() for n in z.namelist() if n.endswith(".opf"))
        except Exception: continue
        for key in BOOKS:
            if key in opf: found.setdefault(key, f)
    return found

def run(path, shelf): return [Importer(f, shelf, BOOKS[key]).run() for key, f in find(path).items()]
