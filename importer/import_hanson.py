"""Herbert M. and Della Hanson's For God and Emperor, from the Internet Archive's scan.

Vision reads the pages (scan.py). The scan's own text is worse at letters, but it has the long dashes and the quotation marks, so a word
that both read alike is taken from there. The photographs, bound together in the middle of a chapter, are gathered at the end.
"""
import re
from pathlib import Path
import pymupdf
from import_dostoyevsky import text_of
from import_novels import plain
from import_scans import Scan

ONE, TWO = "Part I. In the Service of God, as told by Herbert M. Hanson", "Part II. In the Service of the Emperor, as told by Della Hanson"
# page of the PDF where each chapter opens
OPEN = {14: "So This Is Africa", 24: "A Promising Beginning", 35: "What About the Country?", 59: "War Clouds Loom", 69: "Terror in the Streets", 81: "Your Days Are Numbered", 93: "A Time to Weep and a Time to Laugh", 101: "A New Day",
    108: "Then the Train Whistled", 120: "The Unexpected Happens", 129: "Luck or Providence?", 138: "Called to the Palace", 144: "The Empress and Princess Tsahai", 151: "State Dinners and Receptions", 161: "An Imperial Wedding",
    169: "The Death of the Princess", 175: "The Guest of a King", 181: "“Lady, Your Leg Must Be Amputated”", 190: "The Celebration of Christmas", 199: "The Imperial Family at Home", 207: "Farewell to the Palace"}
JACKET = """Supervising the lavish Palace of an Emperor is a rare experience for missionaries; but this position was accepted by Della Hanson after she had spent years as a teacher in Ethiopia. The Hansons also had a hundred thrilling experiences during the Italo-Ethiopian War. They saw God’s providential guidance in crisis after crisis.
How an American woman takes charge of a Palace, directs the planning of royal receptions and banquets, and meets countless delicate situations with a refreshing sense of humor is narrated in fascinating detail.
Here is mission adventure for God and for the country they served, in thrilling form that only the Hansons can write.
Sixteen pages of photographs by the authors."""
# Each photograph: page, its place there in hundredths, and what is printed beside it.
PHOTOS = [
    (36, (0, 0, 100, 44), "The railroad running between Djibouti and Addis Ababa was a narrow-gauge line, with coaches for three classes of accommodations. We traveled first class."),
    (36, (0, 59.5, 100, 100), "Market days in the cities of Ethiopia are gala affairs. At the market place one finds animals, hides, coffee, bracelets, and countless other items for sale."),
    (37, (0, 0, 100, 91), "Empress Itege Menen has contributed much to the welfare of her people. She established girls’ schools, handicraft schools, orphanages, and civic societies."),
    (38, (0, 0, 100, 92.5), "Emperor Haile Selassie came to the throne of Ethiopia in 1930. He has developed the government, sponsored education, and encouraged the economy of the nation."),
    (39, (0, 0, 65, 65.5), "On the primitive roads and trails, we had many difficult moments."),
    (39, (0, 66.5, 100, 100), "New highways in Ethiopia, with their modern bridges, are a great asset."),
    (40, (0, 0, 100, 41), "We arrived at the campus of our school at Addis Alem, located forty miles west of Addis Ababa. Here we organized the class work and taught the eager boys."),
    (40, (0, 58, 100, 100), "Visiting the villages in the interior of Ethiopia, we saw the people building homes of poles and thatch. Smoke from fires helps warm the huts on cold days."),
    (41, (0, 0, 100, 43), "In the interior one finds primitive people with simple, handmade clothes and much jewelry, which consists of amulets and charms to protect from evil."),
    (41, (0, 58, 100, 100), "Young people from the villages of Ethiopia receive a practical education, and Christian ideals change their views and habits, as they train for service."),
    (42, (0, 0, 100, 44.5), "Students at the Akaki Mission School have vocational classes. Here is a group of advanced students weaving an intricate pattern in a large rug."),
    (42, (0, 57, 100, 100), "In order that the young people may go back home and live independently, they are taught to prepare the yarn, spin it, and weave it."),
    (43, (0, 0, 100, 39.5), "The student body and teachers at the Akaki Mission."),
    (43, (0, 40.5, 58, 100), "Della Hanson and a friend stand beside a hill built by termites."),
    (44, (0, 0, 100, 45), "Ever-advancing standards of education produce such classes of nurses as these graduates of the Empress Zauditu Memorial Hospital, in Addis Ababa."),
    (44, (0, 57.5, 100, 100), "H.I.H. The Crown Prince of Ethiopia presents a diploma to a nurse graduating at the Empress Zauditu Memorial Hospital. Dr. Merlin Anderson is in charge."),
    (45, (0, 0, 100, 42), "Emperor Haile Selassie and Della Hanson stand on the steps of the Imperial Palace with two of the Emperor’s dogs, who were usually with him."),
    (45, (0, 53, 100, 100), "The staff of Palace servants, dressed in colorful velvet costumes of green and red, with gold braid and brass buttons. The servants were a well-trained group."),
    (46, (0, 0, 100, 42), "From the second floor of the Imperial Palace one looks out upon stately, well-kept gardens with fountains and pools. The mountains loom above Addis Ababa."),
    (46, (0, 63, 100, 100), "The Imperial Palace in Addis Ababa is a spacious edifice, with ballrooms, conference rooms, offices, dining halls, and household quarters for the Imperial family."),
    (47, (0, 0, 39.3, 32.5), "Della Hanson with the Emperor on a vacation trip."),
    (47, (40.3, 0, 100, 32.5), "The Emperor entertains the American minister and his wife."),
    (47, (0, 34, 100, 68), "The Parliament Building of Ethiopia."),
    (47, (39.5, 69.5, 100, 100), "Prime Minister Bitwodded Makonnen and his wife."),
    (48, (0, 0, 100, 53.5), "The daughter of the Crown Prince and the bridegroom leave the Old Palace following their wedding reception."),
    (48, (0, 58.5, 62, 100), "Their Majesties, the Emperor and Empress, pose for a picture while visiting the Empress Zauditu Memorial Hospital, at Addis Ababa."),
    (49, (0, 0, 100, 42.5), "H.I.H. Princess Ruth Desta in the Imperial Palace gardens."),
    (49, (0, 60.5, 100, 100), "Della Hanson lunches with friends by a lake near Bishofto."),
    (50, (0, 0, 100, 38), "A Coptic church in one of the cities in the interior of Ethiopia."),
    (50, (0, 54, 100, 100), "The Cathedral of the Trinity, a Coptic church in Addis Ababa."),
    (51, (9, 0, 89, 40.5), "An official invitation to a royal reception at the Imperial Palace."),
    (51, (9, 53, 89, 90.5), "The official passport for Della Hanson to enter the Imperial Palace.")]


