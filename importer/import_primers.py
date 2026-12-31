# /// script
# requires-python = ">=3.11"
# dependencies = ["lxml"]
# ///
"""Course primers: Quarto books, read from their built pages (_book), which hold every picture and result.

Usage: uv run importer/import_primers.py <folder with the primers, or one primer> <books-dir>

The .qmd files stay the master. Render a primer again, import it again, and what was written in it stays where it was:
each paragraph keeps the id it had, found by its words, even after paragraphs around it come, go or change.
"""
import difflib, hashlib, json, re, shutil, subprocess, sys, tempfile
from pathlib import Path
from urllib.parse import unquote
from lxml import html

COURSES = {
    "STAT8401": ("Theory of Statistical Inference", "Spring 2027"),
    "STAT8406": ("Regression Methods", "Spring 2027"),
    "STAT8790": ("Data Visualization", "Spring 2027"),
    "STAT7404": ("Statistical Methods", "Fall 2026"),
    "STAT7500": ("Statistical Programming in R and Python", "Fall 2026"),
    "STAT8400": ("Probability", "Fall 2026"),
}
# Where a problem is from, which the site says only in its stylesheet.
FROM = {"final": "Final practice", "quiz": "Quiz", "exam2": "Exam 2", "act": "Class activity", "exam1": "Exam 1", "e1p": "Exam 1 practice", "e2p": "Exam 2 practice", "hw": "Homework", "comp": "Past comp exam"}
SKIP = {"button", "nav", "script", "style", "colgroup", "i"}
SAID = re.compile(r"^(Solution|Answers?\b|Derivation)")
ANSI = re.compile(r"ansi-(\w+)-fg")

find = lambda p: Path(p).is_dir() and bool(primers(p))


def primers(path):
    path = Path(path)
    return sorted(d for d in ([path] if (path / "_book").is_dir() else path.glob("STAT*_Primer")) if (d / "_book/index.html").exists() and d.name[:8] in COURSES)


def classes(e): return (e.get("class") or "").split()
def has(e, *names): return any(n in classes(e) for n in names)
def plain(runs): return "".join(t for t, _ in runs)


class Math:
    """TeX turned into MathML by Pandoc, all at once. A formula is named by its place in the book's list."""
    def __init__(self): self.at, self.tex, self.out = {}, [], []

    def key(self, tex, display):
        k = (tex.strip(), display)
        if k not in self.at: self.at[k] = len(self.tex); self.tex.append(k)
        return self.at[k]

    def convert(self):
        if not self.tex: return
        tidy = lambda t: re.sub(r"\\[dt]binom", r"\\binom", t)
        doc = {"pandoc-api-version": [1, 23, 1], "meta": {}, "blocks": [
            {"t": "Para", "c": [{"t": "Math", "c": [{"t": "DisplayMath" if d else "InlineMath"}, tidy(t)]}]} for t, d in self.tex]}
        # Through files, since Quarto loses pieces of what's piped through it.
        with tempfile.TemporaryDirectory() as d:
            src, dst, log = Path(d) / "in.json", Path(d) / "out.html", Path(d) / "log.json"
            src.write_text(json.dumps(doc), encoding="utf-8")
            r = subprocess.run(["quarto", "pandoc", str(src), "-f", "json", "-t", "html", "--mathml", "--wrap=none", f"--log={log}", "-o", str(dst)], capture_output=True, text=True)
            if r.returncode: sys.exit(f"Pandoc couldn't read the formulas: {r.stderr[:500]}")
            if "CouldNotConvertTeXMath" in log.read_text(encoding="utf-8"): sys.exit(f"Some formulas couldn't be converted:\n{log.read_text(encoding='utf-8')[:2000]}")
            found = re.findall(r"<math.*?</math>", dst.read_text(encoding="utf-8"), re.S)
        if len(found) != len(self.tex): sys.exit(f"{len(self.tex)} formulas went in and {len(found)} came out.")
        for m in found:
            m = re.sub(r"<annotation.*?</annotation>", "", m, flags=re.S)
            m = re.sub(r"</?semantics>| xmlns=\"[^\"]*\"", "", m)
            self.out.append(re.sub(r">\s*\n\s*<", "><", m))

    def text(self, n): return html.fragment_fromstring(self.out[n]).text_content()

    def said(self, n):
        """A formula in a title, where there's only plain text: "χ²"."""
        e = html.fragment_fromstring(self.out[n])
        for tag, small in (("msup", "⁰¹²³⁴⁵⁶⁷⁸⁹"), ("msub", "₀₁₂₃₄₅₆₇₈₉")):
            for x in e.iter(tag):
                if (d := x[1].text_content()).isdigit(): x[1].clear(); x[1].text = d.translate(str.maketrans("0123456789", small))
        return re.sub(r"([=<>≤≥∼+])", r" \1 ", e.text_content())


