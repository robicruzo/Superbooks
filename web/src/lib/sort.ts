import { pace } from "../../../server/pace";
import type { BookSummary, Spent } from "../../../server/types";

export const SORTS = {
  title: { name: "Title", ways: ["A to Z", "Z to A"] },
  author: { name: "Author", ways: ["A to Z", "Z to A"] },
  added: { name: "Date added", ways: ["Newest first", "Oldest first"] },
  read: { name: "Last read", ways: ["Latest first", "Earliest first"] },
  length: { name: "Length", ways: ["Shortest first", "Longest first"] },
  left: { name: "Time left", ways: ["Least first", "Most first"] },
  spent: { name: "Time spent", ways: ["Most first", "Least first"] },
} as const;
export type Sort = keyof typeof SORTS;

export const plainTitle = (b: BookSummary) => b.title.replace(/^(The|A|An) /, "");
/** By last name, as on a shelf. Amharic names go by the first. */
export const surname = (b: BookSummary) => {
  const first = b.author.split(/,| and | & |;/)[0]!.trim().replace(/ (Jr|Sr)\.?$/, "");
  return /[ሀ-፿]/.test(first) ? first : first.split(" ").at(-1)!;
};
export const minutesLeft = (b: BookSummary, all: Spent) => b.left / pace(all, b.time);

/** What isn't there to compare, such as when a book was read that never was, goes last either way. */
export function sortBooks(books: BookSummary[], by: Sort, back: boolean, all: Spent): BookSummary[] {
  const name = (a: BookSummary, b: BookSummary) => plainTitle(a).localeCompare(plainTitle(b), undefined, { numeric: true });
  const turn = back ? -1 : 1;
  if (by === "title") return [...books].sort((a, b) => turn * name(a, b));
  if (by === "author") return [...books].sort((a, b) => turn * surname(a).localeCompare(surname(b)) || name(a, b));
  const value = (b: BookSummary): number | null => (by === "added" ? -b.added : by === "read" ? b.read && -b.read : by === "length" ? b.words : by === "left" ? (b.reference || !b.left ? null : minutesLeft(b, all)) : b.time.seconds ? -b.time.seconds : null);
  return books.map((b) => [b, value(b)] as const).sort(([a, x], [b, y]) => (x === null ? 1 : 0) - (y === null ? 1 : 0) || turn * ((x ?? 0) - (y ?? 0)) || name(a, b)).map(([b]) => b);
}

/** Folders by name, or by the newest or latest read book inside. */
export function sortFolders<T extends { name: string; held: BookSummary[] }>(folders: T[], by: Sort, back: boolean): T[] {
  const turn = back ? -1 : 1, name = (a: T, b: T) => a.name.localeCompare(b.name);
  if (by === "title" || by === "author") return [...folders].sort((a, b) => turn * name(a, b));
  if (by !== "added" && by !== "read") return [...folders].sort(name);
  const latest = (f: T) => Math.max(0, ...f.held.map((b) => b[by] ?? 0));
  return [...folders].sort((a, b) => (latest(a) ? 0 : 1) - (latest(b) ? 0 : 1) || turn * (latest(b) - latest(a)) || name(a, b));
}