class Hanson(Scan):
    id, title, author = "hanson-emperor", "For God and Emperor", "Herbert M. and Della Hanson"
    edition = "Pacific Press Publishing Association, 1958"; opens = "So This Is Africa"; KEEP = "scan-hanson"; TOP = 30; WIDE = 200; TALL = 99; DASHES = True
    LINK = None
    SAID = {(21, "Litj"): "Litj", (55, "F."): "F."}            # right as Vision read it, though no word
    # What both readings have wrong, as the page has it.
    FIXES = {"wistrully": "wistfully", "her scart and": "her scarf and", "dithcult": "difficult", "coming!”How": "coming!” How", "Mare-shah": "Mareshah", "bound-aries": "boundaries", "vacation-ing": "vacationing", "reintorced": "reinforced",
        "Menelik II, Haile Selassie": "Menelik II, ruled prior to Emperor Haile Selassie", "gone, they carcass": "gone, they returned to the carcass", "Asha Tafari": "Asba Tafari", "‘Kickawaisaii": "‘Kickawaisa.’”", "scheduled fights": "scheduled flights", "doc-for": "doctor",
        "family hoarded": "family boarded", "tourteen": "fourteen", "a visifor": "a visitor", "Tenaghne Worg": "Tenaghne Worq", "“What in -- has": "“What in — has", "cloth cloth": "cloth", "“Call -—,”": "“Call — —,”", "Alem,” ‚” he": "Alem,” he", "your ‚salary": "your salary",
        "my head, wouldn’t": "my head, “I wouldn’t", "my ạẠạồ I replied": "my salvation,” I replied", "health,”he": "health,” he", "do,”he": "do,” he", "called?” ears after": "called?” Years after", "this?” ” “What": "this?” “What", "chair, and it a boy": "chair, and if a boy", "the shun.": "the shum.",
        "how he ‘had come": "how he had come", "follows: :": "follows:", "‘I’m afraid": "“I’m afraid", "“No,”I": "“No,” I", "By APRIL": "By April", "On WEDNESDAY": "On Wednesday", "“where did you take": "“Where did you take", "saying, “Why should we bury our enemies?”": "saying, ‘Why should we bury our enemies?’", "Modammedanism": "Mohammedanism", "22: 1.": "22:1."}

    # Titles and words set in italics, some of which are too short or too upright to tell.
    SLANTED = ["For God and Emperor", "Antiquities of the Jews", "Romance of the Portuguese in Abyssinia", "The Desire of Ages", "The World Almanac", "Teff", "Gid jellum", "wott", "enjera", "Jon Hoi", "Mazaja", "shum"]

    def polish(self, chars):
        out = super().polish(chars); t = text_of(out)
        for s in self.SLANTED:
            for m in re.finditer(rf"\b{s}\b", t): out[m.start():m.end()] = [(c, tuple(dict.fromkeys(("i", *k)))) for c, k in out[m.start():m.end()]]
        return out

    def settle(self, n, page, w, ups, last):
        super().settle(n, page, w, ups, last); letters = lambda s: re.sub(r"[^A-Za-z\d]", "", s)
        if any(k == n and w.said.startswith(s) for k, s in self.SAID): return
        old = re.sub("[‘’]", "'", re.sub("[“”]", '"', self.beside(page, w)[1])); fine = not re.search(r"[^\w.,;:?!()\"'—-]|[^\x00-\x7f—]", old)
        # Vision takes a closing quotation mark for letters now and then: "himẠỊi".
        if fine and letters(old) and (re.search(r"[^\x00-\x7f‘’“”—–]|%", w.said) or not self.word(w.t) and self.word(old) and not last or letters(old) == letters(w.t)[:-1] and w.t.endswith("i")): w.t = old
        # W, A and y lean by themselves, so a word with one is judged by its neighbors.
        w.it = 9 < w.slant < 18 and not re.fullmatch(r"\W*(we|way|A|As|At|by|my|I|We|away|new|now|away|were|are|The)\W*", w.t)
        if letters(old) and letters(old) == letters(w.t) and fine: w.t = old

    def repair(self, n, rows):
        """Without the running head, a chapter's title, the page number under its first page, the printer's mark under every sixteenth, and the library's stamps."""
        top = max((r.y for r in rows if n in OPEN and r.y < 270 and not re.search("[a-z]", r.text)), default=0)
        def head(r): s = re.sub("[^A-Za-z]", "", r.text); return r.y < 66 and sum(c.isupper() for c in s) >= .55 * len(s)
        out = [r for r in rows if not (r.y <= top or head(r) or r.y > 540 or re.fullmatch(r"\W*[\dIlJ]{1,3}\W*", r.text) and r.y > 505 or re.search(r"G\. ?A\. ?E", r.text) and r.y > 520)]
        self.cut += [(n, r.text) for r in rows if r not in out]
        left = min((r.x0 for r in out if sum(abs(r.x0 - o.x0) < 3 for o in out) > 1), default=0)
        for r in out: r.left = left
        return out

    cut = []; leads = []; odd = []; letter = False; sign = ""

    def prose(self, n, rows, fresh=False):
        prev = None; foot = False
        for i, r in enumerate(rows):
            gap = r.y - prev.y if prev else 12
            if n == 67 and r.text.startswith("*"): self.end(); self.new(r, fn=1); foot = True; prev = r; continue
            if foot: self.add(r); prev = r; continue
            if "HANSON:" in r.text: self.letter = True; self.end(); self.put("p", plain("Dear Mrs. Hanson:"), **{"in": 1}); prev = r; continue
            if self.letter and r.dx > 100:
                if self.sign: self.sign += "\n" + r.text
                else: self.end(); self.sign = r.text
                prev = r; continue
            if self.sign: self.put("attrib", plain(self.sign)); self.sign = ""; self.letter = False
            if gap > 17 or r.dx > 20 and not (fresh and i == 0) or -90 < r.dx < -3: self.odd.append((n, round(r.y), round(r.dx), round(gap), r.text[:60]))
            if fresh and i == 0:
                self.new(r); c = self.now[1]; t = text_of(c); m = re.match(r"\W*[A-Z]+(?: [A-Z]+\b)*(?= )", t); self.leads.append((n, t))
                if m: self.now[1] = [((ch if k == 0 or ch == "I" and t[k - 1:k] == " " and t[k + 1:k + 2] == " " else ch.lower()), s) for k, (ch, s) in enumerate(c[:m.end()])] + c[m.end():]
            elif r.dx > 7 or not self.now: self.new(r, **({"in": 1} if self.letter else {}))
            else: self.add(r)
            prev = r

    def front(self):
        """The cloth cover has a small gold lion and no words. Draw it again in the same maroon and gold, with the lion large and the title and names above and below."""
        import numpy as np
        maroon, gold, W, H = (66, 28, 38), (196, 146, 52), 400, 600; page = self.doc[0]; r = page.rect
        pix = page.get_pixmap(dpi=900, clip=pymupdf.Rect(r.width * .545, r.height * .7, r.width * .855, r.height * .857)); a = np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.w, pix.n).astype(float)
        # The color says roughly where the gold is, without the pale dots of the weave; how bright the red is there says where its lines run.
        def smooth(v, k): return np.apply_along_axis(lambda x: np.convolve(np.pad(x, k, mode="edge"), np.ones(2 * k + 1) / (2 * k + 1), "valid"), 0, v)
        def soft(v, *ks):
            for k in ks: v = smooth(smooth(v, k).T, k).T
            return v
        near, bright = soft(a[..., 0] - a[..., 2], 5, 5), soft(a[..., 0], 2, 2, 2)
        mask = soft((np.clip((bright - 118) / 24 + .5, 0, 1) * np.clip((near - 38) / 12 + .5, 0, 1)), 3, 3, 2)
        # Specks of the weave have no thick part; what hangs together with a thick part stays.
        keep, some = soft(mask, 6, 6) > .5, mask > .2
        for _ in range(60):
            grown = keep.copy(); grown[1:] |= keep[:-1]; grown[:-1] |= keep[1:]; grown[:, 1:] |= keep[:, :-1]; grown[:, :-1] |= keep[:, 1:]; keep = grown & some
        mask = mask * keep
        mask = (np.clip((mask - .5) * 4 + .5, 0, 1) * 255).astype(np.uint8); ys, xs = np.where(mask > 128); mask = np.ascontiguousarray(mask[ys.min():ys.max() + 1, xs.min():xs.max() + 1]); h, w = mask.shape
        lion = pymupdf.Pixmap(pymupdf.Pixmap(pymupdf.csRGB, w, h, bytes(gold) * (w * h), False), pymupdf.Pixmap(pymupdf.csGRAY, w, h, mask.tobytes(), False))
        out = pymupdf.open().new_page(width=W, height=H); tint = lambda c: tuple(v / 255 for v in c); out.draw_rect(out.rect, fill=tint(maroon), color=None)
        font = pymupdf.Font(fontfile="/System/Library/Fonts/Supplemental/Baskerville.ttc"); ink = pymupdf.TextWriter(out.rect, color=tint(gold))
        def line(s, y, size, gap):
            x = (W - sum(font.text_length(c, size) + gap for c in s) + gap) / 2
            for c in s: ink.append((x, y), c, font, size); x += font.text_length(c, size) + gap
        line("FOR GOD", 98, 62, 4); line("AND", 142, 30, 6); line("EMPEROR", 206, 62, 4)
        line("HERBERT M. HANSON", 536, 21, 2.6); line("DELLA HANSON", 564, 21, 2.6)
        wide = 288; tall = wide * h / w; top = 356 - tall / 2; out.insert_image(pymupdf.Rect((W - wide) / 2, top, (W + wide) / 2, top + tall), pixmap=lion); ink.write_text(out)
        return out.get_pixmap(dpi=216).tobytes("png")

    def build(self):
        self.alone("From the Jacket")
        for t in JACKET.split("\n"): self.put("p", plain(t))
        self.alone("Preface")
        self.prose(8, [r for r in self.rows(8) if r.y > 100], True)
        rows = self.rows(9); k = next(i for i, r in enumerate(rows) if "HALL" in r.text.upper() and r.dx > 100)
        self.prose(9, rows[:k]); self.end(); self.put("attrib", plain("Horace A. Hall, M.D.\nCorona Del Mar, California. April 15, 1958"))
        for n in range(14, 218):
            if 36 <= n < 52 or n in (136, 137): continue            # the photographs, and Part II's title
            rows = self.rows(n)
            if n in OPEN:
                self.end(); self.alone(OPEN[n], part=ONE if n < 136 else TWO, extra=0); self.chapters[-1]["label"] = f"Chapter {list(OPEN).index(n) + 1}"
            self.prose(n, rows, n in OPEN)
        self.end(); self.put("attrib", plain(self.sign))
        self.alone("Photographs", part="Back matter")
        for k, (n, box, said) in enumerate(PHOTOS, 1): self.photo(n, box, f"photo-{k:02}", said)

    def photo(self, n, box, name, said):
        page = self.doc[n].rect; w, h = page.width / 100, page.height / 100; clip = pymupdf.Rect(box[0] * w, box[1] * h, box[2] * w, box[3] * h)
        pix = self.doc[n].get_pixmap(dpi=250, clip=clip, colorspace=pymupdf.csGRAY); pix.save(self.out / "fig" / f"{name}.png")
        wide = min(400, 420 * clip.width / clip.height)
        self.put("fig", src=f"{name}.png", w=round(wide), h=round(wide * clip.height / clip.width), alt=said, ex=False, photo=1); self.put("cap", plain(said))


def find(path):
    if Path(path).suffix.lower() != ".pdf": return None
    try: return Hanson if "forgodemperor0000hans" in (pymupdf.open(path).metadata.get("keywords") or "") else None
    except Exception: return None
