"""Nassim Nicholas Taleb, Skin in the Game, from Allen Lane's EPUB of 2018.

Footnotes open from their numbers and stand under the section that calls them. Words that the glossary explains open
their entry. The technical appendix has its formulas as pictures: those inside a line are drawn at the size of the text.
"""
import html, re, zipfile
from pathlib import Path
import pymupdf
import import_kafka
from import_dostoyevsky import text_of, trim
from import_econbooks import plain, title_case
from import_kafka import Edition

STEM = "9780241247471_SkinInTheGame_"
LETTERS = {"075": "ḋ", "076": "ḣ"}
# What each formula says, for anyone who can't see it. A number after "*" is how much smaller than the others it was made.
FORMULAS = {
    "010": "P(K, M) ≡ γ Σ q (x − K)⁺ 1 *2", "011": "Xʲ = (xʲ at t + iΔt), i = 1 … M, ∈ ℝ", "012": "[t, t + iΔt], i ∈ ℕ, Δt ∈ ℝ⁺", "013": "τ = inf {s : (Σ x_z over z ≤ s) < x_min}", "014": "γ ∈ (0, 1)", "015": "q at t + (i − 1)Δt ∈ [1, ∞)", "016": "t + (i − 1)Δt",
    "017": "F_j⁺ = ∫ f_j(x) dx from K to ∞", "018": "F_j⁻ = ∫ f_j(x) dx from −∞ to K,", "019": "E_j⁺ ≡ ∫ x f_j(x) dx / ∫ f_j(x) dx, both from K to ∞", "020": "E_j⁻ ≡ ∫ x f_j(x) dx / ∫ f_j(x) dx, both from −∞ to K.", "021": "v_j ≡ F_j⁻ / F_j⁺,", "022": "m ∈ (−∞, ∞), F_j⁺ E_j⁺ + F_j⁻ E_j⁻ = m, *1.2",
    "023": "E(P(K, M)) = γ E_j⁺ × E(Σ 1) *1.45", "024": "γ E_j⁺", "025": "E(Σ 1) = (E(Σ 1) ∧ M). *1.55", "026": "E(Σ 1) = Σ F_j⁺ 1 *1.3", "027": "{(1 − F_j⁺), F_j⁺(1 − F_j⁺), F_j⁺²(1 − F_j⁺), …, F_j⁺ᴹ⁻¹(1 − F_j⁺)}, *1.9", "028": "Σ 1 = Σ (i − 1) F_j⁺⁽ⁱ⁻¹⁾ (1 − F_j⁺) = F_j⁺ / (1 − F_j⁺) *1.5", "029": "F_j⁺ ∈ (0, 1)",
    "030": "E(P(K, M)) = γ E_j⁺ F_j⁺ / (1 − F_j⁺)", "031": "E_j⁺,", "032": "F_j⁻,", "033": "E_j⁺ = (m − m⁻) / F_j⁺,", "034": "(X_i), i = 1 … n, = (X_1, X_2, … X_n)", "035": "lim (1/n) Σ X_i = m as n → ∞", "036": "(ℝ⁺)", "037": "(X_i,t), t = 1 … T, = (X_i,1, X_i,2, … X_i,T)",
    "038": "∀t, lim (1/n) Σ 1(X_i,t−1 > 0) X_i,t = m (1 − (1/n) Σ 1(X_i,t−1 ≤ 0)) as n → ∞. *1.45", "039": "∀i, lim (1/T) Σ 1(X_i,t−1 > 0) X_i,t = 0 as T → ∞.", "040": "(1 − (1/n) Σ 1(X_i,t−1 = 0))", "041": "the measure of the union over T of A_t ∩ the complements of A_i up to t", "042": "ν(the union over T of A_t)",
    "043": "S_n = Σ log(X_i), i = 1 … n", "044": "S_T = Σ log(X_t), t = 1 … T", "045": "∀i, X_i,t = X_i,t−1 + Z_i,t if X_i,t−1 > L, 0 otherwise", "046": "∀i, X_i,t = X_i,t−1(1 + Z_i,t) ≈ X_i,t−1 e^Z_i,t if X_i,t−1 > L, 0 otherwise *1.5", "047": "E(τ ∧ T) ≈ E(τ) = Σ i ((p/λ)(1 − p/λ)ⁱ⁻¹), i = 1 … λN, *1.3", "048": "lim (1 − F*²(x)) / (1 − F(x)) = 2 as x → +∞",
    "049": "Σ x_i, i = 1 … n", "050": "a) lim P(S_n > x) / P(X > x) = n as x → ∞; b) lim P(S_n > x) / P(M_n > x) = 1 as x → ∞", "051": "∫ e^εx dF(x) = +∞ from 0 to ∞", "052": "f_j of Xʲ, j ∈ ℕ.", "053": "ν ∈ ℝ⁺", "054": "τ = inf{(t + (i − 1)Δt) : x at Δt(i − 1) + t < K}, *1.25", "055": "Σ", "056": "Σ ≡", "057": "Δt,", "058": "∀t, P(X_t = 0) > 0", "059": "X_0 > 0, E_N(X_t) < ∞", "060": "E_T(X_i)",
    "061": "E_N(X_t) ≥ E_T(X_i)", "062": "1(X_t−1 > 0)", "063": "E_N(X_t−1) ≤ E_N(X_t).", "064": "∞", "065": "1/x,", "066": "τ = {inf t : X_i,t > L}", "067": "t → ∞", "068": "λ", "069": "E(τ) = λ/p,", "070": "X = (X_i), 1 ≤ i ≤ n", "071": "M_n = max x_i, 1 ≤ i ≤ n", "072": "x → +∞", "073": "x → −∞", "074": "Σ F_j⁺⁽ⁱ⁻¹⁾ (1 − F_j⁺) = 1 − F_j⁺ᴹ ≃ 1"}
