/** The shape of book.json, and of everything the reader saves. */
export type Run = [text: string, marks: string];

interface Base { id: string; page: number }
export interface TextBlock extends Base {
  t: "p" | "h2" | "attrib"; r: Run[];
  mk?: string; mb?: 1; in?: number; check?: 1; exm?: 1;
}
export interface TableBlock extends Base { t: "table"; rows: Run[][][]; exm?: 1 }
export interface FigBlock extends Base { t: "fig"; src: string; w: number; h: number; alt: string; ex: boolean }
export interface BoxBlock extends Base {
  t: "box"; kind: "point" | "tip" | "exercise"; title: string; ex?: string; blocks: Block[];
}
export type Block = TextBlock | TableBlock | FigBlock | BoxBlock;

export interface Section { id: string; title: string; page: number; blocks: Block[] }
export interface Chapter {
  id: string; label: string; title: string; part: string | null;
  epigraph: { q: Run[]; by: Run[] }[] | null; sections: Section[];
}
export interface Book {
  id: string; title: string; author: string; edition: string; pageOffset: number;
  chapters: Chapter[]; answers: Record<string, Block[]>; answersIntro: Run[];
}

/** A stretch of text inside one block: block id, start, end, and the words themselves. */
export interface Span { b: string; s: number; e: number; q: string }
export interface Highlight {
  id: string; section: string; spans: Span[]; color: string; note: string; created: number;
}
export interface Saved {
  highlights: Highlight[];
  notes: Record<string, string>;
  answers: Record<string, string>;
  done: string[];
  last: string | null;
}
export interface BookSummary {
  id: string; title: string; author: string; edition: string; sections: number; done: number; last: string | null;
}
