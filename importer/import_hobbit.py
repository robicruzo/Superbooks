"""J. R. R. Tolkien's The Hobbit, from an EPUB made of a scan that nobody proofread.

The scan lost most italics, wrote every dash as a hyphen, broke some paragraphs in two and misread some hundred words. What could be
told from the text itself is mended here. The two notes open where their asterisks stand.
"""
import re, zipfile
from pathlib import Path
from import_dostoyevsky import text_of, trim
from import_ideas import bare, swap
from import_stories import Stories

# A word after a hyphen that shows the hyphen to be a dash, and the compounds that have one all the same.
AFTER = r"(?:a|again|alone|also|and|as|at|because|but|except|for|found|from|had|he|here|if|in|indeed|it|no|none|not|of|or|partly|perhaps|quite|so|some|than|that|the|then|there|they|this|though|to|too|unless|until|up|very|was|we|what|when|where|without|you|probably|only|even|especially|chiefly|changes|one|wrapped|behind)"
KEEP = r"\b(?:well|hide|shut|jack|jack-in|out|out-of|now|washing|up|to|good|in|ding|dong|cake-seed|no|look|some-time|made|unwashed)-$"
MISREAD = (  # what stands in the file, and what it should be
    ("troupe about it", "trouble about it"), ("to seen rude", "to seem rude"), ("had escape adventures", "had escaped adventures"), ("be-x)re they", "before they"), ("four after all, t was FIVE", "four after all, it was FIVE"), ("As soon a the door", "As soon as the door"),
    ("then he-as the host", "then he—as the host"), ("a boiling bawl", "a boiling bowl"), ("to roll !", "to roll!"), ("then be blushed", "then he blushed"), ("biased with light", "blazed with light"), ("dying -fall", "dying fall"), ("sprang Bp knocking", "sprang up knocking"),
    ("You ^an say", "You can say"), ("stuck oat his", "stuck out his"), ("with a red shad he", "with a red shade he"), ("simply lot to be", "simply not to be"), ("At may never return", "It may never return"), ("still lookishly determined", "still Tookishly determined"), ("coffee bad just", "coffee had just"),
    ("if it bad not", "if it had not"), ("I bad a great", "I had a great"), ("What do you mean?\" be said", "What do you mean?\" he said"), ("And this is bow Thorin", "And this is how Thorin"), ("too-far too often", "too far too often"), ("gold-en harp", "golden harp"), ("ding-dong-a-ling-' dang", "ding-dong-a-ling-dang"),
    ("explanation-\"", "explanation—\""), ("Be-sides", "Besides"), ("him-self", "himself"), ("Gol-firnbul", "Golfimbul"), ("grand-father", "grandfather"), ("a sip-in the", "a sip—in the"), ("up--probably", "up—probably"), ("cake-seed-cake", "cake—seed-cake"), ("ale-and coffee", "ale—and coffee"), ("cakes-and ale", "cakes—and ale"), ("gained-well, you", "gained—well, you"),
    ("Dale-the", "Dale—the"), ("it went-up the", "it went—up the"), ("at II a.m.", "at 11 a.m."), ("So be put on an", "So he put on an"), ("the mantel- piece", "the mantelpiece"), ("sup-pose", "suppose"), ("bet-ter", "better"), ("wait-ing", "waiting"), ("un-touched", "untouched"), ("burra- hobbits", "burrahobbits"), ("all over-again. Bill", "all over again, Bill"),
    ("argument beg all", "argument began all"), ("had the-chance", "had the chance"), ("whacked at then both", "whacked at them both"), ("mid- summer eve", "midsummer eve"), ("Hrnmm!", "Hmmm!"), ("never been them before", "never seen them before"), ("oak, and hire was", "oak, and there was"), ("they I seemed", "they seemed"), ("Gandalf s horse", "Gandalf's horse"),
    ("ha! ha.'", "ha! ha!"), ("a tight comer", "a tight corner"), ("turn that comer", "turn that corner"), ("in odd comers", "in odd corners"), ("remotest comers", "remotest corners"), ("in every comer", "in every corner"), ("H^ hurried", "He hurried"), ("the ores of the", "the orcs of the"),
    ("behind again}\"", "behind again!\""), ("don't!\" be heard", "don't!\" he heard"), ("they goon learned", "they soon learned"), ("five firtrees", "five fir-trees"), ("snapped- at", "snapped at"), ("Ya-harri-heyl", "Ya-harri-hey!"), ("That's what Bilbo Baggins hates-", "That's what Bilbo Baggins hates—"),
    ("Where was 1? O", "Where was I? O"), ("And so do 1.", "And so do I."), ("was not 9 friend", "was not a friend"), ("in woods, as 1. have", "in woods, as I have"), ("literally –1 have", "literally – I have"), ("after all – 1 am", "after all – I am"), ("wolf-ring m the", "wolf-ring in the"), ("behind them, arid dark", "behind them, and dark"),
    ("sleep,\" be said", "sleep,\" he said"), ("itself, he bad heard", "itself, he had heard"), ("sitting far of in", "sitting far off in"), ("West to East ;", "West to East;"), ("dragon's lair :", "dragon's lair:"), ("rattling-on it went", "rattling—on it went"), ("o' er shaken", "o'er shaken"), ("the-boxes", "the-boxes"),
    ("panting. put very", "panting. But very"), ("of it) be guessed", "of it) he guessed"), ("bar- gained", "bargained"), ("appeared to be a now dry", "appeared to be a now dry"), ("But be did not tell", "But he did not tell"), ("gates, but be could", "gates, but he could"), ("Perhaps that war part", "Perhaps that was part"),
    ("sure bow the", "sure how the"), ("impatiently. Gallon was", "impatiently. Galion was"), ("Splash plump !", "Splash plump!"), ("and his foreboding</span>", "and his foreboding.</span>"), ("of it all would be</span>", "of it all would be.</span>"), ("been a-bit too", "been a bit too"), ("to .trade and", "to trade and"), ("A great . bridge", "A great bridge"), ("just : above", "just above"),
    ("out- lined", "outlined"), ("further to. wards the", "further towards the"), ("shut-in bay", "shut-in bay"), ("and pushed-in vain", "and pushed in vain"), ("get them out : of", "get them out of"), ("steaming gate! ! !", "steaming gate!!!"), ("so that its vastaess", "so that its vastness"), ("knew what be was", "knew what he was"),
    ("direct-to some", "direct—to some"), ("looking-for them", "looking—for them"), ("where are hi kin", "where are his kin"), ("suspicion an wondered", "suspicion and wondered"), ("Smaug the. Tremendo", "Smaug the Tremendo"), ("I as chosen", "I was chosen"), ("might have teen more", "might have been more"), ("shall choose you own", "shall choose your own"),
    ("couple of hundreds years", "couple of hundred years"), ("broad and lair;", "broad and fair;"), ("\"Come found you, Smaug", "\"Confound you, Smaug"), ("shone before he feet", "shone before his feet"), ("did no dare", "did not dare"), ("stumbled for ward", "stumbled forward"), ("The did say", "They did say"), ("top of his thrill", "top of his shrill"),
    ("and the made a deal", "and they made a deal"), ("about the bring with", "about the brim with"), ("own kingdom-Dale is", "own kingdom—Dale is"), ("'Come hack unto", "'Come back unto"), ("that the joined armies", "that the joined armies"), ("As matter of fact he", "As a matter of fact he"), ("Is this ail the", "Is this all the"), ("time for make any", "time to make any"),
    ("Beorn were m spring", "Beorn were in spring"), ("They it was", "They it was"), ("light–footed", "light-footed"), ("dwarf- lad", "dwarf-lad"), ("in the free-top", "in the tree-top"), ("Grubb, and Bun-owes", "Grubb, and Burrowes"), ("tales . of new", "tales of new"), ("? That marks", "? That marks"), ("But ‘third time", "But 'third time"),
    ("Elrond –for now", "Elrond – for now"), ("ever wind rolled", "ever wind rolled"), ("now-a-days", "nowadays"), ('open-Bilbo was', 'open—Bilbo was'), ('Gandalf-jumped', 'Gandalf—jumped'), ('ago-, and', 'ago—, and'), ('manage it-, pinched', 'manage it—, pinched'), ('slipping-beginning', 'slipping—beginning'), ('have to-they', 'have to—they'), ('put out-but', 'put out—but'), ('carry-nuts', 'carry—nuts'),
    ('scrambled up-only', 'scrambled up—only'), ('waited-all', 'waited—all'), ('Still-all', 'Still—all'), ('came in-no', 'came in—no'), ('allowance-now', 'allowance—now'), ('In-the meanwhile', 'In the meanwhile'), ('undersized-burglar', 'undersized burglar'), ('and out-not', 'and out—not'),
    ('frightened of him-', 'frightened of him'), ('storks-forks', 'storks—forks'), ('a merry gathering!</span>', 'a merry gathering!</span>'), ('red on the Mountain, said', 'red on the Mountain," said'), ('for years and years. "Why?', 'for years and years." "Why?'), ('the hob bit and', 'the hobbit and'), ('Then they I brought', 'Then they brought'), ('lower I part', 'lower part'), ('lit the the hall', 'lit the hall'), ('can get ,away', 'can get away'), ('forest and \' rouse', 'forest and rouse'),
    ('Still, "here we', 'Still, here we'), ('all about it As', 'all about it. As'), ('Fili So they', 'Fili. So they'), ('way out It said', 'way out. It said'), ('main current Then', 'main current. Then'), ('Balin. the look-out', 'Balin, the look-out'), ('held on. leapt', 'held on, leapt'), ('on the march;.', 'on the march;'),
    ('any sort I of', 'any sort of'), ('rate, land that is', 'rate, and that is'), ('had break fast', 'had breakfast'), ('whether I want not', 'whether I want it or not'), ('letters, and begin to read', 'letters, and began to read'), ('the thirteen, dwarves', 'the thirteen dwarves'), ('A live without breath', 'Alive without breath'), ('down the hole I', 'down the hole!'), ('now sing all together?', 'now sing all together!'), ('treasure inside is hid,', 'treasure inside is hid.'), 
    ('Thorin Was stabbing', 'Thorin was stabbing'), ('your grandfather, Thorin, he said', 'your grandfather, Thorin," he said'))


