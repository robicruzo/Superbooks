"""Stephen Toulmin, The Uses of Argument, from an EPUB that calibre made out of a PDF of Cambridge's updated edition.

The conversion ran page numbers, running heads and footnotes into the text, cut paragraphs at lines that open with a
quotation mark, flattened the diagrams into loose words and shuffled the index's two columns together. Here the
paragraphs are joined again, each footnote opens from its number, the diagrams are drawn anew from their words and the
index is sorted back into its columns. The accents the Greek lost are restored. FIXES holds every change to the wording.
"""
import html, re, zipfile
from pathlib import Path
import pymupdf
from import_dostoyevsky import text_of, trim
from import_econbooks import number, plain
from import_kafka import Edition

NOTES = {43: (1, 2), 45: (3,), 47: (4,), 50: (5,), 51: (6,), 52: (7,), 58: (8,), 59: (9,), 66: (10,), 67: (11, 12), 70: (13,), 78: (14,), 79: (15,), 80: (16, 17), 127: (1,), 146: (1,), 149: (2,), 152: (3,), 219: (1,)}
OPENERS = (-5, -1, 1, 11, 41, 87, 135, 195, 233, 239)        # pages with their number at the foot
FRONT = {-2: "xi", -1: "xiii", 0: "xiv"}
ESSAYS = [("I", "Fields of Argument and Modals", ["The Phases of an Argument", "Impossibilities and Improprieties", "Force and Criteria", "The Field-Dependence of Our Standards", "Questions for the Agenda"]),
          ("II", "Probability", ["I Know, I Promise, Probably", "‘Improbable But True’", "Improper Claims and Mistaken Claims", "The Labyrinth of Probability", "Probability and Expectation", "Probability-Relations and Probabilification", "Is the Word ‘Probability’ Ambiguous?", "Probability-Theory and Psychology", "The Development of Our Probability-Concepts"]),
          ("III", "The Layout of Arguments", ["The Pattern of an Argument: Data and Warrants", "The Pattern of an Argument: Backing Our Warrants", "Ambiguities in the Syllogism", "The Notion of ‘Universal Premisses’", "The Notion of Formal Validity", "Analytic and Substantial Arguments", "The Peculiarities of Analytic Arguments", "Some Crucial Distinctions", "The Perils of Simplicity"]),
          ("IV", "Working Logic and Idealised Logic", ["An Hypothesis and Its Consequences", "The Verification of This Hypothesis", "The Irrelevance of Analytic Criteria", "Logical Modalities", "Logic as a System of Eternal Truths", "System-Building and Systematic Necessity"]),
          ("V", "The Origins of Epistemological Theory", ["Further Consequences of Our Hypothesis", "Can Substantial Arguments be Redeemed? I: Transcendentalism", "Can Substantial Arguments be Redeemed? II: Phenomenalism and Scepticism", "Substantial Arguments Do Not Need Redeeming", "The Justification of Induction", "Intuition and the Mechanism of Cognition", "The Irrelevance of the Analytic Ideal"])]
FRONTS = ["Preface to the Updated Edition", "Preface to the Paperback Edition", "Preface to the First Edition", "Introduction", "Conclusion", "References"]
TITLES = sorted([*FRONTS, *(t for _, title, ts in ESSAYS for t in [title, *ts])], key=len, reverse=True)
END = re.compile(r"[.?!][’”)]*$"); PAUSE = re.compile(r"[:;][’”)]*$")


def tidy(s):
    """A line with its italics between underscores, and none around mere spaces and stops."""
    on, cs = False, []
    for ch in re.sub(r"\s+", " ", re.sub("[\uf8e0-\uf8ff]", " ", s)):
        if ch == "_": on = not on
        elif not (ch == " " and cs and cs[-1][0] == " "): cs.append([ch, on])
    for i, (ch, _) in enumerate(cs):
        if ch in " .,;:§": cs[i][1] = bool(i and cs[i - 1][1] and next((o for c, o in cs[i + 1:] if c not in " .,;:§"), False))
    out, on = "", False
    for ch, o in cs:
        if o != on: out += "_"; on = o
        out += ch
    out = (out + "_" * on).strip().replace(" . . . ", " … ").replace(". . .", "…")
    return re.sub(r" (_?)(?=[,.;:)](?!\w))", r"\1", re.sub(r"([(‘“]) (?=_?[\w…])", r"\1", out)).replace("- _h_", "-_h_").replace("fac¸on", "façon")


