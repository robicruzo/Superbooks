import type { Drill } from "../../../server/drills";
import type { Mark } from "../../../server/types";

export type Length = "short" | "medium" | "all";
export const LENGTHS: Record<Length, number> = { short: 5, medium: 10, all: Infinity };
/** A problem's own name: what its first solution is marked under. */
export const idOf = (d: Drill) => d.items[0]!;

/** A rehearsal under way. It's kept in this browser, to go on with later. */
export interface Sitting {
  chapters: string[]; length: Length;
  /** Flashcards and problems still to come, the one on the screen first. */
  cards: string[]; left: string[];
  dealt: number; all: string[];
  /** How each problem went the first time. */
  first: Record<string, Mark>;
  typed: string; shown: boolean;
}

export const shuffle = <T,>(list: T[], random = Math.random) => list.map((x) => [random(), x] as const).sort((a, b) => a[0] - b[0]).map(([, x]) => x);

/** A problem from each chapter in turn, in any order within a chapter. */
function spread(list: Drill[], random: () => number): Drill[] {
  const by = Map.groupBy(shuffle(list, random), (d) => d.chapter), chapters = shuffle([...by.keys()], random), out: Drill[] = [];
  for (let i = 0; out.length < list.length; i++) for (const c of chapters) { const d = by.get(c)![i]; if (d) out.push(d); }
  return out;
}
/** What to rehearse: problems you missed, then ones you haven't tried, then ones you got right, the longest ago first. In each, those from exams go first. */
export function deal(drills: Drill[], marks: Record<string, Mark>, at: Record<string, number>, length: Length, random = Math.random): Drill[] {
  const group = (d: Drill) => (d.items.some((i) => marks[i] === "missed") ? 0 : d.items.every((i) => marks[i] === "right") ? 2 : 1);
  const since = (d: Drill) => Math.min(...d.items.map((i) => at[i] ?? 0));
  return [0, 1, 2].flatMap((g) => [true, false].flatMap((exam) => {
    const some = drills.filter((d) => group(d) === g && d.exam === exam);
    return g === 2 ? some.sort((a, b) => since(a) - since(b)) : spread(some, random);
  })).slice(0, LENGTHS[length]);
}

/** After a problem. Only the first answer counts, and a missed one comes back once. */
export function answered(s: Sitting, right: boolean): Sitting {
  const [id, ...rest] = s.left, again = id! in s.first;
  return { ...s, left: right || again ? rest : [...rest, id!], first: again ? s.first : { ...s.first, [id!]: right ? "right" : "missed" }, typed: "", shown: false };
}
/** A card you don't know yet goes to the back. */
export function turned(s: Sitting, right: boolean): Sitting {
  const [id, ...rest] = s.cards;
  return { ...s, cards: right ? rest : [...rest, id!], shown: false };
}
/** What was kept, without what the book doesn't have anymore. Null when nothing is left to do. */
export function resumed(kept: string | null, drills: Drill[], cards: string[]): Sitting | null {
  try {
    const s = JSON.parse(kept ?? "") as Sitting, ids = new Set(drills.map(idOf)), all = s.all.filter((i) => ids.has(i));
    const now = { ...s, all, left: s.left.filter((i) => ids.has(i)), cards: s.cards.filter((c) => cards.includes(c)), first: Object.fromEntries(Object.entries(s.first).filter(([i]) => ids.has(i))) };
    return now.left.length || now.cards.length ? now : null;
  } catch { return null; }
}
/** How each chapter went, the weakest first. */
export function tally(s: Sitting, drills: Drill[]): { chapter: string; right: number; of: number }[] {
  const by = Map.groupBy(drills.filter((d) => idOf(d) in s.first), (d) => d.chapter);
  return [...by].map(([chapter, ds]) => ({ chapter, right: ds.filter((d) => s.first[idOf(d)] === "right").length, of: ds.length })).sort((a, b) => a.right / a.of - b.right / b.of || b.of - a.of);
}
