/** The shape of book.json, and of everything the reader saves. */
export type Run = [text: string, marks: string];

interface Base { id: string; page: number }
export interface TextBlock extends Base {
  t: "p" | "h2" | "attrib"; r: Run[];
  mk?: string; mb?: 1; in?: number; check?: 1; exm?: 1;
  /** ln: a further line of the item above. fn: footnote. st: starred, so the key answers it. ref: numbered, but not a question. */
  ln?: 1; fn?: 1; st?: 1; ref?: 1;
}
/** d: how many assumptions each line of a proof falls under. */
export interface TableBlock extends Base { t: "table"; rows: Run[][][]; exm?: 1; d?: number[] }
export interface FigBlock extends Base { t: "fig"; src: string; w: number; h: number; alt: string; ex: boolean }
export interface BoxBlock extends Base {
  t: "box"; kind: "point" | "tip" | "exercise"; title: string; ex?: string; blocks: Block[];
  /** Answers here need logic symbols. */
  sym?: 1;
}
export type Block = TextBlock | TableBlock | FigBlock | BoxBlock;

export interface Section { id: string; title: string; page: number; blocks: Block[]; sub?: 1 }
export interface Chapter {
  id: string; label: string; title: string; part: string | null;
  epigraph: { q: Run[]; by: Run[] }[] | null; sections: Section[];
}
export interface Book {
  id: string; title: string; author: string; edition: string; pageOffset: number;
  chapters: Chapter[]; answers: Record<string, Block[]>; answersIntro: Run[];
  /** Offer "right" and "missed" under revealed answers. */
  marking?: true;
  /** Link "section 4.3" instead of "p. 43". */
  sectionRefs?: true;
}

/** A stretch of text inside one block: block id, start, end, and the words themselves. */
export interface Span { b: string; s: number; e: number; q: string }
export interface Highlight {
  id: string; section: string; spans: Span[]; color: string; note: string; created: number;
}
export type Mark = "right" | "missed";
export interface Saved {
  highlights: Highlight[];
  notes: Record<string, string>;
  answers: Record<string, string>;
  marks: Record<string, Mark>;
  done: string[];
  last: string | null;
}
export interface BookSummary {
  id: string; title: string; author: string; edition: string; sections: number; done: number; last: string | null;
}
