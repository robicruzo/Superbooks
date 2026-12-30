import { afterAll, expect, test } from "bun:test";
import { mkdirSync, mkdtempSync, rmSync, utimesSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { serve } from "../server/index";

const home = mkdtempSync(join(tmpdir(), "superbooks-folders-"));
for (const [id, folder] of [["a", null], ["b", "Fiction/Russian"], ["c", "Fiction/Russian"], ["d", "Econ"]] as const) {
  mkdirSync(join(home, "books", id), { recursive: true });
  writeFileSync(join(home, "books", id, "book.json"), JSON.stringify({ id, title: id, folder, author: "", edition: "", pageOffset: 0, answers: {}, answersIntro: [], chapters: [] }));
}
const app = serve(0, home), base = `http://127.0.0.1:${app.server.port}/api`;
afterAll(async () => { await app.stop(); rmSync(home, { recursive: true }); });
const change = async (body: unknown) => {
  const r = await fetch(`${base}/folders`, { method: "PUT", body: JSON.stringify(body) });
  if (!r.ok) return r.status;
  const { books, folders } = await r.json() as any;
  return [folders, Object.fromEntries(books.map((b: any) => [b.id, b.folder ?? ""]))];
};

test("folders can be made, filled, renamed and deleted without losing a book", async () => {
  expect(await (await fetch(`${base}/folders`)).json()).toEqual(["Econ", "Fiction", "Fiction/Russian"]);
  expect(await change({ do: "make", folder: "Fiction", name: "Short" })).toEqual([["Econ", "Fiction", "Fiction/Russian", "Fiction/Short"], { a: "", b: "Fiction/Russian", c: "Fiction/Russian", d: "Econ" }]);
  // A folder stays when its last book leaves.
  expect(await change({ do: "move", books: { a: "Fiction/Short", d: "" } })).toEqual([["Econ", "Fiction", "Fiction/Russian", "Fiction/Short"], { a: "Fiction/Short", b: "Fiction/Russian", c: "Fiction/Russian", d: "" }]);
  expect((await (await fetch(`${base}/books/a`)).json() as any).folder).toBe("Fiction/Short");
  expect(await change({ do: "rename", folder: "Fiction", name: "Novels" })).toEqual([["Econ", "Novels", "Novels/Russian", "Novels/Short"], { a: "Novels/Short", b: "Novels/Russian", c: "Novels/Russian", d: "" }]);
  expect(await change({ do: "rename", folder: "Novels", name: "novels" })).toEqual([["Econ", "novels", "novels/Russian", "novels/Short"], { a: "novels/Short", b: "novels/Russian", c: "novels/Russian", d: "" }]);
  expect(await change({ do: "delete", folder: "novels" })).toEqual([["Econ", "Russian", "Short"], { a: "Short", b: "Russian", c: "Russian", d: "" }]);
  expect(await change({ do: "delete", folder: "Short" })).toEqual([["Econ", "Russian"], { a: "", b: "Russian", c: "Russian", d: "" }]);
});

test("refuses names in use and places that don't exist", async () => {
  expect(await change({ do: "make", folder: "", name: "econ" })).toBe(409);
  expect(await change({ do: "rename", folder: "Russian", name: "Econ" })).toBe(409);
  for (const bad of [null, {}, { do: "make", folder: "", name: " " }, { do: "make", folder: "", name: "a/b" }, { do: "make", folder: "Nowhere", name: "x" },
    { do: "delete", folder: "" }, { do: "delete", folder: "Nowhere" }, { do: "move", books: { zz: "Econ" } }, { do: "move", books: { a: "Nowhere" } }]) expect(await change(bad)).toBe(400);
});

test("a book that changed is read again", async () => {
  const file = join(home, "books", "a", "book.json"), title = async () => (await (await fetch(`${base}/books`)).json() as any[]).find((b) => b.id === "a").title;
  expect(await title()).toBe("a");
  writeFileSync(file, (await Bun.file(file).text()).replace('"title":"a"', '"title":"New"')); utimesSync(file, new Date(), new Date(Date.now() + 5000));
  expect(await title()).toBe("New");
});