def pages(z):
    text = "".join(z.read(f"index_split_00{i}.html").decode().split('<body class="calibre">')[1] for i in range(5)); out, page = {}, None
    for m in re.finditer(r'<p class="calibre1">(.*?)</p>', text, re.S):
        if a := re.search(r'id="p(\d+)"', m[1]): page = int(a[1]) - 12; out[page] = []
        if s := tidy(html.unescape(re.sub("<[^>]+>", "", re.sub(r"</?i\b[^>]*>", "_", m[1])))): out[page].append(s)
    return out


def body(ls, page):
    """A page's lines without its number and running head."""
    bare = lambda s: re.sub(r"[_\s]", "", s)
    if page in OPENERS: ls[-1] = re.sub(r"\s*\b(\d+|[xvi]+)$", "", ls[-1])
    elif bare(ls[0]).isdigit() or re.fullmatch("[xvi]+", ls[0]): ls = ls[2:]
    elif bare(ls[1]).isdigit(): ls = ls[2:]
    elif re.search(r"(\d+|[xvi]+)$", ls[0]) and len(ls[0]) < 90: ls = ls[1:]
    if page == -2: ls = [s for s in ls if s != "xi"]
    return [s for s in ls if s]


def flow(z):
    """The book as paragraphs, "# " before headings, and "⟦5⟧" where page 5 begins. Notes come apart."""
    src, out, notes = pages(z), [], {}
    for page in range(-5, 241):
        ls = body(src[page], page)
        for n in reversed(NOTES.get(page, ())):
            i = max(k for k, s in enumerate(ls) if re.search(rf"(?:^| ){n} (?=[_‘SC])", s)); m = list(re.finditer(rf"(?:^| ){n} (?=[_‘SC])", ls[i]))[-1]
            notes[page, n] = " ".join([ls[i][m.end():], *ls[i + 1:]]); ls[i + 1:] = []; ls[i] = ls[i][:m.start()]
            if not ls[i]: ls.pop(i)
        for n in NOTES.get(page, ()):
            k = next(k for k, s in enumerate(ls) if re.search(rf"(?<=[’.,]){n}(?!\d)", s)); ls[k] = re.sub(rf"(?<=[’.,]){n}(?!\d)", f"[^{page}.{n}]", ls[k], count=1)
        for i, s in enumerate(ls):
            mark = f"⟦{page}⟧" if not i else ""; flat = s.replace("_", ""); t = next((t for t in TITLES if flat.startswith(t) and (len(flat) == len(t) or (flat[len(t)] == " " and flat[len(t) + 1].isupper() and len(t) > 12))), None)
            if t and (len(flat) == len(t) or len(t) > 25): out.append(f"{mark}# {t}"); s = flat[len(t):].strip() if "_" not in s[:len(t)] else ""; mark = ""; s = s and s
            if not s: continue
            was = re.sub(r"\[\^[\d.]+\]$|_$", "", out[-1]) if out else "."
            if not out or out[-1].lstrip("⟦-0123456789⟧").startswith("# ") or not s.lstrip("_").startswith(tuple("abcdefghijklmnopqrstuvwxyz")) and (END.search(was) or PAUSE.search(was) and s[0] not in "‘“"): out.append(mark + s)
            else: out[-1] += ("" if was.endswith("-") or was.endswith("—") else " ") + mark + s
    return out, notes


