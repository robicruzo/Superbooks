"""Adam Tooze, The Wages of Destruction, from Penguin's EPUB.

Its paragraphs are <div>s and its charts and tables are pictures. Those printed sideways are turned upright, and the
lists of abbreviations in the notes, also pictures, are typed out below. The EPUB leaves out the book's page numbers, so
its index leads nowhere and isn't here. Nor are the photographs, or the list of them.
"""
import re, zipfile
from pathlib import Path
import pymupdf
from import_dostoyevsky import text_of, trim
from import_econbooks import Book, plain
from import_kafka import Edition
from import_tetlock import leaves

LEFT = {7, 10, 11, 17, 18, 20, 21, 24, 28, 33, 34, 35, 37, 41, 43, 44, 45, 46, 47, 48, 49, 50, 51}       # pictures to turn a quarter to the right
RIGHT = {32, 36}                                                                                        # and to the left
CAPTIONED = {7, 21}                                                                                     # with their caption and note in the picture
TITLES = {1: "Introduction", 20: "The End"}
SHORT = {
    52: ["Domarus | M. Domarus (ed.), Adolf Hitler: Reden und Proklamationen, 1932–1945 (Munich, 1965), 2 vols.", "DRZW | Das Deutsche Reich und der Zweite Weltkrieg (Stuttgart, 1979–), 9 vols.", "Eichholtz | D. Eichholtz, Geschichte der deutschen Kriegswirtschaft 1939–1945 (Berlin, 1969–96), 3 vols.",
         "Halder Diary | C. Burdick and H.-A. Jacobsen (eds.), The Halder War Diary 1939–1942 (London, 1988)", "Weinberg, Foreign Policy I | G. L. Weinberg, The Foreign Policy of Hitler’s Germany: Diplomatic Revolution in Europe, 1933–1936 (Chicago, 1970)", "Weinberg, Foreign Policy II | G. L. Weinberg, The Foreign Policy of Hitler’s Germany: Starting World War II, 1937–1939 (Chicago, 1980)"],
    53: ["ADAP | Akten zur deutschen auswaertigen Politik, ser. D. (Baden-Baden, 1950–57)", "DGFP | Documents on German Foreign Policy, ser. D (London, 1962–4)", "IMT | International Military Tribunal, Trial of the Major War Criminals before the International Military Tribunal, Nuremberg 14 November 1945–1 October 1946 (Nuremberg, 1949), 42 vols.",
         "Meldungen | H. Boberach (ed.), Meldungen aus dem Reich 1938–1945: Die geheimen Lageberichte des Sicherheitsdienstes der SS (Herrsching, 1984), 17 vols."],
    54: ["BAH | Bundesarchiv Hoppegarten Branch", "BAL | Bundesarchiv Lichterfelde Branch", "BAMA | Bundesarchiv Militaerarchiv Freiburg", "MA | Moscow Archives", "NA | National Archive Washington", "PRO | Public Record Office (National Archive, UK)"],
    55: ["GG | Geschichte und Gesellschaft", "HWJ | History Workshop Journal", "HZ | Historische Zeitschrift", "IfK | Institut fuer Konjunkturforschung", "IWM | Imperial War Museum", "JfW | Jahrbuch fuer Wirtschaftsgeschichte", "MGM | Militaergeschichtliche Mitteilungen", "VfZ | Vierteljahrshefte fuer Zeitgeschichte",
         "VWSG | Vierteljahrsschrift fuer Wirtschafts- und Sozialgeschichte", "VzK | Vierteljahrshefte zur Konjunkturforschung"]}


