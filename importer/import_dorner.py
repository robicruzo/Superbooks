"""Dietrich Dörner, The Logic of Failure, from an EPUB that is an uncorrected scan.

The scan lost umlauts, dashes, the drop capitals and the number of nearly every note, and it has the index only as
pictures. The tables below put back what can be known from the sense, from the notes and from the pictures. The index is
read from its pictures when the book is imported. The scan has no page numbers, so the index can't lead to its pages.
"""
import re, subprocess, tempfile, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pymupdf
from import_dostoyevsky import text_of
from import_econbooks import plain
from import_kafka import Edition

# Two words that the scan joins with a hyphen where the book has a dash.
DASHED = set((
    "2-the Chernobyl-when Tanaland-it World-at act-forward action-after activities-questioning again-unrealistically-the aid-neither all-by altogether-is and-as approach-though ask-is asked-involves "
    "before-if behavior-a but-there's but-to cases-the cattle-their cattle-then causation-an change-the chess-indeed cigarettes-and clarity-or clarity-the climb-on closely-though competence-plays "
    "concept-this consciously-not decisions-presumably degree-active development-exponential device-thus disappears-unclear down-or easier-provided easily-as economize-to effect-that effort-underlies "
    "element-for elements-fish example-that experiment-break experiment-the experts-and fact-would firms-had fish-can form-that's formation-generalizing goal-as goal-the graph-to group-this groups-an "
    "hand-he here-complexity horror-that house-the hypotheses-derived hypothesizing-in illustrates-a increase-that infectiousness-and information-was instruction-can it-human it-led learned-can local-they "
    "mind-assumptions mortality-and not-in nourishment-die ones-varied operators-did origins-a other-and outline-or participants-and particular-had pastureland-can people-in performance-that plan-and "
    "planning-formulating plants-but population-without prey-sheep-variable problems-or problems-these processes-and question-as rapidly-a rationality-all reach-1 real-bad reality-a realize-with "
    "recognize-thus reflection-clearly regulator-at remain-and requested-that rice-one ritualization-there rolling-is secure-we see-in segments-by self-evident-of self-protection-the sequence-that "
    "sequence-without situation-certainly situation-whether some-by something-a star-but subcontractors-and success-in summit-we supren-re system-are system-helping task-to terns-experiment that-at that-we "
    "there-we thinking-without this-very to-of too-by towns-but two-will unpopular-that valve-immediately variable-than variables-athletic variables-constitute variables-what well-goal well-retail "
    "well-versed while-proceeded "
).split())
# Words that lost their hyphen, words cut in two, and words misread. In a pair, "a|b" is what it was and what it is.
WHOLE = "elu cidated|ei ther|prehis toric|ad ministration|con ducted|con viction|par ticipants|peo ple|li brary|possibili ties|chal lenges|ac countable|ac complished|antici pated|exponen tial|con ditions|con stantly|nega tive|inter esting|practi tioners|in stances|cer emony|conse quences|fre quently|with out".split("|")
SLIPS = dict(x.split("|") for x in """birthcontrol|birth-control;selforganization|self-organization;selfdamping|self-damping;selfconfidence|self-confidence;selfprotection|self-protection;userfriendliness|user-friendliness;compoundinterest|compound-interest;wellintentioned|well-intentioned;atomicbomb|atomic-bomb;starshaped|star-shaped
headstart|head-start;HIVinfected|HIV-infected;allencompassing|all-encompassing;predatorprey|predator-prey;efficiencydiversity|efficiency-diversity;timedependent|time-dependent;blueyellow|blue-yellow;greenyellow|green-yellow;illdefined|ill-defined;longterm|long-term;twentyone|twenty-one;TrevorRoper|Trevor-Roper
Noshopping|No—shopping;Noif|No—if;individualfourteen|individual—fourteen;formhad|form—had;subtlylinked|subtly—linked;monthsthe|months—the;though often|though often;randonmly|randomly;comnnunities|communities;systerns|systems;Furthermnore|Furthermore;numhers|numbers;mnakers|makers;and mappropriately|and inappropriately;asyminetry|asymmetry;assunmption|assumption;preprogrannued|preprogrammed;Zangeineister|Zangemeister
bevond|beyond;I lowever|However;methodismn|methodism;supren-re|supreme;higher taxes, sav,|higher taxes, say,;Latnu|Lamu;the power" they|the power they;be clone for|be done for;seen sonic|seen some;predictions arc|predictions are;did lilt on|did hit on;we stiffer a|we suffer a;"tinge" into|"time" into;an(] the right"|and the "right";this hook provides|this book provides;a hank, medical|a bank, medical;leap hack and|leap back and;first thing 1 we|first thing we;5 50?|550?;.. . these|… these
imagination, lie|imagination, he;Then lie|Then he;sudden lie|sudden he;and lie|and he;could not he|could not be;ready to he|ready to be;status will he|status will be;it can he|it can be;Plans must he|Plans must be;appears to he|appears to be;as it should he|as it should be;that it should he|that it should be;building should he|building should be;usually he|usually be;therefore he forced|therefore be forced;has to he|has to be;can also he|can also be;may not he|may not be;stalk, may he|stalk, may be;there must he|there must be;component would he|component would be
the had|the bad;to be had mayors|to be bad mayors;themselves, had participants|themselves, bad participants;and had (|and bad (;The good and had|The good and bad;Dorner|Dörner;Jurgen Kuhle|Jürgen Kühle;Kiihle|Kühle;Kahle|Kühle;Schrodinger|Schrödinger;Rudiger|Rüdiger;Bertalanffv|Bertalanffy;puffs on volt|puis on voit;puffs on voit|puis on voit;papier-mache|papier-mâché;02 injg|02 mjg;FS =|F⟨_5⟩ =
F0, F1, F2, F;....|F⟨_0⟩, F⟨_1⟩, F⟨_2⟩, F⟨_3⟩, ….;F0 = 220 +1=2'+1=2+1=3,F,=5,F2=17,andF3=257|F⟨_0⟩ = 2⟨^2⁰⟩ + 1 = 2⟨^1⟩ + 1 = 2 + 1 = 3, F⟨_1⟩ = 5, F⟨_2⟩ = 17, and F⟨_3⟩ = 257;2"" grains|2⟨^63⟩ grains;11/10 - 1.1, 12/11 - 1.091, 13/12 - 1.083|11/10 = 1.1, 12/11 = 1.091, 13/12 = 1.083;B - 2C - A|B − 2C − A;but A - C|but A − C;where to find|where to find."
Uber die|Über die;Ober die|Über die;Problemlosen|Problemlösen;Enrotionen|Emotionen;Kompliziertheitsmassen fur|Kompliziertheitsmassen für;Informationsverarheitung|Informationsverarbeitung;Begriffshildung|Begriffsbildung;Universitat, Weltbild|Universität, Weltbild;to nie.|to me.;geplundert|geplündert;Veranderung|Veränderung;heim|beim;Fakultat for|Fakultät für;Ausgewahlte|Ausgewählte;quantity k„|quantity k⟨_0⟩;forniula|formula;fornila|formula
A. Biirkle|A. Bürkle;Eire Untersuchung uber|Eine Untersuchung über;Fiihigkeit|Fähigkeit;zu schatzen|zu schätzen;Allgerneine|Allgemeine;FrankischerTag|Fränkischer Tag;Frdnkischer'Iag|Fränkischer Tag;1988;Abendzeitung|1988; Abendzeitung;where In|where ln;values k„|values k⟨_0⟩;Then k„|Then k⟨_10⟩;and th the|and t⟨_h⟩ the;where t; represents|where t⟨_i⟩ represents;If t - t, _ 80|If t − t⟨_i⟩ = 80;Unigang|Umgang;Rauber|Räubern;okologischen|ökologischen;Systems;"|Systems,"
SchUtte|Schütte;morpological|morphological;Welthild|Weltbild;Denken.s|Denkens;Strategic des|Strategie des;fiir Betreibswirtschaft|für Betriebswirtschaft;Untersttclrungen|Untersuchungen;Problemlosekompetenz|Problemlösekompetenz;Problemelosekompetenz|Problemlösekompetenz;Gottingen|Göttingen;Losungen|Lösungen;Hintergrunde fur|Hintergründe für;haufig|häufig;Phanomen|Phänomen;Losungsvorstellungen|Lösungsvorstellungen;Gedachtnisstruktur|Gedächtnisstruktur;1. Kant|I. Kant;Entscheidungssituationen, Sprache|Entscheidungssituationen," Sprache
" Problemlösen, Entscheiden|"Problemlösen, Entscheiden;marked "w"' shows|marked "w" shows;Through,' " Readings|Through,'" Readings;Enzyklopadie|Enzyklopädie;Experten fur|Experten für;Zeitschrift fur|Zeitschrift für;Handle and|Händle and;Greenvale's citizenry.|Greenvale's citizenry.);University Press, 1966.|University Press, 1966).;1 have|I have;S. J. Goebbels|8. J. Goebbels""".replace("1988;Abendz", "1988\0Abendz").replace("1988; Abendz", "1988\0 Abendz").replace('Systems;"', 'Systems\0"').replace("F2, F;", "F2, F\0").replace("t; rep", "t\0 rep").replace("\n", ";").split(";"))
SLIPS = {a.replace("\0", ";"): b.replace("\0", ";") for a, b in SLIPS.items()}
GERMAN = r"(?<=Emotionen )and|(?<=Handlungsregulation )and|(?<=Weltbild )and|(?<=Entstehung )and|(?<=Sprache )and|(?<=Räubern )and|(?<=Information )and(?= Verh)|(?<=Sprachstil )and|(?<=erfolgreicher )and|(?<=Phänomen )and|(?<=Problemsituationen )and|(?<=Entscheiden )and|(?<=Systemtheorie )and"
# Where each note is called: the words before its number, by file.
CALLS = {8: ["Okavango delta.", "prehistoric times.", "cognitive apparatus.", "thinking really is."], 10: ["the inevitable result."], 11: ["administration increased steadily.", "this kind of behavior.", "problem-solving experiment."], 12: ["psychological factors involved.", "Bay of Pigs invasion."],
         15: ["in fact been made."], 21: ['"efficiency diversity."'], 22: ["of moderate difficulty.", 'in the way of insight."', "for many situations.", "repair-service behavior."], 23: ['the need for this."'],
         25: ["amply documented.", "variables in the system."], 27: ["must be the cause.", "supports our hypotheses."], 28: ['value for strategy."', "Russian artillery.", "readiness to reach decisions.", "of the Third Reich."],
         31: ["compound-interest formula.", "days of motorization.", "in West Germany.", "the compound-interest formula.", "have AIDS in 2001.", 'previously feared."'], 32: ['Has Dropped Sharply."', "number of cases.)", "for AIDS cases.", 'is 80 percent."', "artificially high.", "shown in figure 24.", 'here for comfort."'],
         34: ["problems that emerge."], 35: ["have just described.", "answer this question."], 39: ["example of reverse planning.", "a standard method.", "able to effect there.", "the available possibilities.", "unsuccessful strategies.", '11 minutes."', "of the general directives.", 'lose his campaign."', "decision-making capacity they had.", 'relaxed circumstances."', "concept of 'nonplanning.' \"", "and sociology?"],
         40: ["in fact spent.", "of living cells.", 'mastery of nature."', "help of three pitchers.", "each individual trunk.", "deconditionalized planning.", "was quite high.", "certainty of effectiveness.", "Moro planning game.", "good problem solvers.", 'where to find."'], 41: ["of ballistic behavior.", "variability of dosages.", "of our measures."],
         43: ["at their roots.", "played a role.", 'of their possibilities."', "than of genius.", "an array of lights.", 'efficiency analysis."', 'and "implicit" knowledge.']}
