"""Counterfactual Thought Experiments in World Politics, edited by Philip Tetlock and Aaron Belkin, from Princeton's EPUB.

Its paragraphs are <div>s. The notes are footnotes, listed under the section that calls them.
"""
import re, zipfile
from pathlib import Path
from import_dostoyevsky import text_of, trim
from import_econbooks import plain, title_case
from import_kafka import Edition
from openings import Openings

INNER = r"</?(?:div|table|section|h\d|p)\b"


def leaves(t):
    """A <div> with only words in it is a paragraph, and so are the words at the start of a <div> that holds others."""
    t = re.sub(rf"<div([^>]*)>((?:(?!{INNER}).)*)</div>", r"<p\1>\2</p>", t, flags=re.S)
    return re.sub(rf"<div([^>]*)>(\s*[^\s<](?:(?!{INNER}).)*)(?=<)", r"<p\1>\2</p>", t, flags=re.S)


class Tetlock(Edition):
    id, title = "tetlock", "Counterfactual Thought Experiments in World Politics: Logical, Methodological, and Psychological Perspectives"
    author, edition, shelf = "Philip E. Tetlock and Aaron Belkin (editors)", "Princeton University Press, 1996", None
    mend = {'<sup class="item2">11<a href="10_ch1.xhtml#id_1" class="item3"><span id="id_2" class="calibre7"></span></a>': '<sup class="item2"><a href="10_ch1.xhtml#id_1" class="item3"><span id="id_2"></span>1</a>', 'impli-<sup class="item2">11</sup> <span id="page_198"></span>cations': 'impli<span id="page_198"></span>cations',
            'Prisoners<sup class="item2">9</sup> Dilemma': "Prisoners’ Dilemma"}
    root, images, front = "Text/", "Images/", "cover.jpeg"
    PARTS = {9: "Part One", 12: "Part Two", 17: "Part Three", 20: "Part Four", 23: "Part Five", 26: "Part Six"}
    UPPER = {"U.s.": "U.S.", "Ussr": "USSR", "De Mesquita": "de Mesquita"}

    def clean(self, t, f):
        t = re.sub(r"\s+", " ", t)
        for a, b in self.mend.items():                              # those that run over a line's end
            if a in t: self.mended.add(a); t = t.replace(a, b)
        return leaves(t)

    def title_case(self, s):
        s = title_case(s)
        for a, b in (self.UPPER | {"Off-The-": "Off-the-"}).items(): s = s.replace(a, b)
        return s

    def build(self):
        self.page = 1; files = {int(m[1]): n for n in self.z.namelist() if (m := re.match(r"Text/(\d+)_.*\.xhtml", n))}; self.files = {n: x[5:] for n, x in files.items()}
        self.lower = Openings((re.sub("<[^>]+>", "", self.z.read(x).decode()) for n, x in files.items() if n > 6), "Soviet Western Cuban Fearon")
        self.people(); part = held = None
        head, *ps = self.read(self.files[8]); self.chapter("Acknowledgments", "Introductory", p=head, extra=1); self.prose(ps, True)
        for n in range(9, 31):
            if n in self.PARTS:
                ps = self.read(self.files[n]); names = [self.flat(p) for p in ps]; part = f"{self.PARTS[n]}: {self.title_case(' '.join(x for x in names if not re.match(r'(?i)part ', x)))}"; held = ps; continue
            self.one(n, part)
            if held: [self.mark(q, self.chapters[-1]["sections"][0]["id"]) for q in held]; self.at[f"{held[0]['file']}#"] = self.chapters[-1]["sections"][0]["id"]; held = None
        head, *ps = self.read(self.files[31]); self.chapter("References", "Back matter", p=head, extra=1)
        for p in ps: self.put(p, "p", p["c"], hang=1)
        head, *ps = self.read(self.files[32]); self.chapter("Index", "Back matter", p=head, extra=1);
        for p in ps: self.put(p, "p", p["c"], hang=1, **({"gap": 1} if p["k"] == "index-top-a" else {}))

    def people(self):
        head, *ps = self.read(self.files[7]); self.chapter("Contributors", "Introductory", p=head, extra=1)
        for p in ps:
            t = self.flat(p)
            if t.isupper(): self.put(p, "p", plain(self.title_case(t), "b"), gap=1)
            else: b = self.chapters[-1]["sections"][-1]["blocks"][-1]; b["c"] += plain("\n") + trim(p["c"])

    def one(self, n, part):
        ps = self.read(self.files[n]); top = []
        while ps[0]["k"][:2] in ("hd", "h2"): top.append(ps.pop(0))
        parts = {}
        for p in top: parts.setdefault(p["k"], []).append(self.flat(p))
        name = self.title_case(" ".join(parts.get("h2a", []))); sub = self.title_case(" ".join(parts.get("h2b", []))); who = self.title_case(" ".join(parts.get("h2c", [])))
        self.chapter(name + (f": {sub}" if sub else ""), part, f"Chapter {parts['hd1'][0]}" if n < 26 else f"Commentary {parts['hd1'][0]}", top[0], **({"by": who} if who else {}))
        for p in top: self.mark(p, self.chapters[-1]["sections"][0]["id"])
        if who: self.chapters[-1]["by"] = "By " + who
        self.prose(ps, True)

    def prose(self, ps, fresh=False):
        noting = False
        for p in ps:
            k = p["k"]; c = trim(p["c"]) if "c" in p else []; t = text_of(c)
            if p["tag"] == "table": self.table(p)
            elif p["tag"] == "h3": self.section(self.flat(p), p) if k == "h1" else self.put(p, "h2", [(ch, ()) for ch, _ in c])
            elif c and "sup" in c[0][1] and any(x[0] == "@" for x in c[0][1]) and (m := re.match(r"(\d+|\*)\s*", t)): noting = True; p["ids"] = p["ids"] or [f"{p['file']}#id_{int(c[0][1][-1].rpartition('_')[2]) + 1}"]; self.note(p, m[1], c[m.end():], next((x for x in c[0][1] if x[0] == "@"), None), foot=True)
            elif noting: self.terms[f"n{len(self.terms)}"]["def"] += plain(" ") + c
            elif "pic" in p: self.picture({**p, "src": p["pic"]}, self.caption(ps, p))
            elif k == "bor": pass
            elif fresh: self.put(p, "p", self.lower(c)) if k in ("toc-b", "indent-top") else self.other(p, k, c, t); fresh = k not in ("toc-b", "indent-top")
            elif k == "indent-bottom" and t[0].islower(): b = self.chapters[-1]["sections"][-1]["blocks"][-1]; b["c"] += plain(" ") + c; self.mark(p, b["id"].rsplit(".", 1)[0] + "/" + b["id"])     # a paragraph in two pieces
            elif k in ("toc-b", "indent", "indent-top", "indent-bottom", "calibre1"): self.put(p, "p", c)
            else: self.other(p, k, c, t)

    def caption(self, ps, p):
        i = next(i for i, q in enumerate(ps) if q is p); return next((self.flat(q) for q in ps[i + 1:i + 4] if q["k"] == "image-caption"), "")

    def other(self, p, k, c, t):
        if k == "image-caption" or k in ("copyright-top-a", "copyright-a", "normals"): self.put(p, "cap", c)
        elif k == "subheading-b": self.put(p, "h2", plain(self.title_case(t)))
        elif k.startswith("subheading") or k == "h2b": self.section(self.flat(p), p)
        elif k == "copyright-right": self.put(p, "attrib", c)
        elif k.startswith("blockquote"): self.put(p, "attrib" if t.startswith("(") and len(t) < 90 else "p", c, **({} if t.startswith("(") and len(t) < 90 else {"in": 1}))
        elif k.startswith(("list", "normal")): self.put(p, "p", c, **{"in": 1})
        elif k.startswith(("center", "centre")): self.put(p, "p", c, mid=1)
        else: self.problems.append(("kind", k, t[:60])); self.put(p, "p", c)

    def link(self):
        super().link()
        for c in self.chapters:                                     # a footnote is on the page of the words above it
            for s in c["sections"]:
                last = s["page"]
                for b in s["blocks"]:
                    if b.get("fn"): b["page"] = last
                    last = b["page"]


def find(path):
    if Path(path).suffix.lower() != ".epub": return False
    try: z = zipfile.ZipFile(path); return "Text/31_reference.xhtml" in z.namelist() and "Counterfactual" in z.read("content.opf").decode()
    except Exception: return False
