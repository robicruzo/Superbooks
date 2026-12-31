import { alike } from "../../../server/texts";
import type { BookSummary } from "../../../server/types";

/** Without capitals, accents or curly quotes, so "etranger" finds "L’Étranger". */
const plain = (s: string) => alike(s).normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().replace(/[’‘]/g, "'").replace(/[“”]/g, '"');

/** Whether something is called just what was typed. */
export const same = (name: string, query: string) => plain(name).trim() === plain(query).trim();

/** Books and folders anywhere in the library that have every word of the query. Titles that begin with it come first. */
export function findBooks(shelf: BookSummary[], folders: string[], query: string): { books: BookSummary[]; folders: string[] } {
  const q = plain(query).trim(), words = q.split(/\s+/);
  if (!q) return { books: [], folders: [] };
  const has = (text: string) => words.every((w) => text.includes(w));
  const rank = (b: BookSummary) => { const t = plain(b.title); return t.replace(/^(the|a|an) /, "").startsWith(q) || t.startsWith(q) ? 0 : has(t) ? 1 : 2; };
  return {
    books: shelf.filter((b) => has(plain([b.title, b.author, b.edition, b.folder ?? "", ...b.tags ?? []].join("\n")))).map((b) => ({ b, r: rank(b) }))
      .sort((x, y) => x.r - y.r || x.b.title.localeCompare(y.b.title)).map(({ b }) => b),
    folders: folders.filter((f) => has(plain(f.split("/").at(-1)!))),
  };
}
