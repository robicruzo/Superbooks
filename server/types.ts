/** The shape of book.json, and of everything the reader saves. */
/** Marks are style names, plus "term:<key>" for a definition, "to:<section>" or "to:<section>/<block>" for a link,
 *  "go:<book>/<section>" for one to another book, "file:<name>" for a file kept with the book, and "math:<place>" for a formula. */
export type Run = [text: string, marks: string];

interface Base { id: string; page: number }
export interface TextBlock extends Base {
  t: "p" | "h2" | "h3" | "attrib" | "cap"; r: Run[];
  mk?: string; mb?: 1; in?: number; check?: 1; exm?: 1;
  /** ln: a further line of the item above. fn: footnote. st: starred, so the key answers it. ref: numbered, but not a question. */
  ln?: 1; fn?: 1; st?: 1; ref?: 1;
  /** verse: line breaks are kept. mid: a centered ornament. gap: a break in the story comes before it. */
  verse?: 1; mid?: 1; gap?: 1;
  /** An equation or short statement on a line of its own; with "mid", centered. */
  eq?: 1;
  /** Lines after the first are indented, as in a bibliography. */
  hang?: 1;
}
/** d: how many assumptions each line of a proof falls under. */
export interface TableBlock extends Base { t: "table"; rows: Run[][][]; exm?: 1; d?: number[] }
/** hd: how many rows at the top are headings. lay: how each column is set, "lcr". */
export interface TableBlock { hd?: number; lay?: string }
/** Code, or with "out", what it printed. Its marks color it: "k-fu" is a function. */
export interface CodeBlock extends Base { t: "code"; r: Run[]; lang: string; out?: 1; /** The file it belongs in. */ name?: string; /** A warning, such as that it doesn't compile. */ note?: string }
/** Text set at exact places, in printer's points: tables and glossed examples, where position carries meaning. */
export interface PlateLine { x: number; y: number; w: number; r: Run[]; z?: number; turn?: "up" | "down" }
export interface PlateBlock extends Base {
  t: "plate"; w: number; h: number; lines: PlateLine[]; ex?: 1;
  /** eq: equations, centered on the page. fit: a table with room to breathe. Both shrink a little on a phone. */
  eq?: 1; fit?: 1;
  rules?: [x0: number, y0: number, x1: number, y1: number, kind: "" | "dot" | "{" | "}" | "(" | ")" | "_"][];
  shades?: [x0: number, y0: number, x1: number, y1: number, level: number][];
}
export interface FigBlock extends Base { t: "fig"; src: string; w: number; h: number; alt: string; ex: boolean; /** Not to be inverted in dark mode. */ photo?: 1; /** Centered, like the equations around it. */ eq?: 1; /** A picture of a whole slide: which one. With "shut", it waits until it's asked for. */ slide?: number; shut?: 1 }
/** "math" is a definition or theorem, "case" a worked example. "proof" and "solution" stay covered until the reader asks for them. */
export interface BoxBlock extends Base {
  t: "box"; kind: "point" | "tip" | "note" | "exercise" | "math" | "case" | "proof" | "solution" | "skills"; title: string; /** Where a problem is from: "Quiz". */ from?: string; ex?: string; blocks: Block[];
  /** For "skills", which the reader rates from 0 to 5: each one's name and chapters. */
  skills?: { id: string; name: string; ch: string }[];
  /** Answers here need logic symbols. */
  sym?: 1;
}
export type Block = TextBlock | TableBlock | CodeBlock | PlateBlock | FigBlock | BoxBlock;

export interface Section {
  /** The first heading, when it's on the same page as the chapter's opening. */
  with?: string;
  id: string; title: string; page: number; blocks: Block[]; sub?: 1;
  /** An index: not something to complete. */
  extra?: 1;
  /** Terms to study as flashcards: keys of the book's `terms`. */
  cards?: string[];
  /** The heading the flashcards follow, when they don't open the section. */
  cardsAt?: string;
}
export interface Chapter {
  id: string; label: string; title: string; part: string | null;
  /** Who wrote it, when chapters have different authors. */
  by?: string;
  epigraph: { q: Run[]; by: Run[] }[] | null; sections: Section[];
  /** The slides it was made from: the file, the slides that were taken, and those that were left out. */
  deck?: { file: string; sha: string; keys: string[]; left: string[] };
}
export interface Book {
  id: string; title: string; author: string; edition: string; pageOffset: number;
  chapters: Chapter[]; answers: Record<string, Block[]>; answersIntro: Run[];
  /** Offer "right" and "missed" under revealed answers. */
  marking?: true;
  /** Link "section 4.3" instead of "p. 43". */
  sectionRefs?: true;
  /** For looking things up: no exercises, and no tracking of what's complete. */
  reference?: true;
  /** Every cross-reference is already marked "to:", so none are looked for in the text. */
  linked?: true;
  /** Definitions. The mark "term:<key>" on a run opens one; "word" beside it means every word has one, so they aren't underlined.
      more: the words of a phrase, one to a line. */
  terms?: Record<string, { term: string; def: Run[]; more?: Run[] }>;
  /** Exercises are translations, and the book gives its own. */
  translations?: true;
  /** Link "Figure 3.6", "Table 5.1" and "Chapter 4". */
  links?: true;
  /** Offer a graph pad under each question, and marking where the book has no answer. */
  graphs?: true;
  /** Formulas, as MathML and as they were typed. The mark "math:<place>" shows one, on a run that holds the text it shows. */
  math?: { m: string; t: string }[];
  /** A course's own material, kept under Courses rather than on the shelves. */
  course?: { code: string; term: string };
  /** It's a deck of slides in a course, and has one chapter. */
  slides?: true;
  /** A programming tutorial, kept under Programming in the same way: the language or library it's about. */
  programming?: { about: string };
  /** The folder of the library it's kept in. "Fiction/Russian Literature" is a folder inside another. */
  folder?: string | null;
  /** The section to open first. */
  start?: string;
  /** The EPUB it was made from, by its SHA-256. */
  epub?: string;
  /** The book in Calibre it came from. */
  calibre?: string;
  /** A paper read as a PDF, with a section for each page. Only the search and the notes see it this way. */
  paper?: true;
  /** An article from the web, kept as a book of one section. */
  article?: { url: string; site: string; date: string; words: number; added: number };
}

