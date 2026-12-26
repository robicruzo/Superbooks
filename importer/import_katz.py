"""Two more of Dostoyevsky's in Michael R. Katz's translation: The Idiot (Liveright) and Notes from Underground (Norton).

Both keep a chapter in a file of its own, with its notes after it. A note opens where its mark stands, and
is listed at the end of its section. Norton prints its notes again at the back, and those are left out.
"""
import json, re, zipfile
from html.parser import HTMLParser
from pathlib import Path
import pymupdf
from common import squash
from import_dostoyevsky import FOLDER, number, text_of, trim

BLOCKS = {"p", "h1", "h2", "h3", "li", "td"}
CLASSES = {"noi": "i", "it": "i"}      # the verse is in italics, all but one line of Latin; here it is the other way round


class Reader(HTMLParser):
    """One file as paragraphs. A note's mark in the text carries the note's id: "@id"."""
    def __init__(self, page): super().__init__(); self.out, self.on, self.stack, self.page = [], None, [], page

    def handle_starttag(self, tag, attrs):
        a = dict(attrs); k = a.get("class", "")
        if m := re.match(r"page_(\w+)$", a.get("id", "")):
            self.page = number(m[1])
            if self.on and not text_of(self.on["c"]).strip(): self.on["page"] = self.page
        if tag == "tr": self.out.append({"tag": "tr", "k": "", "cells": [], "page": self.page})
        if tag in BLOCKS and not (self.on and self.on["tag"] in ("li", "td")):       # a note or a cell may hold paragraphs
            self.on = {"tag": tag, "k": k, "id": a.get("id"), "c": [], "mark": "", "page": self.page, "quoted": any(t == "blockquote" for t, _ in self.stack)}
            if tag == "td": self.out[-1]["cells"].append(self.on["c"])
            else: self.out.append(self.on)
        if tag in ("br", "img", "link", "meta", "hr", "col"): return
        role = a.get("role")
        mark = ("back" if role == "doc-backlink" else "@" + a["href"].partition("#")[2] if tag == "a" and "#" in a.get("href", "")
                else "hide" if k == "sr-only" else "ct" if k == "ct" else CLASSES.get(k) or {"i": "i", "b": "b", "sup": "sup"}.get(tag))
        self.stack.append((tag, mark))
        if mark == "ct": self.on["c"] = trim(self.on["c"]) + [(ch, ()) for ch in ": "]

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if self.stack and self.stack[-1][0] == tag and tag not in ("br", "img", "link", "meta", "hr", "col"): self.stack.pop()

    def handle_endtag(self, tag):
        while self.stack and self.stack.pop()[0] != tag: pass
        if self.on and tag == self.on["tag"]: self.on = None

    def handle_data(self, data):
        if self.on is None: return
        marks = list(dict.fromkeys(m for _, m in self.stack if m and m != "ct"))
        if "hide" in marks: return
        if "back" in marks: self.on["mark"] += data; return
        if "sup" not in marks: marks = [m for m in marks if m[0] != "@"]       # Norton links the word before the mark too
        self.on["c"] += [(ch, tuple(marks)) for ch in re.sub(r"[ \t\r\n]+", " ", data)]


