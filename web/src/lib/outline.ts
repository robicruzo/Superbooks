/** A heading in a note: how many #s it has, its words without their marks, and where it begins. */
export interface Heading { level: number; name: string; from: number }
/** The same in its place among the others. "up" lists the ones it's under, by key. */
export interface Entry extends Heading { key: string; up: string[]; has: boolean }

/** Headings under the ones they belong to. A skipped level isn't a step further in. */
export function nest(headings: Heading[]): Entry[] {
  const open: Entry[] = [], seen = new Map<string, number>();
  return headings.map((h) => {
    while (open.length && open.at(-1)!.level >= h.level) open.pop();
    const up = open.at(-1), path = `${up?.key ?? ""}\n${h.name}`, n = seen.get(path) ?? 0;
    seen.set(path, n + 1);
    if (up) up.has = true;
    // The key outlasts changes elsewhere in the note, so what's folded stays folded.
    const entry = { ...h, key: n ? `${path}\n\n${n}` : path, up: open.map((o) => o.key), has: false };
    open.push(entry);
    return entry;
  });
}

/**
 * How far down the window the line is that decides which heading you're under. It's just below the top,
 * and moves to the bottom over the last screen, as the headings there can't reach the top.
 */
export function readingLine(top: number, height: number, scrolled: number, most: number): number {
  const last = Math.min(height, most);
  return last <= 0 ? top : top + Math.min(1, Math.max(0, 1 - (most - scrolled) / last)) * (height - top);
}
