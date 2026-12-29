"""Five of Oxford's Very Short Introductions: Ritchie Robertson's Kafka and Jonathan Culler's Literary Theory, which are PDFs with their
own text, and Roger Scruton's Kant, David Miller's Political Philosophy and Steve Bruce's Sociology, which are EPUBs.
"""
import re, zipfile
from pathlib import Path
import pymupdf
from common import squash
from import_dostoyevsky import text_of, trim
from import_elements import Flow
from import_ideas import swap
from import_novels import plain
from import_words import Marked

SERIES, FOLDER = "A Very Short Introduction", "Very Short Introductions"


class Short(Flow):
    """The two PDFs. Their lines end where the next word had no room, so a line with room to spare ends a paragraph, or a line of verse."""
    HYPHENS = {"weary-wide", "inner-worldly"}; folder = FOLDER; quoted = right = None; pictures = {}

    def join(self, chars, row):
        end = text_of(chars[-30:]); m = re.search(r"(?<![\w-])([A-Za-z]+)-$", end); n = re.match(r"\w+", row.text)
        return chars + row.chars if m and (m[1].lower() in ("self", "half", "two", "well", "non", "world") or n and f"{m[1]}-{n[0]}" in self.HYPHENS) else super().join(chars, row)

    def rows(self, page):
        return [r for r in super().rows(page) if not r.blank and r.y < 478 and "intentionally left blank" not in r.text]

    def spare(self, prev, r, right): word = len(r.text.split(" ")[0]) + 1; return prev.x1 + word * (prev.x1 - prev.x0) / max(len(prev.text), 1) * .9 < right

    def flush(self, new=False):
        """What stood in the way of a paragraph follows it, and the quotation it leads to."""
        b = self.end()
        while self.held and not (new and b and b.get("r") and "".join(x[0] for x in b["r"]).endswith(":")): self.held.pop(0)()

    def wait(self, f): self.held.append(f) if self.now else f()

    def draw(self, n):
        if n not in self.pictures: return
        box, caption = self.pictures[n]
        def put():
            self.shot(n, tuple(pymupdf.Rect(box) * self.doc[n].rotation_matrix), f"p{n}", caption, photo=True)
            if caption[0] != "A": self.put("cap", plain(caption))
        self.wait(put)

    def build(self):
        self.now, self.called, self.held, self.back = None, set(), [], False; heading = prev = None
        for n in range(self.begin, self.last):
            if n not in self.pages or n in self.skip: continue
            rows = self.pages[n]; self.draw(n); box = None; prev = self.tail if getattr(self, "tail", None) else None; top = True
            for r in rows:
                kind = self.kind(r, n)
                if kind == "caption": continue
                if kind == "foot":
                    ps = self.notes["star"]["ps"]; ps[0] = self.join(ps[0], r) if ps[0] else trim(r.chars[1:]); continue
                if kind[:3] == "box":
                    self.boxed(r, kind, n); continue
                gap = 0 if top else r.y - prev.y; t = r.text
                if kind in ("chapter", "title", "head", "sub"):
                    if heading and heading[0] == kind and heading[1] is prev: heading[2](t)
                    elif kind == "chapter": self.flush(); self.number = t
                    elif kind == "title":
                        self.flush(); m = re.search(r"\d+", self.number); back = not m and (n > self.main); t = f"{m[0]}. {t}" if m else f"Appendix: {t}" if self.number else t; self.number = ""; self.back = back and not t.startswith("Appendix")
                        self.chapter(t, "Back matter" if back else "The book" if m else None); self.section(t, **({} if m else {"extra": 1})); c = self.chapters[-1]
                        def more(x, c=c): c["title"] = c["sections"][0]["title"] = f"{c['title']} {x}"
                    elif kind == "head":
                        self.flush(); self.section(t)
                        def more(x, s=self.here()): s["title"] += " " + x
                    else:
                        self.flush(); b = self.put("h2", plain(t))
                        def more(x, b=b): b["r"] = squash(plain("".join(q[0] for q in b["r"]) + " " + x))
                    if kind != "chapter": heading = [kind, r, more]
                elif kind == "by":
                    if self.now and self.now.get("source"): self.add(r)
                    else: self.end(); Flow.new(self, r); self.now["source"] = 1
                else:
                    step, right = (self.step, self.right) if kind == "text" else (self.small, self.narrow); quote = kind == "quote"
                    same = self.now and bool(self.now["more"].get("in")) == quote; m = re.match(r"(\d+\.|•)\s+", t)
                    if self.now and self.now["more"].get("mk") and kind != "by" and not m and gap < step * 1.5 and not (top and r.x0 < self.left(n) + 3 and self.spare(prev, r, right) and re.search(r"[.?!]’?$", prev.text)): self.add(r)
                    elif m and kind == "text" and (gap > step * 1.4 or not self.now or self.now["more"].get("mk")): self.flush(); self.new(r, mk=m[1]); self.now["c"] = trim(self.now["c"][m.end():])
                    elif same and not self.now["more"].get("mk") and gap < step * 1.4 and not (top and prev and self.spare(prev, r, right) and re.search(r"[.?!:]’?\)?$", prev.text) and not quote) and not (self.back and r.x0 < self.left(n) + 3 and self.hanging(n, r)):
                        verse = quote and self.verse and self.spare(prev, r, right)
                        if verse: self.now["more"]["verse"] = 1
                        self.add(r, line=verse)
                    else:
                        self.flush(new=True); self.new(r, **({"in": 1} if quote else {"hang": 1} if self.back and self.hanging(n, r) else {}))
                prev = self.tail = r; top = False
        self.flush()

    tail, skip, number, verse = None, (), "", True
    def hanging(self, n, r): return False

    def end(self):
        if self.now and self.now.pop("source", 0): b = self.put("attrib", [(" " if c == "\n" else c, m) for c, m in self.now["c"]]); self.now = None; return b
        return super().end()


