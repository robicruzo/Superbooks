/** How long reading takes. Used by the server and the page alike. */
import { texts } from "./texts";
import type { Block, Book, Section, Spent } from "./types";

/** Words a minute: the average adult reading nonfiction silently in English (Brysbaert, 2019, a review of 190 studies). */
export const AVERAGE = 238;
/** How many words of your own weigh as much as what was assumed before them. */
const TRUST = 2000;

export const nothing = (): Spent => ({ seconds: 0, days: 0, words: 0, paced: 0 });

/** Your pace, starting from the average reader's and moving to your own as you read. In one book, it starts from your pace in all of them. */
export function pace(all: Spent, book?: Spent): number {
  const towards = (from: number, s: Spent) => (TRUST + s.words) / (TRUST / from + s.paced / 60);
  const yours = towards(AVERAGE, all);
  return book ? towards(yours, book) : yours;
}

/** Whether a stretch was read, rather than skipped through or left open. */
export const plausible = (words: number, seconds: number) => words > 0 && seconds > 0 && words / seconds * 60 <= 800 && (words / seconds * 60 >= 20 || words < 15 && seconds < 30);

export const wordsIn = (s: string) => s.match(/\S+/g)?.length ?? 0;

/** The paragraphs of a section with their words. Footnotes, exercises, solutions and what code prints are left out, since not everyone reads or does them. */
export function paragraphs(section: Section): [id: string, words: number][] {
  const out: [string, number][] = [];
  const visit = (b: Block) => {
    if (b.t === "box") { if (b.kind !== "exercise" && b.kind !== "solution") b.blocks.forEach(visit); }
    else if (b.t !== "fig" && !(b.t === "code" && b.out) && !("fn" in b && b.fn)) out.push([b.id, texts({ blocks: [b] } as unknown as Section).reduce((n, [, t]) => n + wordsIn(t), 0)]);
  };
  section.blocks.forEach(visit);
  return out;
}

export interface Size { sections: Map<string, [id: string, words: number][]>; words: number; /** Words in a paragraph, on average. */ paragraph: number }
/** A section that's damaged counts as empty, so that the rest of its book can still be read. */
const counted = (s: Section) => { try { return paragraphs(s); } catch { return []; } };
const sizes = new WeakMap<Book, Size>();
export function size(book: Book): Size {
  let s = sizes.get(book);
  if (s) return s;
  const sections = new Map(book.chapters.flatMap((c) => c.sections.filter((x) => !x.extra).map((x) => [x.id, counted(x)] as const)));
  const prose = book.chapters.flatMap((c) => c.sections.filter((x) => !x.extra).flatMap((x) => { const ps = new Set(x.blocks.filter((b) => b.t === "p").map((b) => b.id)); return sections.get(x.id)!.filter(([id, n]) => n && ps.has(id)); }));
  const sum = (ps: [string, number][]) => ps.reduce((n, [, w]) => n + w, 0);
  s = { sections, words: [...sections.values()].reduce((n, ps) => n + sum(ps), 0), paragraph: prose.length ? sum(prose) / prose.length : 0 };
  sizes.set(book, s);
  return s;
}

const sized = (of: Book | Size) => ("sections" in of ? of : size(of));

/** Words before a paragraph of its section. */
export function before(book: Book | Size, section: string, block: string | null | undefined): number {
  const ps = sized(book).sections.get(section) ?? [], i = block ? ps.findIndex(([id]) => id === block) : 0;
  return ps.slice(0, Math.max(i, 0)).reduce((n, [, w]) => n + w, 0);
}

/** Words still to read: every section that isn't complete, or of "only" those, less what comes before the paragraph you're on. */
export function left(book: Book | Size, done: Set<string>, section?: string | null, block?: string | null, only?: string[]): number {
  const { sections } = sized(book);
  let n = 0;
  for (const id of only ?? sections.keys()) if (!done.has(id)) n += (sections.get(id) ?? []).reduce((k, [, w]) => k + w, 0) - (id === section ? before(book, id, block) : 0);
  return n;
}

/** Minutes for a section you haven't begun, as roughly as they can be known. Null where it wouldn't mean much: an index, or a section with exercises, whose words aren't counted. */
export function ahead(book: Book, section: Section, rate: number): number | null {
  const words = (size(book).sections.get(section.id) ?? []).reduce((n, [, w]) => n + w, 0);
  if (book.reference || !words || section.blocks.some((b) => b.t === "box" && (b.kind === "exercise" || b.kind === "solution"))) return null;
  const m = Math.round(words / rate);
  return m > 20 ? Math.round(m / 5) * 5 : m;
}

/** "6 h 20 min". An estimate over an hour is given to five minutes, since it's no more exact than that. */
export function lasting(minutes: number, rough = false): string {
  let m = Math.round(minutes);
  if (rough && m > 60) m = Math.round(m / 5) * 5;
  if (m < 1) return "under a minute";
  const h = Math.floor(m / 60);
  return [h && `${h} h`, m % 60 && `${m % 60} min`].filter(Boolean).join(" ");
}
/** "35 seconds", for a paragraph. */
export function brief(seconds: number): string {
  const s = Math.max(1, Math.round(seconds));
  return s < 60 ? `${s} s` : [`${Math.floor(s / 60)} min`, s % 60 && `${s % 60} s`].filter(Boolean).join(" ");
}