/** What a paragraph can be, where an EPUB doesn't say. */
export type Kind = "body" | "heading" | "subheading" | "quote" | "verse" | "attribution" | "list" | "caption" | "note" | "reference";
/** A book from an EPUB that isn't on the shelf yet. */
export interface Imported {
  id: string; name: string; state: "working" | "ready" | "failed"; problem?: string;
  title?: string; author?: string; start?: string;
  /** The first note, table and so on, each as [name, "section/block"]. */
  look?: [string, string][];
  text?: { same: boolean; missing: number; added: number };
  /** Pictures that couldn't be read. */
  lost?: number;
  /** Files of the EPUB that weren't there or couldn't be read, and pictures that stood among words and are now below them. */
  unread?: number; moved?: number;
  /** Which version of the preview this is. Sent along with a change, so that nothing is changed or added that wasn't seen. */
  seen?: string;
  /** Read by its markup alone. */
  plain?: boolean;
  /** The sections whose title is in the text, and not only in the contents. */
  titles?: string[];
  /** Corrections that can be taken back. */
  steps?: number;
  /** "own" if the EPUB has a cover, or else the look of the one that was drawn. */
  cover?: string;
  /** It came from Calibre. */
  calibre?: boolean;
  /** One on the shelf that seems to be the same book, or was made from the same file. */
  twin?: { id: string; title: string; author: string; same: boolean } | null;
}

/** A book in Calibre's catalogue. One with an EPUB can go on the shelf, and one with only a PDF in your documents. */
export interface CalibreBook {
  id: number; title: string; author: string; series: string; tags: string[]; formats: string[]; epub: boolean; pdf: boolean; added: number;
  /** When its cover last changed, if it has one. */
  cover: number | null;
  /** What you have that seems to be this one: "seeing" on the shelf, or "papers/seeing". */
  here?: string;
}

/** A deck that was read and isn't in a course yet. "key" is the same for a slide that says the same in another deck, and "same" for one that's repeated within a deck. */
export interface Deck {
  id: string; name: string; sha: string;
  slides: { n: number; title: string; text: string; part: string; hidden: boolean; /** Something was drawn on it that only a picture of the slide can show. */ lacks: boolean; key: string; same: string; page?: true; fig?: string }[];
}
/** A course, and the decks it has. */
export interface SlideCourse { code: string; term: string; decks: { id: string; /** Which version of it this is. */ rev: string; title: string; file: string; sha: string; keys: string[]; left: string[] }[] }
/** What's in a course: its primer, and its decks. */
export interface InCourse { id: string; title: string; slides?: true }

export interface Course { code: string; term: string }
export type DueKind = "homework" | "reading" | "quiz" | "exam" | "other";
/** Something to hand in, read or sit. */
export interface Due {
  id: string; title: string; at: number; /** The day counts, and not the time. */ allDay?: true; kind: DueKind; course: Course | null; about: string;
  /** Null until you say: it then goes by its chapters, or by whether it's over. */
  done: boolean | null;
  covers: { book: string; chapter: string }[];
  /** From a calendar: the course's name there, and its page. "gone": the calendar doesn't have it anymore. */
  feed?: { from: string; url: string; linked?: true; gone?: true };
  /** It was over already when it came. */
  past?: true;
  hidden?: true;
}
/** When a class meets. Days go from 0, a Sunday. Without a first or last day, it's for the whole term. */
export interface Meeting { id: string; course: Course; days: number[]; from: string; to: string; room: string; first: string; last: string }
/** Why a calendar couldn't be had. */
export type Problem = "address" | "refused" | "unreachable" | "kind";
export interface CourseBook { id: string; title: string; slides?: true; chapters: { id: string; title: string; sections: number; done: number; /** How many it has to rehearse. */ problems: number; /** The first section that isn't complete. */ next: string; minutes: number }[] }
export interface Coursework {
  items: Due[]; meetings: Meeting[];
  courses: (Course & { title: string; books: CourseBook[] })[];
  /** What the calendar calls each course, and which one that is. */
  names: { id: string; name: string; term: string; course: Course | null }[];
  link: { host: string; at: number; tried: number; problem?: Problem } | null;
}

