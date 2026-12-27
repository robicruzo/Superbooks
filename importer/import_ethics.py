"""Bernard Williams's Ethics and the Limits of Philosophy, a PDF with its own text, and Simon Blackburn's Think, which is a scan.

Williams's notes open where their numbers stand, and are listed at the end of their section. Blackburn's have no numbers in the text:
each names a page and a few words of it, so its page number leads to the paragraph that has them.
"""
import re
from pathlib import Path
import pymupdf
from common import squash
from import_dostoyevsky import text_of, trim
from import_elements import Flow
from import_novels import plain
from import_scans import Scan
from orwell_capitals import titled


class Williams(Flow):
    id, title, author = "williams-ethics", "Ethics and the Limits of Philosophy", "Bernard Williams"
    edition = "First published in 1985. With a commentary by A. W. Moore, Routledge, 2006"; opens = "1. Socrates’ Question"; LINK = r"Chapters? \d+\b"
    MAIN = {13: "Socrates’ Question", 34: "The Archimedean Point", 42: "Foundations: Well-Being", 66: "Foundations: Practical Reason", 83: "Styles of Ethical Theory", 105: "Theory and Prejudice", 132: "The Linguistic Turn",
            144: "Knowledge, Science, Convergence", 168: "Relativism and Reflection", 186: "Morality, the Peculiar Institution"}
    def rows(self, page):
        """The flower beside each heading is a letter of a font of ornaments, and small capitals are typed in lower case."""
        rows = [r for r in super().rows(page) if not r.blank and "RCLsorts" not in r.font and r.y > 95]
        for r in rows:
            if (i := r.text.find("storntium")) >= 0: r.chars[i:i + 9] = [(c, ()) for c in "strontium"]; r.text = text_of(r.chars)        # a misprint
        big = next((s["text"].strip() for b in page.get_text("dict")["blocks"] for l in b.get("lines", []) for s in l["spans"] if s["size"] > 24 and "RCLsorts" not in s["font"] and s["text"].strip()), None)
        if big:                                             # a chapter's first letter stands beside its second line
            i = next((i for i, r in enumerate(rows) if i and r.text.startswith(big) and 11 < r.y - rows[i - 1].y < 13), None)
            if i is None: return rows
            low = rows[i]; low.chars = trim(low.chars[len(big):]); low.text = text_of(low.chars)
            rows[i - 1].chars = [(c, ()) for c in big + " " * (big == "A")] + rows[i - 1].chars; rows[i - 1].text = text_of(rows[i - 1].chars)
        return rows

    def build(self):
        self.now, self.called = None, set(); self.gather()
        self.alone("Dedication"); self.put("p", plain("For Jacob"), mid=1)
        self.alone("Preface"); self.where = "0"; self.prose(range(7, 10))
        self.alone("Epigraphs")
        for r in self.pages[12]:
            if self.now is None: self.new(r, verse=1, **{"in": 1})
            elif "Stevens" in r.text.title() or "Camus" in r.text.title(): self.end(); self.put("attrib", [(c.upper() if i in (0, r.text.index(" ") + 1) else c, m) for i, (c, m) in enumerate(r.chars)])
            else: self.add(r, line=True)
        starts = sorted(self.MAIN)
        for n, first in enumerate(starts, 1):
            t = self.MAIN[first]; self.chapter(f"{n}. {t}", "Ethics and the Limits of Philosophy"); self.section(t); self.targets[f"Chapter {n}"] = self.here()["id"]; self.where = str(n)
            self.prose(range(first, (starts + [209])[n]))
        self.where = "P"; self.alone("Postscript", part="Ethics and the Limits of Philosophy", extra=0); self.prose(range(209, 215))
        self.where = "C"; self.chapter("Commentary on the Text", "Back matter", by="A. W. Moore"); self.section("Introduction"); self.prose(range(215, 237))

    def gather(self):
        """The notes: small type, each beginning with its number."""
        where = None; self.pages[239] = [r for r in self.pages[239] if r.size < 13]; last = None
        for n in range(239, 261):
            for r in self.pages[n]:
                t = r.text
                if r.size > 9: where = {"Postscript": "P", "Commentary on the Text": "C"}.get(t) or re.match(r"(\d+)\.", t)[1]; last = None; continue
                left = min(x.x0 for x in self.pages[n]); m = re.match(r"(\d+)\.\s*", t)
                if m and r.x0 > left + 10 and int(m[1]) == (last or 0) + 1: last = int(m[1]); key = f"{where}:{last}"; self.note([key], m[1], [trim(r.chars[m.end():])])
                elif r.x0 > left + 10: self.notes[key]["ps"].append(list(r.chars))
                else: ps = self.notes[key]["ps"]; ps[-1] = self.join(ps[-1], r)

    def calls(self, chars):
        out = list(chars); t = "".join(c if "sup" in m else "\0" for c, m in chars)
        for m in re.finditer(r"\d+", t):
            key = f"{self.where}:{m[0]}"
            if key in self.notes:
                for i in range(m.start(), m.end()): out[i] = (out[i][0], (f"@{key}",))
            else: self.problems.append(("no such note", key))
        return out

    def prose(self, pages):
        for k, n in enumerate(pages):
            rows = self.pages[n]
            if not k: rows = [r for r in rows if r.y > 240]
            left = min(r.x0 for r in rows if r.x1 - r.x0 > 150); prev = None
            for r in rows:
                gap = r.y - prev.y if prev else 0; x = r.x0 - left; t = r.text
                if r.size > 11.5 and r.size < 13:
                    self.end(); self.fresh = True; t = "".join(c for c, m in r.chars if "sup" not in m)
                    if self.here()["blocks"]: self.section(t)
                    if m := re.search(r"\d+$", text_of(r.chars)) if "sup" in r.chars[-1][1] else None: self.lead = [(c, m) for c, m in r.chars if "sup" in m]
                elif not self.now or self.fresh: self.new(r); self.fresh = False
                elif t == "question,": self.add(r)            # set apart by mistake
                elif self.now["more"].get("mk") and gap > 15 and not t.startswith("•"): self.new(r)
                elif t.startswith("•"): self.new(r); self.now["c"] = trim(self.now["c"][1:]); self.now["more"]["mk"] = "•"; self.fresh = False
                elif re.match(r"\(\d\) ", t) and gap > 11.5 and x > 25: self.new(r, mk=t[:3]); self.now["c"] = trim(self.now["c"][3:])
                elif self.now["more"].get("mk") and x > 12 and gap < 15: self.add(r)
                elif gap > 15 and x > 12 and gap < 20 or not prev and self.block and x > 12: self.new(r, **{"in": 1}); self.block = True
                elif self.block and x > 12 and gap < 15: self.add(r)
                elif gap > 20: self.new(r, gap=1); self.block = False
                elif self.block or self.now["more"].get("mk"): self.new(r); self.block = False
                elif x > 12 and not self.drop(r, n, pages): self.new(r)
                else: self.add(r)
                prev = r
        self.end(); self.block = False

    fresh = block = False; lead = None
    def end(self):
        """The commentary's first note is called in its first heading, which can't open it, so its first paragraph does."""
        if self.now and self.lead: self.now["c"] += self.lead; self.lead = None
        return super().end()

    def drop(self, r, n, pages): return n == pages[0] and r.y < 285        # beside a chapter's first letter


