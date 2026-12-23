"""What the importers share: text cleanup and undoing end-of-line hyphenation."""
import re
from collections import Counter
from pathlib import Path

LIGATURES = {"ﬁ": "fi", "ﬂ": "fl", "ﬀ": "ff", "ﬃ": "ffi", "ﬄ": "ffl", "\xa0": " "}


def near(a, b, tol): return abs(a - b) <= tol


def squash(chars):
    """Characters with marks -> [[text, "marks"], ...]"""
    runs = []
    for c, m in chars:
        if c == " " and runs and runs[-1][0].endswith(" "): continue
        k = " ".join(m)
        if runs and runs[-1][1] == k: runs[-1][0] += c
        else: runs.append([c, k])
    return runs


class Joiner:
    def learn(self, lines):
        """Note every word used, to tell a broken word from a hyphenated one."""
        self.vocab, self.hyphened = Counter(), Counter()
        for text in lines:
            body = re.sub(r"\S+-$", "", text)
            self.vocab.update(w.lower() for w in re.findall(r"[A-Za-z]+", body))
            self.hyphened.update(w.lower() for w in re.findall(r"[A-Za-z]+(?:-[A-Za-z]+)+", body))
        d = Path("/usr/share/dict/words")
        self.dict = set(d.read_text().lower().split()) if d.exists() else set()

    def join(self, chars, row):
        """Append a row to a paragraph, undoing end-of-line hyphenation."""
        a = re.search(r"([A-Za-z]+(?:-[A-Za-z]+)*)-$", "".join(c for c, _ in chars[-40:]))
        b = re.match(r"[A-Za-z]+", row.text)
        if a and b:
            x, y = a.group(1).lower(), b.group().lower()
            last = x.split("-")[-1]
            keep = b.group()[0].isupper() or len(last) == 1 or f"{x}-{y}" in self.hyphened or (
                last + y not in self.vocab and last + y not in self.dict and last in self.dict and y in self.dict and len(last) > 2 and len(y) > 2)
            return (chars if keep else chars[:-1]) + row.chars
        if chars and chars[-1][0] in "—–/": return chars + row.chars
        shared = tuple(k for k in chars[-1][1] if k in row.chars[0][1]) if chars else ()
        return chars + [(" ", shared)] + row.chars
