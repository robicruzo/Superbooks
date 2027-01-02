import { afterAll, beforeAll, expect, test } from "bun:test";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { bookMarkdown, fileName } from "../server/export";
import { serve } from "../server/index";
import { ahead, AVERAGE, before, brief, lasting, left, nothing, pace, plausible, size } from "../server/pace";
import type { Book, BookSummary } from "../server/types";
import { sortBooks, sortFolders } from "../web/src/lib/sort";

const words = (n: number) => Array(n).fill("word").join(" ");
const p = (id: string, text: string, more = {}) => ({ t: "p", id, page: 1, r: [[text, ""]], ...more });
const book = (id: string, folder?: string) => ({
  id, title: `The ${id}: A Study`, author: "Ann Lee", edition: "1", pageOffset: 0, folder, answers: {}, answersIntro: [], terms: { n1: { term: "1", def: [["See ", ""], ["Emma", "i"]] } },
  chapters: [{ id: "a", label: "Chapter 1", title: "One", part: null, epigraph: null, sections: [
    { id: "a.1", title: "One", page: 1, blocks: [p("a.1.1", words(100)), p("a.1.2", words(300)), p("a.1.3", words(50), { fn: 1 })] },
    { id: "a.2", title: "Two", page: 1, blocks: [{ t: "p", id: "a.2.1", page: 1, r: [["A *star* and ", ""], ["very ", "i"], ["odd", "i"], ["1", "sup term:n1"], [" end", ""]] }, { t: "table", id: "a.2.2", page: 1, rows: [[[["x|y", ""]], [["z", ""]]], [[["1", ""]]]] }] }] },
    { id: "i", label: "", title: "Index", part: null, epigraph: null, sections: [{ id: "i.1", title: "Index", page: 1, extra: 1, blocks: [p("i.1.1", words(900))] }] }],
}) as unknown as Book;

const home = mkdtempSync(join(tmpdir(), "superbooks-"));
let app: ReturnType<typeof serve>, base: string;
beforeAll(() => {
  for (const b of [book("alpha", "Shelf/Inner"), book("beta")]) { mkdirSync(join(home, "books", b.id), { recursive: true }); writeFileSync(join(home, "books", b.id, "book.json"), JSON.stringify(b)); }
  app = serve(0, home); base = `http://127.0.0.1:${app.server.port}/api`;
});
afterAll(async () => { await app.stop(); rmSync(home, { recursive: true }); });
const put = (path: string, body: unknown) => fetch(base + path, { method: "PUT", body: JSON.stringify(body) });

test("the next section's length is a rough one, and left out where it would mislead", () => {
  const b = book("gamma"), [one, , index] = b.chapters.flatMap((c) => c.sections);
  expect([ahead(b, one!, 100), ahead(b, one!, 13), ahead(b, index!, 100)]).toEqual([4, 30, null]);
  expect(ahead({ ...b, reference: true } as unknown as Book, one!, 100)).toBeNull();
  const task = { ...one!, blocks: [...one!.blocks, { t: "box", id: "x", page: 1, kind: "exercise", title: "", blocks: [] }] } as unknown as typeof one;
  expect(ahead(b, task!, 100)).toBeNull();
});

test("a pace starts from the average reader's and moves to yours", () => {
  expect(pace(nothing())).toBeCloseTo(AVERAGE);
  const slow = { seconds: 0, days: 1, words: 20_000, paced: 20_000 / 100 * 60 };
  expect(pace(slow)).toBeGreaterThan(100);
  expect(pace(slow)).toBeLessThan(110);
  expect(pace(slow, nothing())).toBeCloseTo(pace(slow));
  expect(plausible(100, 25)).toBe(true);
  expect(plausible(100, 2)).toBe(false);      // skipped through
  expect(plausible(100, 900)).toBe(false);      // left open
  expect(plausible(2, 10)).toBe(true);
});

test("counts what's left, without footnotes and the index", () => {
  const b = book("x"), two = left(b, new Set(["a.1"]));
  expect(size(b).words - two).toBe(400);
  expect(before(b, "a.1", "a.1.2")).toBe(100);
  expect(left(b, new Set(), "a.1", "a.1.2")).toBe(size(b).words - 100);
  expect(left(b, new Set(), null, null, ["a.1"]) + left(b, new Set(["a.1"]))).toBe(size(b).words);
  expect([lasting(0.2), lasting(59.7), lasting(383, true), lasting(383), brief(70)]).toEqual(["under a minute", "1 h", "6 h 25 min", "6 h 23 min", "1 min 10 s"]);
});

