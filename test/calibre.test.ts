/** Calibre's library is read and never changed, and an EPUB in it can be brought in. */
import { Database } from "bun:sqlite";
import { afterAll, beforeAll, expect, test } from "bun:test";
import { mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, statSync, symlinkSync, utimesSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { serve } from "../server/index";
import type { Book, CalibreBook, Imported } from "../server/types";
import { zip } from "../server/zip";

const home = mkdtempSync(join(tmpdir(), "superbooks-")), library = join(home, "Calibre Library");
let app: ReturnType<typeof serve>, base: string;
const get = async (path: string) => (await fetch(base + path)).json() as any;
const bring = (id: number | string) => fetch(`${base}/api/calibre/${id}`, { method: "PUT" });
const list = async () => (await get("/api/calibre")).books as CalibreBook[];
const named = async (title: string) => (await list()).find((b) => b.title === title)!;
const point = (calibre: string) => writeFileSync(join(home, "import.json"), JSON.stringify({ calibre }));

async function epub(title: string): Promise<Uint8Array> {
  const files: [string, string][] = [
    ["META-INF/container.xml", `<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="book.opf"/></rootfiles></container>`],
    ["book.opf", `<package xmlns="http://www.idpf.org/2007/opf" xmlns:dc="http://purl.org/dc/elements/1.1/"><metadata><dc:title>${title}</dc:title><dc:creator>nobody</dc:creator></metadata><manifest><item id="a" href="a.xhtml" media-type="application/xhtml+xml"/></manifest><spine><itemref idref="a"/></spine></package>`],
    ["a.xhtml", `<html xmlns="http://www.w3.org/1999/xhtml"><head><title>x</title></head><body><h1>Chapter 1</h1><p>The words of it.</p></body></html>`],
  ];
  return new Uint8Array(await new Response(zip((async function* () { for (const f of files) yield f; })())).arrayBuffer());
}
// A picture of one color, 2 across and 3 down, that Calibre would have as its cover.
const COVER = Buffer.from("424d4e000000000000003600000028000000020000000300000001001800000000001800000000000000000000000000000000000000" + "3232c83232c80000".repeat(3), "hex");

beforeAll(async () => {
  mkdirSync(library, { recursive: true });
  const db = new Database(join(library, "metadata.db"));
  db.run(`CREATE TABLE books (id INTEGER PRIMARY KEY, uuid TEXT, title TEXT, path TEXT, has_cover BOOL, timestamp TEXT, last_modified TEXT, series_index REAL DEFAULT 1.0, pubdate TEXT)`);
  for (const t of ["authors", "series", "tags"]) db.run(`CREATE TABLE ${t} (id INTEGER PRIMARY KEY, name TEXT)`);
  for (const [t, c] of [["authors", "author"], ["series", "series"], ["tags", "tag"]]) db.run(`CREATE TABLE books_${t}_link (id INTEGER PRIMARY KEY, book INTEGER, ${c} INTEGER)`);
  db.run(`CREATE TABLE data (id INTEGER PRIMARY KEY, book INTEGER, format TEXT, name TEXT)`);
  db.run(`CREATE TABLE identifiers (id INTEGER PRIMARY KEY, book INTEGER, type TEXT, val TEXT)`);
  db.run("INSERT INTO identifiers (book, type, val) VALUES (6, 'google', 'x'), (6, 'isbn', '0-688-08599-7'), (8, 'isbn', '123')");
  const add = (id: number, title: string, path: string, formats: string[], cover = 0) => {
    db.run("INSERT INTO books VALUES (?, ?, ?, ?, ?, '2025-12-07 20:32:37.235793+00:00', '2026-02-06 16:05:08+00:00', 2.0, ?)", [id, `uuid-${id}`, title, path, cover, id === 6 ? "2011-06-15 12:00:00+00:00" : "0101-01-01 00:00:00+00:00"]);
    for (const f of formats) db.run("INSERT INTO data (book, format, name) VALUES (?, ?, 'file')", [id, f]);
  };
  add(1, "A Good Title: And More", "Ann/Good (1)", ["PDF", "EPUB"], 1);
  add(2, "Only Paper", "Ann/Paper (2)", ["PDF"]);
  add(3, "Gone", "Ann/Gone (3)", ["EPUB"]);
  add(4, "Outside", "../outside", ["EPUB"], 1);
  add(5, "Linked", "Ann/Linked (5)", ["EPUB"]);
  add(6, "A Report", "Ann/Report (6)", ["PDF"]);
  add(7, "Linked Report", "Ann/Linked (7)", ["PDF"]);
  add(8, "Not One", "Ann/Not (8)", ["PDF"]);
  for (const [i, n] of [[5, "Alexis de Tocqueville"], [6, "World Bank"], [1, "Reader| Ann"], [2, "Bo Writer"], [3, "Unknown"], [4, "King| Jr."]] as const) db.run("INSERT INTO authors VALUES (?, ?)", [i, n]);
  for (const [b, a] of [[1, 1], [1, 2], [2, 3], [3, 4], [6, 5], [6, 6], [6, 1]] as const) db.run("INSERT INTO books_authors_link (book, author) VALUES (?, ?)", [b, a]);
  db.run("INSERT INTO series VALUES (1, 'Good Books')"); db.run("INSERT INTO books_series_link (book, series) VALUES (1, 1)");
  db.run("INSERT INTO tags VALUES (1, 'History'), (2, 'Art')"); db.run("INSERT INTO books_tags_link (book, tag) VALUES (1, 1), (1, 2)");
  db.close();
  const bytes = await epub("a_bad_title_v2");
  for (const d of ["Ann/Report (6)", "Ann/Linked (7)", "Ann/Not (8)", "Ann/Good (1)", "Ann/Linked (5)", "../outside"]) mkdirSync(join(library, d), { recursive: true });
  writeFileSync(join(library, "Ann/Good (1)/file.epub"), bytes); writeFileSync(join(library, "Ann/Good (1)/cover.jpg"), COVER);
  writeFileSync(join(home, "outside/file.epub"), bytes); writeFileSync(join(home, "outside/cover.jpg"), COVER);
  symlinkSync(join(home, "outside/file.epub"), join(library, "Ann/Linked (5)/file.epub"));
  writeFileSync(join(library, "Ann/Good (1)/file.pdf"), "%PDF-1.4 good"); writeFileSync(join(library, "Ann/Report (6)/file.pdf"), "%PDF-1.4 report"); writeFileSync(join(library, "Ann/Not (8)/file.pdf"), "words");
  writeFileSync(join(home, "outside/file.pdf"), "%PDF-1.4 secret"); symlinkSync(join(home, "outside/file.pdf"), join(library, "Ann/Linked (7)/file.pdf"));
  utimesSync(join(library, "Ann/Report (6)/file.pdf"), 1000, 1000);
  point(library);
  app = serve(0, home); base = `http://127.0.0.1:${app.server.port}`;
});
afterAll(async () => { await app.stop(); rmSync(home, { recursive: true }); });

/** Everything in the library: each file, what's in it, and when it changed. */
const state = () => (readdirSync(library, { recursive: true }) as string[]).sort().map((f) => { const s = statSync(join(library, f)); return [f, s.mtimeMs, s.isFile() ? Bun.hash(readFileSync(join(library, f))).toString() : ""]; });

test("lists what's in Calibre, and only offers the EPUBs that are really there", async () => {
  expect(await named("A Good Title: And More")).toMatchObject({ author: "Ann Reader and Bo Writer", series: "Good Books 2", tags: ["Art", "History"], formats: ["EPUB", "PDF"], epub: true, added: Date.UTC(2025, 11, 7, 20, 32, 37) });
  expect(await named("Only Paper")).toMatchObject({ author: "", epub: false, cover: null });
  expect(await named("Gone")).toMatchObject({ author: "King, Jr.", epub: false });
  expect(JSON.stringify(await get("/api/calibre"))).not.toContain("Ann/Good");
});

test("never leaves the library's folder", async () => {
  for (const title of ["Outside", "Linked"]) { const b = await named(title); expect(b.epub).toBe(false); expect((await bring(b.id)).status).toBe(404); }
  expect((await fetch(`${base}/api/calibre/4/cover`)).status).toBe(404);
  for (const id of ["99", "-1", "1e0", "x"]) expect((await bring(id)).status).toBe(404);
});

test("brings a book in with Calibre's title, authors and cover, and changes nothing there", async () => {
  const before = state();
  expect((await fetch(`${base}/api/calibre/1/cover`)).headers.get("content-type")).toBe("image/jpeg");
  const { id } = await (await bring(1)).json() as { id: string };
  const now = await get(`/api/imports/${id}`) as Imported;
  expect(now).toMatchObject({ state: "ready", title: "A Good Title: And More", author: "Ann Reader and Bo Writer", cover: "own", calibre: true, twin: null });
  expect((await named("A Good Title: And More")).here).toBeUndefined();
  const { id: to } = await (await fetch(`${base}/api/imports/${id}/add`, { method: "PUT", body: JSON.stringify({ title: "Another Name", author: "", folder: "", cover: "own" }) })).json() as { id: string };
  const png = readFileSync(join(home, "books", to, "fig/cover.png"));
  expect([png.readUInt32BE(16), png.readUInt32BE(20)]).toEqual([2, 3]);
  expect(await get(`/api/books/${to}`) as Book).toMatchObject({ title: "Another Name", calibre: "uuid-1" });
  expect((await named("A Good Title: And More")).here).toBe(to);      // though it's called something else here
  expect(state()).toEqual(before);
});

test("a PDF without an EPUB goes to the documents, and changes nothing there", async () => {
  const before = state(), pages = [[[700, "Rivers rise in spring."]]], tag = async (id: number) => (await fetch(`${base}/api/calibre/${id}/pdf`)).headers.get("etag") ?? "";
  const put = async (id: number, body: any = pages, version?: string) => fetch(`${base}/api/calibre/${id}/pdf`, { method: "PUT", headers: { "if-match": version ?? await tag(id) }, body: JSON.stringify(body) });
  // One with an EPUB belongs on the shelf, and a file that's gone or leads elsewhere isn't offered.
  expect((await list()).filter((b) => b.pdf).map((b) => b.title).sort()).toEqual(["A Report", "Not One"]);
  for (const id of [1, 2, 7]) { expect((await put(id)).status).toBe(404); expect((await fetch(`${base}/api/calibre/${id}/pdf`)).status).toBe(404); }
  expect([(await put(6, "x")).status, (await put(8)).status, await get("/api/papers")]).toEqual([400, 422, []]);
  expect(await (await fetch(`${base}/api/calibre/6/pdf`)).text()).toBe("%PDF-1.4 report");

  // The text of one file isn't kept with another that took its place.
  const old = await tag(6), file = [...new Bun.Glob("**/*.pdf").scanSync({ cwd: library, absolute: true })].find((f) => readFileSync(f, "utf8") === "%PDF-1.4 report")!, when = statSync(file);
  writeFileSync(file, "%PDF-1.4 another");
  for (const version of [old, ""]) expect((await put(6, pages, version)).status).toBe(409);
  expect(await get("/api/papers")).toEqual([]);
  writeFileSync(file, "%PDF-1.4 report"); utimesSync(file, when.atime, when.mtime);

  const { paper } = await (await put(6)).json() as any;
  // Its ISBN comes along, but nothing is looked up by it.
  expect(paper).toMatchObject({ title: "A Report", isbn: "9780688085995", publisher: "", year: "2011", doc: true, calibre: "uuid-6", authors: [{ family: "de Tocqueville", given: "Alexis" }, { family: "World Bank", given: "" }, { family: "Reader", given: "Ann" }] });
  expect(paper.pdf).toBeGreaterThan(Date.now() - 60_000);      // when it came here, not the file's own date
  expect(await (await fetch(`${base}/api/papers/${paper.id}/pdf`)).text()).toBe("%PDF-1.4 report");
  expect((await get("/api/find?q=rivers")).books).toMatchObject([{ id: `papers/${paper.id}` }]);
  expect(await (await put(6)).json()).toEqual({ had: paper.id });

  // It's still that one under another name, and in the papers.
  await fetch(`${base}/api/papers/${paper.id}`, { method: "PUT", body: JSON.stringify({ ...paper, title: "Renamed", doc: false }) });
  expect((await named("A Report")).here).toBe(`papers/${paper.id}`);
  await fetch(`${base}/api/papers/${paper.id}`, { method: "DELETE" });
  expect((await named("A Report")).here).toBeUndefined();
  expect(state()).toEqual(before);
});

test("keeps Calibre's names when the preview is corrected", async () => {
  const { id } = await (await bring(1)).json() as { id: string };
  await get(`/api/imports/${id}`);
  const fixed = await (await fetch(`${base}/api/imports/${id}/fix`, { method: "PUT", body: JSON.stringify({ block: "c1.1.1", kind: "quote", all: false }) })).json() as any;
  expect(fixed.now).toMatchObject({ title: "A Good Title: And More", author: "Ann Reader and Bo Writer", cover: "own", twin: { same: true } });
  await fetch(`${base}/api/imports/${id}`, { method: "DELETE" });
});

test("sees what's new in Calibre, waits its turn, and says when there's no library", async () => {
  const db = new Database(join(library, "metadata.db"));
  db.run("UPDATE books SET title = 'Only on Paper' WHERE id = 2");
  expect(await named("Only on Paper")).toBeDefined();
  db.run("UPDATE books SET title = 'Paper Only' WHERE id = 2");
  db.run("BEGIN EXCLUSIVE");
  expect(await get("/api/calibre")).toEqual({ problem: "busy" });
  db.run("COMMIT"); db.close();
  expect(await named("Paper Only")).toBeDefined();
  point(join(home, "nowhere"));
  expect(await get("/api/calibre")).toEqual({ problem: "none" });
  point(library);
});

test("sees what Calibre keeps in the file beside its database", async () => {
  const other = join(home, "Other Library");
  mkdirSync(other); writeFileSync(join(other, "metadata.db"), readFileSync(join(library, "metadata.db")));
  const db = new Database(join(other, "metadata.db"));
  db.run("PRAGMA journal_mode = WAL"); db.run("UPDATE books SET title = 'Before' WHERE id = 2");
  point(other);
  try {
    expect((await list()).find((b) => b.id === 2)!.title).toBe("Before");
    db.run("UPDATE books SET title = 'After' WHERE id = 2");
    expect((await list()).find((b) => b.id === 2)!.title).toBe("After");
  } finally { db.close(); point(library); }
});

test("a book that came from Calibre is that one, and no other with its title", async () => {
  mkdirSync(join(home, "books", "x"), { recursive: true });
  const shelve = (calibre?: string) => writeFileSync(join(home, "books", "x", "book.json"), JSON.stringify({ id: "x", title: "Outside", author: "", edition: "", calibre, pageOffset: 0, answers: {}, answersIntro: [], chapters: [{ id: "1", label: "", title: "One", sections: [{ id: "1.1", title: "One", page: 1, blocks: [] }] }] }));
  shelve(); expect((await named("Outside")).here).toBe("x");
  await Bun.sleep(5);
  shelve("uuid-of-another"); expect((await named("Outside")).here).toBeUndefined();
  rmSync(join(home, "books", "x"), { recursive: true });
});
