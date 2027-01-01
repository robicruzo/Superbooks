import { afterAll, beforeAll, expect, test } from "bun:test";
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { bookMarkdown } from "../server/export";
import { serve } from "../server/index";

const home = mkdtempSync(join(tmpdir(), "superbooks-"));
let app: ReturnType<typeof serve>, base: string;
const p = (id: string, text: string) => ({ t: "p", id, page: 1, r: [[text, ""]] });

beforeAll(() => {
  mkdirSync(join(home, "books", "demo"), { recursive: true });
  writeFileSync(join(home, "books", "demo", "book.json"), JSON.stringify({
    id: "demo", title: "Demo", folder: "Shelf", author: "A", edition: "1", pageOffset: 0, answers: {}, answersIntro: [],
    chapters: [{ id: "one", label: "Lesson 1", title: "First", part: null, epigraph: null, sections: [
      { id: "one.1", title: "Start", page: 1, blocks: [p("one.1.1", "Hello there"), p("one.1.2", "Second line"),
        { t: "box", id: "one.1.3", page: 1, kind: "exercise", ex: "1.1", title: "Exercise 1.1", blocks: [] }] }] },
      { id: "index", label: "", title: "Index", part: null, epigraph: null, sections: [{ id: "index.1", title: "Index", page: 2, extra: 1, blocks: [] }] }],
  }));
  app = serve(0, home); base = `http://127.0.0.1:${app.server.port}`;
});
afterAll(async () => { await app.stop(); rmSync(home, { recursive: true }); });

const put = (path: string, body: unknown, headers = {}) =>
  fetch(base + path, { method: "PUT", body: JSON.stringify(body), headers });
const mark = (id: string, b: string, q: string, note = "") =>
  ({ id, section: "one.1", spans: [{ b, s: 0, e: q.length, q }], color: "yellow", note, created: 1 });

test("saves and returns everything a reader writes", async () => {
  expect((await put("/api/highlights/demo/b", mark("b", "one.1.2", "Second"))).status).toBe(200);
  await put("/api/highlights/demo/a", mark("a", "one.1.1", "Hello", "A greeting"));
  await put("/api/notes/demo/one", { body: "My notes" });
  await put("/api/answers/demo/1.1%3A10", { body: "tenth" });
  await put("/api/answers/demo/1.1%3A2", { body: "second" });
  await put("/api/marks/demo/1.1%3A2", { mark: "missed" });
  await put("/api/marks/demo/1.1%3A10", { mark: "right" });
  await put("/api/marks/demo/1.1%3A10", { mark: null });
  await put("/api/done/demo/one.1", { done: true });
  await put("/api/last/demo/one.1", {});
  const s = await (await fetch(`${base}/api/saved/demo`)).json() as any;
  expect(s.highlights).toHaveLength(2);
  expect(s.notes.one).toBe("My notes");
  expect(s.answers["1.1:2"]).toBe("second");
  expect(s.marks).toEqual({ "1.1:2": "missed" });
  expect(s.done).toEqual(["one.1"]);
  const [b] = await (await fetch(`${base}/api/books`)).json() as any;
  expect(b).toMatchObject({ sections: 1, done: 1, last: "one.1", folder: "Shelf" });
});

test("keeps the paragraph being read, and lists what isn't finished", async () => {
  const reading = async () => await (await fetch(`${base}/api/reading`)).json() as any;
  expect(await reading()).toEqual([]);      // opened, but not read in
  await put("/api/last/demo/one.1", { block: "one.1.2" });
  expect(await reading()).toEqual([]);      // complete
  await put("/api/done/demo/one.1", { done: false });
  await put("/api/last/demo/one.1", {});      // opened again: the paragraph stays
  expect(await reading()).toEqual([{ id: "demo", title: "Demo", section: "one.1", block: "one.1.2", where: "Lesson 1, Start" }]);
  await put("/api/last/demo/index.1", {});
  expect((await reading())[0]).toMatchObject({ section: "index.1", block: "" });
  await put("/api/last/demo/one.1", {});
  await put("/api/done/demo/one.1", { done: true });
  expect((await put("/api/last/demo/one.1", { block: 5 })).status).toBe(400);
});

