import { expect, test } from "bun:test";
import type { BookSummary } from "../server/types";
import { findBooks } from "../web/src/lib/find";

const book = (id: string, title: string, author: string, folder?: string): BookSummary => ({ id, title, author, edition: "", sections: 1, done: 0, last: null, folder });
const shelf = [
  book("a", "Notes on The Plague", "Someone"), book("b", "The Plague", "Albert Camus", "Albert Camus"),
  book("e", "ከአሜን ባሻገር", "በዕውቀቱ ሥዩም", "Amharic"),
  book("c", "L’Étranger", "Albert Camus", "Albert Camus"), book("d", "Emma", "Jane Austen", "Novels/Jane Austen"),
];
const ids = (q: string) => findBooks(shelf, ["Albert Camus", "Novels", "Novels/Jane Austen"], q).books.map((b) => b.id);

test("finds books in any folder by title or author, best match first", () => {
  expect(ids("plague")).toEqual(["b", "a"]);
  expect(ids("camus plague")).toEqual(["b"]);
  expect(ids("l'etranger")).toEqual(["c"]);
  expect(ids("በእውቀቱ ስዩም")).toEqual(["e"]);
  expect(ids("  ")).toEqual([]);
  expect(ids("zebra")).toEqual([]);
  expect(findBooks(shelf, ["Albert Camus", "Novels", "Novels/Jane Austen"], "austen").folders).toEqual(["Novels/Jane Austen"]);
});
