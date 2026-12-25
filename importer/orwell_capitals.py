"""Orwell's italics, which the plain-text editions typed in capitals: "you MUST", "the GEM and MAGNET", "MON DIEU"."""
import html, re
from collections import Counter

WORD = r"[A-ZÀ-Þ]+(?:[’\-.][A-ZÀ-Þ]+)*(?![\wà-ÿ])(?![’\-][A-Za-zà-ÿ])(?:’(?= [A-ZÀ-Þ]{2}))?"
RUN = re.compile(rf"(?<![\w’])(?=[A-ZÀ-Þ’]{{2,}}|[A-ZÀ-Þ]-[A-ZÀ-Þ]|I [A-ZÀ-Þ]{{2}}|A [A-ZÀ-Þ]{{2}}){WORD}(?:(?:, | & | ){WORD})*")
SMALL = {"a", "an", "and", "as", "at", "au", "but", "by", "de", "et", "for", "from", "in", "la", "le", "no", "of", "on", "or", "the", "to", "vs", "with", "en", "du", "un", "une"}

# Real capitals: initials, signs, slogans and headlines.
KEEP = set("""BBC USSR USA SS ARP GPU OGPU ILP RAF POUM IQ BC AD GB GHQ XY CO MP NB NW ABC ABCA SG TB UGT CNT PSUC FAI JCI GPO YMCA WC RSPCA BF CID LCC HM OBE BA FFCC NCO B-B B-O-A B-O-W II III IV VI VII VIII IX XI XII XIV XLIV CXXVII
BOOM BOOM-BRRRRR EEZE NIL SCENE""".split()) | {s.strip() for s in """
BIG BROTHER IS WATCHING YOU|WAR IS PEACE|FREEDOM IS SLAVERY|IGNORANCE IS STRENGTH|DOWN WITH BIG BROTHER|TWO AND TWO MAKE FIVE|GOD IS POWER|VICTORY GIN|VICTORY CIGARETTES|I LOVE YOU
KING ZOG’S WEDDING POSTPONED|FAMOUS SURGEON’S STATEMENT|ENGLAND DECLARES WAR ON GERMANY|GERMAN ULTIMATUM|FRANCE MOBILIZING|UPPER BINFIELD MODEL YACHT CLUB|FRESH DISCOVERIES|LEGS|BRITONS PREPARE
MANOR FARM|ANIMAL FARM|THE SEVEN COMMANDMENTS|FOUR LEGS GOOD, TWO LEGS BAD|FOUR LEGS GOOD|TWO LEGS BAD|REDS CRUCIFY NUNS|TROTSKYIST REVOLT|SPANISH TROTSKYISTS PLOT WITH FRANCO|PASSION DRAMA IN COUNTRY RECTORY
CREDIT EST MORT|LIBERTE|EGALITE|FRATERNITE|UNA RESOLUCION|NO HAY CABO COMO EL|MH ON""".replace("\n", "|").split("|")}

