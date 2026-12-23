"""Oromo Newspaper Reader, Grammar Sketch and Lexicon (Tucho, Zorc and Barna, Dunwoody Press, 1996).

Reads the folder that Mistral OCR makes: one folder per part, each with pages/page-NNNN/markdown.md
and page-metadata.json. The reading selections get their vocabulary, translation and flashcards;
words in them open the vocabulary or the lexicon.
"""
import json, re, shutil, sys
from collections import Counter, defaultdict
from pathlib import Path

NUMBERS = ("One Two Three Four Five Six Seven Eight Nine Ten Eleven Twelve Thirteen Fourteen Fifteen Sixteen Seventeen Eighteen Nineteen Twenty "
           "Twenty-One Twenty-Two Twenty-Three Twenty-Four Twenty-Five Twenty-Six Twenty-Seven Twenty-Eight Twenty-Nine Thirty Thirty-One Thirty-Two").split()
WORD = r"[A-Za-z][A-Za-z'’]*(?:-[A-Za-z][A-Za-z'’]*)*"
DIALECT = "Amh|Arb|Ars|dial|e|Eng|Geez|Har|Harar|Ital|s|Shaw|Tig|Tul|w|Wel"
STAR = "✪"
STARS = r"(?:\\\(\\text\{[^}]*\}\\\)|\\\(\\bullet\\\)|[☉◎☼ⓂⓍⓧ⊕Ⓞ☒◀▶◉🔵⊙◐✕念⊗©☸日•☆★✪])"
POS = re.compile(r"^(?:n|np|v|vn|vp|adj|adjp|adv|advp|pn|pro|conj|prep|postp|pos|intj|num|nump|qw|aux|root|suf|pref|neg|abr|part|ptc|prv|prev|preverb|deic|dem|phr|cmp|affix|inf|expr|idiom|clit|s|cl|let|letter|sfx|art|interj|poss|rel|sub|vs|dei|deictic|quant|title|circumfix|cfx|alph|loc|time|change|redup|exis|abl|dat|qu|indef|gen|subj|focus|emph|particle|pass|pl|fem|inj|vj|l|b)(?:-[\w.~/]+)*(?:\+\w+)?[,;:]?$")
TAGS = {"inj": "intj", "l": "n", "qu": "qw", "vj": "vp"}
# Headwords the OCR misread, checked against the scans.
HEADS = {"babuuraa sibilla": "babuuraa sibiila", "baarzaafli": "baarzaafii", "daqliqaa": "daqiiqaa", "darbanlif": "darbaniif", "deebli": "deebii", "fddoo": "fiddoo",
         "fril salixaa": "frii salixaa", "hin- -in'": "hin- -in²", "horsis": "horsiis", "ii'li": "ii'ii", "industrii": "industirii", "irradeebli": "irradeebii", "irdi": "irdii",
         "Irdi Goshuu": "Irdii Goshuu", "-f oolch": "oolch³", "qopheesaa": "qopheessaa", "qopheessioota": "qopheessitoota", "qopheessuudhaf": "qopheessuudhaaf",
         "qophi": "qophii", "qophi irratti argam": "qophii irratti argam", "uffatanlin": "uffataniin"}
# Other misreadings: page in the whole book -> [(read, printed)].
FIXES: dict[int, list[tuple[str, str]]] = {
    22: [("G§8.1]]", "G§8.1]")], 25: [("G§12.6]]", "G§12.6]")], 34: [("[participle suffix", "[participle suffix]")],
    43: [("[inf, G§12.4.4", "[inf, G§12.4.4]")], 59: [("away\nContrast: fuudh- (above)]", "away [Contrast: fuudh- (above)]")],
    66: [("apart from ala :", "apart from\nala :"), ("even if baruun", "even if\nbaruun")], 71: [("city =\nmagaala(a)-ttii (G§5.2.2)]", "city [ =\nmagaala(a)-ttii (G§5.2.2)]")],
    85: [("fi Ispoortii\n: Culture", "fi Ispoortii : Culture")], 89: [("(h)aad-tuu]]", "(h)aad-tuu]")], 93: [("in the south)", "in the south))")],
    96: [("dha+a-n\nbulchan =", "dha+a-n]\nbulchan :")], 107: [("«4» Note the", "«4»\n\nNote the")],
    113: [("flood [Contrast:", "flood"), ("swill]", "swill")],
}


def fold(w):
    """The lexicon's own order: long and short sounds together, ch with c."""
    w = re.sub(r"[^a-z]", "", w.lower().replace("ch", "c"))
    return re.sub(r"(.)\1+", r"\1", w)


def norm(w): return re.sub(r"[«»\[\]]", "", w).replace("’", "'").lower().strip("'-.,;:!?\"()")
def text_of(runs): return "".join(t for t, _ in runs)


