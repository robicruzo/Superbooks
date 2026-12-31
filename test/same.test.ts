import { expect, test } from "bun:test";
import { sameBook } from "../server/same";

const book = (s: string) => { const [title, author = ""] = s.split(" / "); return { title: title!, author }; };
const same = (a: string, b: string) => [sameBook(book(a), book(b)), sameBook(book(b), book(a))];

test("a book is known by its title and author, however they're written", () => {
  for (const [a, b] of [
    ["The Brothers Karamazov: A New Translation / Fyodor Dostoevsky", "The Brothers Karamazov / Fyodor Dostoyevsky"],
    ["Crooked Timber: Chapters in Ideas - Second Edition / Isaiah Berlin", "Crooked Timber: Chapters in Ideas / I. Berlin"],
    ["How to Read a Book / Charles Van Doren and Mortimer J. Adler", "How to Read a Book / Mortimer J. Adler"],
    ["ፍቅር እስከ መቃብር / ሐዲስ ዓለማየሁ", "ፍቅር እስከ መቃብር / ሐዲስ ዓለማየሁ"],
    ["Poems / Semahagn Abebe", "Poems / Abebe Semahagn"], ["Poems / ", "Poems / Ann Reader"],
  ] as const) expect([a, ...same(a, b)]).toEqual([a, true, true]);
});

test("two books that only look alike aren't the same", () => {
  for (const [a, b] of [
    ["Signals: Radio / Jane Field", "Signals: Traffic / Jane Marsh"], ["Signals / Jane Field", "Signals / Jane Marsh"],
    ["Signals: Radio / Jane Field", "Signals: Traffic / Jane Field"], ["Signals: Radio / ", "Signals / Jane Field"], ["", ""],
  ] as const) expect([a, ...same(a, b)]).toEqual([a, false, false]);
});