STARTS = {"⟦00082⟧'e": "We", "⟦00094⟧r~ analand": "Tanaland", "⟦00057⟧analand": "Tanaland", "⟦00049⟧rhy": "Why", "⟦00078⟧he": "The", "⟦00053⟧'e": "We", "⟦00042⟧_f": "If", "⟦00079⟧e": "We"}
CHAPTERS = [(10, 13, "Some Examples"), (14, 20, "The Demands"), (21, 24, "Setting Goals"), (25, 29, "Information and Models"), (30, 37, "Time Sequences"), (38, 42, "Planning"), (43, 44, "So Now What Do We Do?")]
HAMLET = ["And thus the native hue of resolution", "Is sicklied o’er with the pale cast of thought,", "And enterprises of great pith and moment", "With this regard their currents turn awry,", "And lose the name of action."]
FORMULAS = {"00038": "Fₙ = 2 to the power of 2ⁿ, + 1", "00086": "kₙ = k₀ × (1 + p/100)ⁿ", "00015": "dt = ln (2) / [ln (1 + p/100)]", "00080": "y = 1 / (1 − exp [−a × (t_h − t)])", "00044": "p = 1 − exp (−r × [t − tᵢ])"}
# What the reading of the index gets wrong.
INDEX = [(r"^([a-z])l(?=efin)", r"\1"), (r"ind~x", "index"), (r"9›", "99"), (r"172-7\S+$", "172-73"), (r"204n.*", "204n"), (r"\+(?=\d)", "4"), (r"126-2\D+$", "126-28"), (r"126-27\D+$", "126-27"), (r"\$7", "57"), (r"18г", "187"), (r"Enterpr\S+?156", "Enterprise,” 156"), (r"\(the C", "(the G"), (r"^Creen", "Green"), (r"^Genn", "Germ"), (r"cynicismn", "cynicism"), (r"meniory", "memory"),
         (r"Intuition and, 41", "intuition and, 41"), (r"(?<=[a-z])[*]", "”"), (r"(?<=,)[*]", "”"), (r'^"magical,\S', '"magical,"'), (r"cont d", "cont'd"), (r"responsibility;", "responsibility,"), (r"57-58\.64", "57-58, 64"), (r"World War 1", "World War I"), (r"Irving\.", "Irving,"), (r"and\. 94", "and, 94"), (r"159\. 160", "159, 160"), (r"ritual and\. 45", "ritual and, 45"), (r"^“?truths? vs\.\.$", "truths vs., 24"), (r"^24$", ""), (r"thinking in,$", "thinking in, 6"), (r"acceleration\."," acceleration,"), (r"18[.]\s*$", "18"), (r"189[.]", "189,"), (r"compound interest formula", "compound-interest formula")]


