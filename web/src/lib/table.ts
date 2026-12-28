import { tr } from "./lang";
import { around } from "../../../server/words";

export const ROLES = ["word", "def", "sentence", "from"] as const;
export type Role = (typeof ROLES)[number];
export interface Table { names: string[]; rows: string[][]; guess: Partial<Record<Role, number>> }

const NAMED: Record<string, string> = { tab: "\t", comma: ",", semicolon: ";", space: " ", pipe: "|", colon: ":" };
const ENTITIES: Record<string, string> = { nbsp: " ", amp: "&", lt: "<", gt: ">", quot: '"', apos: "'", mdash: "—", ndash: "–", hellip: "…", rsquo: "’", lsquo: "‘", rdquo: "”", ldquo: "“" };

/** Anki's fields hold HTML, sounds and gaps to fill. Only the words are kept. */
export const bare = (s: string) => s
  .replace(/\[sound:[^\]]*\]/g, "").replace(/\{\{c\d+::(.*?)(?:::[^}]*)?\}\}/gs, "$1")
  .replace(/<(style|script)\b.*?<\/\1>/gis, "").replace(/<br\s*\/?>|<\/?(?:div|p|li|tr)\b[^>]*>/gi, "\n").replace(/<\/?[a-z][^>]*>/gi, "")
  .replace(/&(#x?[\da-f]+|\w+);/gi, (all, e: string) => (e[0] === "#" ? String.fromCodePoint(Math.min(0x10ffff, Number(e[1]?.toLowerCase() === "x" ? `0${e.slice(1)}` : e.slice(1)) || 32)) : ENTITIES[e.toLowerCase()] ?? all))
  .replace(/[ \t\u00a0]+/g, " ").replace(/ ?\n\s*/g, "\n").trim();

function split(text: string, by: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [], cell = "", quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i]!;
    if (quoted) { if (c !== '"') cell += c; else if (text[i + 1] === '"') { cell += c; i++; } else quoted = false; }
    else if (c === '"' && !cell) quoted = true;
    else if (c === by) { row.push(cell); cell = ""; }
    else if (c === "\n") { rows.push([...row, cell]); row = []; cell = ""; }
    else cell += c;
  }
  if (cell || row.length) rows.push([...row, cell]);
  return rows.filter((r) => r.some((c) => c.trim()));
}

const TITLES: Record<Role, RegExp> = {
  word: /^(word|term|front|vocab(ulary)?|expression|headword|entry)$/i, def: /^(def(inition)?s?|meanings?|back|translation|gloss)$/i,
  sentence: /^(sentences?|context|usages?|examples?|quote|highlight)$/i, from: /^(book( title)?|source|title|from)$/i,
};

/** Reads a CSV file, or notes exported from Anki as plain text, and guesses what each column is. */
export function read(file: string): Table {
  const lines = file.replace(/^\ufeff/, "").replace(/\r\n?/g, "\n");
  const head: Record<string, string> = {};
  let text = lines;
  for (let m; (m = text.match(/^#([\w ]+):(.*)(?:\n|$)/)); text = text.slice(m[0].length)) head[m[1]!.toLowerCase()] = m[2]!;
  const line = text.split("\n", 1)[0]!;
  const by = head.separator ? NAMED[head.separator.trim().toLowerCase()] ?? head.separator[0]! : ["\t", ";", ","].map((c) => [split(line, c)[0]?.length ?? 0, c] as const).sort((a, b) => b[0] - a[0])[0]![1];
  let rows = split(text, by).map((r) => r.map(bare));
  const wide = rows.reduce((n, r) => Math.max(n, r.length), 0);
  // Columns that are Anki's own business.
  const own = new Set(Object.entries(head).filter(([k]) => / column$/.test(k)).map(([, v]) => Number(v) - 1));
  let names = head.columns ? split(head.columns, by)[0]!.map(bare) : [];
  const guess: Table["guess"] = {};
  const named = (list: string[]) => ROLES.forEach((r) => { const i = list.findIndex((n) => TITLES[r].test(n.trim())); if (i >= 0) guess[r] = i; });
  if (names.length) named(names);
  else if (rows[0] && rows.length > 1 && (TITLES.word.test(rows[0][0]!.trim()) || rows[0].filter((c) => ROLES.some((r) => TITLES[r].test(c.trim()))).length > 1)) { names = rows.shift()!; named(names); }

  const some = rows.slice(0, 200), free = (i: number) => !own.has(i) && !Object.values(guess).includes(i);
  const columns = Array.from({ length: wide }, (_, i) => i);
  const share = (test: (r: string[]) => boolean) => some.filter(test).length / (some.length || 1);
  if (guess.word === undefined) guess.word = columns.filter(free).find((i) => share((r) => /\p{L}/u.test(r[i] ?? "") && r[i]!.split(/\s+/).length <= 3) > 0.7);
  const w = guess.word;
  if (w !== undefined) {
    if (guess.sentence === undefined) guess.sentence = columns.filter(free).find((i) => share((r) => (r[i] ?? "").split(/\s+/).length > 4 && !!around(r[i]!, r[w] ?? "")) > 0.5);
    if (guess.def === undefined) guess.def = columns.filter(free).find((i) => share((r) => (r[i] ?? "").split(/\s+/).length > 1) > 0.5);
  }
  return { rows, guess, names: columns.map((i) => (own.has(i) ? Object.entries(head).find(([k, v]) => / column$/.test(k) && Number(v) - 1 === i)![0].replace(" column", "") : names[i]?.trim()) || tr`Column ${i + 1}`) };
}
