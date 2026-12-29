# /// script
# requires-python = ">=3.11"
# dependencies = ["lxml"]
# ///
"""Programming tutorials: a book made with Quarto or mdBook, read from its built pages.

Usage: uv run importer/import_tutorials.py <the book's folder> <books-dir>

As with the primers, the book's own files stay the master. Build it again, import it again, and your notes stay in place.
"""
import hashlib, re, sys, tomllib
from pathlib import Path
from lxml import html
from import_primers import Primer, classes, has, plain, walk

# What a book may be about, looked for in its title and then its description. A book about something else goes by its title.
ABOUT = r"\b(Gleam|OCaml|Polars|Rust|Go|Python|TypeScript|JavaScript|React|Svelte|Astro|Elm|Lustre|Elixir|Erlang|Haskell|Clojure|Scala|Kotlin|Swift|Ruby|Zig|Nim|Julia|Lua|SQL|DuckDB|pandas|NumPy|Quarto|Typst|C\+\+|C#|R)(?![\w+#])"

WORDS = {
    "gleam": "as assert auto case const delegate derive echo else fn if implement import let macro opaque panic pub test todo type use",
    "ocaml": "and as assert begin class constraint do done downto else end exception external for fun function functor if in include inherit lazy let match method module mutable new object of open private rec sig struct then to try type val virtual when while with mod land lor lxor lsl lsr asr true false",
    "python": "and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield match True False None",
    "r": "function if else for while repeat in next break TRUE FALSE NULL NA library",
    "erlang": "after begin case catch end fun if maybe of receive try when",
    "rust": "as async await break const continue crate else enum extern fn for if impl in let loop match mod move mut pub ref return self Self static struct super trait type unsafe use where while true false",
    "go": "break case chan const continue default defer else fallthrough for func go goto if import interface map package range return select struct switch type var true false nil",
    "javascript": "async await break case catch class const continue default delete do else export extends finally for from function if import in instanceof let new of return static switch this throw try typeof var void while yield true false null undefined",
    "nim": "addr and as asm bind block break case cast concept const continue converter defer discard distinct div do elif else end enum except export finally for from func if import in include interface is isnot iterator let macro method mixin mod nil not notin object of or out proc ptr raise ref return shl shr static template try tuple type using var when while xor yield true false result",
    "toml": "true false", "yaml": "true false", "json": "true false null", "bash": "if then else fi for do done while case esac function in",
}
NAMES = {"typescript": "javascript", "js": "javascript", "ts": "javascript", "jsx": "javascript", "tsx": "javascript", "py": "python", "ml": "ocaml", "rs": "rust", "sh": "bash", "shell": "console", "yml": "yaml", "plaintext": "text"}
COMMENT = {"ocaml": r"\(\*.*?\*\)", "erlang": r"%[^\n]*", **{x: r"//[^\n]*|/\*.*?\*/" for x in ("gleam", "rust", "go", "javascript")}}
# What a listing's class says in the book's stylesheet.
FLAGS = {"does_not_compile": "This code doesn’t compile", "panics": "This code compiles but crashes when run", "not_idiomatic": "Works, but not how we’d write it"}


def color(text, lang):
    """Code as runs, each marked with what it is."""
    if lang == "console": return typed(text, "$ ")
    if lang not in WORDS: return [[text, ""]]
    if lang == "ocaml" and text.startswith("# "): return typed(text, "# ")
    string = r'"(?:\\.|[^"\\])*"' + {"ocaml": r"|'(?:\\.[^']*|[^'\\])'|\{\|.*?\|\}", "gleam": ""}.get(lang, r"|'(?:\\.|[^'\\\n])*'") + (r"|`[^`]*`" if lang in ("go", "javascript") else "")
    if lang == "python": string = r'"""(?:.*?)"""|' + string
    token = re.compile("|".join([f"(?P<co>{COMMENT.get(lang, '#[^\n]*')})", f"(?P<st>{string})", r"(?P<dv>\b\d[\d_]*(?:\.[\d_]+)?(?:e[+-]?\d+)?\b|\b0[xob]\w+)",
        rf"(?P<kw>\b(?:{'|'.join(WORDS[lang].split())})\b(?!'))", r"(?P<dt>\b[A-Z]\w*)", r"(?P<fu>\b[a-z_]\w*(?=\())", r"(?P<x>\w[\w']*)"]), re.S)
    out, at = [], 0
    for m in token.finditer(text):
        if m.start() > at: out.append([text[at:m.start()], ""])
        out.append([m[0], "" if m.lastgroup == "x" else f"k-{m.lastgroup}"])
        at = m.end()
    out.append([text[at:], ""])
    joined = []
    for t, k in out:
        if joined and joined[-1][1] == k: joined[-1][0] += t
        elif t: joined.append([t, k])
    return joined