class Tooze(Edition):
    id, title, author = "tooze", "The Wages of Destruction: The Making and Breaking of the Nazi Economy", "Adam Tooze"
    edition, shelf, offset = "Penguin Books, 2008", None, 0
    root, images, front = "text/", "images/", "cover.jpeg"
    mend = {"Figure 4 The competitiveness gap: the of not devaluting": "Figure 4. The competitiveness gap: the price of not devaluing", "Table 3 Germany in the world economy in the (averages 1924-1935)": "Table 3. Germany in the world economy (averages 1924–1935)",
            "arnaments production": "armaments production", "Wagenfuchr": "Wagenfuehr", "1937-1944 (ooo monthly": "1937–1944 (000 monthly", "Febuary": "February", "Statisisches": "Statistisches", "Indwirtschaftliche": "landwirtschaftliche", "Industrieverwaltumgsgesellschaft": "Industrieverwaltungsgesellschaft",
            "the oratorium on": "the moratorium on", "D R Z W": "DRZW", "Sources:Kroener": "Sources: Kroener", "Maddison,‘Quant": "Maddison, ‘Quant", "Maddison,The World": "Maddison, The World", "2001) .": "2001).", "1.the quantity": "1. the quantity", "2.divided into": "2. divided into", "3.what quantities": "3. what quantities", "Workd War": "World War"}
    PARTS = {12: "Part I: Recovery", 18: "Part II: War in Europe", 25: "Part III: World War"}
    # Where the EPUB cuts a paragraph in two, and where a paragraph set like a quotation isn't one.
    JOIN = ("‘completely unusable’.61", "Poles and Soviet prisoners of war’.42", "Siberia.’54")
    OWN = ("The minute concluded that", "To do so the economic")

    def clean(self, t, f): return leaves(re.sub(r"\s+", " ", t))

    def files(self, n): return sorted(x[5:] for x in self.z.namelist() if x.startswith(f"text/part{n:04}"))

    def build(self):
        self.page = 1; ps = self.read(*self.files(9)); self.chapter("List of Frequently Used Abbreviations", "Introductory", p=ps[0], extra=1)
        for p in ps:
            if p["tag"] == "table": self.table(p)
        self.one(10, "Preface", "Introductory"); part, n = "Introductory", 0
        for f in range(11, 34):
            if f in self.PARTS: part = self.PARTS[f]; continue
            n += 1; self.one(f, None, part, f"Chapter {n}")
        self.one(34, "Appendix: Supplementary Data", "Back matter", extra=1); self.one(6, "Sources for Charts", "Back matter", extra=1); self.one(8, "Acknowledgements", "Back matter", extra=1); self.notes()

    def one(self, f, title, part, label="", **extra):
        ps = self.read(*self.files(f)); top = [ps.pop(0)]
        while ps[0]["k"] in ("fmhT", "fmshT"): top.append(ps.pop(0))
        name = self.flat(top[-1]).replace("West–", "West – "); self.chapter(title or name, part, label, top[0], **extra)
        for p in top: self.mark(p, self.chapters[-1]["sections"][0]["id"])
        self.prose(ps)

    def prose(self, ps):
        told, was = "own", None                                     # who speaks, and the paragraph before
        for i, p in enumerate(ps):
            k = p["k"]; c = trim(p["c"]) if "c" in p else []; t = text_of(c); s = self.chapters[-1]["sections"][-1]; last = s["blocks"][-1] if s["blocks"] else None
            if p["tag"][0] == "h": self.section(self.flat(p), p); told = "own"; was = "h"; continue
            if p["tag"] == "table": self.grid(p); was = "pic"; continue
            if "pic" in p or p["tag"] == "img":
                src = p.get("pic") or p["src"]; n = int(src[:5]); near = [q for q in ps[max(0, i - 2):i + 2] if "c" in q and re.match(r"(Table|Figure) ", text_of(trim(q["c"])))]
                self.picture({**p, "src": src}, self.flat(min(near, key=lambda q: abs(ps.index(q) - i))) if near else "Table, continued"); was = "pic"; continue
            if k == "ctag" or re.match(r"(Table|Figure) A?\d+\.? ", t) and len(t) < 200:
                if not any(int(q["pic"][:5]) in CAPTIONED for q in ps[max(0, i - 1):i + 2] if "pic" in q): self.put(p, "cap", [(" " if ch == "\n" else ch, ms) for ch, ms in c])
                was = "cap"; continue
            if re.match(r"Sources?:", t) or was == "source" and re.match(r"Generalsiedlungsplan", t): self.put(p, "cap", c) if was != "source" else last["c"].extend(plain(" ") + c); was = "source"; continue
            if t.startswith(self.JOIN): last["c"] += plain(" ") + c; self.mark(p, f"{s['id']}/{last['id']}"); told = "own"; was = k; continue
            listed = bool(re.match(r"\d+(\.\d+)?(–[\d.]+)? |\d\.\)? ?|I{1,2}\. ", t))
            if k == "fmtx" and self.chapters[-1]["title"] != "Sources for Charts" and was not in (None, "h"):
                told = "own" if t.startswith(self.OWN) else "said" if told == "own" or listed or t.startswith(". . .") else "own"
            elif k == "tx": told = "list"
            else: told = "own"
            self.put(p, "p", c, **({"in": 1} if told == "said" else {"in": 2} if told == "list" else {"hang": 1} if k == "lsl" else {})); was = k

    def grid(self, p):
        """Table 14, the one table that isn't a picture."""
        rows = [[trim(c["c"]) for c in row] for row in p["rows"]]; self.put(p, "table", rows=[[[(ch, ("b", *ms)) for ch, ms in c] for c in rows[0]], *rows[1:]])

    def picture(self, p, alt, **more):
        n = int(p["src"][:5]); pix = pymupdf.Pixmap(self.z.read(self.images + p["src"])); pix = pymupdf.Pixmap(pymupdf.csGRAY, pix) if pix.colorspace and pix.colorspace.n == 3 else pix
        if pix.alpha: pix = pymupdf.Pixmap(pix, 0)
        if n in LEFT | RIGHT:
            w, h, line = pix.width, pix.height, pix.stride; s = pix.samples; rows = [s[y * line:y * line + w] for y in range(h)]
            turned = zip(*(rows[::-1] if n in LEFT else rows)); rows = [bytes(r) for r in turned]; rows = rows if n in LEFT else rows[::-1]
            pix = pymupdf.Pixmap(pymupdf.csGRAY, h, w, b"".join(rows), False)
        name = f"{n:05}.png"; pix.save(self.out / "fig" / name); by = min(1, 640 / pix.width)
        self.put(p, "fig", src=name, w=round(pix.width * by), h=round(pix.height * by), ex=False, alt=alt, **more)

    def notes(self):
        ps = self.read(*self.files(35), *self.files(36)); self.chapter("Notes", "Back matter", p=ps[0], extra=1); chapters = [c for c in self.chapters if c["label"]]
        for p in ps[1:]:
            if p["tag"][0] == "h":
                m = re.match(r"\s*(\d+)", text_of(p["c"])); self.section(f"Chapter {m[1]}: {chapters[int(m[1]) - 1]['title']}" if m else self.flat(p), p, extra=1); continue
            if "pic" in p: Book.table(self, p, SHORT[int(p["pic"][:5])], 0); continue
            c = trim(p["c"]); m = re.match(r"(\d+)\.?\s*", text_of(c)); back = next((x for x in c[0][1] if x[0] == "@"), None)
            if m and back: self.note(p, m[1], c[m.end():], back)
            elif self.chapters[-1]["sections"][-1]["title"] == "Notes": self.put(p, "p", c)
            else: self.more(p)


def find(path):
    if Path(path).suffix.lower() != ".epub": return False
    try: z = zipfile.ZipFile(path); return "text/part0035_split_000_split_002.html" in z.namelist() and "Tooze" in z.read("content.opf").decode()
    except Exception: return False