# Names of books, papers and people. Everything else in capitals was a word under stress, or a foreign one.
TITLES = """ACTION STORIES|ADAM AND EVE|ALDINE BOXING NOVELS|ALL QUIET ON THE WESTERN FRONT|LE FEU|A FAREWELL TO ARMS|DEATH OF A HERO|GOOD-BYE TO ALL THAT|MEMOIRS OF AN INFANTRY OFFICER|AMERICAN TRAGEDY|AN AMERICAN TRAGEDY
AN ARGUMENT TO PROVE THAT THE ABOLISHING OF CHRISTIANITY|ANIMAL FARM|ANNA KARENINA|ARRIVAL AND DEPARTURE|ARSÈNE LUPIN|ASSIGNMENT TO BERLIN|BARNABY RUDGE|BARRACK-ROOM BALLADS|BEAUTIFUL JOE|BLACK BEAUTY|BLACK SPRING|BLACKWOOD’S MAGAZINE
BLEAK HOUSE|BRAVE NEW WORLD|BURMESE DAYS|CANDIDATE FOR TRUTH|CATHOLIC HERALD|CAUCHEMAR EN URSS|CAUDLE’S CURTAIN LECTURES|CAVALRY QUARTERLY|CHU CHIN CHOW|CHURCH TIMES|CONNECTICUT YANKEE IN KING ARTHUR’S COURT|A CONNECTICUT YANKEE IN KING ARTHUR’S COURT
CORAL ISLAND|THE CORAL ISLAND|DAILY HERALD|DAILY MAIL|DAILY MIRROR|DAILY TELEGRAPH|DAILY WORKER|DARKNESS AT NOON|DAVID COPPERFIELD|DECLINE AND FALL|DETECTIVE WEEKLY|DR NIKOLA|ENCYCLOPAEDIA BRITANNICA|ENEMIES OF PROMISE|ENGLAND UNDER QUEEN ANNE
EVENING NEWS|EVENING STANDARD|EXCHANGE AND MART|FAMILY HERALD|FAMILY STAR|PEG’S PAPER|FIGHT STORIES|WESTERN SHORT STORIES|FINANCIAL TIMES|FINNEGAN’S WAKE|FOUL PLAY|HARD CASH|FRANK FAIRLEIGH|MR|FRENCH PHOTO RING|FRIEND LIBRARY|GANDHI AND STALIN
MODERN BOY|THE MODERN BOY|GILDED AGE|THE GILDED AGE|GOOD WIVES|GREAT EXPECTATIONS|GREYFRIARS HERALD|GUIDE TO THE NEW WORLD|GULLIVER’S TRAVELS|HARD TIMES|HELEN’S BABIES|HENRY IV|HOMAGE TO CATALONIA|HUCKLEBERRY FINN|IF WINTER COMES|IT IS NEVER TOO LATE TO MEND
JAIL JOURNEY|MR. JUSTICE RAFFLES|JUSTICE RAFFLES|KING LEAR|KING LEIR|KING SOLOMON’S MINES|LA CUCURACHA|LA DÉBÂCLE|LA MARSEILLAISE|LA VIE PARISIENNE|LE ROSSIGNOL|UNE MONTRE|LE ROUGE ET LE NOIR|LEAVES OF GRASS|LETTERS TO THE BOYS IN THE TRENCHES|LIFE ON THE MISSISSIPPI
LITTLE DORRIT|LITTLE MEN|LITTLE WOMEN|LIVES OF THE HOTCHA CHORUS GIRLS|LONDON MERCURY|MAN AND SUPERMAN|MANON LESCAUT|WUTHERING HEIGHTS|MARK TWAIN|MARTIN CHUZZLEWIT|MARTYRDOM OF MAN|THE MARTYRDOM OF MAN|MARXIST QUARTERLY|MATRIMONIAL TIMES|MAX AND THE WHITE PHAGOCYTES
MAX CARRADOS|MEIN KAMPF|MIDSUMMER NIGHT’S DREAM|A MIDSUMMER NIGHT’S DREAM|MIND IN CHAINS|THE MIND IN CHAINS|MISS CALLAGHAN COMES TO GRIEF|MODERN POETRY|MY MARK TWAIN|NEW ENGLISH REVIEW|NEW MASSES|NEW SIGNATURES|NEW STATESMAN|NEW YORKER|NEWS CHRONICLE|NEWS CHRONICLE’S
NEWS OF THE WORLD|NICHOLAS NICKLEBY|OLIVER TWIST|OUR MUTUAL FRIEND|NO ORCHIDS|NO ORCHIDS FOR MISS BLANDISH|ORLEY FARM|OTHER PEOPLE’S CHILDREN|OUTLINE OF HISTORY|THE OUTLINE OF HISTORY|OWN LIBRARY|OWN PAPER|PALESTINE AT THE CROSS ROADS|SCIENTIFIC DAIRY FARMING
A SHORT HISTORY OF EUROPEAN DEMOCRACY|PARADISE LOST|PARTISAN REVIEW|PASSAGE TO INDIA|A PASSAGE TO INDIA|PEACE NEWS|TWELFTH NIGHT|THE TEMPEST|TROILUS AND CRESSIDA|PETER PAN|PICCADILLY JIM|PICKWICK PAPERS|THE PICKWICK PAPERS|PICTURE POST|POETRY QUARTERLY|PORTRAIT OF THE ARTIST
PROFESSOR HAROLD LASKI|PROFESSOR LANCELOT HOGBEN|PSMITH IN THE CITY|PUT OUT MORE FLAGS|QUARTERLY REVIEW|A THIEF IN THE NIGHT|REBECCA OF SUNNYBROOK FARM|RETOUR DE L’URSS|REVOLT IN THE DESERT|RHODA FLEMING|RIDING DOWN FROM BANGOR|ROBINSON CRUSOE|ROUGHING IT|THE INNOCENTS AT HOME
RUTHLESS RHYMES FOR HEARTLESS HOMES|SATURDAY EVENING POST|SCOTTISH STUDENTS’ SONG BOOK|SCUM OF THE EARTH|SCUM|OF THE EARTH|SHABBY GENTEEL STORY|A SHABBY GENTEEL STORY|SHAKESPEARE AND THE DRAMA|SHAKESPEARE AND THE WORKING CLASSES|SHERLOCK HOLMES|VICE VERSA|SHROPSHIRE LAD|A SHROPSHIRE LAD
SIR THOMAS MORE|SNOOTY BARONET|SOCIALIST APPEAL|SOMETHING FRESH|SPANISH TESTAMENT|THE GLADIATORS|ST WINIFRED’S|STALKY & CO|STALKY|A SUBALTERN ON THE SOMME|SUBALTERN ON THE SOMME|SUMMER LIGHTNING|SUNDAY DISPATCH|SWEENY TODD|TALE OF A TUB|A TALE OF A TUB|TALE OF TWO CITIES|A TALE OF TWO CITIES
TALES OF ST AUSTIN’S|THE AUTOBIOGRAPHY OF A THIEF|THE CLOISTER AND THE HEARTH|THE COMBINED MAZE|THE COMING OF BILL|THE MAN WITH TWO LEFT FEET|THE COSSACKS|THE CRICKET ON THE HEARTH|THE DYNASTS|THE FAIRCHILD FAMILY|THE FIRST HUNDRED THOUSAND|THE FOUR JUST MEN|THE GOLD BAT|THE POTHUNTERS|THE GOOD GORILLA
THE HAMMER AND THE ANVIL|THE HEART OF A GOOF|THE HOUR-GLASS|THE HOUSE WITH THE GREEN SHUTTERS|THE INDISCRETIONS OF ARCHIE|THE IRON HEEL|THE LIGHT THAT FAILED|THE LION AND THE UNICORN|THE LITTLE NUGGET|THE MACHIAVELLIANS|THE MANAGERIAL REVOLUTION|THE MILL ON THE FLOSS|THE NINETEENTH CENTURY AND AFTER
THE OCTAVE OF CLAUDIUS|THE ORATOR|THE PEOPLE|THE PEOPLE OF CLOPTON|THE PLAYBOY OF THE WESTERN WORLD|THE ROAD TO WIGAN PIER|THE SCARLET PIMPERNEL|THE SERVILE STATE|THE SHAPE OF THINGS TO COME|THE SLEEPER AWAKES|THE SMALL HOUSE AT ALLINGTON|THE STORY OF SAN MICHELE|THE THEORY OF PERMANENT ADOLESCENCE|THE THREE CLERKS
THE TIMES|THE TOUR|THE TREASURE SEEKERS|THE WOUND AND THE BOW|THIS SIDE IDOLATRY|TIMON OF ATHENS|TOLD BY AN IDIOT|TOM BROWN’S SCHOOL-DAYS|TOM SAWYER|TRAVELS IN TARTARY|TRIAL OF A JUDGE|TRIBAL CUSTOMS IN PORTUGUESE EAST AFRICA|TROPIC OF CANCER|TROPIC OF CAPRICORN|OF HUMAN BONDAGE|UNCLE TOM’S CABIN
UNSER KAMPF|A HUNDRED MILLION ALLIES|VANITY FAIR|VERDANT GREEN|VOYAGE AU BOUT DE LA NUIT|VOYAGE AU BEUT DE LA NUIT|WALLS HAVE MOUTHS|WAR AND PEACE|WAR COMMENTARY|WE|WE, THE ACCUSED|A CANDIDATE FOR TRUTH|CYNTHIA|SANCTUARY|PINK ’UN|SCHOOLGIRLS’ OWN|SCHOOLGIRLS’ OWN LIBRARY|BOYS’ FRIEND LIBRARY|BOYS’ OWN PAPER|HOW TO LOVE|NAUGHTY NUDIES TRANSFERS|OF THE IMITATION OF CHRIST|QUENTIN DURWARD|UNION JACK|MINISTRY OF TRUTH|COMMUNIST INTERNATIONAL|WHAT KATY DID AT SCHOOL|WHERE THE RAINBOW ENDS|WILD ANIMALS I HAVE KNOWN|YOUNG MEN IN SPATS|ZAMYATIN’S WE|MEMOIRS OF SHERLOCK HOLMES|TOM JONES
DAILY MAIL|PETIT PARISIEN|LA CASE DE L’ONCLE TOM|GUIDE TO THE NEW WORLD|BLACKWOOD’S|GEM|MAGNET|MAGNET’S|WIZARD|HOTSPUR|CHAMPION|ROVER|SKIPPER|ORACLE|SECRETS|TRIUMPH|ADVENTURE|THRILLER|PUNCH|TATLER|BYSTANDER|ESQUIRE|LIFE|TIT-BITS|STAR|TABLET|TRIBUNE|FORWARD|HORIZON|POLEMIC|POLITICS|CRITERION|SPECTATOR
CAVALCADE|BOOSTER|MINUIT|GRINGOIRE|FREEDOM|MIKE|JOURNALIST|PSMITH|TARR|ULYSSES|DUBLINERS|DRACULA|CARMEN|SALAMMBÔ|FONTAMARA|WHITEJACKET|PENDENNIS|AEROPAGITICA|INTERGLOSSA|CHAPAIEV|RAFFLES|STINGAREE|PICKWICK|HAMLET|MACBETH|OTHELLO|LEAR|PERICLES|CYMBELINE|ECCLESIASTES|SEXTUMVIRATE|MISUNDERSTOOD|HUMANITE|MARSEILLAISE""".replace("\n", "|").split("|")
TITLES = set(TITLES)
NAMES = {"achilles’": "Achilles’", "pétain": "Pétain", "marshal": "Marshal", "soviet": "Soviet", "catholic": "Catholic", "church": "Church", "american": "American", "marxist": "Marxist", "tolstoy": "Tolstoy", "english": "English", "i": "I", "i’m": "I’m", "i’ve": "I’ve", "i’d": "I’d", "i’ll": "I’ll",
         "mr": "Mr", "mrs": "Mrs", "fascist": "Fascist", "l’allemagne": "l’Allemagne", "charleston": "Charleston", "dieu": "Dieu", "ingsoc": "Ingsoc", "comintern": "Comintern", "minipax": "Minipax", "minitrue": "Minitrue", "thinkpol": "Thinkpol", "tom": "Tom", "achilles": "Achilles", "junius": "Junius", "socrates": "Socrates", "epaminondas": "Epaminondas", "cato": "Cato", "caliban": "Caliban", "aristotle": "Aristotle", "brutus": "Brutus",
         "georgiana": "Georgiana", "gleichschaltung": "Gleichschaltung", "weltanschauung": "Weltanschauung", "kulturbolschevismus": "Kulturbolschevismus", "zeitgeist": "Zeitgeist", "herrenvolk": "Herrenvolk", "blifil-gordon": "Blifil-Gordon",
         **{w: w for w in "avenue us mon les nom marche vie belle ma mi la le de et des du en un une est que ah mais merde".split()}}
