"""Peter Zeihan's The End of the World Is Just the Beginning, Branko Milanovic's Capitalism, Alone and Eckart Frahm's Assyria,
each from its publisher's EPUB.

A note opens where its number stands, and is listed at the end of its section.
"""
import re, zipfile
from pathlib import Path
from common import squash
from import_dostoyevsky import text_of, trim
from import_ideas import Ideas, bare, strip, swap
from import_novels import plain
from openings import Openings
from orwell_capitals import titled


class World(Ideas):
    """What the three share: links in the text to a figure, table, plate or chapter."""
    LINK = None

    def tidy(self, chars): return swap(strip(chars, "sc"), "[\u2002-\u200a]+", " ")

    def source(self, name): return re.sub(r"(</?)h1\b", r"\1h5", super().source(name))         # the reader knows no h1

    def __init__(self, src, shelf): super().__init__(src, shelf); self.targets = {}

    def link(self, runs):
        out = []
        for t, m in runs:
            at = 0
            for x in re.finditer(self.LINK, t) if "term:" not in m and "to:" not in m else ():
                if not (to := self.targets.get(x[0])): continue
                if x.start() > at: out.append([t[at:x.start()], m])
                out.append([x[0], f"{m} to:{to}".strip()]); at = x.end()
            if t[at:]: out.append([t[at:], m])
        return out

    def run(self):
        """Links are made once everything has its place."""
        build = self.build
        def then():
            build(); self.close()
            if not self.LINK: return
            for c in self.chapters:
                for s in c["sections"]:
                    for b in s["blocks"]:
                        if b["t"] == "p": b["r"] = self.link(b["r"])
            for n in self.terms.values(): n["def"] = self.link(n["def"])
        self.build = then
        return super().run()

    def here(self): return self.chapters[-1]["sections"][-1]


class Zeihan(World):
    id, title, author, cover = "zeihan-end", "The End of the World Is Just the Beginning: Mapping the Collapse of Globalization", "Peter Zeihan", "cover.jpeg"
    edition = "Harper Business, 2022"; opens = "Introduction"
    # What each chart and map is called, which is printed only in its picture.
    PICTURES = dict(enumerate("""Globalization and Its Effects|Historic Fertility Rates|Italy’s population by age and sex, 1950 and 1995|Italy’s population by age and sex, 2020 and 2040|United States Demography 2020|United States Population by Race 2019|US Foreign-born Population
Russian Grain Exports vs. Rail Length|War Risk Insurance Cost Estimates in a High Risk Environment|European Spheres of Influence|Eastern Hemispheric Transport Risk|Global Money Supplies|Total Private Credit|US Net Worth by Age Group, 1000 USD|Persian Gulf Energy|Russian Energy
Canadian Oil Production (mbpd)|America’s Energy Story, Pt. I|America’s Energy Story, Pt. II|Global Oil Exports and Future Risks|Global Energy, 2019|Natural Gas Trade|Global Oil Consumption by Sector (% of total oil demand)|Global Solar Potential|Global Wind Potential|Total Global Energy Use by Source, 2020
Power Costs per Megawatt-Hour|The Black Death|Minerals Used in Green Technologies|Industrial Materials|Freight Flows by Highway, Railroad, and Waterway: 2012|Colombia|Global Manufacturing Revenue by Sector, 2019|Civilization and Technology|International Agriculture and Food Trade, 1870–2000
Global Soy and Grains Production|US & Europe, Wheat Production vs. Hectares Planted|Average Productivity and Cost of Inputs by Crop|Food (In)Security|Caloric and Fertilizer Diplomacy in the Disorder|Global CO₂ Emissions by Emitter|Heating Up: Australia vs. Illinois|The American Climate|The Future of Agriculture|Value of Primary Global Agricultural Trade, 2020""".replace("\n", "|").split("|"), 3))

    def build(self):
        names = sorted(n for n in self.z.namelist() if re.match(r"text/part\d+", n))
        for n in names:
            if n < "text/part0065": continue
            for p in self.read(n):
                m = re.match(r"\*\s*", text_of(p["c"]))
                if m: last = [i for i in p["ids"] if i.startswith("fn")]; self.note(last, "*", [bare(p["c"])[m.end():]])
                else: self.notes[last[0]]["ps"].append(bare(p["c"]))
        part = None
        for n in names:
            i = int(n[9:13])
            if i in (0, 3) or i > 58: continue
            ps = self.read(n); heads = []
            while ps and re.match(r"h\d", ps[0]["tag"]): heads.append(re.sub(r"\s+", " ", text_of(ps.pop(0)["c"])).strip())
            k = " ".join(heads)
            if k.startswith("Section "): part = k; continue
            if i in (57, 58): part = "Back matter"
            if not heads: self.problems.append(("no heading", n)); continue
            if len(heads) == 2 and heads[1].isupper() and not heads[0].isupper(): self.chapter(heads[0], part); self.section(self.name(heads[1]))
            elif heads[0].isupper(): self.section(self.name(k))
            else: self.chapter(": ".join(heads), part); self.section(self.name(k) if len(heads) == 1 else ": ".join(heads), **({"extra": 1} if i in (1, 2, 58) else {}))
            self.body(ps)

    def name(self, t): return titled(t).replace("—danger", "—Danger").replace(" Than ", " than ") if t.isupper() else t

    def body(self, ps):
        for p in ps:
            k = p["k"]; c = p.get("c")
            if p["tag"] == "img": n = int(Path(p["src"]).stem); self.picture(p["src"].replace("../", ""), f"f{n}", None, 1100); self.here()["blocks"][-1]["alt"] = self.PICTURES[n]
            elif re.match(r"h\d", p["tag"]): self.section(self.name(text_of(c)))
            elif k.startswith("hang_para"): self.put("p", trim(c[1:]), mk="»")
            elif p["tag"] == "li": self.put("p", c, mk=f"{p['n']}." if p["n"] else "•")
            elif k in ("ep_pe",): self.put("attrib", c)
            elif k.startswith("ep_"): self.put("p", c, **{"in": 1})
            else: self.words(p)