class Primer:
    def __init__(self, folder, shelf):
        self.dir, self.code = Path(folder), Path(folder).name[:8]
        self.title, self.term = COURSES[self.code]
        self.id = self.code.lower()
        self.begin(shelf, self.dir / "_book")

    def begin(self, shelf, site):
        """site: the folder of built pages. here: the folder in it of the page being read."""
        self.home, self.site, self.here = Path(shelf) / self.id, site, site
        self.math, self.figs, self.diagrams, self.missing = Math(), {}, {}, []

    @staticmethod
    def slug(file): return re.sub(r"[^\w-]+", "-", Path(file).name.removesuffix(".html")).lower()

    def prepare(self, main): return main

    def named(self, file, name):
        """A chapter's label and title, from its heading."""
        m = re.match(r"(Lesson \d+|(?:Chapter )?\d+(?:\.\d+)?(?:(?:[–-]|\s*&\s*)\d+(?:\.\d+)?)*)\s*(?:·|:|\.)?\s+(.+)", name)
        if not m: return "", name
        return f"Section{'s' if re.search('[–&-]', m[1]) else ''} {m[1]}" if "." in m[1] else f"Lesson {m[1]}" if m[1].isdigit() else m[1], m[2]

    def facts(self):
        """What the reader is told about the book, besides its chapters."""
        code = f"STAT {self.code[4:]}"
        return {"id": self.id, "title": self.title, "author": code, "edition": f"{code}, {self.term}", "course": {"code": code, "term": self.term}}

    # Inline text

    def inline(self, node, marks=(), out=None):
        """What's in an element: runs, with formulas on lines of their own, pictures and breaks between them."""
        out = [] if out is None else out
        self.put(out, node.text, marks)
        for e in node:
            if isinstance(e.tag, str): self.element(e, marks, out)
            self.put(out, e.tail, marks)
        return out

    def put(self, out, text, marks):
        if text: out.append([re.sub(r"[ \t\r\n]+", " ", text), " ".join(marks)])

    def element(self, e, marks, out):
        tag, add = e.tag, None
        if e.get("id") and tag != "a": out.append(["", f"anchor:{e.get('id')}"])
        if tag in SKIP or has(e, "screen-reader-only", "header-section-number"): return
        if has(e, "math"):
            tex, shown = e.text_content(), has(e, "display")
            tex = re.sub(r"^\\[\[(]|\\[\])]$", "", tex.strip())
            n = self.math.key(tex, shown)
            out.append(("display", n) if shown else ["", f"math:{n}"])
            return
        if tag == "br": out.append(["\n", ""]); return
        if tag == "img": out.append(("img", e)); return
        if tag == "input": out.append(["☐ ", ""]); return
        if tag == "a":
            href = e.get("href") or ""
            if has(e, "footnote-back"): return
            if e.find(".//img") is None and href and not re.match(r"#cb\d", href): add = f"href:{href}"
        elif tag in ("strong", "b") or has(e, "step", "box-title", "solution-label", "answer"): add = "b"
        elif tag == "em": add = "i"
        elif tag in ("sup", "sub"): add = tag
        elif tag in ("code", "kbd"): add = "code"
        elif has(e, "small"): add = "small"
        elif has(e, "cs") or "background:" in (e.get("style") or ""):
            out.append([" ".join(e.text_content().split()).capitalize(), " ".join((*marks, "tag"))])
            return
        self.inline(e, marks + ((add,) if add and add not in marks else ()), out)

    @staticmethod
    def tidy(runs):
        """One space between words, none at the ends."""
        out = []
        for t, m in runs:
            if m.startswith("anchor:"): continue
            if not t and "math:" not in m: continue
            if t.startswith(" ") and out and out[-1][0].endswith((" ", "\n")): t = t[1:]
            if t.startswith("\n") and out: out[-1][0] = out[-1][0].rstrip(" ")
            if not t and "math:" not in m: continue
            if out and out[-1][1] == m and "math:" not in m: out[-1][0] += t
            else: out.append([t, m])
        while out and "math:" not in out[0][1] and not (t := out[0][0].lstrip()): out.pop(0)
        if out and "math:" not in out[0][1]: out[0][0] = out[0][0].lstrip()
        while out and "math:" not in out[-1][1] and not out[-1][0].rstrip(): out.pop()
        if out and "math:" not in out[-1][1]: out[-1][0] = out[-1][0].rstrip()
        return out

    def paragraph(self, items, depth=0, mk=None, **more):
        """A paragraph, cut where a formula or picture stands by itself."""
        out, held, anchors = [], [], []
        def flush():
            nonlocal mk, held, anchors
            anchors += [m[7:] for _, m in held if m.startswith("anchor:")]
            runs = self.tidy(held)
            held = []
            if runs or mk:
                b = {"t": "p", "r": runs, **more}
                if depth: b["in"] = depth
                if mk: b["mk"] = mk; mk = None
                if anchors: b["_a"], anchors = anchors, []
                out.append(b)
        for x in items:
            if isinstance(x, tuple):
                flush()
                if x[0] == "display": out.append({"t": "p", "eq": 1, "mid": 1, "r": [["", f"math:{x[1]}"]], **({"_a": anchors} if anchors else {})}); anchors = []
                else: out += self.picture(x[1])
            else: held.append(x)
        flush()
        return out

    # Blocks

    def blocks(self, node, depth=0):
        out, loose = [], []
        def flush():
            nonlocal loose
            if loose: out.extend(self.paragraph(loose, depth)); loose = []
        self.put(loose, node.text, ())
        for e in node:
            if isinstance(e.tag, str):
                got = self.block(e, depth)
                if got is None: self.element(e, (), loose)
                else: flush(); out += got
            self.put(loose, e.tail, ())
        flush()
        return out

    def block(self, e, depth):
        """An element as blocks, or None if it belongs to a line of text."""
        tag = e.tag
        if tag in SKIP or tag == "header": return []
        if tag == "p":
            if re.match(r"\s*← All primers", e.text_content()): return []
            if (e.text or "").startswith("![") and len(e) == 1 and re.search(r"\.(png|gif)$", e[0].get("href") or ""):
                # A bracket in a caption, "[1, 2)", kept Quarto from seeing that this is a picture.
                img = html.Element("img"); img.set("src", e[0].get("href"))
                return self.picture(img, self.tidy([[e.text[2:] + "[", ""], *self.inline(e[0])]))
            return self.paragraph(self.inline(e), depth)
        if tag in ("h2", "h3", "h4", "h5"):
            return [{"t": "h2" if tag == "h3" else "h3" if tag != "h2" else "h2", "r": self.tidy(self.inline(e)), "_a": [a for a in (e.get("data-anchor-id"), e.get("id")) if a]}]
        if tag in ("ul", "ol"): return self.items(e, depth)
        if tag == "table": return [self.table(e)]
        if tag == "pre": return self.pre(e)
        if tag == "blockquote":
            got = self.blocks(e, depth + 1)
            return got
        if tag == "details":
            q = e.find("summary")
            ask = self.paragraph(self.inline(q, ("b",)), depth)
            e.text = (e.text or "") + (q.tail or "")      # the answer's first words follow the question
            q.tail = None
            e.remove(q)
            return [*ask, self.solution("Answer", self.blocks(e))]
        if tag == "figure": return self.figure(e)
        if tag in ("section", "main"): return self.anchored(e, self.blocks(e, depth))
        if tag != "div": return None
        if has(e, "callout"): return self.callout(e, depth)
        if has(e, "defn", "thm"): return [self.box(e, "math", defn=has(e, "defn"))]
        if has(e, "example", "src", "hwbox"):
            made = next((FROM[k] for k in classes(e) if k in FROM), "Homework to turn in" if has(e, "hwbox") else None)
            return [{**self.box(e, "case"), **({"from": made} if made else {})}]
        if has(e, "keyidea", "cheat"): return [self.box(e, "point", "" if has(e, "keyidea") else "For the cheat sheet")]
        if has(e, "exam"): return [self.box(e, "note", "For the exam")]
        if has(e, "not-exam"): return [self.box(e, "note")]
        if has(e, "column-margin"):
            got = self.blocks(e)
            for b in got:
                if b["t"] == "p" and not b.get("eq"): b["fn"] = 1
            return got
        if has(e, "panel-tabset"):
            names = {(a.get("data-bs-target") or a.get("href") or "").lstrip("#"): " ".join(a.text_content().split()) for a in e.iter("a") if a.get("role") == "tab"}
            return [b for pane in e.iter("div") if has(pane, "tab-pane") for b in [{"t": "h3", "r": [[names.get(pane.get("id"), "Tab"), ""]]}, *self.blocks(pane)]]
        got = self.blocks(e, depth)
        if has(e, "cell-output", "cell-output-stdout", "cell-output-display", "cell-output-error"):
            for b in got:
                if b["t"] == "code": b["out"] = 1
        return self.anchored(e, got)

    @staticmethod
    def anchored(e, got):
        if got and e.get("id"): got[0].setdefault("_a", []).append(e.get("id"))
        return got

    def items(self, e, depth):
        out, n = [], int(e.get("start") or 1)
        style = e.get("type") or {"lower-alpha": "a", "lower-roman": "i", "upper-alpha": "A"}.get((re.search(r"list-style-type:\s*([\w-]+)", e.get("style") or "") or [0, ""])[1], "1")
        for li in e:
            if li.tag != "li": continue
            mk = "•" if e.tag == "ul" else f"{n}." if style == "1" else f"({chr(96 + n)})" if style == "a" else f"{chr(64 + n)}." if style == "A" else f"({['', 'i', 'ii', 'iii', 'iv', 'v', 'vi', 'vii', 'viii', 'ix', 'x'][n]})"
            n += 1
            got = self.blocks(li, depth + 1)
            for b in got:
                if b["t"] == "p" and not b.get("eq") and "mk" not in b and b.get("in", 0) == depth + 1:
                    if mk: b["mk"], mk = mk, None; b["ref"] = 1; b["in"] = depth
                    if not b.get("in"): b.pop("in", None)
            if mk: got.insert(0, {"t": "p", "r": [], "mk": mk, "ref": 1, **({"in": depth} if depth else {})})
            out += got
        return out

    def table(self, e):
        rows, head = [], 0
        for tr in e.iter("tr"):
            cells = [c for c in tr if c.tag in ("td", "th")]
            row = []
            for c in cells:
                parts = [self.paragraph(self.inline(p)) for p in c] if len(c) and all(x.tag == "p" for x in c) else [self.paragraph(self.inline(c))]
                runs = []
                for b in (b for ps in parts for b in ps):
                    if runs: runs.append(["\n", ""])
                    runs += b.get("r", [])
                row.append(runs)
                row += [[]] * (int(c.get("colspan") or 1) - 1)
            if tr.getparent().tag == "thead": head += 1
            rows.append((row, [re.search(r"text-align:\s*(\w)", c.get("style") or "") for c in cells]))
        wide = max(len(r) for r, _ in rows)
        al = "".join((next((a[i][1] for _, a in rows if i < len(a) and a[i]), "l")) for i in range(wide))
        if has(e, "dataframe"): al = al.replace("l", "r") if not al.strip("l") else al
        b = {"t": "table", "rows": [r for r, _ in rows], "lay": al}
        while b["rows"] and not any(b["rows"][0]): b["rows"].pop(0); head = max(0, head - 1)
        if head: b["hd"] = head
        cap = e.find("caption")
        if cap is not None: b["_cap"] = self.tidy(self.inline(cap))
        return b

    def pre(self, e):
        if has(e, "mermaid"): return self.diagram(e.text_content())
        runs = []
        def visit(n, mark):
            if n.text: runs.append([n.text, mark])
            for c in n:
                if isinstance(c.tag, str):
                    k = classes(c)
                    ansi = next((m[1] for x in k if (m := ANSI.match(x))), None)
                    own = f"k-{k[0]}" if c.tag == "span" and k and re.fullmatch(r"[a-z]{2}", k[0]) else {"red": "k-er", "green": "k-st", "cyan": "k-fu", "blue": "k-kw", "yellow": "k-dv"}.get(ansi, "") if ansi else mark
                    visit(c, own)
                if c.tail: runs.append([c.tail, mark])
        visit(e, "")
        out = []
        for t, m in runs:
            if out and out[-1][1] == m: out[-1][0] += t
            else: out.append([t, m])
        if out: out[0][0] = out[0][0].lstrip("\n"); out[-1][0] = out[-1][0].rstrip()
        out = [r for r in out if r[0]]
        lang = next((x for x in ("r", "python", "yaml", "markdown", "toml", "sql", "bash", "json") if x in " ".join(classes(e) + [c for k in e.iter("code") for c in classes(k)]).lower().split()), "")
        return [{"t": "code", "r": out, "lang": lang}] if out else []

    def box(self, e, kind, title="", **more):
        first = e.find("p")
        label = first.find("span[@class='box-title']") if first is not None else None
        b = {"t": "box", "kind": kind, "title": title}
        if label is not None:
            b["_title"] = self.tidy(self.inline(label))
            label.text, tail = "", label.tail
            for c in list(label): label.remove(c)
            label.tail = tail
            label.set("class", "")
        b["blocks"] = [x for x in self.blocks(e) if x.get("r") or x["t"] != "p" or x.get("mk")]
        for x in b["blocks"]:      # "Solution", alone on its line, opens the worked part of an example
            if x["t"] == "p" and [m for _, m in x["r"]] == ["b"] and SAID.match(plain(x["r"])): x["t"] = "h3"
        if more.get("defn"): b["_defn"] = 1
        return b

    def solution(self, title, blocks): return {"t": "box", "kind": "solution", "title": title, "ex": "", "blocks": blocks}

    def callout(self, e, depth):
        head, body = e.find(".//div[@class='callout-title-container flex-fill']"), next(d for d in e.iter("div") if has(d, "callout-body"))
        title = self.tidy(self.inline(head)) if head is not None else []
        said = plain([[t or "x", m] for t, m in title]).strip()
        shut = any(has(d, "callout-collapse") and not has(d, "show") for d in e)
        if not shut:
            kind = "tip" if has(e, "callout-warning", "callout-important") else "point" if has(e, "callout-tip") else "note"
            return [{"t": "box", "kind": kind, "title": "", "_title": title, "blocks": self.blocks(body)}]
        blocks = self.blocks(body)
        if SAID.match(said): return [self.solution(said, blocks)]
        ask = [{"t": "p", "r": [[t, m if "math:" in m else f"{m} b".strip()] for t, m in title]}] if title else []
        at = next((i for i, b in enumerate(blocks) if b["t"] == "p" and re.match(r"Answers?\b", plain(b["r"]))), 0)
        if re.match(r"Check yourself", said) and at: return [{"t": "box", "kind": "point", "title": said, "blocks": [*blocks[:at], self.solution("Answer", blocks[at:])]}]
        if re.match(r"Optional|Going further|Why divide", said): return [{"t": "box", "kind": "note", "title": "", "_title": title, "blocks": blocks}]
        return [*ask, self.solution("Answer", blocks)]

    # Pictures

    def picture(self, img, caption=None):
        src = unquote((img.get("src") or "").split("?")[0])
        file = self.here / src
        if not file.exists(): self.missing.append(src); return []
        name = re.sub(r"[^\w-]+", "-", "-".join(Path(src).with_suffix("").parts[-3:])).strip("-") + file.suffix.lower()
        self.figs[name] = file
        w, h = self.measure(file)
        share = float((re.search(r"width:\s*([\d.]+)%", img.get("style") or "") or [0, "88"])[1]) / 100
        shown = min(660 * max(share, .55), w)
        plot = "figure-html" in src or "figure-commonmark" in src
        cap = caption or []
        b = {"t": "fig", "src": name, "w": round(shown / 1.62, 1), "h": round(shown / 1.62 * h / w, 1), "alt": (img.get("alt") or " ".join(plain([[t or "…", m] for t, m in cap]).split()))[:400], "ex": False, "eq": 1, "_a": [src]}
        if not plot: b["photo"] = 1
        return [b, *([{"t": "cap", "r": cap}] if cap else [])]

    @staticmethod
    def measure(file):
        d = file.read_bytes()[:400_000]
        if d[:4] == b"\x89PNG": return int.from_bytes(d[16:20]), int.from_bytes(d[20:24])
        if d[:3] == b"GIF": return int.from_bytes(d[6:8], "little"), int.from_bytes(d[8:10], "little")
        sys.exit(f"{file.name} isn't a kind of picture this importer knows.")

    def figure(self, e):
        cap = e.find(".//figcaption")
        said = self.tidy(self.inline(cap)) if cap is not None else []
        imgs = list(e.iter("img"))
        if cap is not None: cap.getparent().remove(cap)
        if not imgs:
            got = self.blocks(e)
            return [*got, *([{"t": "cap", "r": said}] if said else [])]
        return [b for i, img in enumerate(imgs) for b in self.picture(img, said if i == len(imgs) - 1 else None)]

    def diagram(self, text):
        name = f"diagram-{hashlib.sha1(text.encode()).hexdigest()[:10]}.png"
        self.diagrams[name] = text
        words = " → ".join(" ".join(re.sub(r"<[^>]+>", " ", w).split()) for w in re.findall(r'"([^"]+)"', text))
        return [{"t": "fig", "src": name, "w": 0, "h": 0, "alt": f"Flowchart: {words}"[:600], "ex": False, "eq": 1}]

    def draw(self):
        """Flowcharts, drawn by the copy of Mermaid that Quarto keeps with the book."""
        todo = {n: x for n, x in self.diagrams.items() if not (self.home / "fig" / n).exists()}
        js = next(self.site.glob("site_libs/quarto-diagram/mermaid.min.js"), None)
        if not todo: return
        with tempfile.TemporaryDirectory() as d:
            jobs = []
            for name, text in todo.items():
                page = Path(d) / f"{name}.html"
                if text.startswith("<svg"):
                    page.write_text(f"""<!doctype html><meta charset=utf-8><style>body{{margin:0;background:#fff;color:#000;font-family:'Avenir Next'}}svg{{display:block}}</style>{text}
<script>const r=document.querySelector('svg').getBoundingClientRect();document.title=Math.ceil(r.width)+'x'+Math.ceil(r.height)</script>""", encoding="utf-8")
                    jobs += [str(page), str(self.home / "fig" / name)]
                    continue
                if not js: self.missing.append(name); continue
                esc = text.replace("&", "&amp;").replace("<", "&lt;")
                page.write_text(f"""<!doctype html><meta charset=utf-8><title>wait</title><style>body{{margin:0;background:#fff}}pre{{margin:0;width:max-content}}</style><pre class=mermaid>{esc}</pre>
<script src="{js.as_uri()}"></script><script>mermaid.initialize({{startOnLoad:false,theme:'neutral',fontFamily:'Avenir Next',flowchart:{{useMaxWidth:false}}}});
mermaid.run().then(()=>{{const r=document.querySelector('svg').getBoundingClientRect();document.title=Math.ceil(r.width)+'x'+Math.ceil(r.height)}})</script>""", encoding="utf-8")
                jobs += [str(page), str(self.home / "fig" / name)]
            if not jobs: return
            r = subprocess.run(["swift", str(Path(__file__).with_name("draw_page.swift")), *jobs], capture_output=True, text=True)
            if r.returncode: self.missing.append(f"flowcharts ({r.stderr.strip()[-200:]})")

    # The book

    def pages(self):
        """The built pages in the order of the sidebar, each with the part it's in. Exam reviews go after the chapters."""
        index = html.parse(str(self.site / "index.html"), html.HTMLParser(encoding="utf-8")).getroot()
        out, part = [], None
        for li in index.xpath("//*[@id='quarto-sidebar']//li"):
            if has(li, "sidebar-item-section"):
                part = " ".join(li.xpath(".//*[contains(@class,'menu-text')]")[0].text_content().split())
                inside = {a.get("href") for a in li.xpath("./ul//a")}
                continue
            for a in li.xpath(".//a[contains(@class,'sidebar-link')]"):
                href = a.get("href").removeprefix("./")
                if not (self.site / href).exists(): continue
                out.append((href, part if part and a.get("href") in inside else None))
        if not out: out = [("index.html", None)]
        exam = lambda f: bool(re.match(r"00-(exam|final)|05-(exam|final)", f))
        chapters, exams = [(f, p) for f, p in out if not exam(f)], [(f, "Exam review") for f, _ in out if exam(f)]
        back = [(f, "Reference") for f, p in chapters if re.match(r"[ab]-", f) or p == "Appendices"]
        return [x for x in chapters if x[0] not in {f for f, _ in back}] + exams + back

    def chapter(self, file, part):
        self.here = (self.site / file).parent
        main = self.prepare(html.parse(str(self.site / file), html.HTMLParser(encoding="utf-8")).getroot().xpath("//main")[0])
        h1 = (main.findall(".//section/h1") or main.findall(".//h1"))[0]      # the first page has the book's title, then its own
        name = self.tidy([x for x in self.inline(h1) if not isinstance(x, tuple)])
        if h1.getparent().tag == "section": main = h1.getparent(); main.remove(h1)
        for x in main.xpath("./header|./nav|./div[contains(@class,'page-navigation')]"): x.getparent().remove(x)
        c = {"id": self.slug(file), "part": part, "_name": name, "_file": Path(file).name, "_secs": []}
        opening = {"id": "start", "_name": None, "blocks": []}
        c["_secs"].append(opening)
        def section(e):
            h2 = e.find("h2")
            if h2 is None: return False
            if has(e, "lesson-overview"):
                title = self.tidy(self.inline(h2)); e.remove(h2)
                opening["blocks"].append({"t": "box", "kind": "point", "title": "", "_title": title, "blocks": self.blocks(e)})
                return True
            anchor = h2.get("data-anchor-id") or e.get("id") or ""
            title = self.tidy([x for x in self.inline(h2) if not isinstance(x, tuple)])
            e.remove(h2)
            c["_secs"].append({"id": re.sub(r"[^\w-]+", "-", anchor).strip("-")[:60] or "part", "_name": title, "_a": [a for a in {anchor, e.get("id")} if a], "blocks": self.blocks(e)})
            return True
        # Everything before the first heading is the opening.
        rest = html.Element("div"); rest.text = main.text
        for e in list(main):
            if isinstance(e.tag, str) and e.tag == "section" and section(e): continue
            if len(c["_secs"]) == 1: rest.append(e)
            else: c["_secs"][-1]["blocks"] += self.blocks_of(e)
        opening["blocks"] = self.blocks(rest) + opening["blocks"]
        return c

    def blocks_of(self, e):
        w = html.Element("div"); w.append(e)
        return self.blocks(w)

    def fill(self, runs):
        """Gives formulas the words they show, so that places in the text can be counted."""
        out = []
        for t, m in runs:
            k = re.search(r"math:(\d+)", m)
            out.append([self.math.text(int(k[1])), f"math:{k[1]}"] if k else [t, m])
        return [r for r in out if r[0]]

    def heading(self, runs): return " ".join("".join(self.math.said(int(k[1])) if (k := re.search(r"math:(\d+)", m)) else t for t, m in runs).split())

    def settle(self, b):
        if "r" in b: b["r"] = self.fill(b["r"])
        if "rows" in b: b["rows"] = [[self.fill(c) for c in row] for row in b["rows"]]
        if b.get("_title"): b["title"] = self.heading(b.pop("_title"))
        b.pop("_title", None)
        if b["t"] == "table" and b.get("_cap"): b["_cap"] = self.fill(b["_cap"])
        for x in b.get("blocks", []): self.settle(x)

    @staticmethod
    def words(b):
        if "r" in b: return plain(b["r"])
        if "rows" in b: return "\n".join("\t".join(plain(c) for c in r) for r in b["rows"])
        if b["t"] == "fig": return b["src"] + b["alt"]
        return b.get("from", "") + b["title"] + "\n" + "\n".join(Primer.words(x) for x in b.get("blocks", []))

    wanders = False      # whether what was moved may have been changed as well

    def name_blocks(self, new, old, prefix):
        """Gives blocks their ids: the one it had, for a block that was there before, and a new one for the rest."""
        kind = lambda b: (b["t"], b.get("kind"))
        a, z = [(kind(b), self.words(b)) for b in old], [(kind(b), self.words(b)) for b in new]
        pairs, last = {}, (0, 0)
        for m in difflib.SequenceMatcher(None, a, z, autojunk=False).get_matching_blocks():
            gap_old, gap_new = list(range(last[0], m.a)), range(last[1], m.b)
            for j in gap_new:
                near = [(difflib.SequenceMatcher(None, a[i][1], z[j][1], autojunk=False).ratio(), -i) for i in gap_old if a[i][0] == z[j][0]]
                if near and max(near)[0] >= .5: i = -max(near)[1]; pairs[j] = i; gap_old.remove(i)
            for k in range(m.size): pairs[m.b + k] = m.a + k
            last = (m.a + m.size, m.b + m.size)
        # What was moved is still itself.
        spare = [i for i in range(len(a)) if i not in pairs.values()]
        for j in range(len(z)):
            if j not in pairs and (i := next((i for i in spare if a[i] == z[j]), None)) is not None: pairs[j] = i; spare.remove(i)
        for j in range(len(z)) if self.wanders else ():
            if j in pairs or len(z[j][1]) < 25: continue
            near = []
            for i in spare:
                if a[i][0] != z[j][0]: continue
                m = difflib.SequenceMatcher(None, a[i][1], z[j][1], autojunk=False)
                if m.real_quick_ratio() >= .75 and m.quick_ratio() >= .75 and (r := m.ratio()) >= .75: near.append((r, -i))
            if near: i = -max(near)[1]; pairs[j] = i; spare.remove(i)
        for j, b in enumerate(new):
            was = old[pairs[j]] if j in pairs else None
            if was: b["id"] = was["id"]; self.kept += 1
            else: self.seq += 1; b["id"] = f"{prefix}.{self.seq}"
            if b["t"] == "box":
                self.name_blocks(b["blocks"], was["blocks"] if was else [], b["id"])
                if b["kind"] in ("solution", "exercise"): b["ex"] = b["id"]

    @staticmethod
    def defined(b):
        """What a definition defines, from its title: "Definition 2.3 & Theorem 2.2 · Permutations"."""
        if re.match(r"What a|Confirmed|Review|Chapter|Notation", b["title"]): return None
        word = re.sub(r"\s*\(WMS[^)]*\)", "", b["title"]).split(" · ")[-1]
        word = re.sub(r"^(?:(?:Definitions?|Def\.|Theorem|[\d.–-]+|[&/:])\s*)+", "", word).strip()
        if re.match(r"What a|Chapter \d", word): return None
        if not word or word[0] == "(":
            said = next((t for x in b["blocks"] for t, m in x.get("r", []) if m == "b"), None)
            if not said: return None
            word = f"{said.strip(' .:')} {word}".strip()
        return word if word.startswith("kth") else word[0].upper() + word[1:]

    def run(self):
        chapters = [self.chapter(f, p) for f, p in self.pages()]
        self.math.convert()
        file = self.home / "book.json"
        old = json.loads(file.read_text()) if file.exists() else {"chapters": [], "seq": 0}
        self.seq, self.kept = old.get("seq", 0), 0
        before = {c["id"]: c for c in old["chapters"]}
        at, terms, known, page = {}, {}, set(), 0

        def anchors(bs, sec, f):
            for b in bs:
                for a in b.pop("_a", []): at.setdefault((f, a), f"{sec}/{b['id']}")
                anchors(b.get("blocks", []), sec, f)
        def spread(bs):
            """Captions of tables go before them, as blocks."""
            out = []
            for b in bs:
                if b.get("blocks"): b["blocks"] = spread(b["blocks"])
                if cap := b.pop("_cap", None): out.append({"t": "cap", "r": cap})
                out.append(b)
            return out

        for c in chapters:
            f = c.pop("_file")
            name = self.heading(c.pop("_name"))
            c["label"], c["title"] = self.named(f, name)
            c["epigraph"] = None
            olds = {s["id"]: s for s in before.get(c["id"], {}).get("sections", [])}
            secs, used, cards = [], set(), []
            drafts = c.pop("_secs")
            for s in drafts:
                for b in s["blocks"]: self.settle(b)
                s["blocks"] = spread([b for b in s["blocks"] if b["t"] != "p" or b["r"] or b.get("mk")])
            # A few lines before the first heading aren't a page of their own. A page that was joined or apart stays so, for its notes.
            first = olds.get(f"{c['id']}.start")
            if len(drafts) > 1 and drafts[0]["blocks"] and ("with" in first if first else sum(len(self.words(b).split()) for b in drafts[0]["blocks"]) < 200):
                a, b = drafts[0], drafts.pop(1)
                a["with"] = self.heading(b["_name"])
                a["blocks"] += [{"t": "h2", "r": self.fill(b["_name"]), "_a": b.get("_a", [])}, *({**x, "t": "h3"} if x["t"] == "h2" else x for x in b["blocks"])]
            for s in drafts:
                if s["id"] == "start" and not s["blocks"]: s["_empty"] = 1
                sid = base = f"{c['id']}.{s['id']}"
                n = 1
                while sid in used: n += 1; sid = f"{base}-{n}"
                # A heading that was reworded keeps its section, known by the text under it.
                if sid not in olds and s["blocks"]:
                    mine = {self.words(b) for b in s["blocks"]}
                    for k, o in olds.items():
                        if k not in used and k not in {f"{c['id']}.{x['id']}" for x in secs} and len(mine & {self.words(b) for b in o["blocks"]}) * 2 >= max(len(mine), 1): sid = k; break
                used.add(sid)
                page += 1
                s["id"], s["title"], s["page"] = sid, self.heading(s.pop("_name") or []) or c["title"], page
                self.name_blocks(s["blocks"], olds.get(sid, {}).get("blocks", []), sid)
                for a in s.pop("_a", []): at.setdefault((f, a), sid)
                anchors(s["blocks"], sid, f)
                def visit(bs):
                    for b in bs:
                        b["page"] = page
                        if b.pop("_defn", None):
                            word = self.defined(b)
                            runs = []
                            for x in b["blocks"]:
                                if "r" not in x: continue
                                if runs: runs.append(["\n", ""])
                                if x.get("mk"): runs.append([f"{x['mk']} ", ""])
                                runs += x["r"]
                            if word and runs and word.lower() not in known:
                                known.add(word.lower()); terms[b["id"]] = {"term": word, "def": runs}; cards.append(b["id"])
                        visit(b.get("blocks", []))
                visit(s["blocks"])
                secs.append(s)
            if len(secs) > 1 and secs[0].pop("_empty", 0): secs.pop(0)
            for s in secs: s.pop("_empty", None)
            at[(f, "")] = secs[0]["id"]
            if len(cards) > 1: secs.append({"id": f"{c['id']}.cards", "title": "Flashcards", "page": page, "blocks": [], "extra": 1, "cards": cards})
            c["sections"] = secs

        (self.home / "fig").mkdir(parents=True, exist_ok=True)
        for name, src in self.figs.items(): shutil.copyfile(src, self.home / "fig" / name)
        self.draw()

        def finish(bs):
            for b in bs:
                if b["t"] == "fig" and not b["w"]:
                    p = self.home / "fig" / b["src"]
                    w, h = self.measure(p) if p.exists() else (2, 1)
                    shown = min(660, w / 2)
                    b["w"], b["h"] = round(shown / 1.62, 1), round(shown / 1.62 * h / w, 1)
                finish(b.get("blocks", []))
        for c in chapters:
            for s in c["sections"]: finish(s["blocks"])
        self.at = at
        book = {**self.facts(), "pageOffset": 0, "linked": True, "seq": self.seq,
                "chapters": chapters, "answers": {}, "answersIntro": [], "terms": terms, "math": [{"m": m, "t": t} for m, (t, _) in zip(self.math.out, self.math.tex)]}
        self.book = book
        return book

    def link(self, shelf):
        """Points links at their places, in this primer or another. Files they offer are copied beside the book."""
        def to(m, href, f):
            if re.match(r"https?:|mailto:", href): return f"out:{href}" if href.startswith("http") else ""
            path, _, anchor = unquote(href).partition("#")
            other = re.search(r"(STAT\d{4})_\w+/_book/", path)
            book = shelf.get(other[1]) if other else self
            name = Path(path).name or f
            if book:
                got = book.at.get((f, path)) or book.at.get((name, anchor)) or book.at.get((name, ""))
                if got: return f"to:{got}" if book is self else f"go:{book.id}/{got}"
            elif (there := self.home.parent / other[1].lower() / "book.json").exists():      # it was imported before, by itself
                page = re.sub(r"[^\w-]+", "-", name.removesuffix(".html")).lower()
                first = next((c["sections"][0]["id"] for c in json.loads(there.read_text())["chapters"] if c["id"] == page), None)
                if first: return f"go:{other[1].lower()}/{first}"
            src = (self.site / path).resolve()
            if src.is_file() and src.suffix == ".csv" and src.is_relative_to(self.site.resolve()):
                (self.home / "files").mkdir(exist_ok=True); shutil.copyfile(src, self.home / "files" / src.name)
                return f"file:{src.name}"
            self.missing.append(href); return ""
        names = {self.slug(f): Path(f).name for f, _ in self.pages()}
        def runs(rs, f):
            for r in rs:
                if h := re.search(r"href:(\S+)", r[1]): r[1] = " ".join(x for x in [*(k for k in r[1].split() if not k.startswith("href:")), to(r, h[1], f)] if x)
        def visit(bs, f):
            for b in bs:
                runs(b.get("r", []), f)
                for row in b.get("rows", []):
                    for c in row: runs(c, f)
                visit(b.get("blocks", []), f)
        for c in self.book["chapters"]:
            for s in c["sections"]: visit(s["blocks"], names[c["id"]])
        for t in self.book["terms"].values(): t["def"] = [[x, " ".join(k for k in m.split() if not k.startswith("href:"))] for x, m in t["def"]]

    def save(self):
        used = {b["src"] for c in self.book["chapters"] for s in c["sections"] for b in walk(s["blocks"]) if b["t"] == "fig"}
        for p in (self.home / "fig").iterdir():
            if p.name not in used: p.unlink()
        tmp = self.home / "book.json.new"
        tmp.write_text(json.dumps(self.book, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        tmp.replace(self.home / "book.json")


def walk(bs):
    for b in bs:
        yield b
        yield from walk(b.get("blocks", []))


def run(path, shelf):
    all_ = {p.name[:8]: Primer(p, shelf) for p in primers(path)}
    # Links lead from one primer to another, so all of them are read before any is saved.
    for p in all_.values(): p.run()
    for p in all_.values(): p.link(all_)
    for p in all_.values():
        p.save()
        if p.missing: print(f"{p.title}: left out {', '.join(sorted(set(p.missing)))}")
        yield p.book


if __name__ == "__main__":
    if len(sys.argv) != 3 or not find(sys.argv[1]): sys.exit(__doc__)
    for b in run(sys.argv[1], Path(sys.argv[2])):
        bs = [x for c in b["chapters"] for s in c["sections"] for x in walk(s["blocks"])]
        print(f"{b['title']}: {len(b['chapters'])} chapters, {sum(len(c['sections']) for c in b['chapters'])} sections, {len(b['math'])} formulas, "
              f"{sum(x['t'] == 'fig' for x in bs)} pictures, {sum(x['t'] == 'code' for x in bs)} pieces of code, {sum(x.get('kind') == 'solution' for x in bs)} solutions, {len(b['terms'])} flashcards.")
