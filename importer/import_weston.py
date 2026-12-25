"""Anthony Weston, A Rulebook for Arguments, from the EPUB of Hackett's fifth edition.

Every rule is a section. Rules, chapters and appendixes named in the text are links. The publisher's list of its other
books is left out, and so are the page numbers the EPUB prints in braces.
"""
import re, zipfile
from pathlib import Path
from import_dostoyevsky import text_of, trim
from import_econbooks import plain
from import_kafka import Edition

ROMAN = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"]


class Weston(Edition):
    id, title, author = "weston", "A Rulebook for Arguments", "Anthony Weston"
    edition, shelf, front, root = "Fifth edition, Hackett, 2017", None, "OEBPS/images/cover.jpg", "OEBPS/"
    mend = {"not<b>-s</b>": "not-<b>s</b>", **{f">{x}": f">|{x}" for x in ("Who’s got your back?", "Who knows?", "Don’t bet on a one-off")}}

    def build(self):
        self.at_rule = {}
        self.one("prf", "Preface"); self.one("fm1", "Note to the Fifth Edition"); self.one("itr", "Introduction")
        for n in range(1, 11): self.one(f"c{n:02}", None, "Rules", f"Chapter {ROMAN[n]}")
        self.one("app1", None, "Appendixes", "Appendix I"); self.one("app2", None, "Appendixes", "Appendix II"); self.one("res", "Resources", "Back matter", extra=1)
        self.refer()

    def one(self, f, title, part=None, label="", **extra):
        ps = self.read(f"{f}.xhtml")
        for p in ps:
            m = re.match(r"\s*\{[\divxl]+\}\s*", text_of(p["c"]))
            if m: p["c"] = p["c"][m.end():]
            i = 0
            while m := re.search(r"\{[\divxl]+\} ?", text_of(p["c"])[i:]): p["c"][i + m.start():i + m.end()] = []; i += m.start()
        head = ps[0]; ps = ps[1:]
        if label: title, ps = self.flat(ps[0]), ps[1:]
        if ps[0]["k"] == "chaptersubtitlec": title += ": " + self.flat(ps[0]); ps = ps[1:]
        self.chapter(title, part, label, head, **extra); held = head
        for p in ps:
            c = trim(p["c"]); k = p["k"]
            if p["tag"] == "img": continue                          # a rule across the page
            if p["tag"] == "table":
                n, name = (text_of(trim(x["c"])).strip() for x in p["rows"][0]); name, _, aside = name.partition("|"); name = name.strip(); self.section(f"{n}. {name}", p); self.at_rule[n] = self.chapters[-1]["sections"][-1]["id"]
                if aside: self.put(p, "p", plain(aside, "i"))
            elif not c: self.mark(p, f"{self.chapters[-1]['sections'][-1]['id']}")
            elif p["tag"] == "h3": self.put(p, "h2", c)
            elif k == "footnotel":
                m = re.match(r"(\d+)\.?\s*", text_of(c)); self.note(p, m[1], c[m.end():], foot=True)
            elif k in ("right", "right1"): self.put(p, "attrib", c)
            elif "blockquote" in p["within"]: self.put(p, "p", c, **{"in": 1})
            else: self.put(p, "p", c)

    def refer(self):
        """"Rule 5" and "Chapter IV" lead there, and so do both ends of "Rules 22–27"."""
        places = {**{("r", n): s for n, s in self.at_rule.items()}, **{(c["label"].split()[0][0].lower(), c["label"].split()[1]): c["sections"][0]["id"] for c in self.chapters if c["label"]}}
        def lead(c):
            for m in re.finditer(r"\b(Rule|Chapter|Appendix)(?:s|es)? (\d+|[IVX]+)\b(?:(?:–| and (?:Rule )?)(\d+|[IVX]+)\b)?", text_of(c)):
                for g in (2, 3):
                    to = m[g] and places.get((m[1][0].lower(), m[g]))
                    if not to: continue
                    a, b = (m.start() if g == 2 and not m[3] else m.start(g)), m.end(g); self.at[f"ref#{to}"] = to
                    c[a:b] = [(ch, (*ms, f"@ref#{to}")) for ch, ms in c[a:b]]
        for ch in self.chapters:
            for s in ch["sections"]:
                for b in s["blocks"]:
                    if "c" in b: lead(b["c"])
        for t in self.terms.values(): lead(t["def"])


def find(path):
    if Path(path).suffix.lower() != ".epub": return False
    try: return "9781624667398_epub_opf_r1.opf" in zipfile.ZipFile(path).namelist()
    except Exception: return False