# Hyphens left from the ends of lines, and misprints
SOFT = """com-mentary for-malist emerg-ing oper-ations un-ruled indi-visible in-admissibility like-wise straight-forward misappre-hending al-luded
un-deserving crys-tals impover-ishing per-suasively suscep-tible re-mainder enter-tain detec-tion incompre-hensibility equiangu-lar illegiti-mate elabora-tions
theodo-lite ex-perimenters specifi-able doc-umentary ac-quaintances en-deavours asymmetri-cal im-mediately ap-prehending high-way back-gammon inter-personal""".split()
SLIPS = dict(x.split("=") for x in """similiar=similar qualifer=qualifier possiblity=possibility statments=statements statment=statement cetainly=certainly hve=have distincion=distinction
characterstics=characteristics whetever=whatever relatins=relations arguements=arguments alredy=already competitiors=competitors expresssions=expressions occassion=occasion differnt=different furture=future apear=appear
conviced=convinced prolems=problems unaviodable=unavoidable mstaken=mistaken rigourous=rigorous reexpress=re-express sympatrise=sympathise""".split())
FIXES = [
    ("GREEK\nAristotle, _Prior Analytics_, 24a10 ", "@epi Πρῶτον εἰπεῖν περὶ τί καὶ τίνος ἐστὶν ἡ σκέψις, ὅτι περὶ ἀπόδειξιν καὶ ἐπιστήμης ἀποδεικτικῆς. || Aristotle, _Prior Analytics_, 24a10\n"),
    ("(_Is_) _Punch_ A man", "(_Is_) || _Punch_\nA man"), ("_Steward of", "@epi _Steward of"),
    ("So terrified was he", "@epi So terrified was he"), ("perhaps—p’r’haps—paps!’\nEleanor Farjeon, _A Nursery in the Nineties_ ", "perhaps—p’r’haps—paps!’ || Eleanor Farjeon, _A Nursery in the Nineties_\n"),
    ("Stephen Toulmin Los Angeles", "@by Stephen Toulmin, Los Angeles"), ("\nS. T.\n_October 1963_", "\n@by S. T., _October 1963_"), ("Stephen Toulmin Leeds", "@by Stephen Toulmin, Leeds"),
    ("Can Substantial Arguments be Redeemed?\nI: Transcendentalism ", "# Can Substantial Arguments be Redeemed? I: Transcendentalism\n"), ("Can Substantial Arguments be Redeemed?\nII: Phenomenalism and Scepticism ", "# Can Substantial Arguments be Redeemed? II: Phenomenalism and Scepticism\n"),
    (" i ii iii _a_ 25,785 2821 0.109 _b_ 32,318 2410 0.075 _c_ 16,266 785 0.047 Let", "\n@table\nLet"),
    ("fianc ée", "fiancée"), ("i◦ A", "1° A"), ("105◦ F", "105° F"), ("1◦ A", "1° A"), ("at i. i.", "at 1. i."), ("till i. i.", "till 1. i."), ("_rep_ ˆ _echage_", "_repêchage_"), ("(2256 − 1)", "(2^{256} − 1)"), ("mammal’,‘", "mammal’, ‘"), ("Briton’,‘", "Briton’, ‘"),
    ("(W … 1 ) provide", "(W~{1} …) provide"),
    # The diagrams
    (" D So C Since W Or, to give an example:\nHarry was born Harry is a So in Bermuda } {British subject Since A man born in Bermuda will be a British subject As this", "\n@fig warrant\nOr, to give an example:\n@fig harry1\nAs this"),
    ("\nD So, Q, C Since Unless W R i.e. Harry was born So, presumably,—Harry is a in Bermuda } {British subject Since Unless A man born in Both his parents were Bermuda will aliens/he has become generally be a a naturalised American/ … British subject We must", "\n@fig rebuttal\ni.e.\n@fig harry2\nWe must"),
    (" D So, Q, C Since Unless W R need", "\n@fig rebuttal\nneed"), ("\nD So, Q, C Since Unless W R On account of B This", "\n@fig backing\nThis"),
    (" Harry was born So, presumably, Harry is a in Bermuda } {British subject Since Unless A man born in Both his parents were Bermuda will aliens/he has become a generally be a naturalised American/ … British subject On account of The following statutes and other legal provisions:", "\n@fig harry3"),
    ("\nD (Petersen is So Q (almost C (Petersen is not a a Swede) certainly) Roman Catholic) Since W (A Swede can be taken to be almost certainly not a Roman Catholic) Because B (The proportion of Roman Catholic Swedes is less than 2%) ", "\n@fig petersen\n"),
    ("\nAnne is one of So, presumably Anne now has Jack’s sisters } { red hair Since Unless Any sister of Jack’s Anne has dyed/gone may be taken to have white/lost her hair … red hair On account of the fact that All his sisters have previously been observed to have red hair ", "\n@fig anne\n"),
    (" D −−−−−−−−−→ C W ", "\n@fig bare\n"),
    (" D: observed positions C: precise moment at of sun, moon and which next eclipse earth up to −−−−−−−−−−−−−−→ of moon after 6 September 1956 6 September 1956 becomes total W: current laws of planetary dynamics B: totality of experience on which the current laws are based up to 6 September 1956 will", "\n@fig eclipse\nwill"),
    ("\nKing’s Heat 1 Lady Margaret Jesus First Heat 2 Christ Church semi-final Final Oriel Heat 3 Second New College Corpus Christi semi-final Heat 4 Pembroke ", "\n@fig regatta\n"),
    (" _n_ = 1 _h_ = 1 2 3 5 2 4 7 5 3 6 7 6 4 8 A number-pair", "\n@fig schema\nA number-pair"),
    (" has murdered ‘If you know that he is murdering her, why don’t you _do_ something is going to murder about it?’", "\n@fig know"), (" has murdered ‘If you _know_ that he her, is murdering or (alternatively)", "\n@fig wonk\nor (alternatively)"),
    # The calculus of draws, whose raised and lowered figures had come down into the line
    ("2 _m_−1; where _n_ = 1 _n_ 2.", "2^{_m_}−1; where _n_~{1} ≠ _n_~{2}."), ("(_n_, , , 1 2 _m_ − 1) X (_n_ 2 2 _m_ − 1), for all _n_ 1 _n_ 2", "(_n_~{1}, 2^{_m_} − 1) X (_n_~{2}, 2^{_m_} − 1), for all _n_~{1}, _n_~{2}"), ("2 _m_", "2^{_m_}"),
    ("we now have the expression (_f_) X (1, 6).", "we now have the expression\n> (_f_) X (1, 6)."), ("we have the expression (_g_) (1, 7) X (2, 7).", "we have the expression\n> (_g_) (1, 7) X (2, 7)."), ("such as the following: In a draw", "such as the following:\n> In a draw"),
    ("; For _m_ = 3, (1, 7) X (2, 7).", ";\n> For _m_ = 3, (1, 7) X (2, 7)."), ("in a draw of rank three, (1, 5) X (2, 5);\n⟦186⟧(1, 7) only if (1, 5);\n(2, 7) only if (2, 5)—all these", "in a draw of rank three,\n> (1, 5) X (2, 5);\n> ⟦186⟧(1, 7) only if (1, 5);\n> (2, 7) only if (2, 5)—\nall these"),
    ("immediately follows that (1, 7) X (2, 7).", "immediately follows that\n> (1, 7) X (2, 7)."),
    # Lists and set-out sentences
    ("Datum—Anne is one of Jack’s sisters;\nBacking—All Jack’s sisters have previously been observed to have red hair; Conclusion—So", "\n> Datum—Anne is one of Jack’s sisters;\n> Backing—All Jack’s sisters have previously been observed to have red hair;\n> Conclusion—So"),
    ("(_a_) King’s can’t get into the final, (_b_) King’s can’t get into the second semi-final, (_c_) King’s", "> (_a_) King’s can’t get into the final,\n> (_b_) King’s can’t get into the second semi-final,\n> (_c_) King’s"),
    ("(_d_) The first crew in the draw can’t get into the second semi-final, and (_e_) The", "> (_d_) The first crew in the draw can’t get into the second semi-final, and\n> (_e_) The"),
    ("write them:– Regattas", "write them:–\n> Regattas"), ("one’s mind: First thought:", "one’s mind:\nFirst thought:"),
    ("(i) the special notion of logical necessity, (ii) the sorts", "(i) the special notion of logical necessity,\n(ii) the sorts"), ("theoretical sciences, and (iii) the", "theoretical sciences, and\n(iii) the"),
    ("prediction as: ‘Tomorrow midnight Jupiter’s position _will be_ (so-and-so)’ by", "prediction as:\n> ‘Tomorrow midnight Jupiter’s position _will be_ (so-and-so)’\nby"),
    ("available to us: ‘The planetary positions up to date _have been_ (…)’ and ‘The position predicted for Jupiter tomorrow midnight, calculated in accordance with the theories reliable up to now, _is_ (so-and-so)’ together", "available to us:\n> ‘The planetary positions up to date _have been_ (…)’\nand\n> ‘The position predicted for Jupiter tomorrow midnight, calculated in accordance with the theories reliable up to now, _is_ (so-and-so)’\ntogether"),
    ("to the effect that: ‘The theories", "to the effect that:\n> ‘The theories"), ("of the form: ‘The planetary positions up to three days ago _were_ (…)’; ‘The", "of the form:\n> ‘The planetary positions up to three days ago _were_ (…)’;\n> ‘The"), ("_was_ (so-and-so)’; ‘Our theories _proved_ reliable in the event’; _So_", "_was_ (so-and-so)’;\n> ‘Our theories _proved_ reliable in the event’;\n> _So_"),
]
# Arguments set out line by line, whose lines the conversion had partly run together
FIRST = r"(?:Petersen is a Swede|Anne is one of Jack’s sisters|‘?Anne is Jack’s sister|Jack is club-footed|X is an A|Harry was born in Bermuda|Socrates is a man)"
SETOUT = re.compile(rf"(?:^|(?<=[:,—\n])|(?<=form)) ?((?:\([DWB]\) )?{FIRST};)\s+([^;\n]+;)\s+(So\b[^.;:\n⟧]*?(?:B?\.(?=\s|$)|(?<=Catholic),(?= ⟦)|(?<=hair)’,|(?<=Catholic): and,|(?<=hair),|(?<=Catholic)—))", re.M)


