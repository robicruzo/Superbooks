/** The shape of book.json, and of everything the reader saves. */
/** Marks are style names, plus "term:<key>" for a definition and "to:<section>" or "to:<section>/<block>" for a link. */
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
/** Text set at exact places, in printer's points: tables and glossed examples, where position carries meaning. */
export interface PlateLine { x: number; y: number; w: number; r: Run[]; z?: number; turn?: "up" | "down" }
export interface PlateBlock extends Base {
  t: "plate"; w: number; h: number; lines: PlateLine[]; ex?: 1;
  /** eq: equations, centered on the page. fit: a table with room to breathe. Both shrink a little on a phone. */
  eq?: 1; fit?: 1;
  rules?: [x0: number, y0: number, x1: number, y1: number, kind: "" | "dot" | "{" | "}" | "(" | ")" | "_"][];
  shades?: [x0: number, y0: number, x1: number, y1: number, level: number][];
}
export interface FigBlock extends Base { t: "fig"; src: string; w: number; h: number; alt: string; ex: boolean; /** Not to be inverted in dark mode. */ photo?: 1; /** Centered, like the equations around it. */ eq?: 1 }
/** "math" is a definition or theorem. "proof" stays covered until the reader asks for it. */
export interface BoxBlock extends Base {
  t: "box"; kind: "point" | "tip" | "exercise" | "math" | "proof"; title: string; ex?: string; blocks: Block[];
  /** Answers here need logic symbols. */
  sym?: 1;
}
export type Block = TextBlock | TableBlock | PlateBlock | FigBlock | BoxBlock;

export interface Section {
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
  /** The folder of the library it's kept in. "Fiction/Russian Literature" is a folder inside another. */
  folder?: string;
  /** The section to open first. */
  start?: string;
  /** An article from the web, kept as a book of one section. */
  article?: { url: string; site: string; date: string; words: number; added: number };
}

export interface ArticleSummary { id: string; title: string; author: string; url: string; site: string; date: string; words: number; added: number; done: boolean }

/** A stretch of text inside one block: block id, start, end, and the words themselves. */
export interface Span { b: string; s: number; e: number; q: string }
export interface Highlight {
  id: string; section: string; spans: Span[]; color: string; note: string; created: number;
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
  done: string[];
  last: string | null;
  /** The paragraph you were on in the last section, if it's known. */
  at: string | null;
  time: Spent;
  /** The same for everything you've read. */
  all: Spent;
}
/** Time spent reading, and how much of it went to words that were counted: "words" of them, in "paced" seconds. */
export interface Spent { seconds: number; days: number; words: number; paced: number }
/** A book or article being read, and the paragraph to go back to. */
export interface Reading { id: string; title: string; site?: string; section: string; block: string; where: string }
export interface BookSummary {
  id: string; title: string; author: string; edition: string; sections: number; done: number; last: string | null; reference?: true; folder?: string;
  /** When it came into the library, and when it was last read. */
  added: number; read: number | null;
  /** Its words, those still to read, and those of a usual paragraph. */
  words: number; left: number; paragraph: number;
  time: Spent;
}
/** A passage with the words that were looked for: [text, whether it's one of them]. */
export interface Passage { to: string; where: string; text: [string, boolean][] }
/** What a search of every book found. "books" holds the ones with the most, "all" says how many there are. */
export interface Found { notes: Passage[]; books: { id: string; title: string; author: string; article?: true; count: number; passages: Passage[] }[]; all: number; total: number }
/** Something a note can link to. */
export interface Target { to: string; label: string; kind: "note" | "book" | "chapter" | "passage"; where: string }
/** A note that links here. */
export interface Backlink { to: string; name: string; book: string; line: string }