SAID = {"THE A VOCABULARY": "the A vocabulary", "THE B VOCABULARY": "the B vocabulary", "THE C VOCABULARY": "the C vocabulary", "BIG BROTHER IS UNGOOD": "Big Brother is ungood", "THE COMMUNIST INTERNATIONAL": "the Communist International",
        "SOME OF THE STORIES IN THE MAN WITH TWO LEFT FEET": "some of the stories in The Man with Two Left Feet"}
# Words that are names in one place and stressed in another are names only where the file says so.
STRESSED = {"FREEDOM": range(267, 268), "LIFE": range(263, 294), "POLITICS": range(284, 294), "WE": range(0), "MIKE": range(246, 301), "SCUM": range(263, 264), "THE PEOPLE": range(266, 294)}


def capital(w): return re.sub(r"[^\W\d_]", lambda m: m[0].upper(), w, count=1)

def titled(s):
    out = []
    for i, w in enumerate(s.lower().split(" ")):
        first = not i or out[-1][-1] in ":.–" or s.lower().split(" ")[i - 1].endswith((":", ";"))
        if re.fullmatch(r"[ivx]+[.,;:]?", w) and w != "i": w = w.upper()
        elif re.fullmatch(r"([a-z]\.)+", w): w = w.upper()
        elif first or w.strip("“‘(.") not in SMALL: w = re.sub(r"([\-–(“]|^)([^\W\d_])", lambda m: m[1] + m[2].upper(), w)
        out.append(w)
    return " ".join(out).replace("L’urss", "l’URSS").replace("Urss", "URSS").replace("L’onc", "l’Onc").replace("De L’", "de l’").replace("Mcg", "McG")