class Milanovic(World):
    id, title, author, cover, folder = "milanovic-alone", "Capitalism, Alone: The Future of the System That Rules the World", "Branko Milanovic", "OEBPS/images/9780674987593.jpg", "Economics"
    edition = "The Belknap Press of Harvard University Press, 2019"; mend = (("Needed to Being Capitalism", "Needed to Bring Capitalism"),)
    LINK = r"(?:Figure|Table) \d\.\d+|(?:Chapter \d|Appendix [ABC])\b"

    def tidy(self, chars):
        chars = [(c.lower() if "sc" in m and i and chars[i - 1][0].isalpha() and c != "B" else c, m) for i, (c, m) in enumerate(chars)]
        return super().tidy(chars)

    def file(self, name): return self.read(f"OEBPS/xhtml/{name}.xhtml")

    def source(self, name):
        """Cells hold paragraphs, which the reader takes for text. Their lines are kept instead."""
        def table(m):
            cells = lambda row: [re.sub(r"</p>\s*<p[^>]*>", "<br/>", (c or "").strip()) for c in re.findall(r"<td[^>]*?(?:/>|>(.*?)</td>)", row, re.S)]; out = ""
            for r in map(cells, re.findall(r"<tr>(.*?)</tr>", m[0], re.S)):
                r = [re.sub(r"^<p[^>]*>|</p>$", "", c) for c in r]
                if len(r) == 1: out += "".join(f'<p class="{"CAP" if "TABLE" in x else "FIGSN"}">{x}</p>' for x in r[0].split("<br/>"))
                else: out += "<tr>" + "".join(f"<td>{x}</td>" for x in r[::2]) + "</tr>"
            return out
        return re.sub(r"<table.*?</table>", table, super().source(name), flags=re.S)

    def build(self):
        for p in self.file("notes"):
            m = re.match(r"(\d+)\.\s*", text_of(p["c"]))
            if p["k"] == "endnote" and m: last = p["ids"]; self.note(last, m[1], [bare(p["c"])[m.end():]])
            elif p["tag"] == "p": self.notes[last[0]]["ps"].append(bare(p["c"]))
        for n in range(1, 6):
            ps = self.file(f"chapter_{n}"); title = titled(text_of(ps[1]["c"])); self.chapter(f"{n}. {title}", "Capitalism, Alone"); quotes = []
            self.targets[f"Chapter {n}"] = f"c{len(self.chapters)}.1"
            rest = ps[2:]
            while rest[0]["k"].startswith("EP"):
                p = rest.pop(0)
                if p["k"].startswith("EPC"): quotes[-1]["by"] = self.runs(p["c"])
                else: quotes.append({"q": self.runs(p["c"]), "by": []})
            self.chapters[-1]["epigraph"] = quotes or None
            if not (rest[0]["tag"] == "h5"): self.section(title)
            self.body(rest)
        for x in "abc":
            ps = self.file(f"appendix{x}"); self.alone(f"Appendix {x.upper()}: {titled(text_of(ps[1]['c']))}", part="Appendixes"); self.targets[f"Appendix {x.upper()}"] = f"c{len(self.chapters)}.1"; self.body(ps[2:])
        self.alone("References", part="Back matter"); self.body(self.file("references")[1:])
        self.alone("Acknowledgments", part="Back matter"); self.body(self.file("acknowledgments")[1:])

    def runs(self, chars): return squash(bare(chars))

    def body(self, ps):
        for i, p in enumerate(ps):
            k = p["k"]; c = p.get("c")
            if p["tag"] == "tr":
                row = [self.runs([(" " if ch == "\n" else ch, m) for ch, m in trim(self.tidy(x))]) for x in p["cells"]]; bs = self.here()["blocks"]
                if bs[-1]["t"] == "table": bs[-1]["rows"].append(row)
                else: self.put("table", rows=[[[[t, "b"] for t, _ in x] for x in row]])
            elif p["tag"] == "img":
                self.picture("OEBPS" + p["src"][2:], Path(p["src"]).stem, None, 900); b = self.here()["blocks"][-1]; b.pop("photo"); b["alt"] = text_of(ps[i + 1]["c"])
            elif p["tag"] == "h5": self.section(re.sub(r"\s+", " ", text_of(c)))
            elif p["tag"] == "h2" or k == "APH1": self.put("h2", plain(text_of(c)))
            elif k == "XPARA1": self.put("h3", plain(text_of(c)))
            elif k in ("CAP", "CAP1"):
                b = self.put("cap", c); m = re.match(r"(Figure|Table) \d\.\d+", text_of(c)); bs = self.here()["blocks"]
                if m: self.targets.setdefault(m[0], f"{self.here()['id']}/{(bs[-2] if m[1] == 'Figure' and bs[-2]['t'] == 'fig' else b)['id']}")
            elif k in ("FIGSN", "FIGFN", "TSN"): self.put("cap", c)
            elif k == "BIB": self.put("p", c, hang=1)
            elif k in ("EXO", "APEXO", "NL2", "NL2F", "Nl2L"): self.put("p", c, **{"in": 1})
            else: self.words(p)


