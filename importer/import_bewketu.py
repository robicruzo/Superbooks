"""ከአሜን ባሻገር, essays by Bewketu Seyoum, from an EPUB made with Mistral's OCR.

The scan isn't at hand, so its misread words are left as they are. What can be told from the text alone is put right:
slivers of the facing page, notes that landed in the middle of a sentence, songs whose lines became paragraphs, and lists run together.
"""
import re, zipfile
from pathlib import Path
import pymupdf
from import_dostoyevsky import text_of, trim
from import_novels import Novel, Reader, plain

NOTE = lambda key: f'<a href="notes.xhtml#{key}">*</a>'
# Notes from the foot of a page, in the middle of what they interrupt: chapter, the note, and whether the sentence goes on after it.
STRANDED = ((6, "ገብረሥላሴ፣ ታሪክ ዘመን ዘዳማዊ ምኒልክ (ገጽ 138)", 1), (8, "ታሪክ ዘመን፣ (ገጽ 43)", 1), (19, "Géographie, (Page 8)", 0), (19, "Cesar in Abyssinia (Page 62)", 1))
# Songs and poems: chapter, how the first line begins, and how many lines there are.
SONGS = ((4, "“አዲስ አበባ ላይ፤", 2), (6, "“እኔስ አልበላም", 3), (7, "ነይ ነይ በዳመና", 4), (7, "“አገሬ ቆላ", 2), (8, "“አጥንቱን", 12), (8, "“አመ ሠላሳ", 2), (8, "“ይታወሳል", 2), (8, "“የሚሰጡት", 2),
         (9, "“ወዝወዝው", 2), (10, "‘አመጣለሁ", 2), (10, "“አቴጌ ጣይቱ", 2), (11, "“አልተተከለም", 2), (12, "“…የባህታ", 4), (12, "“ሁላችሁም", 2), (12, "“… ከኤውሮፖች", 4), (12, "“ዘወትር", 3), (12, "“አስተርጓሚ", 7),
         (13, "“ቤቴ", 5), (14, "“ወግጅልኝ", 2), (14, "“ወለተ", 5), (14, "“የኢትዮጵያ ልጅ", 8), (14, "“ከሀበሻ ወዲህ", 3), (15, "“ዱብ ዱብ", 2), (15, "“ትመጣለሽ", 2), (18, "አባትህ ለገዛ", 2))
BY = {"(የፍታሒ ንጉሤ)", "(ቅኝት የፍቃድ ገንዳ)", "(አዝማሬት ጣዷቴ)", "(ጸጋዬ ወይን ገብረመድህን (ናስተማስለኪ))", "(Umberto Eco, Inventing The Enemy)"}
CAPTIONS = ("እንጦጦ ለጎበና", "የራስ ጎበና ልጅ እና", "በማስገበር ዘመቻው ወቅት ከተገኙት", "ብላታ ገብረአግዚአብሔር", "ብላታ ሀሳብ")
HEADS = ("ህብተጊወርጊስ ጳጉግዴ", "አፈንጉሥ ነቢቡ መስቀሉ (", "ጸሐፊ ትእዛዝ ገብረሥላሴ (በአናት", "ባልቻ ሳር (")      # one of these four was a heading, the others paragraphs


