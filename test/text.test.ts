import { expect, test } from "bun:test";
import type { Book, Section } from "../server/types";
import { NOTE, portions, rows, sentences } from "../server/sentences";
import { HEADING_REF, INDEX_REF, mentions, pieces, PLACE_REF, texts } from "../web/src/lib/text";

const links = (text: string, re: RegExp) => pieces("x", [[text, ""]], [], re).filter((p) => p.ref).map((p) => p.ref);

test("finds cross-references in a reference book", () => {
  expect(links("see §11.4.1 and Table 27.7, or Map 3 in Chapter 12", HEADING_REF)).toEqual(["11.4.1", "Table 27.7", "Map 3", "Chapter 12"]);
  expect(links("(§§7.2 and 7.3) but Section 7.5", HEADING_REF)).toEqual(["7.2", "7.3", "7.5"]);
  expect(links("(Hetzron 1978: 124), 0.5 million, 7.70%", HEADING_REF)).toEqual([]);
});

test("links index pages, not note numbers", () => {
  expect(links("Afar 7t, 8, 119–20, 113n.4, 402m", INDEX_REF)).toEqual(["7", "8", "119–20", "113", "402"]);
});

test("text inside a plate can be searched and highlighted line by line", () => {
  const s: Section = { id: "a.1", title: "", page: 1, blocks: [{ t: "plate", id: "a.1.1", page: 1, w: 10, h: 10, lines: [
    { x: 0, y: 0, w: 5, r: [["aqa", "i"], ["-da", "i"]] }, { x: 0, y: 5, w: 5, r: [["woman", ""]] }] }] };
  expect(texts(s)).toEqual([["a.1.1.l0", "aqa-da"], ["a.1.1.l1", "woman"]]);
});

test("finds figures, tables and chapters in a textbook", () => {
  expect(links("Figure 3.6, Figure A5.1 and Table 14.2; see Chapter 4. In 2014, 3.6 million", PLACE_REF)).toEqual(["Figure 3.6", "Figure A5.1", "Table 14.2", "Chapter 4"]);
});

const cut = (text: string) => sentences(text).map(([s, e]) => text.slice(s, e));

test("cuts a paragraph into sentences", () => {
  expect(cut("A young hoodlum, say, heaves a brick. The shopkeeper runs out furious! Why? “It is gone.” He sighs.")).toEqual(["A young hoodlum, say, heaves a brick.", "The shopkeeper runs out furious!", "Why?", "“It is gone.”", "He sighs."]);
  expect(cut(`It improved.${NOTE} Since then it fell. . . . There is more.`)).toEqual([`It improved.${NOTE}`, "Since then it fell. . . .", "There is more."]);
  expect(cut("ሰላም ነው። እሺ።")).toEqual(["ሰላም ነው።", "እሺ።"]);
  expect(cut("“እንዴት ነው?” ስል ጠየኩት። “ደህና።” “እሺ” አለኝ። በ2008 ዓ.ም. ታተመ።")).toEqual(["“እንዴት ነው?” ስል ጠየኩት።", "“ደህና።”", "“እሺ” አለኝ።", "በ2008 ዓ.ም. ታተመ።"]);
});

test("isn’t fooled by short forms, initials and numbers", () => {
  for (const one of ["Dr. Smith met J. K. Galbraith in the U.S. Senate.", "See p. 96, vol. 2, and Fig. 3 for 2.5 percent.", "Gains (e.g. Wages) grew, etc.", "1. Prices rose.", "PHILIP. Come in, won’t you?", "“Really?” he said.", "It ends without a stop"]) expect(cut(one)).toEqual([one]);
  expect(cut("He left the U.S. The rest stayed. It was a work of art. She knew. After World War I. Then peace.")).toEqual(["He left the U.S.", "The rest stayed.", "It was a work of art.", "She knew.", "After World War I.", "Then peace."]);
});

test("deals a long paragraph into slides at the ends of sentences", () => {
  const words = (...lengths: number[]) => lengths.map((n) => `${"Word ".repeat(n - 1)}end.`).join(" ");
  const deal = (text: string) => portions(text, sentences(text), 100);
  expect(deal(words(40, 60))).toEqual([[0, 2]]);
  expect(deal(words(40, 40, 40, 40))).toEqual([[0, 2], [2, 4]]);
  expect(deal(words(30, 30, 30, 30))).toEqual([[0, 2], [2, 4]]);
  expect(deal(words(10, 150, 10))).toEqual([[0, 1], [1, 2], [2, 3]]);      // too long a sentence stands alone
});

