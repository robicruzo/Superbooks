import { afterAll, beforeAll, expect, test } from "bun:test";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { serve } from "../server/index";
import type { Marked } from "../server/types";

const home = mkdtempSync(join(tmpdir(), "superbooks-"));
let app: ReturnType<typeof serve>, base: string;
const p = (id: string) => ({ t: "p", id, page: 1, r: [["Some words to read here", ""]] });
const book = (id: string, title: string) => {
  mkdirSync(join(home, "books", id), { recursive: true });
  const section = (n: number) => ({ id: `c1.${n}`, title: n === 3 ? "" : `Part ${n}`, page: 1, blocks: Array.from({ length: 12 }, (_, i) => p(`c1.${n}.${i + 1}`)) });
  writeFileSync(join(home, "books", id, "book.json"), JSON.stringify({ id, title, author: "A", edition: "", pageOffset: 0, answers: {}, answersIntro: [],
    chapters: [{ id: "c1", label: "", title: "Opening", part: null, epigraph: null, sections: [1, 2, 3].map(section) }] }));
};
const put = (path: string, body: unknown) => fetch(base + path, { method: "PUT", body: JSON.stringify(body) });
const mark = (id: string, section: string, b: string, created: number, more = {}) => ({ id, section, spans: [{ b, s: 0, e: 4, q: "Some" }], color: "blue", note: "", created, ...more });
const all = async () => await (await fetch(`${base}/api/highlights`)).json() as Marked[];

beforeAll(() => {
  book("zebra", "The Zebra: A Life"); book("yak", "Yak");
  app = serve(0, home); base = `http://127.0.0.1:${app.server.port}`;
});
afterAll(async () => { await app.stop(); rmSync(home, { recursive: true }); });

test("there are none at first", async () => { expect(await all()).toEqual([]); });

test("they come by title, and in reading order within a book", async () => {
  // Made out of order, and the tenth paragraph comes after the second.
  await put("/api/highlights/zebra/a", mark("a", "c1.2", "c1.2.1", 1));
  await put("/api/highlights/zebra/b", mark("b", "c1.1", "c1.1.10", 2));
  await put("/api/highlights/zebra/c", mark("c", "c1.1", "c1.1.2", 3, { note: " Why? ", color: "green" }));
  await put("/api/highlights/zebra/d", mark("d", "c1.3", "c1.3.1", 4));
  await put("/api/highlights/yak/e", mark("e", "c1.1", "c1.1.1", 5));
  await put("/api/tags/zebra", { tags: ["animals"] });
  const now = await all();
  expect(now.map((h) => h.id)).toEqual(["e", "c", "b", "a", "d"]);
  expect(now[1]).toEqual({ id: "c", book: "zebra", name: "The Zebra", kind: "book", tags: ["animals"], where: "Part 1", to: "#/zebra/c1.1/c1.1.2", text: "Some", note: "Why?", color: "green", created: 3 });
  expect(now[4]!.where).toBe("Opening");      // a section with no title goes by its chapter
});

test("an article's and a paper's are there too", async () => {
  const { id } = await (await put("/api/articles", { url: "https://example.com/a", title: "News: today", author: "", site: "", date: "", blocks: [{ t: "p", r: [["Some words", ""]] }] })).json() as { id: string };
  await put(`/api/highlights/${id}/f`, mark("f", "a.1", "a.1.1", 6));
  const { paper } = await (await put("/api/papers", { kind: "article", authors: [], doi: "", title: "On Oxen", year: "", within: "", volume: "", issue: "", pages: "", publisher: "", url: "", abstract: "" })).json() as { paper: { id: string } };
  await put(`/api/papers/${paper.id}/groups`, { groups: ["farm"] });
  const at = (id: string, page: number) => ({ id, section: `p.${page}`, spans: [{ b: id, s: 0, e: 4, q: "Some", p: page, at: [[0.1, 0.2, 0.3, 0.02]] }], color: "yellow", note: "", created: 7 });
  for (const [id, page] of [["g", 12], ["h", 3]] as const) expect((await put(`/api/papers/${paper.id}/highlights/${id}`, at(id, page))).status).toBe(200);
  const now = await all();
  expect(now.find((h) => h.id === "f")).toMatchObject({ kind: "article", name: "News: today", where: "", to: `#/${id}/a.1/a.1.1` });
  expect(now.filter((h) => h.kind === "paper").map((h) => [h.id, h.page, h.to, h.tags])).toEqual([["h", 3, `#/papers/${paper.id}/p.3/h`, ["farm"]], ["g", 12, `#/papers/${paper.id}/p.12/g`, ["farm"]]]);
});

test("a deleted book's are gone, and come back with it", async () => {
  const { trash } = await (await fetch(`${base}/api/books/yak`, { method: "DELETE" })).json() as { trash: string };
  expect((await all()).some((h) => h.book === "yak")).toBe(false);
  expect((await put("/api/books", { restore: trash })).status).toBe(200);
  expect((await all()).some((h) => h.id === "e")).toBe(true);
});