class Importer:
    def __init__(self, source, out):
        self.src, self.out = Path(source), Path(out)
        self.notes, self.applied = [], set()

    # ---- pages ----------------------------------------------------------------
    def load(self):
        parts = sorted((p.parent for p in self.src.glob("*/markdown.md")), key=lambda p: int(re.search(r"part (\d)", p.name).group(1)))
        if len(parts) != 3: sys.exit("The Oromo reader comes in three parts. Point to the folder that holds all three.")
        self.pages = []
        for part in parts:
            for d in sorted((part / "pages").iterdir()):
                if d.is_dir():
                    foot = d / "footer.md"
                    self.pages.append((d, foot.read_text() if foot.exists() else ""))
        if len(self.pages) != 406: sys.exit(f"Expected 406 pages in the three parts, found {len(self.pages)}.")

    @staticmethod
    def printed(i): return i - (20 if i < 114 else 19 if i < 136 else 18)
    def number(self, i): return self.printed(i) + 20 if i > 20 else i

    def clean(self, i, t):
        for a, b in FIXES.get(i, []):
            if a in t: self.applied.add((i, a))
            t = t.replace(a, b)
        t = re.sub(r"(?<=[^\n]) («\d+»)(?: (?=Note)|(?=\n|$))", r"\n\n\1\n\n", t) if "Vocabulary" in t or i < 113 and re.search(r"(?m)^\S+ : ", t) else t
        t = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", t)
        t = "\n".join(l for l in t.split("\n") if not re.search(r"[\u4e00-\u9fff]{4}", l))
        t = t.replace("\\~", "~").replace("\\(\\sim\\)", "~").replace("\\[", "[").replace("\\]", "]").replace("&amp;", "&").replace("’", "'").replace("‘", "'")
        t = re.sub(r"\$\^\{?(\w+)\}?\$", lambda m: "".join("⁰¹²³⁴⁵⁶⁷⁸⁹"[int(c)] if c.isdigit() else "ˣ" for c in m.group(1)), t)
        t = re.sub(r"\bG5(?=\d{1,2}\.\d)", "G§", t)
        return re.sub(r"<(\w{1,3})»", r"«\1»", t.replace("‹", "«").replace("›", "»"))

    def md(self, i): return self.clean(i, (self.pages[i][0] / "markdown.md").read_text())
    def blocks(self, i):
        m = json.loads((self.pages[i][0] / "page-metadata.json").read_text())
        return [(b["topLeftX"], b["type"], self.clean(i, b["content"])) for b in m["blocks"] if b["type"] not in ("header", "footer")]

    def paras(self, i):
        """Paragraphs of a page, with tables kept whole."""
        ps = [p.strip("\n") for p in re.split(r"\n\s*\n", self.md(i)) if p.strip()]
        if "Person" in ps and "OTHER FORMS" in ps[ps.index("Person"):]:
            # Verb forms the OCR read down the columns instead of across.
            a = ps.index("Person"); c = [ps[a + 8 * k:a + 8 * k + 8] for k in range(4)]; d = ps[a + 32:a + 61]
            forms = d[23:27] + [""] + d[27:29] if len(d) == 29 else d[23:]
            grid = lambda cols: "\n".join("| " + " | ".join(row) + " |" for row in zip(*cols))
            ps[a:a + 61] = [grid(c), grid([d[:8], [""] + d[8:15], d[15:23], [""] + forms])]
        return ps

    # ---- text -----------------------------------------------------------------
    def learn(self):
        d = Path("/usr/share/dict/words")
        self.english = set(d.read_text().lower().split()) if d.exists() else set()

    def flow(self, lines):
        """Join printed lines, undoing hyphens at line ends."""
        out = ""
        for l in (x.strip() for x in lines.split("\n") if x.strip()):
            m = re.search(r"([A-Za-z]+)-$", out)
            n = re.match(r"[a-z']+", l)
            if m and n:
                whole = (m.group(1) + n.group()).lower()
                stem = re.sub(r"(?:s|es|ed|d|ing|ly)$", "", whole)
                left, right = m.group(1).lower(), n.group()
                known = lambda w: w in self.english or w in self.forms
                broken = known(whole) or stem in self.english or stem + "e" in self.english or re.sub(r"i(?:es|ed|ly)$", "y", whole) in self.english \
                    or min(len(left), len(right)) > 3 and not known(left) and not known(right)
                out = out[:-1] + l if broken else out + l
            else: out += (" " if out and not re.search(r"[A-Za-z][+-]$", out) else "") + l
        return re.sub(r"\s+", " ", out)

    def runs(self, s, base="", oromo=False):
        """Text with **bold**, *italic*, and links to the grammar and the readings."""
        out = []
        def put(t, m):
            m = " ".join(x for x in m.split() if x)
            if t: out[-1][0] += t if out and out[-1][1] == m else "" 
            if t and not (out and out[-1][1] == m and out[-1][0].endswith(t)): out.append([t, m])
        for k, piece in enumerate(re.split(r"(\*\*.+?\*\*|(?<![\w*])\*[^*\s][^*]*?\*(?![\w*]))", s)):
            mark = base
            if k % 2:
                n = 2 if piece.startswith("**") else 1
                piece, mark = piece[n:-n], f"{base} {'b' if n == 2 else 'i'}"
            pos = 0
            for m in re.finditer(r"(?:G?§)(\d{1,2}(?:\.\d+)*)|\bR(\d\d)([ab]?)[abx]*(?:=\d+)?(?:#(\d+))?", piece):
                to = self.place(m)
                if not to: continue
                self.plain(piece[pos:m.start()], mark, oromo, out)
                out.append([m.group(), f"{mark} to:{to}".strip()]); pos = m.end()
            self.plain(piece[pos:], mark, oromo, out)
        return [r for r in out if r[0]]

    def plain(self, t, mark, oromo, out):
        def put(x, m):
            if x and out and out[-1][1] == m: out[-1][0] += x
            elif x: out.append([x, m])
        mark = mark.strip()
        if not oromo or mark: return put(t, mark)
        pos = 0
        for m in re.finditer(r"-?" + WORD + r"-?[⁰¹²³⁴⁵⁶⁷⁸⁹]?", t):
            w = m.group()
            if self.is_oromo(w): put(t[pos:m.start()], ""); put(w, "b"); pos = m.end()
        put(t[pos:], "")

    def is_oromo(self, w):
        k = w.lower().strip("-⁰¹²³⁴⁵⁶⁷⁸⁹")
        if k in self.english or len(k) < 3 and not w.startswith("-"): return False
        return w.startswith("-") and len(k) > 0 and k not in self.english or k in self.forms

    def place(self, m):
        if m.group(1): return self.grammar_at.get(m.group(1)) or self.grammar_at.get(m.group(1).rsplit(".", 1)[0])
        n = int(m.group(2))
        if not 1 <= n <= 32: return None
        s = f"s{n}.{2 if m.group(3) == 'b' and n in self.split else 1}"
        return f"{s}/{s}.p{m.group(4)}" if m.group(4) and n >= 29 else s

    # ---- lexicon ----------------------------------------------------------------
    def lexicon(self):
        self.entries = []
        for i in range(198, 405):
            t = self.md(i)
            quoted = t.count("«") < 5
            for line in (l.strip() for l in t.split("\n")):
                if not line or line.startswith("#"): continue
                line = re.sub(r"\\\((?:\\mathbf\{(\w)\}|[^)]){3,}\\\)", self.math, re.sub(r"\*+", "", re.sub(STARS, STAR, self.latex(line))))
                e = self.entry(line)
                if e: self.entries.append({**e, "i": i, "q": quoted})
                elif self.entries: self.entries[-1]["rest"] = self.flow(self.entries[-1]["rest"] + "\n" + line)
                else: self.notes.append(f"p. {self.printed(i)}: no entry for {line[:50]!r}")
        for e in self.entries: e["rest"] = self.symbols(e["rest"], e["q"])
        self.forms, self.by_form, self.by_fold = set(), defaultdict(list), defaultdict(list)
        for n, e in enumerate(self.entries):
            rest = e["rest"]
            alts = re.findall(r"«([^»]*)»", rest)
            words = {norm(e["head"])} | {norm(a) for s in alts for a in re.split(r"[,;=~]", s)}
            for w in filter(None, words):
                self.by_form[w].append(n); self.by_fold[fold(w)].append(n)
                if " " not in w: self.forms.add(w)

    @staticmethod
    def latex(s): return re.sub(r"\\\((?:\\cdot|\\ll) ?=\\\)|\\\(\\ll\\\) ?=", "« =", s).replace("\\(\\ll\\)", "«").replace("\\(\\gg\\)", "»")

    def symbols(self, s, quoted):
        s = re.sub(r"(?<= )[O0Qo○◯●] (?=[A-Z'a-z(-])", STAR + " ", s)
        s = re.sub(rf"[\[(]({DIALECT})[\])}}]", r"{\1}", s)
        s = re.sub(r"« ?= ?", "« = ", s)
        if quoted: s = re.sub(r" '((?:= )?[^\[✪]{2,}?)' (?=\[(?:[A-Z§]))", r" «\1» ", s)
        if s.count("«") > s.count("»"): s = re.sub(r"«([^«»\[{]*?) ?(?=\[|\{|$)", r"«\1» ", s).strip()
        if STAR not in s: s = re.sub(r" (?=(?:Cf|Syn|See|See also|Ant|Opp|Alt|Contrast): )", f" {STAR} ", s, count=1)
        return re.sub(r"\s+", " ", s)

    @staticmethod
    def math(m):
        t = re.sub(r"\\mathbf\{(\w)\}", r"\1", m.group())
        return re.sub(r"[\\(){}^]|prime", lambda x: "'" if x.group() == "prime" else "", t)

    def entry(self, line):
        w = line.split(" ")
        for k in range(1, min(len(w), 9)):
            if POS.match(w[k]):
                head = " ".join(w[:k])
                if re.search(r"^'|[\[\]{}«»;✪]", head): return None
                tag = re.sub(r"\blsg", "1sg", re.sub(r"^b-", "v-", w[k]))
                return {"head": HEADS.get(head, head), "pos": TAGS.get(tag, tag), "rest": " ".join(w[k + 1:])}
        return None

    # The list of places a word is found, which a pop-up leaves to the lexicon.
    SOURCES = r"(?: ?\[(?=[^\[\]]*(?:[A-Z]{2}-\d|\bR\d\d|G§|\b[A-Z]{2}\b))[^\[\]]*\])+(?= \{[^}]*\}$|$)"
    def lex_runs(self, e): return self.runs(f"{e['rest']}")

    # ---- grammar ------------------------------------------------------------------
    def grammar_outline(self):
        """Where each numbered heading of the grammar goes, needed before any text is linked."""
        self.grammar_at, self.heads, sub = {}, {}, None
        for i in range(137, 195):
            for p in self.paras(i):
                m = re.match(r"#+ (\d{1,2})\.((?:\d+\.?)*) *(.+)", p.replace("**", ""))
                if not m: continue
                rest = [x for x in m.group(2).split(".") if x]
                c, key = m.group(1), ".".join([m.group(1), *rest])
                if not rest: at = f"g{c}.0"
                elif len(rest) == 1: at = f"g{c}.{rest[0]}"
                else: at = f"g{c}.{rest[0]}/g{c}.{rest[0]}.h{rest[1]}"
                self.grammar_at[key] = at
                self.heads[key] = m.group(3).strip()

    def table(self, p):
        rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in p.split("\n") if l.startswith("|") and not re.fullmatch(r"[|\s:-]+", l)]
        # "|  |" rows lose their edges to strip("|"), so pad them back.
        n = max(map(len, rows)); rows = [r + [""] * (n - len(r)) for r in rows]
        keep = [c for c in range(n) if any(r[c] for r in rows)]
        return [[r[c] for c in keep] for r in rows if any(r)]

    def prose(self, indexes, sid, oromo=False, start=None):
        """Pages of ordinary text -> blocks, with paragraphs that cross a page rejoined."""
        out, n = [], 0
        for i in indexes:
            for k, p in enumerate(start(i) if start else self.paras(i)):
                n += 1
                b = {"id": f"{sid}.{n}", "page": self.number(i)}
                if p.startswith("|"):
                    out.append({**b, "t": "table", "rows": [[[[c, ""]] if "1sg (" in p else self.runs(re.sub(r"<br ?/?>", " ", c), oromo=oromo) for c in r] for r in self.table(p)]}); continue
                if p.startswith("#"):
                    out.append({**b, "t": "h3", "r": self.runs(p.lstrip("# ").replace("**", ""))}); continue
                note = re.match(r"(?:\*|[⁰¹²³⁴⁵⁶⁷⁸⁹]+) ?(?=[A-Z])(?!\*)", p)
                item = re.match(r"[-•] (?=\S)", p)
                s = self.flow(p[item.end():] if item else p)
                last = next((x for x in reversed(out) if not x.get("fn")), None)
                if k == 0 and last and last["t"] == "p" and re.search(r"[a-z,]$", text_of(last["r"])) and re.match(r"[a-z«(]", s) and not item:
                    last["r"] += [[" ", ""]] + self.runs(s, oromo=oromo); continue
                out.append({**b, "t": "p", "r": self.runs(s, oromo=oromo), **({"mk": "•"} if item else {}), **({"fn": 1} if note else {})})
        return out

    def grammar(self):
        chapters, sec, held = [], None, []
        for i in range(137, 195):
            for k, p in enumerate(self.paras(i)):
                m = re.match(r"#+ (\d{1,2})\.((?:\d+\.?)*) *(.+)", p.replace("**", ""))
                if m:
                    rest = [x for x in m.group(2).split(".") if x]
                    c, title = m.group(1), m.group(3).strip()
                    if len(rest) < 2:
                        if not rest: chapters.append({"id": f"g{c}", "label": f"Chapter {c}", "title": title, "part": "Grammar sketch", "epigraph": None, "sections": []})
                        sec = {"id": f"g{c}.{rest[0] if rest else 0}", "title": title, "page": self.number(i), "blocks": [], "src": []}
                        chapters[-1]["sections"].append(sec)
                    else: sec["src"].append((i, k, f"@{rest[1]} {title}"))
                else: sec["src"].append((i, k, p))
            self.foot_notes(i, sec)
        for c in chapters:
            for s in c["sections"]:
                groups = []
                for i, k, p in s.pop("src"):
                    if not groups or groups[-1][0] != i: groups.append((i, k == 0, []))
                    groups[-1][2].append(p)
                by = {i: ps for i, _, ps in groups}
                whole = {i: first for i, first, _ in groups}
                blocks = self.prose(by, s["id"], True, lambda i: by[i])
                for b in blocks:
                    t = text_of(b["r"]) if "r" in b else ""
                    h = re.match(r"@(\d+) (.+)", t)
                    if h: b.update(t="h2", id=f"{s['id']}.h{h.group(1)}", r=[[h.group(2), ""]])
                s["blocks"] = blocks
            # A chapter that opens straight into its first numbered section needs no page of its own.
            if len(c["sections"]) > 1 and not c["sections"][0]["blocks"]:
                gone = c["sections"].pop(0)["id"]
                for k, v in self.grammar_at.items():
                    if v == gone: self.moved[v] = c["sections"][0]["id"]
        return chapters

    def foot_notes(self, i, sec):
        t = re.sub(r"-? ?\d{3} ?-?\s*$", "", self.clean(i, self.pages[i][1])).strip()
        if len(t) > 12: sec["src"].append((i, 99, t if t[0] in "*¹²³⁴⁵⁶⁷⁸⁹" else t))

    # ---- readings --------------------------------------------------------------------
    def reading_pages(self):
        """Cut pages 2-93 into selections and their parts: [(number, part, [page...])]."""
        out = []
        for i in range(22, 114):
            m = re.match(r"# Selection ([\w-]+)", self.md(i))
            if m:
                n = NUMBERS.index(m.group(1)) + 1
                part = 2 if out and out[-1][0] == n else 1
                out.append((n, part, []))
            out[-1][2].append(i)
        self.split = {n for n, part, _ in out if part == 2}
        return out

    def vocabulary(self, pages, words):
        """The vocabulary list: [(indent, head, gloss, page)], or (None, note, "", page)."""
        out, on, self.carry = [], False, None
        for i in pages:
            blocks = self.blocks(i)
            tops = []
            for x, kind, t in blocks:
                if re.match(r"#* ?Vocabulary", t): on = True; continue
                if not on: continue
                tops += [(x, chunk) for chunk in re.split(r"\n\s*\n", t) if chunk.strip()]
            left = {}
            for x, _ in tops: left[x > 300] = min(left.get(x > 300, 999), x)
            for x, chunk in tops:
                chunk = re.sub(r"(?m)^(\S[^\[\]\n]{0,40} \[[^\]\[=]{3,110}\])\s*:(?=\s)", lambda m: m.group() if " : " in m.group(1) else m.group(1).replace("\n", " ") + " :", chunk)
                if self.carry: x, chunk = self.carry[0], self.carry[1] + "\n" + chunk; self.carry = None
                deep = x - left[x > 300]
                lines = [l.strip() for l in chunk.strip("# ").split("\n") if l.strip()]
                self.vocab_lines(lines, deep, i, out, words)
        return out

    def vocab_lines(self, lines, deep, i, out, words):
        spaced = f" {' '.join(words)} "
        group = []
        def starts(l): return re.match(r"[^\[]*?\S\s+:(?:\s|$)", l) or re.match(r"(?:(?!\s:\s)[^\[\]])+\[[^\]]*\]\s+:(?:\s|$)", l) or re.match(r"[a-z' ]+ = (?:[a-z]+ [a-z]+|\{)", l) and not self.unfinished([0, "", group[-1] if group else "x"])
        def in_text(l):
            w = [norm(x) for x in re.sub(r"\(.*", "", l).split()]
            w = [x for x in w if x][:2 if not l.endswith("-") or len(l.split()) > 2 else 1]
            return bool(w) and f" {' '.join(w)} " in spaced and not all(x in self.english for x in w)
        # A headword cut off by a gap in the page belongs to the next entry.
        if len(lines) < 4 and "«" not in lines[0] and not any(map(starts, lines)) and in_text(lines[0]) and out and not self.unfinished(out[-1]):
            self.carry = (deep, "\n".join(lines)); return
        for l in lines:
            if starts(l):
                # A headword too long for its line starts on the lines before.
                while group and "\n" in group[-1]:
                    rest, last = group[-1].rsplit("\n", 1)
                    head = l.split(" : ")[0]
                    if head.count(")") > head.count("(") or head.count("]") > head.count("[") or in_text(last) and not self.unfinished([0, "", rest]): group[-1] = rest; l = last + "\n" + l
                    else: break
                if len(group) == 1 and not starts(group[0]) and (in_text(group[0]) or group[0].count("[") > group[0].count("]") or group[0].count("(") > group[0].count(")")): l = group.pop() + "\n" + l
                group.append(l)
            elif group and not re.match(r"«\d+»|[A-Z]{3,} \(", l): group[-1] += "\n" + l
            else: group.append(l)
        whole = []
        for s in map(self.flow, group):
            # Two entries on one line: the second starts at its Oromo words.
            while (at := s.find(" : ", s.find(" : ") + 3)) > 0 and s.find(" : ") > 0 and s[:at].count("[") <= s[:at].count("]") and not s.startswith("Cf: "):
                w = s[:at].split(" "); k = len(w)
                if "]" in w[-1]:
                    while k and "[" not in w[k - 1]: k -= 1
                    k -= 1
                while k > 1 and (w[k - 1].endswith("-") or norm(w[k - 1]) in self.forms and norm(w[k - 1]) not in self.english or f" {norm(w[k - 1])} " in spaced and norm(w[k - 1]) not in self.english or re.match(r"\d", w[k - 1])): k -= 1
                if k >= len(w) or k < 3: break
                whole.append(" ".join(w[:k])); s = " ".join(w[k:]) + s[at:]
            whole.append(s)
        group = whole
        for k, s in enumerate(group):
            m = re.match(r"(.*?\S)\s+[:=]\s*(.*)$", s) if re.match(r"[^\[]*?\S\s+:(?:\s|$)", s) or re.match(r"[a-z' ]+ = (?:[a-z]+ [a-z]+|\{)", s) or re.match(r"(?:(?!\s:\s)[^\[\]])+\[[^\]]*\]\s+:(?:\s|$)", s) else None
            if m:
                head, gloss = m.group(1), m.group(2)
                inner = len(group) > 1 and k > 0
                sub = f" {norm(head)} " not in spaced if inner or (len(group) > 1 and deep < 9) else deep >= 9
                if len(group) > 1 and k == 0: sub = deep >= 9
                if head.startswith(("Cf", "-", "Contrast")): sub = True
                out.append([1 if sub else 0, head, gloss, i])
            elif re.fullmatch(r"«\d+»", s): out.append([None, s, "", i])
            elif out and out[-1][0] is not None and (self.unfinished(out[-1]) or not re.match(r"[A-Z3]", s)):
                out[-1][2] = self.flow(out[-1][2] + "\n" + s)
            else: out.append([2, s, "", i])

    @staticmethod
    def unfinished(v):
        t = v[1] + " " + v[2]
        return t.count("[") > t.count("]") or t.count("(") > t.count(")") or not v[2] or t.endswith(("-", ",", ";"))

    def body(self, pages):
        """The Oromo text above the vocabulary: title lines, then paragraphs."""
        titles, paras, credit = [], [], ""
        for i in pages:
            done = False
            for p in self.paras(i):
                if re.match(r"#* ?Vocabulary", p): done = True; break
                if re.match(r"#* ?(Selection|Part [AB]$)", p):
                    p = re.sub(r"^#* ?Selection [\w-]+\s*(?:#* ?Part [AB])?\s*|^#* ?Part [AB]$", "", p).strip()
                    if not p: continue
                if p.startswith("#") : titles.append((i, len(paras), p.lstrip("# "))); continue
                paras.append((i, p))
            if done: break
            foot = re.sub(r"-? ?\d+ ?-?\s*$", "", self.pages[i][1]).strip()
            if foot: credit = foot
        return titles, paras, credit

    def word_runs(self, s, vocab, n, key):
        """Every word becomes something to tap: its longest match in the vocabulary, else the lexicon."""
        toks = [(m.group(), m.start(), m.end()) for m in re.finditer(r"[\w'«»./-]*[A-Za-z][\w'«»-]*|\d[\d.,:/]*\w*", s)]
        ns = [norm(t[0]) for t in toks]
        out, pos, k = [], 0, 0
        while k < len(toks):
            hit, size = None, 1
            for ln in range(min(9, len(toks) - k), 0, -1):
                ph = " ".join(ns[k:k + ln])
                gap = s[toks[k][1]:toks[k + ln - 1][2]]
                if ph in vocab and not re.search(r"[.!?] |\n", gap): hit, size = vocab[ph], ln; break
            a, b = toks[k][1], toks[k + size - 1][2]
            if hit is None and ns[k] != "sic":
                x = self.look_up(ns[k], n)
                if x is not None: hit = f"x{x}"; self.used.add(x)
                elif re.search(r"[A-Za-z]{2}", ns[k]) and ns[k] != "sic": self.unmatched[ns[k]].append(n)
            self.seen += 1; self.found += hit is not None
            if a > pos: out.append([s[pos:a], ""])
            word = s[a:b]
            trail = re.search(r"[.»-]*$", word).group() if word.endswith((".", "-")) else ""
            if hit and size > 1: self.phrases[hit] = ns[k:k + size]
            out.append([word, f"word term:{hit}" if hit else ""])
            pos = b; k += size
        if pos < len(s): out.append([s[pos:], ""])
        merged = []
        for t, m in out:
            if merged and merged[-1][1] == m == "": merged[-1][0] += t
            else: merged.append([t, m])
        return merged

    def look_up(self, w, n):
        def best(ids):
            tag = re.compile(rf"\bR{n:02}")
            return min(ids, key=lambda x: (not tag.search(self.entries[x]["rest"]), norm(self.entries[x]["head"]) != w, x))
        if self.by_form.get(w): return best(self.by_form[w])
        near = [x for x in self.by_fold.get(fold(w), []) if re.search(rf"\bR{n:02}", self.entries[x]["rest"])]
        return best(near) if near and len(fold(w)) > 2 else None

    def readings(self, cuts):
        chapters, self.terms, self.answers = {}, {}, {}
        self.used, self.unmatched, self.phrases, self.seen, self.found = set(), defaultdict(list), {}, 0, 0
        for n, part, pages in cuts:
            sid = f"s{n}.{part}"
            titles, paras, credit = self.body(pages)
            words = [norm(w) for _, p in [*((0, t[2]) for t in titles), *paras] for w in p.split()]
            words = [w for w in words if w]
            voc = self.vocabulary(pages, words)
            table, k0 = {}, f"v{n}{'ab'[part - 1]}"
            for v, (deep, head, gloss, i) in enumerate(voc):
                if deep not in (0, 1) or not gloss: continue
                self.terms[f"{k0}.{v}"] = {"term": re.sub(r"^Cf: ", "", head), "def": self.runs(gloss)}
                h = re.sub(r"^Cf:? ", "", head)
                for form in {norm(re.sub(r"\([^)]*\)|\[[^\]]*\]", "", h)), norm(re.sub(r"[\[(].*", "", h)), norm(re.sub(r"\([^)]*\)|\[[^\]]*\]", "", h)).replace(",", "")}:
                    form = " ".join(norm(x) for x in form.split())
                    if form and "..." not in form and not (h.startswith("-") or h.endswith("-")):
                        if form not in table or deep == 0 and voc[int(table[form].split(".")[1])][0] == 1: table[form] = f"{k0}.{v}"
            main = titles[0][2] if titles else None
            if part == 1: chapters[n] = {"id": f"s{n}", "label": f"Selection {n}", "title": re.sub(r"[«»]| \(sic\)", "", main), "part": "Readings", "epigraph": None, "sections": []}
            blocks, seq = [], 0
            def add(i, **b):
                nonlocal seq; seq += 1
                blocks.append({"id": b.pop("id", f"{sid}.{seq}"), "page": self.number(i), **b})
            heads = [(at, i, t) for i, at, t in titles[(0 if n == 5 or "«" in (main or "") else 1):]] if part == 1 else [(at, i, t) for i, at, t in titles]
            poem, verse, items = n == 32, False, []
            for at, (i, p) in enumerate(paras):
                for h in [h for h in heads if h[0] == at]: add(h[1], t="h3", r=self.word_runs(h[2], table, n, sid))
                m = re.fullmatch(r"«(\d+)»", p)
                if p.startswith("Grammar note:"): add(i, t="p", fn=1, r=self.runs(self.flow(p))); continue
                if m: add(i, t="h3", id=f"{sid}.p{m.group(1)}", r=[[p, ""]]); items.append((m.group(1), i, None)); verse = False; continue
                s = p if poem else self.flow(p)
                if items and items[-1][2] is None:
                    w = s.split(); items[-1] = (*items[-1][:2], " ".join(w[:7]) + ("…" if len(w) > 7 or poem else ""))
                last = blocks[-1] if blocks else None
                if not poem and at and paras[at - 1][0] != i and last and last["t"] == "p" and re.match(r"[a-z]", s) and not re.search(r"[.!?:»]\s*$", text_of(last["r"])):
                    last["r"] += [[" ", ""]] + self.word_runs(s, table, n, sid); continue
                if re.fullmatch(r"(Gara fuula|Fuula) .{2,12}", s): add(i, t="p", fn=1, r=self.word_runs(s, table, n, sid)); continue
                for li, line in enumerate(re.split(r"\n", s)):
                    add(i, t="p", **({"ln": 1} if (poem and verse) or li else {}), r=self.word_runs(line.strip(), table, n, sid)); verse = poem
            if credit: add(pages[1], t="attrib", r=[[credit, ""]])
            box = {"t": "box", "id": f"{sid}.t", "page": self.number(pages[0]), "kind": "exercise", "title": "Your translation", "ex": sid, "blocks": []}
            for num, i, start in items:
                box["blocks"].append({"t": "p", "id": f"{sid}.t.{num}", "page": self.number(i), "mk": f"{num}.", "r": [[start, ""]]})
            blocks.append(box)
            head = f"{sid}.v"
            blocks.append({"t": "h2", "id": head, "page": self.number(pages[0]), "r": [["Vocabulary", ""]]})
            cards = []
            for v, (deep, h, gloss, i) in enumerate(voc):
                b = {"id": f"{sid}.v{v}", "page": self.number(i)}
                if deep is None: blocks.append({**b, "t": "h3", "r": [[h, ""]]}); continue
                if deep == 2: blocks.append({**b, "t": "p", "in": 1, "fn": 1, "r": self.runs(h)}); continue
                cf = re.match(r"((?:Cf|Contrast):? )?(.*)", h)
                r = ([[cf.group(1), ""]] if cf.group(1) else []) + [[cf.group(2), "b"]] + ([["  ", ""]] + self.runs(gloss) if gloss else [])
                blocks.append({**b, "t": "p", "hang": 1, **({"in": 1} if deep else {}), "r": r})
                if deep == 0 and gloss and not re.search(r"^\(|personal name|family name|place name", gloss): cards.append(f"{k0}.{v}")
            title = chapters[n]["title"] if n not in self.split else f"Part {'AB'[part - 1]}"
            chapters[n]["sections"].append({"id": sid, "title": title, "page": self.number(pages[0]), "blocks": blocks, "cards": cards, "cardsAt": head})
        # A tapped phrase shows its own meaning first, then its words.
        for key, ws in self.phrases.items():
            if not key.startswith("v"): continue
            n = int(re.match(r"v(\d+)", key).group(1)); d = self.terms[key]["def"] = list(self.terms[key]["def"])
            extra = []
            for w in dict.fromkeys(ws):
                own = next((t for q, t in self.terms.items() if q.startswith(key.split(".")[0] + ".") and q != key and norm(t["term"]) == w), None)
                if not own:
                    x = self.look_up(w, n)
                    if x is None: continue
                    own = {"def": self.runs(re.split(r" ?(?:✪|«|\[(?:[GR§]|[A-Z]{2,3}-))", self.entries[x]["rest"])[0])}
                gloss = [r for r in own["def"] if r[0].strip()]
                if gloss: extra += [["\n", ""], [w, "b"], [" ", ""], *[list(r) for r in own["def"]]]
            self.parts[key] = extra
        for key, extra in self.parts.items(): self.terms[key] = {**self.terms[key], "more": extra[1:]} if extra else self.terms[key]
        for x in sorted(self.used):
            e = self.entries[x]
            self.terms[f"x{x}"] = {"term": e["head"], "def": [[e["pos"], "i"], [" ", ""], *self.lex_runs({**e, "rest": re.sub(self.SOURCES, "", e["rest"])})]}
        return list(chapters.values())

    # ---- translations -------------------------------------------------------------------
    def translations(self):
        n, part, at = 0, 1, None
        keys = defaultdict(list)
        for i in range(116, 136):
            ps = self.paras(i)
            foot = re.sub(r"-? ?\d+ ?-?\s*$", "", self.clean(i, self.pages[i][1])).strip()
            head = self.pages[i][0] / "header.md"
            if foot: ps.append(foot)
            for k, p in enumerate(ps):
                p = re.sub(r"^#+ ", "", p)
                m = re.match(r"Selection ([\w-]+)$", p)
                if m: n, part = NUMBERS.index(m.group(1)) + 1, 1; continue
                m = re.match(r"Part ([AB])\b\s*", p)
                if m:
                    part = "AB".index(m.group(1)) + 1; p = p[m.end():]
                    if not p: continue
                if n in self.split: sid = f"s{n}.{part}"
                else: sid = f"s{n}.1"
                key = keys[sid]
                b = {"id": f"{sid}.k{len(key)}", "page": self.number(i)}
                if p.startswith("|"): key.append({**b, "t": "table", "rows": [[self.runs(c) for c in r] for r in self.table(p)]}); continue
                m = re.match(r"«(\d+)»\s*", p)
                if m: b["mk"] = f"{m.group(1)}."; p = p[m.end():]
                caps = re.sub(r"[^A-Za-z]", "", p)
                if caps and caps.isupper() and len(p) < 120: key.append({**b, "t": "p", "r": [[self.flow(p), "b"]]}); continue
                note = re.match(r"\* ?(?=[A-Zl])", p) and p.count("*") == 1
                last = next((x for x in reversed(key) if not x.get("fn")), None)
                if n == 32 and not note:
                    for line in p.split("\n") if p else [""]:
                        if b.get("mk") or not key or not text_of(key[-1]["r"]).strip(): pass
                        if key and "mk" in key[-1] and not key[-1]["r"]: key[-1]["r"] = self.runs(line)
                        else: key.append({**b, "id": f"{sid}.k{len(key)}", "t": "p", "r": self.runs(line) if line else [], **({} if b.get("mk") else {"ln": 1})})
                    continue
                s = self.flow(p)
                if k == 0 and last and last["t"] == "p" and "mk" not in b and not re.search(r"[.!?:»\"]$", text_of(last["r"])) and "b" != last["r"][-1][1]:
                    last["r"] += [[" ", ""]] + self.runs(s); continue
                key.append({**b, "t": "p", "r": self.runs(s), **({"fn": 1} if note else {})})
        return keys

    # ---- all together ----------------------------------------------------------------------
    def front(self):
        def of(*i): return lambda sid: self.prose(i, sid)
        titles = [("Preface", (5, 6, 7)), ("Sources of the reading selections", (8,)), ("Abbreviations", (9,)), ("Acknowledgements", (10,)),
                  ("Resources", (11, 12)), ("Most frequent words", (18, 19, 20)), ("About the translations", (115,))]
        out = []
        for k, (title, pages) in enumerate(titles, 1):
            blocks = [b for b in self.prose(pages, f"about.{k}") if b["t"] != "h3"]
            if title == "Resources":
                for b in blocks: b["hang"] = 1
            out.append({"id": f"about.{k}", "title": title, "page": self.number(pages[0]), "blocks": blocks})
        return {"id": "about", "label": "", "title": "About this book", "part": None, "epigraph": None, "sections": out}

    def lexicon_chapter(self):
        guide = {"id": "lex.0", "title": "How to use the lexicon", "page": self.number(196), "blocks": [b for b in self.prose((196, 197), "lex.0") if text_of(b.get("r", [])) != "Please Note"]}
        secs = {}
        last = ""
        for x, e in enumerate(self.entries):
            c = fold(e["head"])[:1].upper() or last
            if last and c != last and (c < last or c not in secs and abs(ord(c) - ord(last)) > 4): c = last
            last = c
            s = secs.setdefault(c, {"id": f"lex.{c.lower()}", "title": c, "page": self.number(e["i"]), "blocks": []})
            s["blocks"].append({"t": "p", "id": f"lex.{c.lower()}.{x}", "page": self.number(e["i"]), "hang": 1,
                                "r": [[e["head"], "b"], [" ", ""], [e["pos"], "i"], [" ", ""], *self.lex_runs(e)]})
            if f"x{x}" in self.terms: self.terms[f"x{x}"]["def"] += [[" ", ""], ["Lexicon entry", f"to:lex.{c.lower()}/lex.{c.lower()}.{x}"]]
        return {"id": "lex", "label": "", "title": "Oromo lexicon", "part": "Lexicon", "epigraph": None, "sections": [guide, *secs.values()]}

    def cover(self):
        """The OCR folder has no picture of the cover, so draw it: gold letters on red cloth."""
        import pymupdf
        d = pymupdf.open(); p = d.new_page(width=300, height=440)
        p.draw_rect(p.rect, fill=(.82, .05, .2), color=None); p.draw_rect((0, 0, 9, 440), fill=(.66, .03, .15), color=None)
        for y, t, z in [(118, "Oromo Newspaper Reader,", 19), (142, "Grammar Sketch,", 19), (166, "and", 19), (190, "Lexicon", 19), (262, "Yigazu Tucho", 12), (279, "R. David Zorc", 12), (296, "and", 12), (313, "Eleanor C. Barna", 12)]:
            w = pymupdf.get_text_length(t, "helv", z); p.insert_text((154 - w / 2, y), t, fontname="helv", fontsize=z, color=(.96, .87, .6))
        p.get_pixmap(matrix=pymupdf.Matrix(2, 2)).save(self.tmp / "fig" / "cover.png")

    def run(self):
        self.load(); self.learn(); self.moved, self.parts, self.applied = {}, {}, set()
        self.split, self.grammar_at, self.forms = set(), {}, set()
        cuts = self.reading_pages()
        self.lexicon(); self.grammar_outline()
        grammar = self.grammar()
        readings = self.readings(cuts)
        answers = self.translations()
        book = {
            "id": "oromo", "title": "Oromo Newspaper Reader, Grammar Sketch, and Lexicon", "author": "Yigazu Tucho, R. David Zorc and Eleanor C. Barna",
            "edition": "Dunwoody Press, 1996", "pageOffset": 20, "marking": True, "translations": True, "start": "s1.1",
            "chapters": [self.front(), *readings, *grammar, self.lexicon_chapter()], "answers": answers, "answersIntro": [], "terms": self.terms,
        }
        text = json.dumps(book, ensure_ascii=False)
        for a, b in self.moved.items(): text = re.sub(rf'to:{re.escape(a)}(?=[" ])', f"to:{b}", text)
        ids = set(re.findall(r'"id": "([^"]+)"', text))
        # The lexicon cites a few paragraphs the readings don't have.
        text = re.sub(r'(to:[^/" ]+)/([^" ]+)', lambda m: m.group() if m.group(2) in ids else m.group(1), text)
        self.tmp = self.out.with_name(self.out.name + ".new")
        shutil.rmtree(self.tmp, ignore_errors=True); (self.tmp / "fig").mkdir(parents=True)
        self.cover()
        (self.tmp / "book.json").write_text(text)
        if self.out.exists(): shutil.rmtree(self.out)
        self.tmp.rename(self.out)
        self.notes += [f"p. {self.printed(i)}: this correction no longer applies: {a!r}" for i, fs in FIXES.items() for a, _ in fs if (i, a) not in self.applied]
        for n in self.notes: print("  " + n)
        return json.loads(text)