test("exports Markdown in book order", async () => {
  const md = await (await fetch(`${base}/api/export/demo`)).text();
  const at = ["## Lesson 1: First", "My notes", "> Hello", "A greeting", "> Second", "2. second (missed)", "10. tenth"].map((x) => md.indexOf(x));
  expect(at).toEqual([...at].sort((a, b) => a - b));
  expect(at[0]).toBeGreaterThan(-1);
  expect(await (await fetch(`${base}/api/export/demo/one`)).text()).toContain("My notes");
  expect((await fetch(`${base}/api/export/demo/none`)).status).toBe(404);
});

test("knows a course's book from the others, and hands over its files", async () => {
  const dir = join(home, "books", "stat1");
  mkdirSync(join(dir, "files"), { recursive: true });
  writeFileSync(join(dir, "files", "fat.csv"), "a,b\n1,2\n");
  writeFileSync(join(dir, "book.json"), JSON.stringify({ id: "stat1", title: "Stats", author: "STAT 1", edition: "", pageOffset: 0, answers: {}, answersIntro: [], course: { code: "STAT 1", term: "Fall 2026" },
    chapters: [{ id: "one", label: "", title: "Welcome", part: null, epigraph: null, sections: [{ id: "one.1", title: "Welcome", page: 1, blocks: [p("one.1.1", "Hi")] }, { id: "one.2", title: "Next", page: 2, blocks: [] }] }] }));
  const course = async () => ((await (await fetch(`${base}/api/books`)).json()) as { id: string; course?: object }[]).find((b) => b.id === "stat1")!.course;
  expect(await course()).toEqual({ code: "STAT 1", term: "Fall 2026", next: "Welcome" });
  await put("/api/last/stat1/one.2", {});
  expect(await course()).toMatchObject({ next: "Next" });
  const file = await fetch(`${base}/api/file/stat1/fat.csv`);
  expect(file.headers.get("content-disposition")).toContain("fat.csv");
  expect(await file.text()).toBe("a,b\n1,2\n");
  expect((await fetch(`${base}/api/file/stat1/${encodeURIComponent("../book.json")}`)).status).toBe(404);
  rmSync(dir, { recursive: true });
});

test("knows a tutorial by what it's about, and exports its code with file names", async () => {
  const dir = join(home, "books", "gleam");
  mkdirSync(dir, { recursive: true });
  writeFileSync(join(dir, "book.json"), JSON.stringify({ id: "gleam", title: "Gleamings", author: "Gleam", edition: "", pageOffset: 0, answers: {}, answersIntro: [], programming: { about: "Gleam" },
    chapters: [{ id: "one", label: "", title: "Start", part: null, epigraph: null, sections: [{ id: "one.1", title: "Hello", page: 1, blocks: [{ t: "code", id: "one.1.1", page: 1, r: [["let x: Int = 1.0", ""]], lang: "gleam", name: "src/hello.gleam", note: "This code doesn’t compile" }] }] }] }));
  const found = ((await (await fetch(`${base}/api/books`)).json()) as { id: string; programming?: object }[]).find((b) => b.id === "gleam")!;
  expect(found.programming).toEqual({ about: "Gleam", next: "Hello" });
  const text = bookMarkdown(JSON.parse(readFileSync(join(dir, "book.json"), "utf8")));
  expect(text).toContain("`src/hello.gleam`");
  expect(text).toContain("*This code doesn’t compile*");
  rmSync(dir, { recursive: true });
});

test("deletes highlights and clears completion", async () => {
  await fetch(`${base}/api/highlights/demo/a`, { method: "DELETE" });
  await put("/api/done/demo/one.1", { done: false });
  const s = await (await fetch(`${base}/api/saved/demo`)).json() as any;
  expect(s.highlights.map((h: any) => h.id)).toEqual(["b"]);
  expect(s.done).toEqual([]);
});

