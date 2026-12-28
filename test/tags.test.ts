import { afterAll, expect, test } from "bun:test";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { serve } from "../server/index";

const home = mkdtempSync(join(tmpdir(), "superbooks-tags-"));
for (const id of ["a", "b", "c"]) {
  mkdirSync(join(home, "books", id), { recursive: true });
  writeFileSync(join(home, "books", id, "book.json"), JSON.stringify({ id, title: id, author: "", edition: "", pageOffset: 0, answers: {}, answersIntro: [], chapters: [] }));
}
const app = serve(0, home), base = `http://127.0.0.1:${app.server.port}/api`;
afterAll(async () => { await app.stop(); rmSync(home, { recursive: true }); });
const put = async (path: string, body: unknown) => (await fetch(`${base}/${path}`, { method: "PUT", body: JSON.stringify(body) })).status;
const get = async (path: string) => (await fetch(`${base}/${path}`)).json() as any;
const tags = async () => Object.fromEntries((await get("books")).map((b: any) => [b.id, b.tags]));

test("a star can be put on a book and taken off", async () => {
  expect(await put("star/a", { on: true })).toBe(200);
  expect((await get("books")).map((b: any) => b.star)).toEqual([true, false, false]);
  expect((await get("saved/a")).star).toBe(true);
  expect(await put("star/a", { on: false })).toBe(200);
  expect((await get("saved/a")).star).toBe(false);
  expect(await put("star/a", { on: 1 })).toBe(400);
  expect(await put("star/zz", { on: true })).toBe(404);
});

test("tags are kept with one spelling, and can be given to many books, renamed and deleted", async () => {
  expect(await put("tags/a", { tags: ["Philosophy", "Éthique"] })).toBe(200);
  expect(await put("tags/b", { tags: ["philosophy", "éthique", "PHILOSOPHY"] })).toBe(200);
  expect(await tags()).toEqual({ a: ["Éthique", "Philosophy"], b: ["Éthique", "Philosophy"], c: [] });
  expect(await get("tags")).toEqual(["Éthique", "Philosophy"]);
  expect(await put("tags", { do: "set", tag: "philosophy", books: ["b", "c"] })).toBe(200);
  expect(await tags()).toEqual({ a: ["Éthique"], b: ["Éthique", "Philosophy"], c: ["Philosophy"] });
  expect(await put("tags", { do: "rename", tag: "Philosophy", name: "éthique" })).toBe(409);
  expect(await put("tags", { do: "rename", tag: "Philosophy", name: "philosophy" })).toBe(200);
  expect((await tags()).c).toEqual(["philosophy"]);
  expect(await put("tags", { do: "delete", tag: "Éthique" })).toBe(200);
  expect(await tags()).toEqual({ a: [], b: ["philosophy"], c: ["philosophy"] });
  expect(await put("tags/b", { tags: [] })).toBe(200);
  expect((await get("saved/b")).tags).toEqual([]);
  for (const bad of [null, { do: "set", tag: " x", books: [] }, { do: "set", tag: "x", books: ["zz"] }, { do: "rename", tag: "None", name: "x" }, { do: "delete", tag: "None" }]) expect(await put("tags", bad)).toBe(400);
  for (const bad of [["a,b"], [""], ["x".repeat(41)], "x"]) expect(await put("tags/a", { tags: bad })).toBe(400);
});