class Capitals:
    """What each word looks like in ordinary print, learned from the whole edition."""
    def __init__(self, z):
        self.low, self.up, self.log = Counter(), Counter(), []
        for n in range(15, 301):
            t = html.unescape(re.sub("<[^>]+>", "", z.read(f"Ops/{n:03}.html").decode()))
            for m in re.finditer(r"(?<=[a-z,;] )([A-Za-zÀ-ÿ]+)", t):
                w = m[1]
                if w[0].isupper() and w[1:].islower(): self.up[w.lower()] += 1
                elif w.islower(): self.low[w] += 1

    def word(self, w):
        lw = w.lower()
        if lw in NAMES: return NAMES[lw]
        if w in KEEP: return w
        base = re.split(r"[’\-]", lw)[0]
        return capital(lw) if self.up[base] > 2 * self.low[base] and self.up[base] > 1 else lw

    def fix(self, chars, n, keep=()):
        """The same characters, with each run in capitals set in italics instead."""
        text = "".join(c for c, _ in chars); out = list(chars)
        if not re.search(r"[a-zà-ÿ]", text): return out
        for m in RUN.finditer(text):
            run = m[0]; a = m.start()
            if text[a + len(run):].startswith("."): run = re.sub(r",? [A-Z](\.[A-Z])*$", "", run)              # someone's initials
            run = re.sub(r",? [IA]$", "", run)
            if run not in KEEP and (run.startswith("I ") or run.startswith("A ") and run not in TITLES and run[2:] in TITLES): a += 2; run = run[2:]
            b = a + len(run); before, after = text[:a], text[b:]
            if len(run) < 2 or run in KEEP or run.replace("-", "").strip() in KEEP: continue
            if n < 246 and not before.strip("‘ ") and re.match(r"’?:| \[", after): continue                          # who is speaking, in a script
            if n < 246 and not before and after.startswith(" —") and run.startswith(("DEAR", "MY DEAR")): new, look = titled(run), False
            else: new, look = self.words(run, n), run not in ("MR", "MRS")
            if re.search(r"(^|[.!?]’? ?|[.!?]” |: (?=[‘“]))[‘“(]*$", before) or re.fullmatch(r"\(?\w{1,3}[.)] ?", before): new = capital(new)
            if len(new) != len(run): raise ValueError(run)
            self.log.append((n, run, new, text[max(0, a - 25):b + 20]))
            for i, ch in enumerate(new): out[a + i] = (ch, tuple(dict.fromkeys((*out[a + i][1], *(("i",) if look else ())))))
        return out

    def words(self, run, n):
        def one(s):
            if s in TITLES and n in STRESSED.get(s, range(150, 301)): return titled(s)
            return " ".join(self.word(w) for w in s.split(" "))
        if run in SAID: return SAID[run]
        return one(run) if run in TITLES else ", ".join(one(s) for s in run.split(", "))