def curl(t):
    t = re.sub(r"(^|(?<=[\s(\[—–‘“/]))[\"]", "“", t).replace('"', "”"); return re.sub(r"(^|(?<=[\s(\[—–“/]))'", "‘", t).replace("'", "’")


def read_pictures(pictures):
    """What stands in the pictures, line by line, in their order. Four readers share the work."""
    with tempfile.TemporaryDirectory() as d:
        for n, data in pictures.items(): (Path(d) / n).write_bytes(data)
        subprocess.run(["swiftc", str(Path(__file__).with_name("read_picture.swift")), "-o", f"{d}/read"], check=True, capture_output=True)
        names = [f"{d}/{n}" for n in pictures]; size = -(-len(names) // 4)
        with ThreadPoolExecutor(4) as pool: return "".join(pool.map(lambda i: subprocess.run([f"{d}/read", *names[i:i + size]], check=True, capture_output=True, text=True).stdout, range(0, len(names), size)))


class Dorner(Edition):
    id, title, author = "dorner", "The Logic of Failure: Recognizing and Avoiding Error in Complex Situations", "Dietrich Dörner"
    edition, shelf, root, images, front = "Translated by Rita and Robert Kimber. Metropolitan Books, 1996", None, "", "images/", "images/00028.jpg"

    def clean(self, t, f): return re.sub(r"<(/?)blockquote", r"<\1p", t)

    def files(self, n): return next(f for f in self.z.namelist() if f.endswith(f"split_{n:03}.html"))

    def pieces(self, *ns):
        """Paragraphs with their text put right. A picture is "⟦number⟧", and a note's call "⁅number⁆"."""
        out = []
        for n in ns:
            calls = list(CALLS.get(n, []))
            for p in self.read(self.files(n)):
                t = p["src"] if p["tag"] == "img" else "".join(ch if ch != "￼" else f"⟦{ms[0][4:9]}⟧" for ch, ms in p["c"]); t = f"⟦{t[:5]}⟧" if p["tag"] == "img" else t
                t = self.right(re.sub(r"\s+", " ", t).strip())
                while calls:
                    at = t.find(calls[0])
                    if at < 0: break
                    end = at + len(calls[0]); junk = re.match(r"""[\)]?['"`\-\d]*u?(?=$|\s|[A-Z(])""", t[end:]); self.called += 1
                    t = t[:end] + f"⁅{self.called}⁆" + ("" if re.match(r"$|\s", t[end + len(junk[0] if junk else ""):]) else " ") + t[end + len(junk[0] if junk else ""):]; calls.pop(0)
                if t: out.append({**p, "t": curl(t).replace("⁅", "⁅").strip(), "n": n})
            self.problems += [("no place for a note", n, c) for c in calls]
        return out

    def right(self, t):
        for a, b in STARTS.items(): t = t.replace(a, b)
        t = t.replace("AIDS- Forschung", "AIDS-Forschung"); t = re.sub(r"(\w)- (?!and |or )(\w)", r"\1\2", t)
        for w in WHOLE: t = re.sub(rf"\b{w}\b", w.replace(" ", ""), t)
        for a, b in SLIPS.items():
            if a in t:
                t, n = re.subn((r"\b" if a[0].isalnum() else "") + re.escape(a) + (r"\b" if a[-1].isalpha() else ""), lambda m: b, t)
                if n: self.mended.add(a)
        t = re.sub(GERMAN, "und", t); t = re.sub(r"[\w']+(?:-[\w']+)+", lambda m: m[0].replace("-", "—") if m[0].strip("'") in DASHED else m[0], t)
        t = re.sub(r'(?<=[a-z.,)]")-(?=\w)|(?<=[a-z])-(?=")', "—", t); t = re.sub(r"(?<=[a-z]) - (?=[a-z])", "—", t); t = re.sub(r"(?<=\d)-(?=\d)", "–", t)
        t = t.replace(" x ", " × ").replace("pop - ", "pop − ").replace("(pop—oldinfe", "(pop − oldinfe").replace("`", "'"); t = re.sub(r"\((?:\+-\+-\+)\)", "(+)", t); t = re.sub(r"\((?:[♦vVyY](?:-[♦vVY]-[vVY])?)\)", "(▼)", t)
        return re.sub(r"\. \. \.|\.\.\.", "…", t).replace("….", "….")

    def text(self, t, n):
        """The marks in a paragraph: raised and lowered figures, notes, and figures named in the text."""
        out = []
        for m in re.finditer(r"⟨([_^])(.*?)⟩|⁅(\d+)⁆|([^⟨⁅]+)", t):
            if m[1]: out += plain(m[2], "sub" if m[1] == "_" else "sup")
            elif m[3]: out += plain(m[3], f"@note#{n}-{m[3]}")
            else:
                c = plain(m[4])
                for f in re.finditer(r"\b[Ff]ig(?:ure|\.) (\d+[a-d]?)", m[4]):
                    if f.start(): self.named.append(f[1].rstrip("abcd")); c[f.start():f.end()] = plain(f[0], f"@fig#{f[1].rstrip('abcd')}")
                out += c
        return out

    def build(self):
        self.page, self.called, self.named = 1, 0, []
        self.one("Acknowledgments", [6], extra=1); self.one("Introduction", [8])
        for n, (a, b, title) in enumerate(CHAPTERS, 1): self.one(title, range(a, b), f"Chapter {n}", n)
        self.notes(); self.index(); self.one("About the Author", [46], part="Back matter", extra=1)
        self.at |= {f"fig#{n}": self.at.get(f"fig#{n}", self.at.get(f"fig#{n}a")) for n in self.named}; self.problems += [("no figure", k) for k, v in self.at.items() if v is None]
        self.problems += [("slip not found", a) for a in SLIPS if a not in self.mended]

    def one(self, title, ns, label="", number=0, part=None, **extra):
        self.called = 0; ps = [p for p in self.pieces(*ns) if not self.rule(p["t"])]; self.chapter(title, part, label, {"ids": [], "page": 1, "file": f"part{ns[0]}"}, **extra); held, seen = None, set()
        for i, p in enumerate(ps):
            t, k = p["t"], p["k"]; pic = re.fullmatch(r"⟦(\d+)⟧", t); after = ps[i + 1]["t"] if i + 1 < len(ps) else ""
            if k == "calibre1" and not pic and not t.startswith("Fig"): continue               # the chapter's name
            if pic and pic[1] == "00093": self.section("The Pale Cast of Thought", p)
            elif pic and pic[1] == "00056": self.put(p, "p", plain("\n".join(HAMLET)), verse=1, **{"in": 1})
            elif pic and pic[1] in FORMULAS: self.formula(p, pic[1])
            elif pic and pic[1] == "00011": self.shown(p, pic[1], "Four lines from Brecht’s “Song on the Inadequacy of Human Enterprise”", 250)
            elif pic:
                said = held or after; self.shown(p, pic[1], re.sub(r"^Fig\. \w+\. ?", "", said) or "A participant’s settings and the temperature that followed")
                if held: self.caption(p, held, number); held = None
            elif t.startswith("Fig.") and k == "calibre1":
                last = self.chapters[-1]["sections"][-1]["blocks"][-1:]
                if last and last[0]["t"] == "fig": self.caption(p, t, number)
                elif re.fullmatch(r"⟦\d+⟧", after): held = t
                else: self.problems.append(("caption alone", t))
            elif k == "calibre24": self.section(t.replace("...", "…"), p)
            elif k == "calibre20": self.put(p, "attrib", plain(t))
            else: self.put(p, "p", self.text(t, number), **({"in": 1} if k in ("calibre61", "calibre31") else {}))

    def rule(self, t):
        """A line across the page, or the publisher's mark."""
        m = re.fullmatch(r"⟦(\d+)⟧", t)
        return m and (m[1] == "00055" or pymupdf.Pixmap(self.z.read(f"images/{m[1]}.jpg")).height <= 30)

    def caption(self, p, t, number):
        m = re.match(r"Fig\. (\w+)\. ?", t); self.put({**p, "ids": [f"fig#{m[1]}"]}, "cap", self.text(t, number))

    def shown(self, p, name, alt, wide=420, **more):
        """A drawing, with the grey of the scan's paper turned white."""
        self.picture({**p, "src": f"{name}.jpg"}, alt, wide, **more); to = str(self.out / "fig" / f"{name}.png"); pix = pymupdf.Pixmap(to)
        pymupdf.Pixmap(pymupdf.csGRAY, pix.width, pix.height, pix.samples.translate(bytes(min(255, max(0, (v - 20) * 255 // 205)) for v in range(256))), False).save(to)

    def formula(self, p, n): self.shown(p, n, FORMULAS[n], 85 if n == "00038" else 165 if n in ("00086", "00015") else 185, eq=1)

    def notes(self):
        self.chapter("Notes", "Back matter", p={"ids": [], "page": 1, "file": "notes"}, extra=1); n = 0
        for p in self.pieces(44):
            t = p["t"]; pic = re.fullmatch(r"⟦(\d+)⟧", t)
            if p["k"] == "calibre24": m = re.match(r"(\d)\. ", t); n = int(m[1]) if m else 0; self.section(f"Chapter {n}: {CHAPTERS[n - 1][2]}" if n else t, p, extra=1); continue
            if p["k"] == "calibre1" and not pic: continue
            if pic: self.formula(p, pic[1]); self.terms[f"n{len(self.terms)}"]["def"] += plain(f" {FORMULAS[pic[1]]},"); continue
            m = re.match(r"(\d+)\. ", t); c = self.text(t, n)
            if m and p["k"] == "calibre31": self.note({**p, "ids": [f"note#{n}-{m[1]}"]}, m[1], c[m.end():], f"@call#{n}-{m[1]}")
            else: self.more({**p, "c": c})

    def link(self):
        for c in self.chapters:
            for s in c["sections"]:
                for b in s["blocks"]:
                    for _, ms in b.get("c", []):
                        for m in ms:
                            if m.startswith("@note#"): self.at.setdefault("call" + m[5:], f"{s['id']}/{b['id']}")
        super().link()

    def index(self):
        """The index, read from its pictures."""
        names = re.findall(r"images/(\d+\.jpg)", self.z.read(self.files(45)).decode()); self.chapter("Index", "Back matter", p={"ids": [], "page": 1, "file": "index"}, extra=1)
        try: said = read_pictures({n: self.z.read(f"images/{n}") for n in names})
        except (OSError, subprocess.CalledProcessError) as e: self.problems.append(("the index can’t be read without Xcode’s command line tools", str(e))); self.put(None, "p", plain("The index is only in the EPUB’s pictures, and they couldn’t be read when this book was imported.")); return
        entries, page = [], ""
        for line in said.splitlines():
            if line.startswith("==="): page = line[-9:-4]; continue
            x, _, t = line.split("\t"); x = float(x); t = t.strip()
            for a, b in INDEX: t = re.sub(a, b, t)
            if not t or "(cont" in t: continue
            whole = not entries or not re.fullmatch(r"[\d,–\s-]+", t) and (re.search(r"\d(?:n)?$|:$", entries[-1]["t"]) or re.search(r"\bsee (?:also )?\w[\w\s,-]*$", entries[-1]["t"]) and x < entries[-1]["x"] + .04)
            if whole: entries.append({"t": t, "x": x, "sub": x > .035 or page == "00063"})
            else: entries[-1]["t"] += (", " if entries[-1]["t"][-1].isdigit() else " ") + t
        letter = ""
        for e in entries:
            t = curl(re.sub(r"(?<=\d),(?=\d)", ", ", re.sub(r"(?<=\d)\s*-\s*(?=\d)", "–", e["t"]))); a = "" if e["sub"] else re.sub(r"\W", "", t)[:1].upper(); new = a and a != letter; letter = a or letter
            self.put(None, "p", plain(t), hang=1, **({"in": 1} if e["sub"] else {}), **({"gap": 1} if new else {}))


def find(path):
    if Path(path).suffix.lower() != ".epub": return False
    try: z = zipfile.ZipFile(path); return any("The_Logic_Of_Failure" in n and n.endswith("split_045.html") for n in z.namelist()) and "images/00064.jpg" in z.namelist()
    except Exception: return False