class Kafka(Short):
    id, title, author, folder = "robertson-kafka", f"Kafka: {SERIES}", "Ritchie Robertson", "Franz Kafka"
    edition = "Very Short Introductions 115. Oxford University Press, 2004"; opens = "1. Life and myth"
    begin, last, main, step, small, right, narrow, skip = 8, 142, 135, 12, 12, 287, 273, (9, 10)
    pictures = {13: ((38, 81, 284, 439), "1. Kafka at the age of four."), 17: ((38, 37, 284, 301), "2. Kafka’s father, Hermann Kafka."), 20: ((58, 83, 292, 443), "3. Kafka as a university student with one of his college flames, Hansi Szokoll, who was a waitress, c. 1906–8."),
                22: ((38, 81, 284, 434), "4. Kafka’s mother, Julie Kafka."), 25: ((38, 81, 284, 430), "5. Milena Jesenská."), 29: ((38, 81, 284, 434), "6. Kafka and Felice Bauer, 1917."), 32: ((56, 58, 290, 468), "7. The Old Town Square in Prague."),
                60: ((38, 37, 284, 351), "8. Kafka and Ernst Weiss on the beach at Marielyst, Denmark, in 1914."), 89: ((38, 81, 284, 429), "9. Kafka, 1923 or 1924."), 108: ((38, 73, 284, 451), "10. Dora Diamant."), 110: ((38, 37, 284, 294), "11. Kafka and his sister Ottla, 1914.")}

    def left(self, n): return 36
    def hanging(self, n, r): return r.x0 < 40 and (n == 136 and "Italic" in r.font or n == 137 and 200 < r.y < 300)
    verse = False

    def kind(self, r, n):
        f = r.font
        if "MillerText-Bold" in f: return "caption" if r.size == 7.5 else "box-title" if r.size > 10 else "box-by" if r.size < 7.5 else "box"
        if r.size > 15: return "chapter" if r.text.startswith("Chapter") else "title"
        if "OUPArgo" in f: return "head" if r.size > 10 else "sub"
        return "text" if r.size != 7.5 else "by" if r.x0 > 57 else "quote"

    def boxed(self, r, kind, n):
        """A passage set apart, with a title of its own."""
        c = [(ch, tuple(m for m in ms if m != "b")) for ch, ms in r.chars]; r.chars = c
        if kind == "box-title": self.passage = {"title": r.text, "ps": [], "by": [], "row": None}; self.wait(lambda p=self.passage: self.show(p)); return
        p = self.passage; last = p["row"]; p["row"] = r
        if kind == "box-by": p["by"] = self.join(p["by"], r) if p["by"] else c
        elif p["ps"] and (r.y < last.y and not (re.search(r"[.?!]$", last.text) and self.spare(last, r, 274)) or 0 < r.y - last.y < 15): p["ps"][-1] = self.join(p["ps"][-1], r)
        else: p["ps"].append(c)

    def show(self, p):
        self.put("h3", plain(p["title"]))
        for c in p["ps"]: self.put("p", c, **{"in": 1})
        if p["by"]: self.put("attrib", p["by"])