class Beyond(Novel):
    id, title, author, cover, folder = "bewketu-amen", "ከአሜን ባሻገር", "በዕውቀቱ ሥዩም", "EPUB/media/file15.jpg", "Amharic"
    edition = "First published in 2015 (2008 ዓ.ም.)"
    first = 2      # reading starts at the introduction

    def clean(self, t, n):
        """The markup as the reader expects it, with what the OCR misplaced put back."""
        def sub(a, b, times=1, flags=re.S):
            nonlocal t
            t, k = re.subn(a, b, t, flags=flags)
            if times is not None and k != times: self.problems.append((n, k, a[:60]))
        t = t[t.index("<body"):]; t, _, notes = t.partition('<section id="footnotes"')
        for key, body in re.findall(r'<aside[^>]*id="(fn\d+)">(.*?)</aside>', notes, re.S): self.feet_of[f"{n}-{key}"] = re.sub("<[^>]+>", "", body).strip()
        sub(r'<a href="#(fn\d+)"[^>]*>\d+</a>', lambda m: NOTE(f"{n}-{m[1]}"), None)
        def foot(key, text): self.feet_of[f"{n}-{key}"] = text; return NOTE(f"{n}-{key}")
        if n == 8:
            for k in "56":
                sub(rf'<p><span class="math inline"><sup>{k}</sup></span>(.*?\(Page \d+\))\s*(.*?)</p>\n', lambda m: foot(f"in{k}", m[1]) and (f"<p>{m[2]}</p>\n" if m[2] else ""))
                sub(rf'<span class="math inline"><sup>{k}</sup></span>', NOTE(f"8-in{k}"))
        if n == 16: sub(r"</p>\s*<p>56(Passing .*? no 2) ", lambda m: foot("in1", m[1]) + " ")
        if n == 20:
            sub(r"</p>\s*<p>73(Narrative \(page 165\)) ", lambda m: foot("in1", m[1]) and " "); sub(r"”73 ይላል", f"”{NOTE('20-in1')} ይላል")
            sub(r"</p>\s*<p>“(Une expedition … J\.Gaston Vanderheym \(Page 93\)) ", lambda m: foot("in2", m[1]) + "</p>\n<p>")
        # Slivers of the facing page: runs of lines with a syllable or two on each.
        sub(r'<div class="line-block">((?:[^<\s]{1,5}(?: ነገር| በዘ)?(?:<br />\n)?)+)</div>\n?', "", {11: 1, 16: 5, 18: 3, 19: 1}.get(n, 0))
        for c, text, on in STRANDED:
            if c == n: sub(rf"</p>\s*<p>(?:20\d\d )?({re.escape(text)})(?:</p>\s*<p>| )?", lambda m: foot(f"at{text[:4]}", m[1]) + (" " if on else "</p>\n<p>"))
        for a, b, c in ((8, "ስናየው", "ነው።"), (16, "በጨዋታ ላይ", "ሕይወት"), (18, "ደልክ", "የቀሰሙ"), (19, "ይታወቅ", "ነበር።"), (20, "ገብረሥላሴ", "(የየፍቃዱ")):
            if a == n: sub(rf"({b}(?:<a [^>]*>\*</a>)*)</p>\s*<p>(?={re.escape(c)})", r"\1 ")
        # Asterisks between two parts became bullets in bullets; numbered lists lost all but their first number.
        sub(r'<p style="text-align:center">\s*<ul>.*?</ul></li>\s*</ul>', "<hr />", None)
        sub(r"<ul>\s*<li>11 (.*?)</li>\s*</ul>", r"<p>-11 \1</p>", int(n == 9))
        sub(r"<ol[^>]*>\s*<li>(.*?)</li>\s*</ol>", lambda m: "".join(f'<p class="item">{x}</p>' for x in re.split(r" (?=\d\. )", "1. " + m[1])), None)
        for c, start, lines in SONGS:
            if c == n: sub(rf"<p>(?={start})" + r"((?:(?!</p>).)*)</p>" + r"\s*<p>((?:(?!</p>).)*)</p>" * (lines - 1), lambda m: '<p class="poem">' + "<br />".join(m.groups()) + "</p>", None if start.startswith("ነይ") else 1)
        sub(r"<div class=\"line-block\">(.*?)</div>", lambda m: ("<p>" + m[1].replace("<br />", "") if re.search("‘ሰው<|ጥቂቶችን<|ይዘህለት<", m[1]) else '<p class="poem">' + m[1]) + "</p>", None)
        sub(r"<h2>(ህብተጊወርጊስ[^<]*)</h2>", r"<p>\1</p>", int(n == 19)); sub(r"<p>ሦስት፥</p>", "<h2>ሦስት፥</h2>", int(n == 11))
        t = re.sub(r"<br />\s*", "<br />", t)
        t = re.sub(r" +(?=[።፣፤፥፡])", "", t); return re.sub(r"(?<=[።፣፤])(?=[ሀ-ፚ“‘(])", " ", t)

    def picture(self, src, name, caption=""):
        """The photos were scanned a little askew, which left white slivers along their edges."""
        super().picture(src, name, caption)
        file = self.out / "fig" / f"{name}.png"; pix = pymupdf.Pixmap(str(file)); x, y = round(pix.width * .03), round(pix.height * .03)
        cut = pymupdf.Pixmap(pix.colorspace, pymupdf.IRect(x, y, pix.width - x, pix.height - y)); cut.copy(pix, cut.irect); cut.save(file)
        b = next(b for b in reversed(self.chapters[-1]["sections"][-1]["blocks"]) if b["t"] == "fig"); b["w"], b["h"] = round(b["w"] * .94), round(b["h"] * .94)

    def build(self):
        self.feet_of = {}
        for n in range(1, 23):
            r = Reader(); r.feed(self.clean(self.z.read(f"EPUB/text/ch{n:03}.xhtml").decode(), n).replace("<hr />", '<p class="break">*</p>')); r.close()
            ps = [{**p, "c": trim(p["c"])} if "c" in p else p for p in r.out]; ps = [p for p in ps if p.get("c") or p["tag"] == "img"]
            count = 0
            for p in ps:      # numbered afresh in each essay, in the order they're called
                for _, ms in p.get("c", ()):
                    for m in ms:
                        if m[0] == "@" and m[1:] not in self.notes: count += 1; self.note([m[1:]], str(count), [plain(self.feet_of[m[1:]])])
            for p in ps: p["c"] = [(self.notes[m[0][1:]]["mark"], ms) if ch == "*" and (m := [m for m in ms if m[0] == "@"]) else (ch, ms) for ch, ms in p["c"]] if "c" in p else None
            head = text_of(ps[0]["c"]); self.chapter(head)
            if n < 3: self.section(head, extra=1)
            elif ps[1]["tag"] != "h2" and ps[1]["k"] != "secnum" and text_of(ps[1]["c"] or []) not in ("1", "2"): self.section(head)
            self.essay(ps[1:])
        self.problems += [("note not used", k) for k in self.feet_of if k not in self.notes]

    def essay(self, ps):
        gap, i = {}, 0
        while i < len(ps):
            p, i = ps[i], i + 1
            if p["tag"] == "img":
                caption = text_of(ps[i]["c"]) if i < len(ps) and ps[i]["c"] else ""; caption = caption if caption.startswith(CAPTIONS) else ""
                name = Path(p["src"]).stem; self.picture("EPUB/media/" + Path(p["src"]).name, name, caption); i += bool(caption); continue
            t = text_of(p["c"])
            if p["k"] == "break": gap = {"gap": 1}; continue
            if p["tag"] == "h2" or re.fullmatch(r"[12]", t): self.section(t.rstrip("፥፡")); continue
            if t.startswith(HEADS): self.put("h2", p["c"])
            elif t in BY: self.put("attrib", p["c"])
            elif p["k"] == "poem": self.put("p", p["c"], verse=1, **{"in": 1})
            elif p["k"] == "item": self.put("p", p["c"], **{"in": 1})
            else: self.put("p", p["c"], **gap)
            gap = {}


def find(path):
    if Path(path).suffix.lower() != ".epub": return False
    try: return "<dc:title id=\"epub-title-1\">ከአሜን ባሻገር<" in zipfile.ZipFile(path).read("EPUB/content.opf").decode()
    except Exception: return False
