"""Vladimir Nabokov's Lolita, from an old scan made into an EPUB. The copy is a poor one, so its text is repaired first."""
import re, zipfile
from pathlib import Path
from import_dostoyevsky import text_of
from import_ideas import Ideas, strip, swap
from import_novels import plain
from lolita_repairs import DASHES, WORDS

LETTER = "A-Za-zÀ-ÿ"
SAID = "said|asked|cried|gasped|exclaimed|shouted|murmured|answered|replied|repeated|whispered|yelled|remarked|went|called|added|put|inquired|continued"


class Lolita(Ideas):
    id, title, author, cover = "nabokov-lolita", "Lolita", "Vladimir Nabokov", "cover.jpeg"
    edition = "First published in 1955. Penguin Books"; opens = "Part One"
    mend = (("spread fo Lor, dryflowers", "spread for Lo, dry flowers"), ("suffice\\iently", "sufficiently"), ("unsweri\\vingly", "unswervingly"), ("Oh, d not scowl", "Oh, do not scowl"), ("who like in wait", "who lie in wait"), ("will be seem from", "will be seen from"),
            ("a fter asession", "after a session"), ("{I liked the", "[I liked the"), ("... “ came from", "...” came from"), ("may... “ “...", "may...” “..."), ("oh my... “ “...", "oh my...” “..."), ("of... “ quacked", "of...” quacked"),
            ("“Half-past” she", "“Half-past—” she"), ("“You have never” she", "“You have never—” she"), ("Mr. And Mrs.", "Mr. and Mrs."), ("why don’ I", "why don’t I"), ("”‘s", "”’s"), ("A.D.and", "A.D.—and"))

    def tidy(self, chars):
        chars = strip(chars, "sc", "b"); fixed = {**DASHES, **WORDS}
        chars = swap(chars, rf"(?<![{LETTER}])[{LETTER}]+(?![{LETTER}])", lambda m: fixed.get(m[0], m[0]))
        chars = swap(chars, r" +(?=[,;:?!])| +(?=\.(?!\s?\.))(?! \.\d)|(?<=“) +| +(?=”)", ""); chars = swap(chars, r"(?<=\.\.\.) ?“$", "”")
        for pattern, new in ((r"(?<=\d)(?=mon )", " "), (r",([A-Za-z])", r", \1"), (r"([!?;])([A-Za-z])", r"\1—\2"), (r"([.)])“(?=\w)", r"\1 “"), (r"([.,])”(?=[A-Za-z])", r"\1” "), (rf"([?!])”(?=(I|he|she|we|they|[A-Z]\w+) ({SAID})\b)", r"\1” "), (r"([a-z]\.)([A-Z])", r"\1 \2")): chars = swap(chars, pattern, new)
        # A dash is lost beside a quotation mark too, and then the mark may face the wrong way.
        out, inside = [], False; t = text_of(chars)
        for i, (c, m) in enumerate(chars):
            after = t[i + 1:i + 2]
            if c == "“": inside = True
            elif c == "”":
                if after.isalpha() and not inside: out += [("—", m), ("“", m)]; inside = True; continue
                inside = False
                if i and t[i - 1].islower() and re.match(r"\s*$| [A-Z“]", t[i + 1:]) and " " in t[t.rfind("“", 0, i):i]: out.append(("—", m))      # broken off
                out.append((c, m))
                if after.isalpha(): out.append(("—", m))
                continue
            out.append((c, m))
        return out

    def build(self):
        part = None
        for i in range(2, 56):
            ps = self.read(f"Lolita_split_{i:03}.html"); held = None
            for j, p in enumerate(ps):
                if p["tag"] == "img": continue
                t = text_of(p["c"]).strip()
                if t == "FOREWORD": self.alone("Foreword", "John Ray, Jr., Ph.D."); continue
                if m := re.match(r"\* PART (ONE|TWO) \*", t): part = f"Part {m[1].capitalize()}"; self.chapter(part, "Lolita"); continue
                if re.fullmatch(r"\d+", t): self.section(t); continue
                if t.startswith("She had entered my world, umber"): self.section("3")            # its number is missing
                if t in ("342 Lawn Street", "Lawn Street") and held is not None: held["c"] = held["c"] + [(" ", ())] * (text_of(held["c"])[-1:] != " ") + p["c"]; held["on"] = True; continue
                if held is not None and held.get("on"): held["c"] += p["c"]; held["on"] = False; continue
                if held is not None: self.flush(held)
                held = {"c": p["c"], "k": p["k"], "tag": p["tag"]}
                if j + 1 == len(ps) or not self.street(ps[j + 1]): self.flush(held); held = None
            if held is not None: self.flush(held)

    def street(self, p): return "c" in p and text_of(p["c"]).strip() in ("342 Lawn Street", "Lawn Street")
    def flush(self, p):
        if p["tag"] == "blockquote": self.put("p", p["c"], **{"in": 1}, **({"verse": 1} if "\n" in text_of(p["c"]) else {}))
        elif re.match(r"(John Ray, Jr|Widworth, Mass)", text_of(p["c"])): self.put("attrib", p["c"])
        else: self.words(p)


def find(path):
    if Path(path).suffix.lower() != ".epub": return False
    try: names = zipfile.ZipFile(path).namelist()
    except Exception: return False
    return "Lolita_split_055.html" in names
