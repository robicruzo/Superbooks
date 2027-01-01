"""አልቦ ዘመድ, by Berhanu Dinke, from a scan that Mistral read and Gemini corrected page by page.

It takes a folder with the corrected text as 01-fixed.txt, 02-fixed.txt and so on, and cover.png. Each page starts with its marker, "=== PDF 41 | PAGE 34 ===",
and the text is marked lightly: # and ## for headings, > for verse, *italics*, **bold**, __underlined__, and [+] where a page goes on with the paragraph before it.
The batches have to follow each other, but the last ones can still be missing. The book then says how far it goes.
"""
import re
from pathlib import Path
from import_dostoyevsky import trim
from import_novels import Novel

PAGE = re.compile(r"^=== PDF (\d+) \| PAGE (\d+|-) ===$", re.M)
MARK = re.compile(r"(\*\*|__|\*)(?=\S)(.+?)(?<=\S)\1")
FIRST, LAST = 2, 114      # the pages between the covers


def marked(s, marks=()):
    """Text with its asterisks and underscores as marks on its characters."""
    out, at = [], 0
    for m in MARK.finditer(s):
        out += [(c, marks) for c in s[at:m.start()]]; out += marked(m[2], tuple(dict.fromkeys((*marks, {"**": "b", "__": "u", "*": "i"}[m[1]])))); at = m.end()
    return out + [(c, marks) for c in s[at:]]


def paragraphs(pages):
    """Every page's paragraphs in one run, joined where a page broke one in two."""
    out = []
    for n, text in pages:
        for p in re.split(r"\n\s*\n", text.strip()):
            p = "\n".join(l.strip() for l in p.split("\n") if l.strip())
            if not p: continue
            if p.startswith("[+]"):
                p = p[3:].strip()
                if out and not out[-1][1].startswith("#"): out[-1] = (out[-1][0], f"{out[-1][1]} {p}"); continue
            out.append((n, p))
    return out


class Albo(Novel):
    id, title, author, folder = "berhanu-albo", "አልቦ ዘመድ", "ብርሃኑ ድንቄ", "Amharic"
    first = 1      # reading starts at the preface, after the letter

    def __init__(self, src, shelf):
        self.src, self.out = Path(src), Path(shelf) / self.id; (self.out / "fig").mkdir(parents=True, exist_ok=True)
        self.chapters, self.terms, self.notes, self.used, self.feet, self.problems, self.mended = [], {}, {}, set(), [], [], set()

    def pages(self):
        """The corrected pages in order. A missing or doubled page stops the import, since the text would run on over the hole."""
        out = []
        for f in sorted(self.src.glob("[0-9][0-9]-fixed.txt")):
            t = f.read_text(encoding="utf8").replace("\r", "").replace("```", "")
            if "=== END ===" not in t: raise SystemExit(f"{f.name} stops before its end.")
            t = re.sub(r"::|፡፡", "።", t[:t.index("=== END ===")]); ms = list(PAGE.finditer(t))
            out += [(int(m[1]), t[m.end():b.start() if b else len(t)]) for m, b in zip(ms, ms[1:] + [None])]
        got = [n for n, _ in out]
        if got != list(range(FIRST, FIRST + len(got))): raise SystemExit(f"The pages don't follow each other: {next(f'{a} comes after {b}' for a, b in zip(got, [FIRST - 1, *got]) if a != b + 1)}.")
        return out

    def build(self):
        pages = self.pages(); last = pages[-1][0]; self.edition = "1987 ዓ.ም." + ("" if last == LAST else f" (እስከ ገጽ {last - 7})")
        for n, p in paragraphs([p for p in pages if p[0] > 3]):      # after the title page
            if p.startswith("# "): self.chapter(p[2:]); self.section(p[2:]); continue
            if p.startswith("## "): self.put("h2", marked(p[3:])); continue
            if p == "***": self.put("p", marked("* * *"), mid=1); continue
            if "[?]" in p: self.problems.append((n, "a doubtful word", p[max(0, p.index("[?]") - 20):p.index("[?]") + 3]))
            if p.startswith(">"):
                lines = re.sub(r"^> ?", "", p, flags=re.M)
                lines = re.sub(r"\n(?=[a-z])", " ", lines).replace("ይስሐቅ\nበበግዕ", "ይስሐቅ በበግዕ")      # prose, and a line too long for its page
                self.put("p", trim(marked(lines)), verse=1, **{"in": 1}); continue
            self.put("p", trim(marked(p)), **({"verse": 1} if "\n" in p else {}), **({"gap": 1} if p.startswith("One might say:") else {}))

    def run(self):
        self.z = self; self.cover = "cover.png"; return super().run()

    def read(self, name): return (self.src / name).read_bytes()      # the cover, where the others have an EPUB to read it from


def find(path):
    p = Path(path) / "01-fixed.txt"
    return p.is_file() and "አልቦ ዘመድ" in p.read_text(encoding="utf8")[:400]