class Importer:
    def __init__(self, src, shelf, plan):
        self.z, self.plan, self.out = zipfile.ZipFile(src), plan, Path(shelf) / plan["id"]
        (self.out / "fig").mkdir(parents=True, exist_ok=True)
        self.chapters, self.terms, self.problems, self.page = [], {}, [], None

    def read(self, *names):
        out = []
        for n in names:
            r = Reader(self.page); r.feed(self.z.read(self.root + n).decode()); r.close(); self.page = r.page; out += r.out
        return [p for p in out if p["tag"] == "tr" or text_of(p["c"]).strip()]

    def chapter(self, title, part): self.chapters.append({"id": f"c{len(self.chapters) + 1}", "label": "", "title": title, "part": part, "epigraph": None, "sections": []})

    def note(self, p):
        """Keep a note, and return what stands for it in the text and under it."""
        m = re.sub(r"Return to reference.*", "", p["mark"]).strip(); chars = trim(p["c"]); chars = chars[2:] if text_of(chars[:2]) == ". " else chars; key = f"n{len(self.terms) + 1}"
        self.terms[key] = {"term": m, "def": chars}
        return {"id": p["id"], "key": key, "c": [*((ch, ("sup",)) for ch in m), *[(" ", ())] * bool(m), *chars]}

    def section(self, ps, first=(), **extra):
        """Paragraphs as a section. `first` are the notes to the title of the part, which open it."""
        c = self.chapters[-1]; heads = [p for p in ps if p["tag"] in ("h1", "h2", "h3")]
        s = {"id": f"{c['id']}.{len(c['sections']) + 1}", "title": text_of(trim(heads[0]["c"])), "page": ps[0]["page"] or 1, "blocks": [], **extra}; c["sections"].append(s)
        def put(p, t, **more): s["blocks"].append({"t": t, "id": f"{s['id']}.{len(s['blocks']) + 1}", "page": p.get("page") or 1, **more}); return s["blocks"][-1]
        notes = [self.note(p) for p in ps if p["tag"] == "li"]; keys = {n["id"]: n["key"] for n in notes}
        for n in first: put({}, "p", r=squash(n["c"]), fn=1)
        used = set(); last = None
        for p in ps:
            k = p["k"]
            if p["tag"] in ("h1", "h2", "h3", "li"): continue
            if p["tag"] == "tr":
                row = [squash(trim(cell)) for cell in p["cells"]]
                if last == "tr": s["blocks"][-1]["rows"].append(row)
                else: put(p, "table", rows=[row])
                last = "tr"; continue
            chars = self.marks(p["c"], keys, used)
            if self.is_verse(p) and last == "verse" and not k.endswith("tryf"): s["blocks"][-1]["r"] = squash([*self.held, ("\n", ()), *chars]); self.held += [("\n", ()), *chars]; continue
            last = None
            if self.is_verse(p): put(p, "p", r=squash(chars), verse=1, **{"in": 1}); self.held, last = chars, "verse"
            elif k == "letter_signature" or p["quoted"] and k == "verse-text-indent": put(p, "attrib", r=squash(chars))
            else:
                deep = 2 if k in ("extractb", "fmhang2") else 1 if p["quoted"] or k == "fmhang1" else 0
                put(p, "p", r=squash(chars), **({"in": deep} if deep else {}), **({"gap": 1} if text_of(chars).startswith("However, the “notes” of this paradoxalist") and not p["quoted"] else {}))
        for n in notes: put({"page": s["blocks"][-1]["page"]}, "p", r=squash(n["c"]), fn=1)
        self.problems += [("uncalled note", s["id"], i) for i in keys if i not in used]

    def is_verse(self, p): return p["k"].startswith("poetry") or p["k"] in ("verse-text-top", "verse-text-indent") and not p["quoted"] or p["quoted"] and self.verse_quotes and p["k"] == "about-the-author"

    def marks(self, chars, keys, used):
        out = []
        for ch, ms in trim(chars):
            for m in ms:
                if m[0] == "@": used.add(m[1:]); m[1:] in keys or self.problems.append(("nowhere", m))
            if ms and ms[-1][0] == "@" or "sup" in ms:
                while out and out[-1][0] == " ": out.pop()
            out.append((ch, tuple(f"term:{keys[m[1:]]}" if m[0] == "@" else m for m in ms if m[0] != "@" or m[1:] in keys)))
        return out

    verse_quotes = False

    def run(self):
        getattr(self, self.plan["read"])()
        for t in self.terms.values(): t["def"] = squash(t["def"])
        cover = pymupdf.Pixmap(self.z.read(self.plan["cover"]))
        while cover.width > 1400: cover.shrink(1)
        cover.save(self.out / "fig/cover.png")
        start = next(c for c in self.chapters if c["part"] == "The novel")["sections"][0]["id"]
        book = {"id": self.plan["id"], "title": self.plan["title"], "author": "Fyodor Dostoyevsky", "edition": self.plan["edition"], "folder": FOLDER, "linked": True,
                "answers": {}, "answersIntro": [], "terms": self.terms, "chapters": self.chapters, "pageOffset": 60 if self.page else 0, "start": start}
        (self.out / "book.json").write_text(json.dumps(book, ensure_ascii=False, separators=(",", ":")))
        return {**book, "problems": self.problems}

    def idiot(self):
        self.root = "OEBPS/text/"; files = sorted(n.removeprefix(self.root) for n in self.z.namelist() if re.search(r"/\d\d_\w+\.xhtml$", n))
        def alone(name, part):
            ps = self.read(next(f for f in files if name in f)); self.chapter(text_of(trim(ps[0]["c"])), part); self.section(ps, extra=1)
        for name in ("Introduction", "Fm01", "Fm02"): alone(name, None)
        self.page = None
        for f in files:
            if m := re.search(r"_Part0(\d)", f): self.chapter("Part " + ["One", "Two", "Three", "Four"][int(m[1]) - 1], "The novel")
            elif "_Chapter" in f: self.section(self.read(f))
        last = self.page; alone("Acknowledgments", "Back matter"); self.page = last

    def notes(self):
        self.root = "text/"; names = self.z.namelist()
        def part(n): return self.read(*sorted(x.removeprefix(self.root) for x in names if x.startswith(f"text/part{n:04}")))
        for n in (7, 8, 9): ps = part(n); self.chapter(text_of(trim(ps[0]["c"])), None); self.section(ps, extra=1)
        self.verse_quotes = True
        for title, opens, chapters in (("Part One: Underground", 11, range(12, 23)), ("Part Two: Apropos of Wet Snow", 23, range(24, 34))):
            self.chapter(title, "The novel"); ps = part(opens); notes = [self.note(p) for p in ps if p["tag"] == "li"]; poem = [trim(p["c"]) for p in ps if p["tag"] == "p"]
            if poem:
                # The file runs the poem's lines together, but each one starts with a capital.
                lines = re.sub(r" (?=[A-Z])", "\n", "\n".join(map(text_of, poem[:-1])))
                self.chapters[-1]["epigraph"] = [{"q": [[lines, ""]], "by": squash(self.marks(poem[-1], {n["id"]: n["key"] for n in notes}, set()))}]
            for n in chapters: self.section(part(n), first=notes if n == chapters[0] else ())
        for t in [*self.terms.values(), *(b for c in self.chapters for s in c["sections"] for b in s["blocks"] if b.get("fn"))]:
            runs = t.get("r") or []       # "See note to p. 47 above", in a book without pages
            for i, (words, m) in enumerate(runs):
                if "note to p. 47" in words: a, b = words.split("p. 47"); t["r"][i:i + 1] = [[a, m], ["p. 47", f"to:{self.chapters[-1]['id']}.1/{self.chapters[-1]['id']}.1.2"], [b, m]]; break
