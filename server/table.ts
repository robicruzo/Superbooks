/** Tables as Markdown writes them, a row to a line. In a cell, "\|" is a bar and "<br>" starts a new line. */
export interface Table { cells: string[][]; /** How each column is set: "---", ":--", ":-:" or "--:". */ rules: string[] }

const RULES = /^\s*\|?(\s*:?-+:?\s*\|)+(\s*:?-+:?\s*)?$/;
export const isRules = (line: string) => RULES.test(line);

/** Where each cell of a line is, from bar to bar. */
export function spans(line: string): [from: number, to: number][] {
  const out: [number, number][] = [];
  let from = line.search(/\S/), escaped = false;
  if (from < 0) return out;
  if (line[from] === "|") from++;
  for (let i = from; i < line.length; i++) {
    if (line[i] === "|" && !escaped) { out.push([from, i]); from = i + 1; }
    escaped = !escaped && line[i] === "\\";
  }
  if (line.slice(from).trim()) out.push([from, line.length]);
  return out;
}
const decode = (raw: string) => raw.trim().replace(/<br\s*\/?>/gi, "\n").replace(/\\\|/g, "|");
/** A bar with an odd number of backslashes before it is already escaped. */
export const encode = (text: string) => text.replace(/\r?\n/g, "<br>").replace(/(\\*)\|/g, (all, s: string) => (s.length % 2 ? all : `${s}\\|`));
export const cellsOf = (line: string) => spans(line).map(([a, b]) => decode(line.slice(a, b)));

/** Every row as long as the longest, so that nothing is left out. */
export function readTable(source: string): Table {
  const [head = "", rules = "", ...body] = source.split("\n"), rows = [head, ...body].map(cellsOf), wide = Math.max(1, ...rows.map((r) => r.length));
  const fill = <T>(row: T[], blank: T) => [...row, ...Array<T>(wide - row.length).fill(blank)];
  return { cells: rows.map((r) => fill(r, "")), rules: fill(spans(rules).map(([a, b]) => { const r = rules.slice(a, b).trim(), l = r.startsWith(":"), e = r.endsWith(":"); return l && e ? ":-:" : l ? ":--" : e ? "--:" : "---"; }), "---") };
}
export function writeTable({ cells, rules }: Table): string {
  const row = (r: string[]) => `|${r.map((c) => ` ${encode(c.trim())} `).join("|")}|`, [head, ...body] = cells;
  return [row(head!), `|${rules.map((r) => ` ${r} `).join("|")}|`, ...body.map(row)].join("\n");
}
export const blankTable = (rows: number, columns: number): Table => ({ cells: Array.from({ length: rows }, () => Array<string>(columns).fill("")), rules: Array<string>(columns).fill("---") });

/** Where a cell is written in the source, or null when its row stops before it. */
export function cellAt(source: string, row: number, column: number): [from: number, to: number] | null {
  const lines = source.split("\n"), n = row ? row + 1 : 0, at = lines[n] === undefined ? undefined : spans(lines[n])[column];
  if (!at || !lines[n]!.slice(at[1]).startsWith("|")) return null;
  const start = lines.slice(0, n).reduce((sum, l) => sum + l.length + 1, 0);
  return [start + at[0], start + at[1]];
}

const insert = <T>(list: T[], at: number, x: T) => list.toSpliced(at, 0, x);
const without = <T>(list: T[], at: number) => list.toSpliced(at, 1);
const columns = (t: Table, each: <T>(list: T[], blank: T) => T[]): Table => ({ cells: t.cells.map((r) => each(r, "")), rules: each(t.rules, "---") });
export const addRow = (t: Table, at: number): Table => ({ ...t, cells: insert(t.cells, at, t.rules.map(() => "")) });
export const addColumn = (t: Table, at: number) => columns(t, (l, blank) => insert(l, at, blank));
export const moveRow = (t: Table, from: number, to: number): Table => ({ ...t, cells: insert(without(t.cells, from), to, t.cells[from]!) });
export const moveColumn = (t: Table, from: number, to: number) => columns(t, (l) => insert(without(l, from), to, l[from]!));
export const copyRow = (t: Table, at: number): Table => ({ ...t, cells: insert(t.cells, at, t.cells[at]!) });
export const copyColumn = (t: Table, at: number) => columns(t, (l) => insert(l, at, l[at]!));
export const clear = (t: Table, row: number | null, column: number | null): Table => ({ ...t, cells: t.cells.map((r, i) => r.map((c, j) => (i === row || j === column ? "" : c))) });
/** Null when nothing would be left. */
export const dropRow = (t: Table, at: number): Table | null => (t.cells.length > 1 ? { ...t, cells: without(t.cells, at) } : null);
export const dropColumn = (t: Table, at: number): Table | null => (t.rules.length > 1 ? columns(t, (l) => without(l, at)) : null);