class Frahm(World):
    id, title, author, cover = "frahm-assyria", "Assyria: The Rise and Fall of the World’s First Empire", "Eckart Frahm", "OEBPS/html/images/cover.jpg"
    edition = "Bloomsbury, 2023"; opens = "Introduction"
    LINK = r"Plate \d+\b|Chapter \d+\b"
    NAMES = "BCE CE Assyria Assyrian Assyrians"
    PARTS = {7: "The Long Road to Glory", 12: "Empire", 23: "Afterlife"}

    def tidy(self, chars): return [(c, tuple(m for m in ms if m[0] != "@" or m[:4] == "@id_" or m[:5] == "@page" and "sup" in ms)) for c, ms in super().tidy(chars) if c not in "\xad\u200b"]
    def file(self, i): return self.read(self.names[i])

    def build(self):
        self.names = {int(Path(n).name[:2]): n for n in sorted(self.z.namelist(), reverse=True) if re.match(r"OEBPS/html/\d\d_", n)}      # of two with a number, the first
        file = None
        for p in self.file(31)[2:]:
            m = re.match(r"(\d+)\.\s*", text_of(p["c"]))
            if p["k"] == "C120": file = text_of(p["c"]).split(":")[0]; continue
            if m: self.note([f"{file} {m[1]}"] + [i for i in p["ids"] if i.startswith("id_")], m[1], [bare(p["c"])[m.end():]])
            else: self.problems.append(("odd note", text_of(p["c"])[:60]))
        self.openings = Openings([text_of(p["c"]) for i in (*range(6, 29), 31) for p in self.file(i) if "c" in p], self.NAMES)
        self.alone("Assyria’s Most Important Rulers"); ps = self.file(3)[1:]; star = ps.pop(); self.note([i for i in star["ids"]], "*", [bare(star["c"])[2:]]); self.body(ps)
        self.alone("A Note on Translations"); self.body([p for p in self.file(4)[1:] if p["tag"] != "img"])
        self.alone("Maps"); self.pictures(self.file(5))
        def told(where, ps):
            """A few numbers lead to the notes' page, not to the note."""
            for p in ps:
                if "c" in p:
                    numbers = {m: "" for _, ms in p["c"] for m in ms if m[:5] == "@page"}
                    for c, ms in p["c"]:
                        for m in ms: numbers[m] = numbers.get(m, "") + c
                    p["c"] = [(c, tuple(f"@{where} {numbers[m].strip()}" if m[:5] == "@page" else m for m in ms)) for c, ms in p["c"]]
            return ps
        self.chapter("Introduction"); self.section("Introduction"); self.body(told("Introduction", self.file(6)[1:])); part, n = None, 0
        for i in range(7, 29):
            if i in self.PARTS: part = self.PARTS[i]; continue
            ps = self.file(i)
            if i == 28: self.chapter("Epilogue", "Epilogue"); self.section("Epilogue"); self.body(told("Epilogue", ps[1:])); continue
            n += 1; assert text_of(ps[0]["c"]) == str(n); t = text_of(ps[1]["c"]); self.chapter(f"{n}. {t}", part); self.section(t); self.targets[f"Chapter {n}"] = f"c{len(self.chapters)}.1"; self.body(told(f"Chapter {n}", ps[2:]))
        self.alone("Plates", part="Back matter"); self.pictures(self.file(34))
        self.alone("Abbreviations of Important Text Editions", part="Back matter"); self.body(self.file(30)[1:])
        self.alone("Acknowledgments", part="Back matter"); self.body(self.file(29)[1:])
        self.alone("About the Notes", part="Back matter"); self.body(self.file(31)[1:2])

    def pictures(self, ps):
        for i, p in enumerate(ps):
            if p["tag"] == "img":
                self.picture("OEBPS/html/" + p["src"], Path(p["src"]).stem, None, 1100); b = self.here()["blocks"][-1]; t = text_of(ps[i + 1]["c"]); b["alt"] = t
                if m := re.match(r"(\d+)\. ", t): self.targets[f"Plate {m[1]}"] = f"{self.here()['id']}/{b['id']}"
            else: self.put("cap", p["c"])

    CAPITALS = [(a, b) for b in ("(r. ca.", "Ninurta II’s", "Ashurnasirpal II’s", "Sargon II’s", "in 2 Kings", "fractious chapter", "The western and southern", "in western Iran", "a bright spot", "bottom of society", "defined the Old Assyrian", "earlier Old Assyrian", "in the triangle between", "whom ISIS", "leaders of ISIS") for a in {b.replace("ca.", "Ca.").replace("II’s", "ii’s").replace("Kings", "kings").replace("Old A", "old A").replace("ISIS", "isis"), re.sub(r"\b(chapter|western(?= Iran)|bright|society|triangle)\b", lambda m: m[0].capitalize(), b).replace("The western", "The Western")} - {b}] + [("shumuukin", "shumu-ukin")]

    def body(self, ps):
        verse = []
        def flush():
            if verse: self.put("p", verse[:-1], verse=1, **{"in": 1}); verse.clear()
        for p in ps:
            k = p["k"]; c = p.get("c")
            if k in ("C102", "C128", "P54", "P48"):
                if k == "C102": flush()
                verse += [(" " if ch == "\n" else ch, m) for ch, m in c] + [("\n", ())]; continue
            flush()
            if p["tag"] == "tr":
                row = [self.runs(self.tidy(x)) for x in p["cells"]]; bs = self.here()["blocks"]
                if not any(row): continue
                if bs[-1]["t"] == "table": bs[-1]["rows"].append(row)
                else: self.put("table", rows=[row])
            elif k == "C120": self.put("h2", [(ch, tuple(m for m in ms if m != "b")) for ch, ms in c])
            elif k == "P18":
                c = self.openings(c); t = text_of(c)
                for a, b in self.CAPITALS:              # the words the small capitals hid
                    if (i := t.find(a)) >= 0: c = c[:i] + [(ch, c[i + j][1]) for j, ch in enumerate(b)] + c[i + len(a):]
                self.put("p", c, gap=1)
            elif k == "P58": self.put("p", c, hang=1)
            elif k in ("P27", "C123", "C124", "P24", "P28"): self.put("p", c, **{"in": 1})
            else: self.words(p)
        flush()

    def runs(self, chars): return squash(self.marks(trim(chars)))


def find(path):
    if Path(path).suffix.lower() != ".epub": return None
    try: z = zipfile.ZipFile(path); opf = " ".join(z.read(n).decode() for n in z.namelist() if n.endswith(".opf"))
    except Exception: return None
    return next((b for key, b in (("B09C65JNPF", Zeihan), ("9780674987593", Milanovic), ("9781526623829", Frahm)) if key in opf), None)