def mended(paragraphs, problems):
    t = "\n".join(paragraphs)
    for x in SOFT:
        if x not in t: problems.append(("not found", x))
        t = t.replace(x, x.replace("-", ""))
    for a, b in SLIPS.items():
        t, n = re.subn(rf"\b{a}\b", b, t); n or problems.append(("not found", a))
    t = re.sub("Πρ.*(?=\nAristotle)", "GREEK", t)                    # its accented letters are missing
    for a, b in FIXES:
        if a not in t: problems.append(("not found", a[:60]))
        t = t.replace(a, b)
    t = re.sub(r"\b(probability)([12])\b", r"\1~{\2}", t)
    t = SETOUT.sub(lambda m: f"\n> {m[1]}\n> {m[2]}\n> {m[3]}\n", t)
    return [x.strip() for x in t.split("\n") if x.strip()]


# The index: lines that stand in the same column as the line before, where the two columns otherwise take turns, and
# lines in which both columns ran together, as (where to cut, columns)
STAY = {242: {14, 33, 41, 76}, 243: {9, 22, 39, 49}, 244: {24, 48, 52}, 245: {8, 25, 32, 88}, 246: {16, 24, 38, 74, 93}}
BOTH = {(241, 42): (["art, as implicit model for logic, 4. _See also_", "apodeixis: definition of, 2; and logic"], "RL"),
        (243, 90): (["term in logic, 40. _See also_ logical form", "_inter alia_ clause, and pattern of argument,", "formal logic, and mathematics, 172–3"], "LRL"),
        (244, 68): (["applicability in, 95. _See also_ calculus;", "108"], "RL")}


