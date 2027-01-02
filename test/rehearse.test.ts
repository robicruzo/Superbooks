/** Rehearsing for an exam: which problems a primer has, and the order they come in. */
import { afterAll, expect, test } from "bun:test";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { type Drill, drills, wordsIn } from "../server/drills";
import { outline } from "../server/outline";
import { Store } from "../server/store";
import type { Block, Book } from "../server/types";
import { rehearsal } from "../web/src/lib/agenda";
import { answered, deal, idOf, resumed, type Sitting, tally, turned } from "../web/src/lib/rehearse";

let n = 0;
const p = (text: string, bold = false): Block => ({ t: "p", id: `p${++n}`, r: bold ? [[text.split(" ")[0]!, "b"], [text.slice(text.indexOf(" ")), ""]] : [[text, ""]] }) as Block;
const h = (text: string): Block => ({ t: "h2", id: `h${++n}`, r: [[text, ""]] }) as Block;
const box = (kind: string, title: string, blocks: Block[], more = {}): Block => ({ t: "box", id: `x${++n}`, kind, title, blocks, ...more }) as Block;
const sol = (ex: string, title = "Solution"): Block => box("solution", title, [p(`Worked ${ex}`)], { ex });
const book = (...sections: [title: string, blocks: Block[]][]): Book => ({ id: "b", title: "B", author: "", edition: "", course: { code: "A", term: "Spring 2027" }, chapters: sections.map(([title, blocks], i) => ({ id: `c${i}`, label: "", title, sections: [{ id: `c${i}.1`, title, page: 0, blocks }] })) }) as unknown as Book;
const found = (...blocks: Block[]) => drills(book(["Ferries", blocks]));

test("a question is what's above its solution, and no more", () => {
  const all = found(h("Practice"), p("The harbor is open all year and has two quays."), p("1.1 How many ferries cross in a day, on average?", true), sol("a"), p("1.2 Find the mean wait at the second quay?", true), p("Use the table from the harbor office."), sol("b"));
  expect(all.map((d) => wordsIn(d.asks))).toEqual(["1.1 How many ferries cross in a day, on average?", "1.2 Find the mean wait at the second quay? Use the table from the harbor office."]);
  expect(all.map((d) => [d.items, d.before.length])).toEqual([[["a:"], 0], [["b:"], 0]]);
});
test("solutions for the parts of one question stay together", () => {
  const [d, ...rest] = found(p("3.1 Find (a) the mean and (b) the variance of the daily count?", true), sol("a", "Solution (a)"), sol("b", "Solution (b)"));
  expect([d!.items, d!.solved.map((b) => b.title), rest.length]).toEqual([["a:", "b:"], ["Solution (a)", "Solution (b)"], 0]);
});
test("one that goes on from another brings it along, or is left out", () => {
  const first = () => p("3.56 Ten wells are drilled, each with a 0.1 chance of water. How many succeed?", true);
  const on = found(first(), sol("a"), p("3.60 A ferry leaves every twenty minutes. How long is the wait?", true), sol("b"), p("3.57 In 3.56, each well costs $20,000. Find the expected total cost for the firm.", true), sol("c"));
  expect(on.map((d) => wordsIn(d.before).slice(0, 4))).toEqual(["", "", "3.56"]);
  expect(found(p("3.57 In 3.56, each well costs $20,000. Find the expected total cost for the firm.", true), sol("c"))).toEqual([]);
  const parts = found(p("(a) Find the chance that the ferry is late in any one week?"), sol("a"), p("(b) And in two weeks running, if the weeks are independent?"), sol("b"));
  expect(parts.map((d) => d.before.length)).toEqual([0, 1]);
  expect(found(h("Practice"), p("(b) And in two weeks running, if the weeks are independent?"), sol("b"))).toEqual([]);
});
test("answers to a list of short ones aren't a problem, and exams are told apart", () => {
  expect(found(p("Ten short questions about the harbor, each with one word to fill in?"), sol("a", "Answers"))).toEqual([]);
  const [a, b, c] = drills(book(["Ferries", [box("case", "", [p("What does a lighthouse keeper write down each night?")], { from: "Past comp exam" }), sol("a"), box("case", "", [p("How deep is the water at the northern quay?")], { from: "Homework" }), sol("b")]], ["Final review", [p("Which of the two quays is the busier one?"), sol("c")]]));
  expect([a!.exam, b!.exam, c!.exam]).toEqual([true, false, true]);
});

const drill = (id: string, chapter: string, exam = false): Drill => ({ items: [`${id}:`], chapter, section: `${chapter}.1`, before: [], asks: [], solved: [], exam });
const ids = (list: Drill[]) => list.map((d) => idOf(d).slice(0, -1));

