import type { Block, Run, Section } from "./types";

export const plain = (runs: Run[]) => runs.map(([t]) => t).join("");

/** Every stretch of selectable text in a section, as [container id, text]. */
export function texts(section: Section, read = plain): [string, string][] {
  const out: [string, string][] = [];
  const visit = (b: Block) => {
    if (b.t === "box") b.blocks.forEach(visit);
    else if (b.t === "table") b.rows.forEach((row, r) => row.forEach((c, i) => c.length && out.push([`${b.id}.r${r}.c${i}`, read(c)])));
    else if (b.t === "plate") b.lines.forEach((l, i) => out.push([`${b.id}.l${i}`, read(l.r)]));
    else if (b.t === "fig") out.push([b.id, b.alt]);
    else out.push([b.id, read(b.r)]);
  };
  section.blocks.forEach(visit);
  return out;
}
