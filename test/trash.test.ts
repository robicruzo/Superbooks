import { afterAll, expect, test } from "bun:test";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { serve } from "../server/index";

const home = mkdtempSync(join(tmpdir(), "superbooks-trash-")), shelf = join(home, "books");
const put = (id: string, title: string) => {
  mkdirSync(join(shelf, id), { recursive: true });
  writeFileSync(join(shelf, id, "book.json"), JSON.stringify({ id, title, folder: "Essays", author: "", edition: "", pageOffset: 0, answers: {}, answersIntro: [],
    chapters: [{ id: "1", label: "", title: "One", sections: [{ id: "1.1", title: "One", page: 1, blocks: [{ t: "p", id: "b1", page: 1, r: [[`${title} zebra`, ""]] }] }] }] }));
};
put("a", "First"); put("b", "Second");
const app = serve(0, home), base = `http://127.0.0.1:${app.server.port}/api`;
afterAll(async () => { await app.stop(); rmSync(home, { recursive: true }); });
const send = async (method: string, path: string, body?: unknown) => { const r = await fetch(`${base}/${path}`, { method, body: body === undefined ? undefined : JSON.stringify(body) }); return r.ok ? await r.json() as any : r.status; };
const get = (path: string) => send("GET", path);
const ids = async () => (await get("books")).map((b: any) => b.id);

test("a deleted book is gone everywhere, and comes back with everything written in it", async () => {
  await send("PUT", "notes/a/1", { body: "My note" });
  await send("PUT", "highlights/a/h", { id: "h", section: "1.1", color: "yellow", note: "", created: 1, spans: [{ b: "b1", q: "First", s: 0, e: 5 }] });
  await send("PUT", "star/a", { on: true });
  await send("PUT", "tags/a", { tags: ["Old"] });
  await send("PUT", "done/a/1.1", { done: true });
  await send("PUT", "bookmarks/a/1", { on: true });
  await send("PUT", "last/a/1.1", { block: "b1" });
  await send("PUT", "time/a/s", { day: 20000, seconds: 60, words: 10, paced: 5 });
  await send("PUT", "folders", { do: "make", folder: "", name: "Kept" });
  await send("PUT", "folders", { do: "move", books: { a: "Kept" } });
  await send("PUT", "words/w", { id: "w", word: "zebra", def: "", pos: "", say: "", sentence: "", form: "", from: "First", at: "a/1.1/b1", created: 1, step: 0, due: 0, began: 0, known: false });
  const before = await get("saved/a"), book = readFileSync(join(shelf, "a", "book.json"), "utf8"), listed = await get("books");
  expect(before.notes).toEqual({ 1: "My note" });
  expect((await get("find?q=zebra")).total).toBe(2);

  const { trash } = await send("DELETE", "books/a");
  expect(await ids()).toEqual(["b"]);
  expect(await get("books/a")).toBe(404);
  expect((await get("find?q=zebra")).total).toBe(1);
  expect(await get("tags")).toEqual([]);
  expect((await get("vault")).books).toEqual([]);
  expect((await get("time")).seconds).toBe(0);
  expect((await get("words"))[0].at).toBe("");
  expect(await get("folders")).toEqual(["Essays", "Kept"]);

  expect(await send("PUT", "books", { restore: trash })).toEqual({ id: "a" });
  expect(await get("saved/a")).toEqual(before);
  expect(await get("books")).toEqual(listed);
  expect(readFileSync(join(shelf, "a", "book.json"), "utf8")).toBe(book);
  expect(existsSync(join(shelf, "a", "written.json"))).toBe(false);
  expect((await get("words"))[0].at).toBe("a/1.1/b1");
  expect((await get("find?q=zebra")).total).toBe(2);
});

test("a new book with the same name starts empty, and isn't replaced", async () => {
  const { trash } = await send("DELETE", "books/a");
  put("a", "Another");
  expect((await get("saved/a")).notes).toEqual({});
  expect(await send("PUT", "books", { restore: trash })).toBe(409);
  expect((await get("books/a")).title).toBe("Another");
  const second = (await send("DELETE", "books/a")).trash;
  expect(second).not.toBe(trash);
  expect(await send("PUT", "books", { restore: trash })).toEqual({ id: "a" });
  expect((await get("saved/a")).notes).toEqual({ 1: "My note" });
});

test("only a book on the shelf can be deleted, and only one in the trash restored", async () => {
  for (const id of ["zz", "..", "%2E%2E", "..%2Fnotes", "import-abc", ".trash"]) expect(await send("DELETE", `books/${id}`)).toBeGreaterThanOrEqual(400);
  for (const restore of [null, "", "..", "../books/b", "zz"]) expect(await send("PUT", "books", { restore })).toBe(404);
  expect(await ids()).toEqual(["a", "b"]);
});

test("one that was cut short is finished or undone the next time", async () => {
  const run = (home: string, code: string) => Bun.spawnSync(["bun", "-e", `import { Store } from "./server/store"; import { Trash } from "./server/trash"; const home = ${JSON.stringify(home)}, shelf = home + "/books", store = new Store(home), trash = new Trash(home, store); ${code}`]).stdout.toString().trim();
  // It stops as a deleted book leaves the shelf or its notes go, and as one comes back.
  for (const [name, code, there] of [
    ["before it's moved", `store.written = () => process.exit(); trash.drop(shelf, "a")`, true],
    ["before it's forgotten", `store.forget = () => process.exit(); trash.drop(shelf, "a")`, false],
    ["before its notes are back", `const name = trash.drop(shelf, "a"); store.putBack = () => process.exit(); trash.restore(shelf, name)`, true],
  ] as const) {
    const home = mkdtempSync(join(tmpdir(), "superbooks-crash-"));
    mkdirSync(join(home, "books", "a"), { recursive: true });
    run(home, `store.putNote("a", "1", "My note"); ${code}`);
    const now = JSON.parse(run(home, `trash.recover(shelf); console.log(JSON.stringify(store.saved("a").notes))`));
    expect([name, existsSync(join(home, "books", "a")), now]).toEqual([name, there, there ? { 1: "My note" } : {}]);
    expect(existsSync(join(home, "books", "a", "written.json"))).toBe(false);
    if (there) run(home, `trash.drop(shelf, "a")`);
    expect(JSON.parse(run(home, `trash.restore(shelf, "a"); console.log(JSON.stringify(store.saved("a").notes))`))).toEqual({ 1: "My note" });
    rmSync(home, { recursive: true });
  }
});
