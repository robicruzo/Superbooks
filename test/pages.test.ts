import { expect, test } from "bun:test";
import { onPage } from "../web/src/lib/sort";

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