class Theory(Short):
    id, title, author = "culler-literary", f"Literary Theory: {SERIES}", "Jonathan Culler"
    edition = "Very Short Introductions. Oxford University Press, 1997"; opens = "1. What is theory?"
    begin, last, main, step, small, right, narrow, skip = 4, 152, 127, 13, 13, 289, 275, (6, 7)
    pictures = {22: ((43, 277, 296, 455), "‘You’re a terrorist? Thank God. I understood Meg to say you were a theorist.’"), 33: ((37, 172, 297, 464), "‘He read for two straight hours without any training’."), 59: ((37, 73, 292, 348), "‘I’m sorry sir, but Dostoyevsky is not considered summer reading.’"),
                109: ((37, 190, 314, 463), "‘The one on the left is cute.’"), 119: ((37, 36, 289, 221), "‘We don’t believe in pressuring the children. When the time is right, they’ll choose the appropriate gender.’"), 134: ((43, 77, 302, 427), "A cartoon: Ed Flanders, deconstruction worker, at his desk in front of his bookshelves.")}

    def left(self, n): return 37 if n % 2 else 43

    def rows(self, page):
        """Where a word in bold or italics ends, the space after it may be lost."""
        rows = super().rows(page)
        for r in rows:
            if re.search(self.GLUED, r.text): r.chars = [x for i, c in enumerate(r.chars) for x in ([(" ", ()), c] if i in {m.start() for m in re.finditer(self.GLUED, r.text)} else [c])]; r.text = text_of(r.chars)
        return rows
    GLUED = r"(?<=structuralism)(?=(?:and|is|also)\b)|(?<=deconstruction)(?=(?:and|that)\b)|(?<=opposition)(?=to\b)|(?<=new)(?=historicism)|(?<=colonial)(?=theory)|(?<=cultural)(?=materialism)"

    def build(self):
        self.note(["star"], "*", [[]]); super().build()

    def calls(self, chars): return [(c, ("@star",)) if c == "*" else (c, m) for c, m in chars]

    def kind(self, r, n):
        f = r.font
        if r.size > 15: return "chapter" if re.match("Chapter|Appendix:", r.text) else "title"
        if "Light" in f: return "head" if r.size > 10 else "sub"
        if "Medium" in f: return "caption"
        if "Bold" in f: return "head" if n < 140 else "sub"
        return "foot" if r.size < 6.8 else "quote" if r.size == 7 else "text"