test("refuses bad input, other sites and paths outside the library", async () => {
  expect((await put("/api/highlights/demo/x", { id: "x" })).status).toBe(400);
  expect((await put("/api/marks/demo/1.1%3A2", { mark: "wrong" })).status).toBe(400);
  expect((await put("/api/notes/demo/one", { body: "evil" }, { origin: "https://example.com" })).status).toBe(403);
  expect((await fetch(`${base}/api/books`, { headers: { host: "evil.example" } })).status).toBe(403);
  expect((await fetch(`${base}/api/books/..%2F..`)).status).toBe(404);
  expect((await fetch(`${base}/api/fig/demo/..%2Fbook.json`)).status).toBe(404);
  await Bun.write(join(home, "books", "demo", "fig", "Figure_2.7_rev2.png"), "x");
  expect((await fetch(`${base}/api/fig/demo/Figure_2.7_rev2.png`)).status).toBe(200);
  expect((await fetch(`${base}/api/fig/demo/..png`)).status).toBe(404);
  expect((await put("/api/notes/missing/one", { body: "x" })).status).toBe(404);
});

test("keeps graphs, refuses broken ones, and exports them in words", async () => {
  const graph = { x: "Quantity", y: "Price", items: [{ t: "line", p: [[10, 90], [90, 10]], label: "D", color: "blue" }] };
  expect((await put("/api/graphs/demo/1.1%3A3", { graph })).status).toBe(200);
  expect((await put("/api/graphs/demo/1.1%3A4", { graph: { ...graph, items: [{ ...graph.items[0], p: [[10, 900]] }] } })).status).toBe(400);
  const saved = async () => (await (await fetch(`${base}/api/saved/demo`)).json() as any).graphs;
  expect(await saved()).toEqual({ "1.1:3": graph });
  expect(await (await fetch(`${base}/api/export/demo`)).text()).toContain("3. Graph of Price against Quantity: line “D” through (10, 90), (90, 10)");
  await put("/api/graphs/demo/1.1%3A3", { graph: null });
  expect(await saved()).toEqual({});
});

test("a chapter can be bookmarked, if it's in the book", async () => {
  const kept = async () => (await (await fetch(`${base}/api/saved/demo`)).json() as any).bookmarks;
  for (let i = 0; i < 2; i++) expect((await put("/api/bookmarks/demo/one", { on: true })).status).toBe(200);
  expect(await kept()).toEqual(["one"]);
  expect((await put("/api/bookmarks/demo/nowhere", { on: true })).status).toBe(400);
  expect((await put("/api/bookmarks/demo/one", { on: 1 })).status).toBe(400);
  expect((await put("/api/bookmarks/demo/one", { on: false })).status).toBe(200);
  expect(await kept()).toEqual([]);
});

test("a book that changes is read again, and more books than stay open still open", async () => {
  const own = mkdtempSync(join(tmpdir(), "superbooks-")), ids = Array.from({ length: 9 }, (_, i) => `b${i}`);
  const write = (id: string, title: string, text: string) => {
    mkdirSync(join(own, "books", id), { recursive: true });
    writeFileSync(join(own, "books", id, "book.json"), JSON.stringify({ id, title, author: "A", edition: "1", pageOffset: 0, answers: {}, answersIntro: [],
      chapters: [{ id: "a", label: "", title: "One", part: null, epigraph: null, sections: [{ id: "a.1", title: "One", page: 1, blocks: [p("a.1.1", text)] }] }] }));
  };
  for (const id of ids) write(id, `Book ${id}`, "two words");
  const s = serve(0, own), get = async (path: string) => (await fetch(`http://127.0.0.1:${s.server.port}/api/${path}`)).json() as Promise<any>;
  try {
    for (const id of [...ids, ids[0]!]) expect((await get(`books/${id}`)).chapters[0].sections[0].blocks[0].r[0][0]).toBe("two words");
    expect((await get("books")).map((b: any) => b.words)).toEqual(ids.map(() => 2));
    await Bun.sleep(5);
    write("b0", "Renamed", "now three words");
    expect((await get("books")).find((b: any) => b.id === "b0")).toMatchObject({ title: "Renamed", words: 3 });
    expect((await get("books/b0")).chapters[0].sections[0].blocks[0].r[0][0]).toBe("now three words");
  } finally { await s.stop(); rmSync(own, { recursive: true }); }
});

test("another website can't show the app inside itself", async () => {
  const r = await fetch(`${base}/`);
  expect([r.headers.get("content-security-policy"), r.headers.get("x-frame-options")]).toEqual(["frame-ancestors 'self'", "SAMEORIGIN"]);
});
