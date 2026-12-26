import { afterAll, beforeAll, expect, test } from "bun:test";
import { mkdirSync, mkdtempSync, rmSync, utimesSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { serve } from "../server/index";
import type { Backlink, Found, Target } from "../server/types";

const home = mkdtempSync(join(tmpdir(), "superbooks-"));
let app: ReturnType<typeof serve>, base: string;
function book(id: string, title: string, lines: ([string, string][] | string)[], when = 1000) {
  mkdirSync(join(home, "books", id), { recursive: true });
  const file = join(home, "books", id, "book.json");
  writeFileSync(file, JSON.stringify({ id, title, author: "Someone", edition: "", pageOffset: 0, answers: {}, answersIntro: [], chapters: [
    { id: "c1", label: "Chapter 1", title: "Opening [draft]", part: null, epigraph: null, sections: [
      { id: "c1.1", title: "Start", page: 1, blocks: lines.map((l, i) => ({ t: "p", id: `c1.1.${i + 1}`, page: 1, r: typeof l === "string" ? [[l, ""]] : l })) },
      { id: "c1.2", title: "Index", page: 2, extra: 1, blocks: [{ t: "p", id: "c1.2.1", page: 2, r: [["liberty, 4", ""]] }] }] }] }));
  utimesSync(file, when, when);
}
beforeAll(() => {
  book("one", "First Book: A Study", ["On liberty and its negative sense.", "Negative liberty comes first.", [["Thus liberty", ""], ["12", "sup"], [" ends. L’Étranger’s party.", ""]]]);
  book("two", "Second", ["A liberty taken.", "Nothing here, but art."]);
  app = serve(0, home); base = `http://127.0.0.1:${app.server.port}`;
});
afterAll(async () => { await app.stop(); rmSync(home, { recursive: true }); });
const get = async <T>(path: string, params = {}): Promise<T> => (await fetch(`${base}/api/${path}?${new URLSearchParams(params)}`)).json() as Promise<T>;
const find = (q: string, more = {}) => get<Found>("find", { q, ...more });
const note = (at: string, body: string) => fetch(`${base}/api/notes/${at}`, { method: "PUT", body: JSON.stringify({ body }) });
const to = (f: Found) => f.books.map((b) => b.passages.map((p) => p.to.split("/").at(-1)));

test("finds words in every book, the closest and most frequent first", async () => {
  expect(to(await find("liberty"))).toEqual([["c1.1.1", "c1.1.2", "c1.1.3"], ["c1.1.1"]]);
  const both = await find("negative liberty");
  expect(to(both)).toEqual([["c1.1.2", "c1.1.1"]]);
  expect(both.books[0]!.passages[0]!.text[0]).toEqual(["Negative liberty", true]);
  expect(to(await find('"negative liberty"'))).toEqual([["c1.1.2"]]);
  expect(to(await find("etranger"))).toEqual([["c1.1.3"]]);
  expect((await find("libert")).total).toBe(4);
  expect((await find("art")).total).toBe(1);      // not "party"
  expect((await find('liberty" OR (')).total).toBe(0);
  for (const q of ["", "  ", "a", "“", "*", "NEAR("]) expect((await find(q)).total).toBe(0);
  expect(to(await find("liberty", { in: "two" }))).toEqual([["c1.1.1"]]);
});

test("notices when a book changes or leaves", async () => {
  book("three", "Third", ["Old zebra."]);
  expect((await find("zebra")).total).toBe(1);
  book("three", "Third", ["New giraffe."], 2000);
  expect([(await find("zebra")).total, (await find("giraffe")).total]).toEqual([0, 1]);
  rmSync(join(home, "books", "three"), { recursive: true });
  expect((await find("giraffe")).total).toBe(0);
});

test("links notes to notes, books and passages, and back", async () => {
  await note("two/c1", "- See [“a (good) \\[x\\]”](#/one/c1.1/c1.1.2) on **freedom**\n\nAnd [First](#/one)");
  const kinds = async (q: string) => (await get<Target[]>("targets", { q, from: "one/c1" })).map((t) => `${t.kind} ${t.to}`);
  expect(await kinds("second")).toEqual(["note #/two/c1.notes", "book #/two"]);
  expect(await kinds("negative")).toEqual(["passage #/one/c1.1/c1.1.1", "passage #/one/c1.1/c1.1.2"]);
  expect((await kinds("opening"))[1]).toBe("chapter #/one/c1.1");      // its own book first
  expect(await kinds("")).toEqual(["note #/two/c1.notes"]);
  const back = await get<Backlink[]>("linked/one/c1");
  expect(back).toEqual([{ to: "#/two/c1.notes", name: "Chapter 1: Opening [draft]", book: "Second", line: "See “a (good) [x]” on freedom" }]);
  expect(await get<Backlink[]>("linked/one")).toHaveLength(1);
  expect(await get<Backlink[]>("linked/two/c1")).toEqual([]);
  expect((await find("freedom")).notes.map((n) => n.to)).toEqual(["#/two/c1.notes"]);
  expect((await find("freedom zebra")).notes).toEqual([]);
  expect(await (await fetch(`${base}/api/export/two`)).text()).toContain(`(${base}/#/one/c1.1/c1.1.2)`);
});
