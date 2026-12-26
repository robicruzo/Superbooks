"""Too Weird to Believe, Too Plausible to Deny, thirty essays edited by Cliff Sosis, from Routledge's EPUB.

A citation leads to its entry in the references at the end of the chapter, and the index to the pages it names.
"""
import re, zipfile
from pathlib import Path
from import_dostoyevsky import text_of, trim
from import_econbooks import plain
from import_kafka import Edition, Reader


class Pages(Reader):
    """Also remembers which paragraphs stand in a quotation."""
    PAGE = r"p(\d+|[ivxl]+)$"
    def add(self, tag, k, **more): return super().add(tag, k, quoted=any(x[0] == "blockquote" for x in self.stack), **more)


class Sosis(Edition):
    id, title, author = "sosis", "Too Weird to Believe, Too Plausible to Deny: Mind-Blowing Philosophical Ideas", "Cliff Sosis (editor)"
    edition, shelf, reader = "Routledge, 2025", None, Pages
    root, images, front = "ops/xhtml/", "ops/images/", "ops/images/9781040432976.jpg"
    mend = {'29</span> Nothingness': '29</span> Nothingness:'}
    PARTS = {1: "Part 1: What Should We Do?", 16: "Part 2: What Is True?"}

    def clean(self, t, f):
        """List items become paragraphs that know their number or letter. The page numbers and the ways back go."""
        t = re.sub(r"<span[^>]*\bhidden=[^>]*>.*?</span>", "", t, flags=re.S); t = re.sub(r'<a[^>]*role="doc-backlink"[^>]*>.*?</a>', "", t, flags=re.S)
        t = re.sub(r'(<li\b[^>]*>)\s*<p\b[^>]*>(.*?)</p>\s*</li>', r"\1\2</li>", t, flags=re.S)
        def items(m):
            kind, n = m[1] + " " + m[2], 0
            def item(li):
                nonlocal n; n += 1; at = re.search(r'\bid="[^"]*"', li[1])
                k = "ref" if 'class="ref"' in li[1] else "speech" if "speech" in kind else "entry" if "index-entry" in kind else "item " + ("" if "none" in kind else f"{chr(64 + n)}." if "upper-alpha" in kind else f"{n}." if m[1] == "ol" else "•")
                return f'<p class="{k}" {at[0] if at else ""}>{li[2]}</p>'
            return re.sub(r"<li\b([^>]*)>(.*?)</li>", item, m[3], flags=re.S)
        if "fm-chapter1" in f:                                      # the contents, with what each essay says
            t = re.sub(r"</?(?:ul|ol)\b[^>]*>|</li>", "", t); return re.sub(r'<li[^>]*class="(\w+)"[^>]*>\s*(<a.*?</a>)', r'<p class="\1">\2</p>', t, flags=re.S)
        if "index" in f:                                            # entries under entries
            deep = 0; out = []
            for x in re.split(r"(</?(?:ul|li)\b[^>]*>)", t):
                if x.startswith("<ul"): deep += 1; x = "</p>" if deep > 1 else ""
                elif x.startswith("</ul"): deep -= 1; x = ""
                elif x.startswith("<li"): x = f'<p class="entry{deep}" ' + re.sub(r'epub:type="[^"]*"', '', x[3:])
                elif x.startswith("</li"): x = "</p>"
                out.append(x)
            return "".join(out)
        return re.sub(r"<(ul|ol)\b([^>]*)>(.*?)</\1>", items, t, flags=re.S)

    def build(self):
        self.page = 1
        for f, title in (("A_002_dedication", "Dedication"), ("A_004_fm-chapter1", "Extended Contents"), ("A_005_authbio", "Contributors"), ("A_006_ack", "Acknowledgements")):
            ps = self.read(f"{f}.xhtml"); head = ps[0]["tag"] in ("h1", "h2"); self.chapter(title, "Introductory", p=ps[0], extra=1); self.prose(ps[1:] if head else ps)
        self.one("C_006_c101", "Introduction", "Introductory", ""); part = None
        for n in range(1, 30): 
            part = self.PARTS.get(n, part)
            if n in self.PARTS: held = [f"@C_{f}#{i}" for f, i in ((("007_part1", ""), ("007_part1", "p10")) if n == 1 else (("023_part2", ""), ("023_part2", "p153"), ("023_part2", "p154")))]
            self.one(f"C_{n + (7 if n < 16 else 8):03}_c{n}", None, part, f"Chapter {n}")
            if n in self.PARTS: self.at.update({i[1:]: self.chapters[-1]["sections"][0]["id"] for i in held})
        head, *ps = self.read("Z_038_index.xhtml"); self.chapter("Index", "Back matter", p=head, extra=1); last = ""
        for p in ps:
            t = self.flat(p); new = p["k"] == "entry1" and t.lstrip("‘“")[0].lower() != last
            if p["k"] == "entry1": first = last; last = t.lstrip("‘“")[0].lower()
            self.put(p, "p", p["c"], hang=1, **({"in": 1} if p["k"] > "entry1" else {}), **({"gap": 1} if new and first else {}))

    def one(self, f, title, part, label):
        head, who, *ps = self.read(f"{f}.xhtml"); self.chapter(title or re.sub(r"^\d+\s+", "", self.flat(head)), part, label, head)
        ps = [p for p in ps if p["k"] != "doi"]
        if ps[0]["tag"] in ("h1", "h2"): self.prose([ps.pop(0)])        # so the author's name isn't on a page by itself
        if "*" in self.flat(who): self.put(who, "p", plain("By ") + who["c"], mid=1)
        else: self.chapters[-1]["by"] = "By " + self.flat(who); self.mark(who, self.chapters[-1]["sections"][0]["id"])
        self.prose(ps)

    def prose(self, ps):
        for p in ps:
            k, c = p["k"], trim(p["c"]); quoted = {"in": 1} if p["quoted"] else {}
            if p["tag"] == "h1": self.section(self.flat(p), p)
            elif p["tag"] == "h2": t = self.flat(p); self.section(t, p, **({"extra": 1} if t in ("References", "Suggested Reading", "Suggested Readings", "Note", "Notes") else {}))
            elif p["tag"][0] == "h": self.put(p, "h2", c)
            elif k == "toc_part": self.section(self.flat(p), p, extra=1)
            elif k.startswith("toc_"): self.put(p, "p", [(ch, ("b", *ms)) for ch, ms in c], gap=1)
            elif k == "ref": self.put(p, "p", c, hang=1)
            elif k == "tc-i": self.put(p, "attrib", c)
            elif k == "speech": self.put(p, "p", c, hang=1)
            elif k == "center": self.put(p, "p", c, mid=1)
            elif k.startswith("item") and text_of(c).startswith("*") and self.chapters[-1]["sections"][-1]["title"] == "Note": self.note(p, "*", c[1:], None)
            elif k.startswith("item"): self.put(p, "p", c, **{"in": 1}, **({"mk": k[5:]} if k[5:] else {"hang": 1}))
            else: self.put(p, "p", c, **quoted)


def find(path):
    if Path(path).suffix.lower() != ".epub": return False
    try: return "ops/images/9781040432976.jpg" in zipfile.ZipFile(path).namelist()
    except Exception: return False