test("a sitting saved twice counts once, and a bad one not at all", async () => {
  const s = { day: 20000, seconds: 60, words: 200, paced: 50 };
  await put("/time/alpha/s1", s);
  await put("/time/alpha/s1", { ...s, seconds: 90 });
  await put("/time/alpha/s2", { ...s, day: 20001 });
  await put("/time/beta/s3", s);
  expect((await put("/time/alpha/s4", { ...s, seconds: -5 })).status).toBe(400);
  const { time, all } = await (await fetch(`${base}/saved/alpha`)).json() as any;
  expect(time).toEqual({ seconds: 150, days: 2, words: 400, paced: 100 });
  expect(all).toEqual({ seconds: 210, days: 2, words: 600, paced: 150 });
  const [a] = await (await fetch(`${base}/books`)).json() as BookSummary[];
  expect(a).toMatchObject({ id: "alpha", time, read: null });
  expect(Date.now() - a!.added).toBeLessThan(60_000);
});

test("a book becomes Markdown, with its notes as footnotes", () => {
  const md = bookMarkdown(book("x"));
  expect(md).toContain("## Chapter 1: One\n");
  expect(md).toContain("A \\*star\\* and *very odd*[^1] end");
  expect(md).toContain("[^1]: See *Emma*");
  expect(md).toContain("| x\\|y | z |\n| --- | --- |\n| 1 |  |");
  expect(fileName("1177 B.C.: The / Year?")).toBe("1177 B.C. - The - Year");
});

test("exports a folder, or the library, as a zip", async () => {
  const names = async (q: string) => {
    const file = join(home, "out.zip"), r = await fetch(`${base}/export?${q}`);
    if (!r.ok) return r.status;
    writeFileSync(file, new Uint8Array(await r.arrayBuffer()));
    expect(Bun.spawnSync(["unzip", "-tq", file]).exitCode).toBe(0);
    return Bun.spawnSync(["unzip", "-Z1", file]).stdout.toString().trim().split("\n");
  };
  expect(await names("what=text")).toEqual(["Shelf/Inner/The alpha - A Study.md", "The beta - A Study.md"]);
  expect(await names("what=text&folder=Shelf")).toEqual(["Shelf/Inner/The alpha - A Study.md"]);
  expect(await names("what=notes")).toBe(404);
  await put("/notes/beta/a", { body: "Mine" });
  expect(await names("what=notes")).toEqual(["The beta - A Study.md"]);
  expect(await names("what=notes&folder=Shelf")).toBe(404);
  expect(await names("what=text&folder=Nowhere")).toBe(400);
});

test("sorts books, with what can't be compared last", () => {
  const b = (title: string, author: string, more = {}) => ({ id: title, title, author, words: 1, left: 1, added: 0, read: null, time: nothing(), ...more }) as unknown as BookSummary;
  const books = [b("The Zoo", "Al Young", { words: 5, read: 2 }), b("Ant", "Bo Zed and Cy Abe", { words: 9 }), b("Bee", "Cy Abe Jr.", { words: 7, read: 9 })];
  const by = (...a: [any, boolean]) => sortBooks(books, ...a, nothing()).map((x) => x.id);
  expect(by("title", false)).toEqual(["Ant", "Bee", "The Zoo"]);
  expect(by("author", false)).toEqual(["Bee", "The Zoo", "Ant"]);
  expect(by("length", true)).toEqual(["Ant", "Bee", "The Zoo"]);
  expect(by("read", false)).toEqual(["Bee", "The Zoo", "Ant"]);
  expect(by("read", true)).toEqual(["The Zoo", "Bee", "Ant"]);
  expect(sortFolders([{ name: "A", held: [] }, { name: "B", held: books }], "read", true).map((f) => f.name)).toEqual(["B", "A"]);
});

test("a primer becomes Markdown, with LaTeX, code and where a problem is from", () => {
  const b = book("p");
  b.math = [{ m: "<math><mi>x</mi></math>", t: "\\bar{x}" }];
  b.chapters[0]!.sections[0]!.blocks = [
    { t: "p", id: "a", page: 1, r: [["Take ", ""], ["x", "math:0"], [" and ", ""], ["lm()", "code k-fu"]] },
    { t: "code", id: "b", page: 1, lang: "r", r: [["lm", "k-fu"], ["(y ~ x)\nsummary(m)", ""]] },
    { t: "box", id: "c", page: 1, kind: "case", from: "Quiz", title: "Problem 1", blocks: [] }];
  const md = bookMarkdown(b);
  expect(md).toContain("Take $\\bar{x}$ and `lm()`");
  expect(md).toContain("```r\nlm(y ~ x)\nsummary(m)\n```");
  expect(md).toContain("> **Quiz: Problem 1**");
});