/** In bytes. */
export interface LibrarySize { books: number; papers: number; articles: number; notes: number; deleted: number; search: number; audio: number }
export interface ArticleSummary { id: string; title: string; author: string; url: string; site: string; date: string; words: number; added: number; done: boolean }

/** A stretch of text inside one block: block id, start, end, and the words themselves. */
export interface Span {
  b: string; s: number; e: number; q: string;
  /** On a PDF: the page, and the lines marked on it as [left, top, width, height], each a share of the page. "b" is then the highlight's own id. */
  p?: number; at?: [number, number, number, number][];
}
export interface Highlight {
  id: string; section: string; spans: Span[]; color: string; note: string; created: number;
  /** A newer version of the deck doesn't have these words. This is the section they were in, or "" if that isn't known. */
  was?: string;
}
/** A highlight on the page that gathers them all, with where it's from. */
export interface Marked {
  id: string; book: string; name: string; kind: "book" | "article" | "paper"; tags: string[];
  /** The section it's in, or for a paper the page. */
  where: string; page?: number;
  /** A newer version of the deck doesn't have it anymore. */
  gone?: true;
  to: string; text: string; note: string; color: string; created: number;
}
export type Mark = "right" | "missed";
/** Points run from 0 to 100 along each axis. A line has two, a curve three (it bends through the middle one). */
export interface GraphItem { t: "line" | "curve" | "point"; p: [x: number, y: number][]; label: string; color: string }
export interface Graph { x: string; y: string; items: GraphItem[] }
export interface Saved {
  graphs: Record<string, Graph>;
  highlights: Highlight[];
  notes: Record<string, string>;
  answers: Record<string, string>;
  marks: Record<string, Mark>;
  /** When each of them was given. */
  marked: Record<string, number>;
  done: string[];
  last: string | null;
  /** The paragraph you were on in the last section, if it's known. */
  at: string | null;
  /** A favorite, and what you've tagged the book with. */
  star: boolean; tags: string[];
  /** The chapters with a bookmark. */
  bookmarks: string[];
  time: Spent;
  /** The same for everything you've read. */
  all: Spent;
}
/** Time spent reading, and how much of it went to words that were counted: "words" of them, in "paced" seconds. */
export interface Spent { seconds: number; days: number; words: number; paced: number }
/** A book or article being read, and the paragraph to go back to. */
export interface Reading { id: string; title: string; slides?: true; site?: string; course?: string; section: string; block: string; where: string }
export interface BookSummary {
  id: string; title: string; author: string; edition: string; sections: number; done: number; last: string | null; reference?: true; folder?: string;
  /** A favorite, and what you've tagged it with. */
  star?: boolean; tags?: string[];
  course?: { code: string; term: string; /** Where to go on: the section last read, or the first. */ next: string };
  /** It's a deck in the course, and not its primer. */
  slides?: true;
  programming?: { about: string; next: string };
  /** When it came into the library, and when it was last read. */
  added: number; read: number | null;
  /** Its words, those still to read, and those of a usual paragraph. */
  words: number; left: number; paragraph: number;
  time: Spent;
}
/** A passage with the words that were looked for: [text, whether it's one of them]. */
export interface Passage { to: string; where: string; text: [string, boolean][] }
/** What a search of every book found. "names" are the papers, documents and notes called that, "books" holds the ones with the most, "all" says how many there are. */
export interface Found { names: Target[]; notes: Passage[]; books: { id: string; title: string; author: string; article?: true; count: number; passages: Passage[] }[]; all: number; total: number }
/** Something a note can link to. */
export interface Target {
  to: string; label: string; kind: "note" | "book" | "paper" | "document" | "chapter" | "passage" | "highlight"; where: string;
  /** A book's id, to look inside it. */
  book?: string;
  /** A highlight's words, a paragraph each. */
  quote?: string[];
}
/** A note that links here. */
export interface Backlink { to: string; name: string; book: string; line: string }
/** The notes outside the books: the path of each, its folders, and the pinned ones. A pinned folder ends in a slash. */
export interface Vault { notes: string[]; folders: string[]; pins: string[]; books?: { id: string; title: string }[] }

/** An equation in a note, and how it was drawn. Sizes are in ems. "depth" is how far it goes below the line that words stand on. */
export type Drawn = { svg: string; width: number; height: number; depth: number } | { error: string };
export type Equation = [source: string, block: boolean];