class Hobbit(Stories):
    id, title, author, cover, edition = "tolkien-hobbit", "The Hobbit", "J. R. R. Tolkien", "tolk-gollum2.jpg", "First published in 1937"
    opens = "1. An Unexpected Party"; inset = staticmethod(lambda tag, k: False)
    mend = (*((a.replace("&", "&amp;"), b) for a, b in MISREAD if a != b),)

    def tidy(self, chars):
        """Dashes for hyphens, and curled quotation marks."""
        chars = [(c, tuple(m for m in ms if m != "b")) for c, ms in chars]
        chars = [x for i, x in enumerate(chars) if not (x[0] == "*" and i and chars[i - 1][0] == "*")]
        for a, b in ((r"(?<=to be) +at +(?=in)", " fat "), (r"goblets, +thought(?=,)", 'goblets," thought Bilbo'), (r'(?<=[-–—]")(?=said)', " ")): chars = swap(chars, a, b)
        chars = swap(chars, r"\. \.$", "."); chars = swap(chars, r"(?<=[a-z]{2})\.(?= [a-z])|(?<= a)\.(?= [a-z])|(?<=into)\.", ""); chars = swap(chars, r"(?<=[a-z]) +(?=[;:!?](?: |$))", "")
        t = text_of(chars)
        for m in reversed(list(re.finditer(rf"(?<=[a-zA-Z.,!?\"'])-(?={AFTER}\b)|(?<=\")-|-(?=\")|--| *[–—] *| - |(?<=\w)- | -(?=\w)", t))):
            before = t[:m.start()]
            if m[0] == "-" and re.search(KEEP, before + "-", re.I) and not (t[m.end():m.end() + 4] in ("and ",)): continue
            if m[0].strip() == "-" and re.search(r"(?:^|[ \"])(?:a|half|great|great-great|thank)$", before): continue
            chars[m.start():m.end()] = [("—", chars[m.start()][1])]
        t, out, inside = text_of(chars), [], False
        for i, (c, ms) in enumerate(chars):
            prev, after = t[i - 1:i], t[i + 1:i + 2]
            if c in "\"“”":
                opens = False if i == len(t) - 1 else True if i == 0 or t[:i] in ("'",) else not inside if prev in ("—", "'") or not prev.strip() and not after.strip() else (not prev.strip() or prev in "(—") and bool(after.strip())
                inside = opens; c = "“" if opens else "”"
            elif c in "'‘’":
                c = "‘" if (not prev.strip() or prev in "\"“(—") and after.strip() and not re.match(r"'(?:em|ell|ere|tis|twas|un|Tis|Twas|ave|e|im)\b", t[i:i + 6]) else "’"
            out.append((c, ms))
        out = swap(out, r"(?<=[.,!?—’…]) +(?=”(?: |$))", ""); out = swap(out, r"(?<=[“‘]) +", "")
        out = swap(swap(out, r"^‘“", "“"), r"^‘(?=How came)", "“")
        return swap(out, r"\. \. \.", "…")

    def page(self, i): return self.read(next(n for n in self.z.namelist() if n.endswith(f"HOBBIT_split_{i:03}.htm")))

    def build(self):
        last = self.page(20)
        for p in [p for p in last if any(i.startswith("_ftn") and not i.startswith("_ftnref") for i in p["ids"])]:
            last.remove(p); self.note([i for i in p["ids"]], "*", [trim(bare(p["c"][next(k for k, (c, _) in enumerate(p["c"]) if c not in "* "):]))])
        self.alone("Foreword"); self.body(self.page(1))
        for i in range(2, 21):
            ps = self.join(last if i == 20 else self.page(i)); ps = [p for p in ps if p["k"] not in ("chapternumber", "chapternumber1")]
            name = " ".join(text_of(p["c"]) for p in ps if p["k"].startswith("chaptername"))
            self.chapter(f"{i - 1}. {name}"); self.section(name); self.body([p for p in ps if not p["k"].startswith("chaptername")])

    def read(self, name):
        """An empty paragraph is a break here."""
        t = self.z.read(name).decode(); real = self.z.read
        t = re.sub(r"(<p [^>]*>)(?:\s|&nbsp;|&#160;|</?span[^>]*>)*+</p>", r"\1<br/></p>", t)
        self.z.read = lambda n: t.encode()
        try: return super().read(name)
        finally: self.z.read = real

    def join(self, ps):
        """A paragraph that the scan broke in two begins its second half in the middle of a sentence."""
        out = []
        for p in ps:
            t = text_of(p["c"])
            if p["k"].startswith("poetry") or p["tag"] == "gap" or not out or out[-1]["tag"] == "gap" or not out[-1]["k"].startswith("mso") or not (t[0].islower() or t[0] not in "\"“‘'" and text_of(out[-1]["c"]).count('"') % 2): out.append(p)
            else: out[-1]["c"] += [(" ", ()), *p["c"]]; out[-1]["ids"] += p["ids"]
        return out

    def body(self, ps):
        stanza, gap = [], False
        for p in [*ps, None]:
            verse = p and p["k"].startswith("poetry")
            if stanza and not verse: self.put("p", stanza, verse=1, **{"in": 1}); stanza = []
            if p is None: return
            if p["tag"] == "gap": gap = True; continue
            if verse: stanza += ([("\n", ())] if stanza else []) + p["c"]
            else: self.para({**p, "in": p["k"] == "msonormal3"}, gap)
            gap = False


def find(path):
    if Path(path).suffix.lower() != ".epub": return None
    with zipfile.ZipFile(path) as z: return Hobbit if any(n.endswith("HOBBIT_split_020.htm") for n in z.namelist()) else None