test("highlights a formula whole, or not at all", () => {
  const h = (s: number, e: number) => ({ id: "h", section: "", color: "yellow", note: "", created: 1, spans: [{ b: "x", s, e, q: "so x2+1 is".slice(s, e) }] });
  const lit = (s: number, e: number) => pieces("x", [["so ", ""], ["x2+1", "math:0"], [" is", ""]], [h(s, e)], null).filter((p) => p.h).map((p) => p.text);
  expect(lit(0, 5)).toEqual(["so ", "x2+1"]);
  expect(lit(4, 10)).toEqual(["x2+1", " is"]);
  expect(lit(0, 2)).toEqual(["so"]);
});

test("finds where a paragraph's lines begin", () => {
  const at = (s: number, l: number, t: number, h = 20) => ({ s, l, t, h });
  // Two lines, the first with a raised note number; what stands lower on the same line doesn't start one.
  expect(rows([at(0, 0, 0), at(1, 10, 0), at(2, 20, -4, 10), at(4, 30, 6), at(6, 0, 30), at(7, 10, 30)], 0, 9)).toEqual([[0, 6], [6, 9]]);
  expect(rows([at(50, 0, 0), at(51, 10, 0)], 48, 60)).toEqual([[48, 60]]);
  expect(rows([], 0, 5)).toEqual([]);
});

const told = (...sections: (string | [string, string][])[][]) => ({ chapters: [{ id: "c1", label: "", title: "One", sections: sections.map((ps, i) => ({ id: `c1.${i + 1}`, title: `Part ${i + 1}`, page: 1,
  blocks: ps.map((p, j) => ({ t: "p", id: `c1.${i + 1}.${j + 1}`, page: 1, r: typeof p === "string" ? [[p, ""]] : p })) })) }] }) as unknown as Book;
const met = (book: Book, form: string, b: string, loose = false) => mentions(book, form, { section: b.split(".").slice(0, 2).join("."), b }, loose).list.map((m) => m.block);

test("finds where a name came up before, and never what's ahead", () => {
  const book = told(["Will Hardy came. He will stay.", "He will go.", "Hardy’s dog, and the HARDY house."], ["Hardyng left.", "Here is Hardy.", "Hardy dies."], ["Hardy again."]);
  expect(met(book, "Hardy", "c1.2.2")).toEqual(["c1.1.1", "c1.1.3"]);
  expect(met(book, "Hardy’s", "c1.3.1")).toEqual(["c1.1.1", "c1.2.3", "c1.2.2", "c1.1.3"]);      // the first, then the latest
  expect(met(book, "Hardy", "c1.1.1")).toEqual([]);
  expect(met(book, "Will", "c1.3.1")).toEqual(["c1.1.1"]);
  expect(met(book, "Will", "c1.3.1", true)).toEqual(["c1.1.1", "c1.1.2"]);
  expect(met(book, "Hardy", "c1.2.epigraph")).toEqual(["c1.1.1", "c1.1.3"]);      // from a place that isn't in the text, the whole section is left out
});

test("shows the sentence, without the numbers of its notes, and skips the index", () => {
  const book = told([[["Rain fell. The old", ""], [" ledger", "i"], [".", ""], ["12", "sup"], [" Nobody read it.", ""]]], ["ledger, 4"], ["The ledger (C++)."]);
  (book.chapters[0]!.sections[1] as Section).extra = 1;
  const { list: [m], total } = mentions(book, "ledger", { section: "c1.3", b: "c1.3.1" });
  expect([total, m!.before, m!.match, m!.after, m!.where]).toEqual([1, "The old ", "ledger", ".", "One, Part 1"]);
  expect(met(book, "ledger (C++", "c1.3.1")).toEqual([]);
  const many = mentions(told(Array.from({ length: 50 }, () => "A clock."), ["The clock."]), "clock", { section: "c1.2", b: "c1.2.1" });
  expect([many.total, many.list.length, many.list[0]!.block, many.list[1]!.block]).toEqual([50, 30, "c1.1.1", "c1.1.50"]);
  expect(met(told(["ወደ አክሱም ሄደ።", "የአክሱም ሐውልት።"], ["አክሱም"]), "አክሱም", "c1.2.1")).toEqual(["c1.1.1", "c1.1.2"]);
});