class Scruton(Marked):
    id, title, author, cover, folder = "scruton-kant", f"Kant: {SERIES}", "Roger Scruton", "cover.jpeg", FOLDER
    edition = "Very Short Introductions. Oxford University Press, revised edition, 2001"; opens = "1. Life, works, and character"

    def source(self, name):
        t = super().source(name); t = re.sub(r"(<td[^>]*>)\s*<p[^>]*>(.*?)</p>\s*(?=</td>)", r"\1\2", t, flags=re.S); t = re.sub(r'(<blockquote[^>]*>)\s*(?=<p)', "", t)
        return re.sub(r'(<p class="calibre_">(?:(?!</p>|<img).)*</p>)(.*?)(<p class="calibre_">\s*<img[^>]*>\s*</p>)', r"\3\1", t, flags=re.S)       # a caption is printed before its picture

    def build(self):
        for i in (4, 5, 8, *range(9, 18)):
            ps = self.read(f"index_split_{i:03}.html"); h = re.split(r"\s*\n\s*", text_of(next(p["c"] for p in ps if p["tag"] == "h2")), maxsplit=1); number = 9 <= i < 17; title = f"{h[0].split()[-1]}. {h[1]}" if number else h[0]; title = title.replace("\n", " ")
            self.chapter(title, "The book" if number else "Back matter" if i == 17 else None); self.section(title, **({} if number else {"extra": 1})); self.body(p for p in ps if p["tag"] != "h2")

    def block(self, p):
        k = p["k"]; c = p.get("c")
        if p["tag"] == "img": self.picture(p["src"], Path(p["src"]).stem, None, 900); self.fig = self.here()["blocks"][-1]
        elif p["tag"] == "h3": self.section(text_of(c))
        elif k == "calibre_": self.fig["alt"] = text_of(c)[:160]; self.put("cap", c)
        elif k == "calibre_11": self.lines(c, "attrib")
        elif k == "calibre_14": self.words(p, **{"in": 1})
        else: self.words(p)


class Bruce(Marked):
    id, title, author, cover, folder = "bruce-sociology", f"Sociology: {SERIES}", "Steve Bruce", "cover.jpeg", FOLDER
    edition = "Very Short Introductions. Oxford University Press, 1999"; opens = "Preface"
    APART = {w.replace("|", ""): w.replace("|", "-") for w in "natural|selection far|reaching well|beaten nineteenth|century public|relations working|class social|security middle|management like|situated social|history white|collar middle|class".split()} | {"notjust": "not just", "theirjust": "their just"}
    JOINED = r"\b(?:" + "|".join(APART) + r")\b"
    TITLES = ["The Status of Sociology", "Social Constructions", "Causes and Consequences", "The Modern World", "The Impostors"]

    def source(self, name): return re.sub(r"(</?)h1\b", r"\1h2", self.z.read(name).decode()).replace("<h6", "<h3").replace("</h6>", "</h3>")

    def tidy(self, chars):
        """The scan's quotation marks, dashes and figures, as they are printed."""
        c = swap([(" " if ch == "\n" else ch, m) for ch, m in chars], " {2,}", " "); f = lambda a, b: swap(c, a, b)
        c = f(r"(?<=\d)[oO](?=[\doOs.,;:)\- ]|$)", "0"); c = f(r"(?<=\d)[oO](?=[\doOs.,;:)\- ]|$)", "0"); c = f(r"\b(?<=1[89]\d0)6\b", "s"); c = f(r"\bigoo\b", "1900"); c = f(r" - | -- ", " – "); c = f(r"(?<=\d)-(?=\d)", "–")
        c = f(r"\b1[g9]g0\b|\biggo\b|\b1ggo\b", "1990"); c = f(r"\b[i1][g9](?=\d\d)", "19"); c = f(r"\bi(?=8\d\d)", "1"); c = f(r"(?<=Erving,)(?=The)", " "); c = f(r"(?<=[a-z]{2}\.)(?=They )", " "); c = f(r" \.(?=salary)", " ")
        c = f(self.JOINED, lambda m: self.APART[m[0]]); c = f("`", "‘"); c = f(r"(?<![\w.,?!)\]’])'(?=\w)", "‘"); c = f("'", "’"); c = f(r'(?<![\w.,?!)])"(?=\w)', "“"); return f('"', "”")

    def build(self):
        for i, title in ((5, "Preface"), (6, "Acknowledgements"), *((8 + 2 * k, t) for k, t in enumerate(self.TITLES)), (17, "Further Reading")):
            ps = self.read(f"book_split_{i:03}.html"); number = title in self.TITLES; back = i == 17; title = f"{self.TITLES.index(title) + 1}. {title}" if number else title
            self.chapter(title, "The book" if number else "Back matter" if back else None); self.section(title, **({} if number else {"extra": 1})); self.body(p for p in ps if p["tag"] != "h2")

    def block(self, p):
        c = p.get("c")
        if p["tag"] == "img":
            cap = self.here()["blocks"].pop(); pix = pymupdf.open("svg", self.z.read(p["src"]))[0].get_pixmap(dpi=220); pix.save(self.out / "fig" / "merton.png"); alt = "".join(r[0] for r in cap["r"])
            self.put("fig", src="merton.png", w=560, h=round(560 * pix.height / pix.width), alt=alt, ex=False); self.put("cap", plain(alt))
        elif p["tag"] == "h3": self.section(text_of(c))
        else: self.words(p)


