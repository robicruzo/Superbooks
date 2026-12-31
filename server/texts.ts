import type { Block, Run, Section } from "./types";

// Amharic letters that sound alike, by the start of their rows, and the row they're usually typed with.
const ROWS: [number, number][] = [[0x1210, 0x1200], [0x1280, 0x1200], [0x1220, 0x1230], [0x12d0, 0x12a0], [0x1340, 0x1338]];
const ALIKE = new Map(ROWS.flatMap(([from, to]) => Array.from({ length: 7 }, (_, i) => [String.fromCharCode(from + i), String.fromCharCode(to + i)] as const)));
for (const [a, b] of ["ሃሀ", "ሓሀ", "ኃሀ", "ኣአ", "ዓአ"]) ALIKE.set(a!, b!);
/** Amharic with one letter for each sound, so that "ስዩም" finds "ሥዩም". As long as it was. */
export const alike = (s: string) => s.replace(/[ሀ-ፆ]/g, (c) => ALIKE.get(c) ?? c);

/** Every block of a section, with those inside boxes. */
export const every = (blocks: Block[]): Block[] => blocks.flatMap((b) => (b.t === "box" ? [b, ...every(b.blocks)] : [b]));

export const plain = (runs: Run[]) => runs.map(([t]) => t).join("");

/** Every stretch of selectable text in a section, as [container id, text]. */
export function texts(section: Section, read = plain): [string, string][] {
  const out: [string, string][] = [];
  const visit = (b: Block) => {
    if (b.t === "box") b.blocks.forEach(visit);
    else if (b.t === "table") b.rows.forEach((row, r) => row.forEach((c, i) => c.length && out.push([`${b.id}.r${r}.c${i}`, read(c)])));
    else if (b.t === "plate") b.lines.forEach((l, i) => out.push([`${b.id}.l${i}`, read(l.r)]));
    else if (b.t === "fig") { if (!b.shut) out.push([b.id, b.alt]); }
    else out.push([b.id, read(b.r)]);
  };
  section.blocks.forEach(visit);
  return out;
}
