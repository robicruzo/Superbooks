import { expect, test } from "bun:test";
import { numbered, onPage } from "../web/src/lib/sort";

const of = (n: number, name: string) => Array.from({ length: n }, (_, i) => `${name}${i + 1}`);

test("folders come first, and books fill the rest of their last page", () => {
  const folders = of(4, "f"), books = of(9, "b");
  expect(onPage(folders, books, 1, 5)).toEqual({ pages: 3, page: 1, folders, books: ["b1"] });
  expect(onPage(folders, books, 2, 5)).toEqual({ pages: 3, page: 2, folders: [], books: of(6, "b").slice(1) });
  expect(onPage(folders, books, 3, 5).books).toEqual(["b7", "b8", "b9"]);
  expect(onPage(of(7, "f"), books, 2, 5)).toMatchObject({ folders: ["f6", "f7"], books: ["b1", "b2", "b3"] });
});

test("every book is on one page only", () => {
  const books = of(137, "b");
  expect(Array.from({ length: onPage([], books, 1).pages }, (_, i) => onPage([], books, i + 1).books).flat()).toEqual(books);
});

test("a page past the end is the last, and a full shelf has no empty page", () => {
  expect(onPage([], of(10, "b"), 9, 5)).toMatchObject({ pages: 2, page: 2 });
  expect(onPage([], [], 3)).toEqual({ pages: 1, page: 1, folders: [], books: [] });
});

test("with very many pages, those around this one can be chosen, the first and the last", () => {
  expect(numbered(1, 1)).toEqual([1]);
  expect(numbered(9, 15)).toHaveLength(15);
  expect(numbered(1, 40)).toEqual([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 0, 40]);
  expect(numbered(20, 40)).toEqual([1, 0, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 0, 40]);
  expect(numbered(40, 40)).toEqual([1, 0, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40]);
  for (const pages of [16, 17, 40]) for (let p = 1; p <= pages; p++) {
    const all = numbered(p, pages), shown = all.filter(Boolean);
    expect(shown).toContain(p);
    expect(new Set(shown).size).toBe(shown.length);
    all.forEach((n, i) => { if (!n) expect(all[i + 1]! - all[i - 1]!).toBeGreaterThan(1); else if (all[i - 1]) expect(n).toBe(all[i - 1]! + 1); });
  }
});