def index_lines(z):
    """The index's entries, each column read from top to bottom."""
    src, lines = pages(z), []
    for page in range(241, 248):
        ls = [s for s in src[page] if s not in ("Index", "_Index_", str(page))]; first = {241: 1}.get(page, 2); col, sides = "R", {"L": [], "R": []}
        for i, s in enumerate(ls, first):
            if (page, i) in BOTH:
                parts, cols = BOTH[page, i]
                for x, c in zip(parts, cols): sides[c].append(x)
                col = cols[-1]; continue
            if i not in STAY.get(page, ()): col = "L" if col == "R" else "R"
            sides[col].append(s)
        lines += [*(("L", page, s) for s in sides["L"]), *(("R", page, s) for s in sides["R"])]
    out = []
    for _, _, s in lines:
        was = out[-1] if out else ""; see = re.search(r"_See(?: also)?_(.*)$|_See(?: also)? (.*)$", was)
        done = not was or (see and (see[1] or see[2] or "").strip(" _") and was[-1] not in ",;" or not see and re.search(r"\d\.?$", was)) and s not in ("arguments", "syllogisms; quasi-syllogisms")
        if done: out.append(s)
        else: out[-1] = (was + " " + s).replace("_See_ _also_", "_See also_")
    return out


class Toulmin(Edition):
    id, title, author = "toulmin", "The Uses of Argument", "Stephen E. Toulmin"
    edition, shelf, front = "Updated edition, Cambridge University Press, 2003", None, "cover.jpeg"

    def build(self):
        paragraphs, notes = flow(self.z); self.paper = 1
        for key, s in sorted(notes.items()): self.note({"ids": [f"note#{key[0]}.{key[1]}"], "page": self.offset + key[0]}, str(key[1]), self.parse(s, False), foot=True)
        src = pages(self.z)[-10]; self.page = 2; self.chapter("About the Book", extra=1); c = ""
        for s in src[1:]: c += (" " if c else "") + s
        quote, by = c.split(" Frans van Eemeren, "); a, b = quote.split(" ‘In _The Uses of Argument_ (1958)"); b, d = b.split(" ‘In spite of")
        for x in (a, "‘In _The Uses of Argument_ (1958)" + b, "‘In spite of" + d): self.put(None, "p", self.parse(x))
        self.put(None, "attrib", self.parse("Frans van Eemeren, " + by))
        essays = {t: n for n, t, _ in ESSAYS}; begun = None
        for s in mended(paragraphs, self.problems):
            m = re.match(r"⟦(-?\d+)⟧", s); body = s[m.end():] if m else s
            if m: self.turn(int(m[1]))
            if re.fullmatch("[IV]+", body): continue                    # an essay's number
            if body.startswith("# "):
                t = body[2:]
                if t in essays: self.chapter(t, "Essays", f"Essay {essays[t]}")
                elif t in FRONTS: self.chapter(t, None if t in FRONTS[:4] else "Back matter", **({"extra": 1} if t == "References" else {}))
                else: self.section(t)
                begun = t; self.anchor(f"{self.chapters[-1]['sections'][-1]['id']}"); continue
            if body.startswith("@epi "):
                q, by = body[5:].split(" || "); self.chapters[-1]["epigraph"] = [{"q": trim(self.parse(q)), "by": trim(self.parse(by))}]; continue
            if body.startswith("@fig "): self.figure(body[5:]); continue
            if body == "@table": self.put(None, "table", rows=[[plain(x, *("b",) if not r else ("i",) if not i else ()) for i, x in enumerate(row)] for r, row in enumerate([["", "i", "ii", "iii"], ["a", "25,785", "2821", "0.109"], ["b", "32,318", "2410", "0.075"], ["c", "16,266", "785", "0.047"]])]); continue
            if body.startswith("@by "): self.put(None, "attrib", self.parse(body[4:])); continue
            said = body.startswith("> "); blocks = self.chapters[-1]["sections"][-1]["blocks"]; self.fresh = []; c = self.parse(body[2:] if said else body); page = self.page if not self.fresh else self.fresh[0][1]
            if said and blocks and blocks[-1].get("verse"): blocks[-1]["c"] += plain("\n") + trim(c); b = blocks[-1]
            else: b = self.put({"ids": [], "page": page}, "p", c, **({"verse": 1, "in": 1} if said else {}))
            self.anchor(f"{self.chapters[-1]['sections'][-1]['id']}/{b['id']}")
            for i, _ in self.fresh: self.at[i] = f"{self.chapters[-1]['sections'][-1]['id']}/{b['id']}"
        self.page = self.offset + 241; self.chapter("Index", "Back matter", extra=1); self.waiting = []
        for s in index_lines(self.z):
            c = self.parse(s)
            for m in re.finditer(r"\d+(?=[–,;.]|$)", text_of(c)):
                if m.start() and text_of(c)[m.start() - 1] == "–": continue
                if f"page#{m[0]}" in self.at: c[m.start():m.end()] = [(ch, (*ms, f"@page#{m[0]}")) for ch, ms in c[m.start():m.end()]]
                else: self.problems.append(("index page", m[0], s[:40]))
            self.put(None, "p", c, hang=1)
        self.essays()

    def turn(self, n):
        self.page = self.offset + n if n > 0 else number(FRONT.get(n) or "vii viii ix".split()[n + 5]); self.waiting = [*getattr(self, "waiting", []), f"page#{n}"]

    def anchor(self, to):
        """The pages that began just before this now lead here."""
        for i in getattr(self, "waiting", []): self.at.setdefault(i, to)
        self.waiting = []

    def parse(self, s, turns=True):
        """Underscores as italics, [^43.1] as a note's number, ^{} and ~{} as raised and lowered, and page turns."""
        out, italic, shift = [], False, None
        for m in re.finditer(r"⟦(-?\d+)⟧|\[\^([\d.]+)\]|([\^~])\{|(\})|(_)|(.)", s, re.S):
            if m[1]:
                was = self.page; self.turn(int(m[1])); self.waiting.pop(); self.fresh.append((f"page#{m[1]}", self.page if not out else was))
            elif m[2]: out += [(ch, (f"@note#{m[2]}",)) for ch in m[2].split(".")[1]]
            elif m[3]: shift = {"^": "sup", "~": "sub"}[m[3]]
            elif m[4] and shift: shift = None
            elif m[5]: italic = not italic
            else: out.append((m[4] or m[6], (*(("i",) if italic else ()), *((shift,) if shift else ()))))
        return out

    def essays(self):
        """"Essay iii" leads to that essay."""
        first = {c["label"].lower(): c["sections"][0]["id"] for c in self.chapters if c["label"]}
        for ch in self.chapters:
            for s in ch["sections"]:
                for b in s["blocks"]:
                    for m in re.finditer(r"\bessay (?:iii|ii|iv|i|v)\b", text_of(b.get("c", [])).lower()):
                        self.at[f"essay#{m[0]}"] = first[m[0]]; b["c"][m.start():m.end()] = [(x, (*ms, f"@essay#{m[0]}")) for x, ms in b["c"][m.start():m.end()]]

    def figure(self, name):
        import toulmin_figures
        w, h, alt = toulmin_figures.draw(name, self.out / "fig" / f"{name}.png"); self.put(None, "fig", src=f"{name}.png", w=w, h=h, ex=False, alt=alt)

    def cover(self):
        """Without the strip that a library added at the foot."""
        d = pymupdf.open(); p = d.new_page(width=647, height=972); p.insert_image((0, 0, 647, 1037), stream=self.z.read(self.front)); p.get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5)).save(self.out / "fig/cover.png")


def find(path):
    if Path(path).suffix.lower() != ".epub": return False
    try: return "<dc:title>The Uses of Argument" in zipfile.ZipFile(path).read("content.opf").decode()
    except Exception: return False