class Miller(Marked):
    """The running heads, which stand on their side in the margin, are broken into bold pieces among the lines; page numbers end a page's text."""
    id, title, author, cover, folder = "miller-political", f"Political Philosophy: {SERIES}", "David Miller", "cover.jpg", FOLDER
    edition = "Very Short Introductions. Oxford University Press, 2003"; opens = "1. Why do we need political philosophy?"
    TITLES = ["Why do we need political philosophy?", "Political authority", "Democracy", "Freedom and the limits of government", "Justice", "Feminism and multiculturalism", "Nations, states, and global justice"]
    QUOTED = ("Without fear every", "Because each seeks", "In such condition,", "The people of England deceive", "There is no reason that all human", "I deny that anyone knows")
    APART = {w.replace("|", ""): w.replace("|", "-") for w in "long|established low|status off|putting present|day self|determination self|esteem".split()}
    CAPTIONS = """The virtuous ruler from <i>The Allegory of Good and Bad Government</i> by Ambrogio Lorenzetti.|Plato and Socrates, frontispiece by Matthew Paris (<i>d</i>. 1259) for <i>The Prognostics of Socrates the King</i>.|Thomas Hobbes, defender of political authority.|How anarchists see political authority: Russian cartoon, 1900.
The Goddess of Democracy facing a portrait of Mao in Tiananmen Square, Beijing.|One way to invigorate democracy: politicians beware!|Jean-Jacques Rousseau, philosopher of democracy.|A controversial view of liberty, 1950.|Isaiah Berlin, the most widely read philosopher of liberty in the 20th century.|John Stuart Mill, utilitarian, feminist, and defender of liberty.
Justice from <i>The Allegory of Good and Bad Government</i> by Ambrogio Lorenzetti.|John Rawls, author of the hugely influential <i>A Theory of Justice</i>.|The price of women’s liberation: the suffragette Emmeline Pankhurst arrested outside Buckingham Palace, 1914.|Muslims burn <i>The Satanic Verses</i> in Bradford, UK, 1989.
Multicultural harmony: the Notting Hill Carnival, 1980.|Canadians rally for national unity against Quebec separatism, Montreal, 1995.|Resisting globalization, US-style: Latvia, 1996.|Universal human rights: actors Julie Christie and Cy Grant marking UN Human Rights Day.""".replace("\n", "|").split("|")

    def pieces(self):
        """What stands between two breaks: ("p", text), ("img", name) or ("h", number)."""
        page = 1
        for i in (2, 3, 4):
            t = self.z.read(f"index_split_{i}.html").decode(); t = t[t.find("<body"):]; t = re.sub(r"\s+", " ", t)
            t = re.sub(r"<h1[^>]*>(?:<b[^>]*>)?\s*Chapter (\d).*?</h1>", r"\n#1\1\n" if i == 4 else r"\n#\1\n", t); t = re.sub(r"<h1[^>]*>.*?</h1>", "\n#9\n", t); t = re.split(r"\bIndex</p>", t)[0]; t = re.sub(r'<img[^>]*src="([^"]*)"[^>]*>', r"\n@\1\n", t)
            if i == 3: t = re.sub(r"(<p[^>]*>)\s*Further reading\s*</p>", "\n#9\n", t)
            for x in re.split(r"\n|</p>|<p[^>]*>|</?div[^>]*>|</?body[^>]*>|</html>", t):
                bold = re.findall(r"<b [^>]*>(.*?)</b>", x); whole = bool(bold) and not re.sub(r"<b [^>]*>.*?</b>|<[^>]+>|\s", "", x)
                kept = re.sub(r"<b [^>]*>.*?</b>", " ", x); kept = re.sub(r"</?(?!i\b)\w[^>]*>|</?(?:b|a|span)\b[^>]*>", "", kept); kept = re.sub(r"<i [^>]*>", "<i>", kept); kept = re.sub(r" +", " ", kept).strip()
                if x[:1] == "#": yield "h", x[1:].strip(); continue
                if x[:1] == "@": yield "img", x[1:]; continue
                for k in range(page, page + 4):         # a page's number, which may skip pages with only a picture
                    if m := re.search(rf"(?:^|(?<=\s)){k}$", kept):
                        kept = kept[:m.start()].strip(); page = k + 1; self.numbers.append(k); kept += "\x00"; break
                if whole and bold: yield "b", re.sub(r"<[^>]+>", "", " ".join(bold)).strip()
                if kept: yield "p", kept

    def source(self, name): return self.made

    def build(self):
        self.numbers, out, last = [], [], None; ended = lambda t: re.search(r"[.?!:]['’”)]*(?:</i>)?[’)]*\s*$", t)
        for kind, x in self.pieces():
            if kind == "h" and int(x) > 9: out.append(["h3", f"Chapter {x[1]}"]); last = None; continue
            if kind == "h": out.append(["h", x]); last = None; continue
            if kind == "img": out.append(["img", x]); continue
            if kind == "b": continue
            x = x.replace("\x00", "").strip()
            if not x: continue
            if last and (not ended(last[1]) or x[0].islower()): last[1] += ("" if re.search(r"\w-$", last[1]) else " ") + x
            else: last = ["p", x]; out.append(last)
        self.gap = False; images = 0; waiting = []
        def flush():
            for k, f in waiting: self.picture(f, f"f{k}", None, 900); b = self.here()["blocks"][-1]; b["w"], b["h"] = round(b["w"] * 1.62), round(b["h"] * 1.62); cap = self.letters(f"{k}. {self.CAPTIONS[k - 1]}"); b["alt"] = text_of(cap)[:160]; self.put("cap", cap)
            waiting.clear()
        self.chapter("Preface", None); self.section("Preface", extra=1); t = self.z.read("index_split_1.html").decode(); t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)); i = t.index("I wanted this book to make"); self.put("p", self.letters(t[i:t.index("nal manuscript.", i) + 15]))
        for x in out:
            if x[0] == "h":
                flush(); k = int(x[1]); title = "Further reading" if k == 9 else f"{k}. {self.TITLES[k - 1]}"
                self.chapter(title, "Back matter" if k == 9 else "The book"); self.section(title, **({"extra": 1} if k == 9 else {}))
            elif x[0] == "img": images += 1; waiting.append((images, x[1]))
            elif x[0] == "h3": self.put("h2", plain(x[1]))
            else: self.put("p", self.letters(x[1]), **({"in": 1} if x[1].startswith(self.QUOTED) else {})); flush()
        flush()

    def letters(self, t):
        t = re.sub(r"\b(?:" + "|".join(self.APART) + r")\b", lambda m: self.APART[m[0]], t.replace("ﬁ", "fi").replace("ﬂ", "fl"))
        self.made = f"<body><p>{t}</p>"; return super().read("")[0]["c"]


def find(path):
    p = Path(path); kind = p.suffix.lower()
    try:
        if kind == ".pdf":
            d = pymupdf.open(path); t = " ".join(d[i].get_text() for i in range(min(8, len(d)))); return next((b for a, k, b in (("Robertson", "Kafka", Kafka), ("Culler", "Literary Theory", Theory)) if a in t and k in t and "Very Short Introduction" in t and 145 <= len(d) <= 175), None)
        if kind != ".epub": return None
        z = zipfile.ZipFile(path); opf = " ".join(z.read(n).decode() for n in z.namelist() if n.endswith(".opf"))
    except Exception: return None
    return next((b for a, b in (("Scruton", Scruton), ("Steve Bruce", Bruce), ("olitical philosophy. A Very Short", Miller)) if a in opf and "Very Short Introduction" in opf), None)