def typed(text, prompt):
    """A session at a prompt: what's typed stands out from what comes back."""
    out, more = [], False
    for line in text.split("\n"):
        if line.startswith(prompt) or more:
            said = line.removeprefix(prompt)
            if not more: out.append([prompt, "k-co"])
            out += (color(said, "ocaml") if prompt == "# " and said else [[said, ""]]) + [["\n", ""]]
            more = not said.rstrip().endswith(";;") if prompt == "# " else said.endswith("\\")
        else: out.append([line + "\n", "k-co"])
    out[-1][0] = out[-1][0].rstrip("\n")
    return [r for r in out if r[0]]


class Tutorial(Primer):
    def __init__(self, folder, shelf, title, said, edition=""):
        self.dir, self.title, self.edition = Path(folder), title, edition
        m = re.search(ABOUT, title) or re.search(ABOUT, said)
        self.about = m[1] if m else title.split(":")[0]
        self.code = self.id = re.sub(r"[^\w]+", "-", self.about.lower().replace("+", "p").replace("#", "sharp")).strip("-")
        self.begin(shelf, self.built(self.dir))

    def facts(self): return {"id": self.id, "title": self.title, "author": self.about, "edition": self.edition, "programming": {"about": self.about}}

    def named(self, file, name):
        if m := re.match(r"(Appendix [A-Z]|[A-Z](?=\.\s))\s*(?:—|:|\.)\s*(.+)", name): return m[1] if m[1].startswith("App") else f"Appendix {m[1]}", m[2]
        if m := re.match(r"ch(\d+)-(\d+)-", file):
            n, k = int(m[1]), int(m[2])
            return f"Section {n}.{k}" if k else f"Chapter {n}", re.sub(r"^(?:Chapter )?\d+(?:\.\d+)?\s*[.:]?\s+", "", name)
        m = re.match(r"(?:Chapter )?(\d+)\s*[.:·]?\s+(.+)", name)
        return (f"Chapter {m[1]}", m[2]) if m else ("", name)

    def element(self, e, marks, out):
        if e.tag == "small" or has(e, "on"): return self.inline(e, (*marks, "small" if e.tag == "small" else "b"), out)
        return super().element(e, marks, out)

    def block(self, e, depth):
        if e.tag == "i" and not classes(e) and (e.text or "").strip(): return self.paragraph(self.inline(e, ("i",)), depth)      # Quarto's own <i> are icons
        return super().block(e, depth)

    def lead(self, e, kind, label=None):
        """A box that opens with its title, in bold or in a label."""
        first = e.find("p") if label is None else e
        title = first.find("strong") if label is None and first is not None and not (first.text or "").strip() else label
        said = " ".join(title.text_content().split()).rstrip(".:") if title is not None else ""
        if title is not None and len(said) < 60:
            title.text = ""
            for c in list(title): title.remove(c)
        else: said = ""
        return {"t": "box", "kind": kind, "title": said, "blocks": self.blocks(e)}


class Quarto(Tutorial):
    built = staticmethod(lambda d: d / "_book")

    def drawing(self, e, said=""):
        for x in e.iter():      # Graphviz names each shape by a number
            if isinstance(x.tag, str) and x.tag == "title": x.text = ""
        text = html.tostring(e, encoding="unicode", with_tail=False)
        name = f"drawing-{hashlib.sha1(text.encode()).hexdigest()[:10]}.png"
        self.diagrams[name] = text
        said = said or e.get("aria-label") or " → ".join(" ".join(x.text_content().split()) for x in e.iter("text"))
        return [{"t": "fig", "src": name, "w": 0, "h": 0, "alt": said[:600], "ex": False, "eq": 1}]

    def picture(self, img, caption=None):
        file = self.here / (img.get("src") or "")
        if file.suffix != ".svg" or not file.exists(): return super().picture(img, caption)
        svg = next(html.fromstring(file.read_bytes()).iter("svg"))
        return [*self.drawing(svg, img.get("alt") or ""), *([{"t": "cap", "r": caption}] if caption else [])]

    def block(self, e, depth):
        if e.tag == "svg": return self.drawing(e)
        if has(e, "code-with-filename"):
            name = next(x for x in e if has(x, "code-with-filename-file"))
            e.remove(name)
            got = self.blocks(e)
            for b in got[:1]: b["name"] = " ".join(name.text_content().split())
            return got
        if has(e, "model-thread"): return [{"t": "box", "kind": "note", "title": "", "blocks": self.blocks(e)}]
        return super().block(e, depth)

    def pre(self, e):
        if has(e, "console"): return [{"t": "code", "lang": "console", "r": color(e.text_content().strip("\n"), "console")}]
        return super().pre(e)