POINTS = .285       # of the text's ten, for each pixel


class Reader(import_kafka.Reader):
    PAGE = r"pg(\d+|[ivxl]+)$"
    def mark(self, tag, k): return "b" if k == "strong" else super().mark(tag, k)


class Taleb(Edition):
    id, title, author, edition = "taleb", "Skin in the Game: Hidden Asymmetries in Daily Life", "Nassim Nicholas Taleb", "Allen Lane, 2018"
    shelf, root, images, front, reader, chapterlinks = None, "OPS/xhtml/", "OPS/images/", "OPS/images/cover.jpg", Reader, True
    mend = {"It may be that be that some": "It may be that some"}
    ALT = {"001": "A lemonade container with a small circled U on its label", "002": "Renormalization in three steps: four boxes, each of four boxes, turn one colour as the minority wins", "003": "Two targets: shots spread around the centre, and shots close together away from it",
           "004": "The real world as a large area, and what science knows as a small one inside it", "005": "A drawing comparing one person’s path through time with many people at once", "006": "Layers of risk, from the individual to the tribe, humanity and the ecosystem",
           "007": "A payoff that rises in small steps and then falls sharply", "008": "Bars of steady gains, and one very large loss at the end", "009": "A curve that comes ever closer to certain ruin with time"}

    def clean(self, t, f):
        t = re.sub(r'<div style="display:none;">.*?</div>|<a id="GBS[^"]*"/>', "", t, flags=re.S); t = re.sub(r'<div class="caption"([^>]*)>(.*?)</div>', r'<p class="caption"\1>\2</p>', t, flags=re.S)
        t = re.sub(r'<span class="bi">(.*?)</span>', r"<strong><em>\1</em></strong>", t, flags=re.S); t = re.sub(r'<li class="EB24List1?"([^>]*)>(.*?)</li>', r'<p class="li"\1>\2</p>', t, flags=re.S)
        t = re.sub(r'(class="footnote_(?:link|return)"[^>]*>)fn(\d+)', r"\1\2", t); return t.replace("<blockquote", '<blockquote class="bq"')

    def build(self):
        self.contents(); self.page = 1; self.waiting = []; self.used = set()
        for p in (ps := self.read("dedication.xhtml")): p["c"] = [(" " if ch == "\n" else ch, ms) for ch, ms in p["c"]]
        self.chapter("Dedication", p=ps[0], extra=1)
        for p in ps: self.put(p, "p", p["c"], mid=1)
        self.footnotes(); self.glossary(); part, parts = None, []
        for f in self.order:
            if f.startswith("part"): part = title_case(self.names[f"{f}.xhtml"]).replace("Into", "into"); parts.append(f); continue
            self.one(f, part)
            while parts: self.at[f"{parts.pop()}#"] = self.chapters[-1]["sections"][0]["id"]
        self.one("epilogue", "Closing"); self.one("appendix", "Back matter"); self.back("notes"); self.back("glossary"); self.back("bibliography")
        ps = self.read("acknowledgments.xhtml"); self.chapter("Acknowledgments", "Back matter", p=ps[0], extra=1)
        for p in ps[1:]: self.put(p, "p", p["c"])

    def contents(self):
        """The contents page has the order, and every heading in upper and lower case."""
        t = self.z.read(f"{self.root}toc.xhtml").decode(); t = t[t.index("<body"):]; self.names, self.order = {}, []
        for to, name in re.findall(r'<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', t, re.S):
            self.names.setdefault(to, re.sub(r"\s+", " ", html.unescape(re.sub("<[^>]+>", "", name))).strip())
            if (m := re.match(r"(part|introduction|prologue|chapter)\w*(?=\.xhtml)", to)) and m[0] not in self.order: self.order.append(m[0])

    def footnotes(self):
        page = self.page; key = None
        for p in self.read("footnotes.xhtml"):
            if p["tag"] == "h5": continue
            c = trim(self.shown(p["c"])); m = re.match(r"(\d+)\s*", text_of(c))
            if m and any(x[0] == "@" for x in c[0][1]): self.note(p, m[1], c[m.end():], foot=True)
            else: self.terms[f"n{len(self.terms)}"]["def"] += plain(" ") + c
        self.page = page

    def glossary(self):
        page = self.page
        for p in self.read("glossary.xhtml")[1:]:
            c = trim(p["c"]); m = re.match(r"([^:]+):\s*", text_of(c)); i = next(i for i in p["ids"] if "#glos_" in i)
            self.terms["g" + i[-2:]] = {"term": m[1], "def": [(ch, tuple(x for x in ms if x[0] != "@")) for ch, ms in c[m.end():]]}
        self.page = page

    def link(self):
        def opened(c): return [(ch, tuple(re.sub(r"^@glossary#glos_", "term:g", m) for m in ms)) for ch, ms in c]
        for c in self.chapters:
            for s in c["sections"]:
                for b in s["blocks"]:
                    if "c" in b: b["c"] = opened(b["c"])
        for t in self.terms.values(): t["def"] = opened(t["def"])
        super().link(); self.problems = [x for x in self.problems if not (x[0] == "uncalled note" and x[1][0] == "g")]

    def one(self, f, part):
        ps = self.read(f"{f}.xhtml"); heads = []
        while ps[0]["tag"] == "h2": heads.append(ps.pop(0))
        head = heads[0] if heads else ps[0]; said = [self.flat(p) for p in heads] or ["Introduction"]
        label = said[0] if said[0].startswith("Chapter") else ""; self.chapter(said[-1] if label else ": ".join(x.rstrip(":") for x in said), part, label, head)
        for p in heads: self.mark(p, self.chapters[-1]["sections"][0]["id"])
        self.waiting = [x for p in heads for x in p["c"] if any(m.startswith("@footnotes") for m in x[1])]
        if f == "epilogue": self.chapters[-1]["title"] = self.chapters[-1]["sections"][0]["title"] = self.flat(head)
        for i, p in enumerate(ps):
            k, c = p["k"], p["c"]; quoted = "bq" in p["within"]; pics = [ms[0][4:] for ch, ms in c if ch == "￼"]
            if p["tag"] == "h5" and k.startswith("EB07SmallCapsMediumHeadL"): self.head(p, f)
            elif p["tag"] == "h5": self.put(p, "cap", plain(title_case(self.flat(p)) if "TBLNT" not in k else self.flat(p).replace("FROM TALEB AND SANDIS", "From Taleb and Sandis").replace("WHERE WE LEFT OFF IN ", "Where We Left Off in ").replace("ANTIFRAGILE", "Antifragile")))
            elif p["tag"] == "h4": self.put(p, "h2", c)
            elif p["tag"] == "table": p["rows"][0] = [{**x, "c": [(ch, ("b",)) for ch, _ in x["c"]]} for x in p["rows"][0]]; self.table(p)
            elif p["tag"] == "img": n = p["src"][len(STEM):][:3]; self.picture(p, self.ALT[n], 400, **({"photo": 1} if n == "001" else {}))
            elif k == "caption": self.put(p, "cap", c)
            elif k.startswith("EB20") and not i: self.put(p, "p", [(ch, tuple(m for m in ms if m != "i") if "i" in ms else (*ms, "i")) for ch, ms in c], mid=1)
            elif pics and len(pics) == 1 and not re.search(r"\w", text_of(c)): self.formula(p, pics[0][len(STEM):][:3])
            else:
                c = self.shown(c)
                if self.waiting: c = trim(c) + self.waiting; self.waiting = []
                self.put(p, "p", c, **({"in": 1} if quoted or k == "li" else {}), **({"gap": 1} if k.startswith("EB01") else {}))

    def head(self, p, f):
        """A section. A note called from a heading is called from the end of its first paragraph instead."""
        i = next(i for i in p["ids"] if "#ski" in i).split("#")[1]; c = trim(p["c"]); n = next((k for k, (_, ms) in enumerate(c) if any(m.startswith("@footnotes") for m in ms)), len(c))
        self.section((self.names.get(f"{f}.xhtml#{i}") or "").replace("Pikketism", "Pikettism") or title_case(text_of(c[:n]).strip()), p); self.waiting = c[n:]

    def shown(self, c):
        """Text with the formulas in it."""
        out = []
        for ch, ms in c:
            if ch != "￼": out.append((" " if ch == "\n" else ch, ms)); continue
            n = ms[0][4 + len(STEM):][:3]
            if n in LETTERS: out.append((LETTERS[n], ("i",))); continue
            w, h, more = self.drawn(n); w, h = w * POINTS * more, h * POINTS * more; said = FORMULAS[n].partition(" *")[0]
            out += [(x, (f"pic:f{n}:{w:.1f}x{h:.1f}:{max(0, h / 2 - 2.6):.1f}",)) for x in said]
        return out

    def drawn(self, n):
        """A formula cut to its ink, as black on white, and how much to enlarge it."""
        self.used.add(n); pix = pymupdf.Pixmap(pymupdf.csGRAY, pymupdf.Pixmap(self.z.read(f"{self.images}{STEM}{n}_IMGX.jpg"))); s, w = pix.samples, pix.width
        dark = [i for i, v in enumerate(s) if v < 150]; x0, x1, y0, y1 = min(i % w for i in dark), max(i % w for i in dark) + 1, dark[0] // w, dark[-1] // w + 1
        rows = b"".join(s[y * w + x0:y * w + x1] for y in range(y0, y1)); low = min(rows); rows = rows.translate(bytes(min(255, max(0, (v - low) * 255 // (245 - low))) for v in range(256)))
        pymupdf.Pixmap(pymupdf.csGRAY, x1 - x0, y1 - y0, rows, False).save(self.out / "fig" / f"f{n}.png"); return x1 - x0, y1 - y0, float(FORMULAS[n].partition(" *")[2] or 1)

    def formula(self, p, n):
        w, h, more = self.drawn(n); by = min(POINTS * 1.08 * more, 415 / w); self.put(p, "fig", src=f"f{n}.png", w=round(w * by), h=round(h * by), ex=False, alt=FORMULAS[n].partition(" *")[0], eq=1)

    def back(self, f):
        ps = self.read(f"{f}.xhtml"); self.chapter(self.flat(ps[0]), "Back matter", p=ps[0], extra=1)
        for p in ps[1:]: self.put(p, "p", [(" " if ch == "\n" else ch, ms) for ch, ms in p["c"]], **({"hang": 1} if p["k"].startswith("Hang") and p["k"] != "Hang1" else {}), **({"in": 1} if p["k"] == "Hang1" else {}))


def find(path):
    if Path(path).suffix.lower() != ".epub": return False
    try: return f"{Taleb.images}{STEM}010_IMGX.jpg" in zipfile.ZipFile(path).namelist()
    except Exception: return False