test("missed ones come first, then new ones, then right ones with the oldest first", () => {
  const all = [drill("right new", "x"), drill("right old", "y"), drill("right exam", "x", true), drill("new", "x"), drill("new exam", "y", true), drill("missed", "y"), drill("half", "x")];
  all[6]!.items.push("half b:");
  const marks = { "right new:": "right", "right old:": "right", "right exam:": "right", "missed:": "missed", "half:": "right" } as const;
  const order = ids(deal(all, marks, { "right new:": 9, "right old:": 2, "right exam:": 10 }, "all"));
  expect([order[0], order[1], order[2], ...order.slice(3).filter((i) => i.startsWith("right"))]).toEqual(["missed", "new exam", order[2]!, "right exam", "right old", "right new"]);
  expect(order.slice(2, 4).sort()).toEqual(["half", "new"]);
  expect(deal(all, marks, {}, "short")).toHaveLength(5);
});
test("new ones are spread across the chapters", () => {
  const all = [..."abcdefgh"].map((i) => drill(i, "big")).concat(drill("i", "small"), drill("j", "tiny"));
  for (let i = 0; i < 20; i++) expect(new Set(deal(all, {}, {}, "short").slice(0, 3).map((d) => d.chapter)).size).toBe(3);
});

const sitting = (more: Partial<Sitting> = {}): Sitting => ({ chapters: ["x"], length: "short", cards: [], left: ["a:", "b:"], dealt: 0, all: ["a:", "b:"], first: {}, typed: "half a thought", shown: true, ...more });
test("a missed one comes back once, and the first answer counts", () => {
  let s = answered(sitting(), false);
  expect(s).toMatchObject({ left: ["b:", "a:"], first: { "a:": "missed" }, typed: "", shown: false });
  s = answered(s, true);
  expect(answered(s, false)).toMatchObject({ left: [], first: { "a:": "missed", "b:": "right" } });
  expect(answered(s, true).first["a:"]).toBe("missed");
  expect(turned(sitting({ cards: ["tide", "quay"] }), false).cards).toEqual(["quay", "tide"]);
});
test("it's picked up where it was, without what's gone from the book", () => {
  const all = [drill("a", "x")], kept = JSON.stringify(sitting({ cards: ["tide", "gone"], first: { "z:": "right" } }));
  expect(resumed(kept, all, ["tide"])).toMatchObject({ left: ["a:"], all: ["a:"], cards: ["tide"], first: {}, typed: "half a thought" });
  expect([resumed(kept, [], []), resumed(null, all, []), resumed("{", all, []), resumed("{}", all, [])]).toEqual([null, null, null, null]);
});
test("the weakest chapter is listed first", () => {
  expect(tally(sitting({ first: { "a:": "right", "b:": "missed", "c:": "right" } }), [drill("a", "x"), drill("b", "y"), drill("c", "y"), drill("d", "z")])).toEqual([{ chapter: "y", right: 1, of: 2 }, { chapter: "x", right: 1, of: 1 }]);
});
test("an exam leads to its course's primer, if it has problems", () => {
  const counts = outline(book(["Ferries", [p("How many ferries cross in a day, on average?"), sol("a")]], ["Plain", [p("Nothing to solve.")]])).chapters.map((c) => c.problems);
  expect(counts).toEqual([1, 0]);
  const chapter = (problems: number) => ({ id: "c", title: "C", sections: 1, done: 0, problems, next: "c.1", minutes: 1 });
  const courses = [{ code: "A", term: "Spring 2027", title: "", books: [{ id: "deck", title: "", slides: true as const, chapters: [chapter(3)] }, { id: "b", title: "", chapters: [chapter(1)] }] }, { code: "B", term: "Spring 2027", title: "", books: [{ id: "none", title: "", chapters: [chapter(0)] }] }];
  expect([rehearsal({ code: "A", term: "Spring 2027" }, courses)?.id, rehearsal({ code: "B", term: "Spring 2027" }, courses), rehearsal({ code: "A", term: "Fall 2026" }, courses), rehearsal(null, courses)]).toEqual(["b", undefined, undefined, undefined]);
});
test("marks come with when they were given", () => {
  const home = mkdtempSync(join(tmpdir(), "rehearse-")), store = new Store(home), before = Date.now();
  afterAll(() => { store.close(); rmSync(home, { recursive: true }); });
  store.setMark("b", "a:", "right");
  const { marks, marked } = store.saved("b");
  expect(marks).toEqual({ "a:": "right" });
  expect(marked["a:"]).toBeGreaterThanOrEqual(before);
});
