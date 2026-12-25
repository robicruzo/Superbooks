"""The first words of a chapter, printed in capitals, as ordinary words. How each is written is learned from the rest of the text."""
import re
from collections import Counter

WORD = re.compile(r"[^\W\d_]+(?:[’\-][^\W\d_]+)*")


class Openings:
    def __init__(self, texts, names=""):
        self.low, self.up, self.log = Counter(), Counter(), []; self.names = {w.upper(): w for w in names.split()}
        for t in texts:
            for m in re.finditer(r"(?:(?<=[a-z] )|(?<=[a-z][,;] ))" + WORD.pattern, t):
                for w in {m[0], *re.split(r"[’\-]", m[0])}:
                    if w.islower(): self.low[w] += 1
                    elif w[:1].isupper() and w[1:].islower() or "-" in w and not w.isupper(): self.up[w.lower()] += 1

    def word(self, w):
        if w in self.names: return self.names[w]
        if w in ("I", "II", "III", "IV") or re.match(r"I’", w): return "I" + w[1:].lower() if w[1:2] == "’" else w
        low = w.lower(); base = re.sub(r"’s?$", "", low)
        if self.up[base] > self.low[base] and "-" not in base: return low[0].upper() + low[1:]
        if "-" in low and not self.low[low]: return "-".join(p[0].upper() + p[1:] if self.up[p] > self.low[p] else p for p in low.split("-"))
        return low

    def __call__(self, chars, least=2):
        """Lower the capitals chars begin with, if there are at least so many letters of them."""
        t = "".join(c for c, _ in chars); m = re.match(r"(?:[^\sa-zß-öø-ÿ]+(?:\s|$|(?=—)))+", t)
        if not m or len(re.findall(r"[^\W\d_]", m[0])) < least or not re.search(r"[^\W\d_]{2}", m[0]): return chars
        out, start, at = [], True, 0
        for w in WORD.finditer(m[0]):
            between = m[0][at:w.start()]; start = start or bool(re.search(r"[.?!]”?\s+[“‘]?$", between)) and m[0][:at].split()[-1] not in ("MR", "MRS", "DR", "M", "MME", "K"); s = self.word(w[0])
            out.append(between + (s[0].upper() + s[1:] if start else s)); start, at = False, w.end()
        new = "".join(out) + m[0][at:]; assert len(new) == m.end()
        self.log.append(new + t[m.end():m.end() + 30])
        return [(c, ms) for c, (_, ms) in zip(new, chars)] + chars[m.end():]