class Blackburn(Scan):
    id, title, author = "blackburn-think", "Think: A Compelling Introduction to Philosophy", "Simon Blackburn"
    edition = "Oxford University Press, 1999"; opens = "Introduction"; KEEP = "scan-think"; TOP = 32; WIDE = 200; TALL = 99; DASHES = True

    def front(self):
        """A library's green label shows through on the scan's cover. It's an even tint, so lift it off."""
        import numpy as np
        pix = self.doc[0].get_pixmap(dpi=200); w, h = pix.width, pix.height; a = np.frombuffer(pix.samples, np.uint8).reshape(h, w, 3).astype(float)
        yy, xx = np.mgrid[:h, :w]; x, y, r = xx * 956 / w, yy * 1409 / h, 14
        far = np.hypot(np.maximum(x - (202 - r), 0), np.maximum(np.abs(y - 1113) - (202 - r), 0)) - r       # from the label's rounded edge
        a += np.clip(.5 - far / 14, 0, 1)[..., None] * (34, 13, 35); left = 8 * w // 956
        a = np.clip(a, 0, 255).astype(np.uint8)[:, left:]
        return pymupdf.Pixmap(pymupdf.csRGB, w - left, h, a.tobytes(), False).tobytes("png")

    # where a chapter opens: page of the PDF
    OPEN = {8: "Preface", 12: "Introduction", 26: "1. Knowledge", 60: "2. Mind", 92: "3. Free Will", 131: "4. The Self", 160: "5. God", 204: "6. Reasoning", 244: "7. The World", 281: "8. What to Do", 310: "Notes", 318: "Bibliography"}
    LINK = r"[Cc]hapter \d\b"
    # Tables, formulas and drawings: page, top and bottom, and what stands there. In a formula what is between asterisks is italic.
    GRID = "red orange yellow green blue violet".split()
    DRAWN = {103: [(118, 165, "fig", "modules", "A row of boxes joined by arrows: scanner, tree producer, evaluator, producer")],
        125: [(290, 375, "fig", "open-future", "A line, marked “time”, that spreads into seven arrows")],
        126: [(134, 222, "fig", "gods-eye", "God’s eye above a long box, which a dashed line crosses, marked “moving present”")],
        198: [(200, 242, "table", ["|God exists|God does not", "I believe in him|+infinity!|0", "I do not believe in him|−infinity!|0"])],
        206: [(72, 110, "verse", "*p*;\nIf *p* then *q*;\n*So, q.*")],
        207: [(195, 238, "table", ["*p*|¬*p*", "T|F", "F|T"]), (332, 402, "table", ["*p*|*q*|*p* & *q*", "T|T|T", "T|F|F", "F|T|F", "F|F|F"])],
        208: [(170, 242, "table", ["*p*|*q*|*p* → *q*", "T|T|T", "T|F|F", "F|T|T", "F|F|T"])],
        209: [(154, 166, "eq", "*p* & ¬*p*."), (290, 302, "eq", "¬(*p* & ¬*p*).")],
        225: [(259, 364, "sky", "blue green green yellow orange yellow green blue violet")],
        226: [(41, 147, "sky", "blue " * 9), (328, 436, "sky", "blue " * 5 + "yellow " * 4)],
        231: [(45, 58, "eq", "Prob (*a* & *b*) = Prob (*a*) × Prob (*b/a*),"), (82, 94, "eq", "Prob (*a* & *b*) = Prob (*b*) × Prob (*a/b*)."), (269, 281, "eq", "Prob (*a*) × Prob (*b/a*) = Prob (*b*) × Prob (*a/b*)"),
            (306, 335, "eq", "Prob (*b/a*) = [Prob (*b*) × Prob (*a/b*)] / Prob (*a*).")],
        232: [(81, 109, "eq", "Prob (*h/e*) = [Prob (*h*) × Prob (*e/h*)] / Prob (*e*).")], 233: [(402, 430, "eq", "Prob (S/E) = [Prob (S) × Prob (E/S)] / Prob (E).")],
        293: [(338, 362, "eq", "One of X’s concerns is to aim for/promote/endorse ϕ =\nX thinks ϕ is good/thinks ϕ is a reason for action.")]}
    # Signs the readings have wrong, as the page has them.
    FIXES = {"written -p,": "written ¬p,", "then up is": "then ¬p is", "then -p is": "then ¬p is", "‘If p then q, regarded": "‘If p then q’, regarded", "‘p → q, its": "‘p → q’, its", "‘p & q true": "‘p & q’ true", "outside - negates": "outside ¬ negates", "by -p & -p,": "by ¬p & ¬p,", "conjoins ~p": "conjoins ¬p",
        "- (p & -p), rev": "¬(p & ¬p), rev", "predicate by o (": "predicate by ϕ (", "‘Is this o, is this o?’": "‘Is this ϕ, is this ϕ?’", "not-o? Contrast": "not-ϕ.’ Contrast", "‘Something is o’ Or": "‘Something is ϕ’. Or", "‘Nothing is o? Or": "‘Nothing is ϕ.’ Or", "‘Everything is o?": "‘Everything is ϕ.’",
        "‘Something is o’ is": "‘Something is ϕ’ is", "(Ex)x (the": "(∃x)ϕx (the", "‘ox’whereas": "‘ϕx’ whereas", "- (x)x: nothing is d.": "¬(∃x)ϕx: nothing is ϕ.", "(Ex) - (0x).": "(∃x)¬(ϕx).", "-(x)-ox.": "¬(∃x)¬ϕx.", "not o. Or,": "not ϕ. Or,", "everything is o.": "everything is ϕ.", "(Vx)øx": "(∀x)ϕx", "is ф.?": "is ϕ.’",
        "-(Ex)": "¬(∃x)", "(Ex)": "(∃x)", "(3x)": "(∃x)", "(Vy)": "(∀y)", "(∃x) (∀y)": "(∃x)(∀y)", "(∀y) (∃x)": "(∀y)(∃x)", "‘p & q. But": "‘p & q’. But", "→..? we": "→ …’ we", "to be 60 of": "to be 6⁹ of", "1/60": "1/6⁹", "from 60 down to 64,": "from 6⁹ down to 6⁴,", "is 1/65.": "is 1/6⁵.", "is 1/64,": "is 1/6⁴,",
        "b& a)": "b & a)", "probability’ The second": "probability’. The second", "put o in": "put 0 in", "+ infinity’": "+infinity’", "10 to the 10125": "10 to the 10¹²⁵", "horrors! -you": "horrors!—you",
        "‘it thinks¿ust as we say,t thunders¿’ Even to saycogito¿ is too much, if we translate it with ‘I think’?": "“it thinks” just as we say, “it thunders”. Even to say “cogito” is too much, if we translate it with “I think”.’", "Argos, might": "Argos₁ might", "Argos,, and Argos2": "Argos₂, and Argos₂", "Argos,, but Argos, not": "Argos₃, but Argos₁ not", "ship as Argos,.": "ship as Argos₃.",
        "ported into the Genghis": "Here it should be more obvious that there is no soul of Me transported into the Genghis",       # Vision skips a line
        "substance-immaterial": "substance—immaterial", "flight-if": "flight—if", "own-perhaps": "own—perhaps", "proved-Cartesian": "proved—Cartesian", "none-and": "none—and", "unwritten-on": "unwritten—on", "along-otherwise": "along—otherwise", "another-there": "another—there", "subject-ethics": "subject—ethics", "Then-horrors": "Then—horrors", "with-centrally": "with—centrally", "seeing-from": "seeing—from", "convey-ing": "conveying", "embody-ing": "embodying", "hon-our": "honour", "lurk-ing": "lurking", "perch-ing": "perching", "wrench-ing": "wrenching",
        "but which bear no relation to reality": "but which bear no relation to reality.", "So for all we know, they always make mistakes": "So for all we know, they always make mistakes.", "one of them went wrong": "one of them went wrong.", "so-andso?’ asked Death": "so-and-so?’ asked Death.",
        "the outside—negates": "the outside ¬ negates", "that Gonly": "that G only", "ancesfor": "ancestor", "that taces": "that faces", "the wallit": "the wall it", "difterent": "different", "sucessor": "successor", "of lifeiỊSame man or woman’": "of life. ‘Same man or woman’", "sayỊomething": "say, ‘something", "thinạithis": "thin—this", "analyseạ stopped": "analyse ‘X stopped", "ideiằ_ But": "idea’. But", "and ebe": "and e be",
        "belief that o is": "belief that ϕ is", "seeing that o is": "seeing that ϕ is", "‘self is the": "‘self’ is the", "his ‘self,": "his ‘self’,", "‘C-fibres are": "‘C-fibres’ are", "‘brain were": "‘brain’ were", "sensory ‘fillings.": "sensory ‘fillings’.", "‘rights, meaning": "‘rights’, meaning", "‘ouch, just": "‘ouch’, just", "‘noncog": "‘non-cog", "present xas": "present x as", "be talling": "be falling", "itselfas": "itself as",
        "body-tomind": "body-to-mind", "of Belief,": "of Belief’,", "Il. 251": "ll. 251", "o’ clock": "o’clock", "iii. ],": "iii. 1,", "PP.": "pp.", "4. P.": "4, p.", "David пите, р.": "David Hume, p.", "so-andso": "so-and-so", "a twoby": "a two-by", "softpedalled": "soft-pedalled", "illfounded": "ill-founded", "spaceoccupying": "space-occupying", "exemployee": "ex-employee", "minitransplant": "mini-transplant",
        "dogchuckers": "dog-chuckers", "Blooming-ton": "Bloomington", "00o million": "000 million", "‘l’ might": "‘I’ might", "thatijust": "that ‘just", "evenitouch": "even ‘touch", "thatisame": "that ‘same", "ofbelief": "of belief", "ofthe": "of the", "ofour": "of our", "oflife": "of life", "Isuppose heis": "I suppose he is", "HYL. Ido.": "HYL. I do.", "grooves-": "grooves—", "but it perhaps it is": "but perhaps it is"}
    NAMES = {"‘i’": "‘I’", "God S": "God’s", "Bondle": "Bundle", "Truth—tables": "Truth-Tables", "‘S Arg": "’s Arg", "Anselm’S": "Anselm’s", "Kant’S": "Kant’s", "Berkeley’S": "Berkeley’s"}
    VERSE = {92}

    def settle(self, n, page, w, ups, last):
        """The scan's own text is worse at letters, but it has the long dashes and the quotation marks that Vision leaves out."""
        super().settle(n, page, w, ups, last); old = re.sub("[‘’]", "'", self.beside(page, w)[1]); letters = lambda s: re.sub(r"[^A-Za-z\d]", "", s)
        w.t = w.t.replace('"', "'").replace("1,o0o", "1,000")
        if 206 <= n < 236 and re.fullmatch(r"\W*[pqxyzhe]\W*|\([ab]\)\W*|\(?[abhe]/[abhe]\)\W*", w.t): w.var = True
        if letters(old) != letters(w.t) or not letters(old) or re.search(r"[^\w\s.,;:?!()\[\]'\"—-]", old): return
        if old.count("'") > w.t.count("'") or "—" in old and old.count("'") == w.t.count("'"): w.t = old
        elif "—" in old and old.count("—") + old.count("-") == w.t.count("-"): parts = iter(re.findall("[—-]", old)); w.t = re.sub("-", lambda m: next(parts), w.t)

    def repair(self, n, rows):
        """The margin is the leftmost place where lines begin, since a page may be mostly quotation."""
        rows = [r for r in rows if not (r.y > 430 and re.fullmatch(r"[\W_]*\d*\W*", r.text) or r.y < 38 and not re.search("[a-z]", r.text))]; xs = [r.x0 for r in rows]
        left = min((x for x in xs if sum(abs(x - y) < 2.5 for y in xs) > 1), default=min(xs, default=0))
        short = min(xs, default=0)
        if 16 < left - short < 24: left = short
        elif len(rows) > 9 and max(r.x1 - r.x0 for r in rows) < 240 and n < 310: left -= 20        # nothing but quotation
        for r in rows:
            r.left = left
            for w in r.w: w.it = w.it or getattr(w, "var", False)
            for a, b in [*zip(r.w, r.w[1:]), *zip(r.w[::-1], r.w[-2::-1])] if n >= 310 else ():     # a short word in a title is hard to judge alone
                if a.it and not re.search(r"[.,;]$", min(a, b, key=lambda w: w.x0).t) and re.fullmatch(r"(An?|On|De|The|Essays?|New|Ways?|Works|Powers|Arrow|Assayer|Practical|Critique|Doctrine|Other|From|Truth|Discoveries|of|and|the)", b.t): b.it = True
        return rows

    def polish(self, chars):
        """Quotations stand in single marks here, which an apostrophe looks like. Vision often drops the space before one, or reads it as an i."""
        t = text_of(chars)
        for m in reversed(list(re.finditer(r"(?<![A-Za-z])i(?=(The|They|An|In|Same|This)\b)|(?<=\d)iI(?=W\]e)|(?<=\d)- (?=\d|\))", t))): chars = chars[:m.start()] + [(c, ()) for c in ({"iI": " '[", "- ": "–"}.get(m[0]) or ("'" if t[m.start() - 1:m.start()] in ("", " ") else " '"))] + chars[m.end():]
        out = []; open_ = False; t = text_of(chars)
        for i, (c, m) in enumerate(chars):
            if c == "-" and t[i - 1:i].isdigit() and t[i + 1:i + 2].isdigit(): c = "–"
            if c in "'‘’":
                a, b = t[i - 1:i] if i else " ", t[i + 1:i + 2]
                if re.match(r"(Sblood|tis|twas)\b", t[i + 1:]): c = "’"
                elif (a.isspace() or a in "([—/'‘") and b.strip(): c = "‘"; open_ = True
                elif a.isalpha() and re.match(r"(s|t|ll|re|ve|d|m)\b", t[i + 1:]): c = "’"
                elif re.match(r"[\w.,;:)?!]", a) and re.match(r"[\w(+]", b):
                    if open_: out.append(("’", m)); out.append((" ", ())); open_ = False; continue
                    out.append((" ", ())); c = "‘"; open_ = True
                else: c = "’"; open_ = False
            out.append((c, m))
        return super().polish(out)

    def styled(self, t): return [(c, ("i",) * (k % 2)) for k, part in enumerate(t.split("*")) for c in part]

    def draw(self, n, spot):
        self.end(); kind, *more = spot[2:]
        if kind == "fig": self.shot(n, (20, spot[0], 305, spot[1]), more[0], more[1])
        elif kind == "eq": self.put("p", self.styled(more[0]), eq=1)
        elif kind == "verse": self.put("p", self.styled(more[0]), verse=1, **{"in": 1})
        else:
            if kind == "sky": days = more[0].split(); rows = ["Time|" + "|".join("123456789")] + [c + "|" + "|".join("×" if d == c else "" for d in days) for c in self.GRID]
            else: rows = more[0]
            self.put("table", rows=[[squash(self.marks([(c, m + ("b",) * (not i)) for c, m in self.styled(x)])) if x else [] for x in r.split("|")] for i, r in enumerate(rows)])

    def build(self):
        self.places = {}; self.seen = []
        for n in range(8, 322):
            if n in (10, 11, 317): continue                 # the contents, and blank pages
            rows = self.rows(n)
            if n in self.OPEN:
                self.end(); t = self.OPEN[n]; self.quote = False
                self.alone(t, part="Back matter" if n >= 310 else None if n < 26 else "Think", extra=0 if n == 12 else 1); self.here()["title"] = re.sub(r"^\d\. ", "", t)
                if n < 310 and n >= 26: self.targets[f"Chapter {t[0]}"] = self.targets[f"chapter {t[0]}"] = self.here()["id"]
                rows = [r for r in rows if r.y > 195]
            self.listed(n, rows) if n >= 310 else self.prose(n, rows)
        self.end()

    quote = False
    def end(self):
        b = super().end()
        for n in self.seen: self.places.setdefault(n, []).append((self.here()["id"], b))
        self.seen = []; return b
    def new(self, r, n=None, **more):
        super().new(r, **more)
        if n: self.seen = [n - 11]
    def add(self, r, line=False, n=None):
        super().add(r, line)
        if n and n - 11 not in self.seen: self.seen.append(n - 11)

    def prose(self, n, rows):
        prev = None; head = None; drawn = []; fresh = n in self.OPEN
        for r in rows:
            if spot := next((s for s in self.DRAWN.get(n, ()) if s[0] <= r.y <= s[1]), None):
                if spot not in drawn: drawn.append(spot); self.draw(n, spot); fresh = True; self.quote = False
                prev = r; continue
            gap = r.y - prev.y if prev else 0; t = r.text.strip(); caps = t.upper() == t and len(re.sub("[^A-Z]", "", t)) > 3 and r.dx > 18
            if caps and re.search(r"LIST \d", t): self.end(); self.put("h2", plain(re.search(r"LIST \d", t)[0].capitalize())); fresh = True; self.quote = True; prev = r; continue
            if caps and head is prev and prev: s = self.here(); s["title"] = self.name(self.caps + " " + t); head = prev = r; continue
            if caps and "—RIEN" not in t: self.end(); self.caps = t; self.section(self.name(t)); fresh = True; self.quote = False; head = prev = r; continue
            if n in self.VERSE and r.dx > 30 and not (r.dx > 100):
                if self.now and self.now[2].get("verse"): self.add(r, line=True)
                else: self.new(r, n=n, verse=1, **{"in": 1})
                prev = r; fresh = False; continue
            if n in self.VERSE and r.dx > 100: self.end(); self.put("attrib", self.polish(r.chars)); prev = r; fresh = True; continue
            m = re.match(r"[■▪•·] ?|(?=(REALISM|CONCEPTUALISM|NOMINALISM)\b)", t); inside = r.dx > 16
            if m and inside: k = len(m[0]); self.new(r, n=n, drop=k, mk="•"); self.quote = True
            elif inside and not self.quote: self.new(r, n=n, **{"in": 1}); self.quote = True
            elif inside and self.now and not fresh and gap < 15.6 and r.dx < 27: self.add(r, n=n)
            elif inside: self.new(r, n=n, **{"in": 1})
            elif self.quote or fresh or not self.now or r.dx > 6.5 or gap > 21: self.new(r, n=n); self.quote = False
            else: self.add(r, n=n)
            fresh = False; prev = r

    def name(self, t):
        t = text_of(self.polish(plain_chars(titled(t))))
        for a, b in self.NAMES.items(): t = t.replace(a, b)
        return t

    def put(self, t, chars=None, **more):
        """A chapter's first words are in small capitals."""
        if t == "p" and chars and not self.here()["blocks"] and (m := re.match(r"(?:[A-Z’]+,? ){2,}(?=[a-z])|THIS CHAPTER GIVES US,? ", text_of(chars))):
            k = len(m[0]); chars = [(c if not i or text_of(chars)[i - 1:i + 2] in (" I ",) else c.lower(), x) for i, (c, x) in enumerate(chars[:k])] + chars[k:]
        return super().put(t, chars, **more) if chars is not None else super().put(t, **more)

    def listed(self, n, rows):
        """The notes and the books, each with its later lines set in."""
        for r in rows:
            t = r.text
            if m := re.match(r"(\d)\. ([A-Z ]{3,})$", t): self.end(); self.put("h2", plain(f"{m[1]}. {titled(m[2])}"))
            elif r.dx < 7: self.new(r, hang=1)
            elif self.now: self.add(r)
            else: self.new(r, hang=1)

    def finish(self, chars):
        chars = super().finish(chars); t = text_of(chars)
        if self.here()["title"] != "Notes" or not (m := re.match(r"\d+", t)): return chars
        here = self.places.get(int(m[0]), []); low = lambda s: re.sub(r"[^a-z]", "", s.lower())
        if not here: self.problems.append(("no such page", t[:40])); return chars
        said = re.search(r"‘([^’]+)", t); names = re.findall(r"\b[A-Z][a-z]{3,}", t)
        best = max(here, key=lambda h: (bool(said) and low(said[1])[:40] in low("".join(x[0] for x in h[1]["r"])), sum(x in "".join(y[0] for y in h[1]["r"]) for x in names)))
        return [(c, (*k, f"to:{best[0]}/{best[1]['id']}")) if i < m.end() else (c, k) for i, (c, k) in enumerate(chars)]


def plain_chars(t): return [(c, ()) for c in t]


def find(path):
    if Path(path).suffix.lower() != ".pdf": return None
    try: d = pymupdf.open(path); t = " ".join(d[i].get_text() for i in range(min(12, len(d))))
    except Exception: return None
    if "978-0-203-96984-7" in t and len(d) == 273: return Williams
    if len(d) == 328 and "0-19-210024" in t: return Blackburn