class MdBook(Tutorial):
    built = staticmethod(lambda d: d / tomllib.loads((d / "book.toml").read_text(encoding="utf-8")).get("build", {}).get("build-dir", "book") if (d / "book.toml").exists() else d / "book" / "build")

    def __init__(self, *a):
        super().__init__(*a)
        self.skills = [{"id": i, "name": n, "ch": c} for js in self.dir.glob("theme/*.js") for i, n, c in re.findall(r'\{ id: "(\w+)", label: "([^"]+)", ch: "([^"]+)" \}', js.read_text(encoding="utf-8"))]

    def pages(self):
        toc = html.parse(str(self.site / "toc.html"), html.HTMLParser(encoding="utf-8")).getroot()
        out, part = [], None
        for li in toc.iter("li"):
            if has(li, "part-title"): part = " ".join(li.text_content().split())
            elif has(li, "spacer"): part = None
            elif has(li, "chapter-item"):
                a = next((a for a in li.iter("a") if a.get("href", "").endswith(".html")), None)
                if a is not None: out.append((a.get("href"), "Reference" if a.get("href").startswith("appendix") else part))
        return list(dict.fromkeys(out))

    def prepare(self, main):
        """Headings and what follows them become sections, as Quarto has them."""
        for a in main.xpath(".//a[contains(@class,'header')]"): a.drop_tag()
        out, at = html.Element("main"), None
        for e in list(main):
            if not isinstance(e.tag, str): continue
            if e.tag == "h1": out.append(html.Element("header")); out[-1].append(e); continue
            if e.tag == "h2":
                at = html.Element("section"); at.set("id", e.get("id") or ""); out.append(at)
            (out if at is None else at).append(e)
        return out

    def block(self, e, depth):
        name = e.find("span") if e.tag == "p" and len(e) == 1 and not (e.text or "").strip() and not (e[0].tail or "").strip() else None
        if name is not None and has(name, "filename") and e.getnext() is not None and e.getnext().tag == "pre":
            e.getnext().set("data-name", " ".join(name.text_content().split()).removeprefix("Filename: "))
            return []
        if name is not None and has(name, "caption"): return [{"t": "cap", "r": self.tidy(self.inline(name))}]
        if has(e, "skill-check", "skill-map"):
            return [{"t": "box", "kind": "skills", "title": "", "blocks": [], "skills": [s for s in self.skills if e.get("data-skill") in (None, s["id"])]}]
        if e.tag == "details":
            # What to think about comes before the answer, sometimes with code of its own.
            label = next((x for x in e.iter("span") if has(x, "answer-label")), None)
            if label is not None:
                top = next(x for x in e if x is label or label in x.iter())
                held = html.Element("div")
                for x in list(e)[1:list(e).index(top)]: held.append(x)
                label.drop_tree()
                ask = self.paragraph(self.inline(e.find("summary"), ("b",)), depth)
                e.remove(e.find("summary"))
                return [*ask, *self.blocks(held), self.solution("Answer", self.blocks(e))]
        if has(e, "callout"):
            label = next(x for x in e.iter("span") if has(x, "label"))
            kind = "exercise" if label.text_content().strip() == "Try it" else "tip" if has(e, "warn") else "note"
            b = self.lead(e, kind, label)
            if kind == "exercise":
                for x in b["blocks"]: x.pop("ref", None)      # each question gets a place for its answer
            return [b]
        if has(e, "box"): return [self.lead(e, "note")]
        return super().block(e, depth)

    def pre(self, e):
        code = e.find("code")
        if code is None: return super().pre(e)
        kinds = [c.removeprefix("language-") for c in classes(code)]
        lang = next((NAMES.get(k, k) for k in kinds if k), "text")
        b = {"t": "code", "lang": "" if lang == "text" else lang, "r": color(code.text_content().rstrip("\n"), lang)}
        if e.get("data-name"): b["name"] = e.get("data-name")
        if flag := next((FLAGS[k] for k in kinds if k in FLAGS), None): b["note"] = flag
        return [b]


def find(path):
    """The importer for a folder, if it holds a book that Quarto or mdBook has built."""
    d = Path(path)
    if (d / "_book/index.html").exists() and (d / "_quarto.yml").exists():
        text = (d / "_quarto.yml").read_text(encoding="utf-8")
        got = lambda k: (re.search(rf'^\s+{k}:\s*"?(.*?)"?\s*$', text, re.M) or ["", ""])[1]
        return lambda shelf: Quarto(d, shelf, got("title"), got("subtitle"), got("author"))
    for d in (d, d / "book"):
        if (d / "book.toml").exists():
            book = tomllib.loads((d / "book.toml").read_text(encoding="utf-8"))["book"]
            if (MdBook.built(d) / "toc.html").exists(): return lambda shelf: MdBook(d, shelf, book["title"], book.get("description", ""))
    return None


def run(path, shelf):
    p = find(path)(shelf)
    p.run()
    p.link({p.code: p})
    p.save()
    if p.missing: print(f"{p.title}: left out {', '.join(sorted(set(p.missing)))}")
    return p.book


if __name__ == "__main__":
    if len(sys.argv) != 3 or not find(sys.argv[1]): sys.exit(__doc__)
    b = run(sys.argv[1], Path(sys.argv[2]))
    bs = [x for c in b["chapters"] for s in c["sections"] for x in walk(s["blocks"])]
    kinds = lambda k: sum(x.get("kind") == k for x in bs)
    print(f"{b['title']}: {len(b['chapters'])} chapters, {sum(len(c['sections']) for c in b['chapters'])} sections, {sum(x['t'] == 'fig' for x in bs)} pictures, {sum(x['t'] == 'code' for x in bs)} pieces of code, {kinds('solution')} answers, {kinds('exercise')} exercises.")
