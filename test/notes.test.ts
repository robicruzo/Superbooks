import { afterAll, beforeAll, expect, test } from "bun:test";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { mark } from "../server/address";
import { serve } from "../server/index";
import type { Backlink, Found, Target, Vault } from "../server/types";
import { colors } from "../web/src/lib/code";

const home = mkdtempSync(join(tmpdir(), "superbooks-")), dir = join(home, "notes");
let app: ReturnType<typeof serve>, base: string;
beforeAll(() => {
  mkdirSync(join(home, "books", "one"), { recursive: true });
  writeFileSync(join(home, "books", "one", "book.json"), JSON.stringify({ id: "one", title: "One", author: "Someone", edition: "", pageOffset: 0, answers: {}, answersIntro: [], chapters: [{ id: "c1", label: "", title: "Start", part: null, epigraph: null, sections: [{ id: "c1.1", title: "Start", page: 1, blocks: [{ t: "p", id: "c1.1.1", page: 1, r: [["Text.", ""]] }] }] }] }));
  app = serve(0, home); base = `http://127.0.0.1:${app.server.port}/api`;
});
afterAll(async () => { await app.stop(); rmSync(home, { recursive: true }); });
const get = async <T>(path: string): Promise<T> => (await fetch(`${base}/${path}`)).json() as Promise<T>;
const tend = async (body: object) => { const r = await fetch(`${base}/vault`, { method: "PUT", body: JSON.stringify(body) }); return { status: r.status, ...await r.json() as Vault & { path: string; trash: string } }; };
const at = (path: string) => `vault/${encodeURIComponent(path)}`;
const write = async (path: string, text: string, was: string | string[] = "", recovered = false) => { const r = await fetch(`${base}/${at(path)}`, { method: "PUT", body: JSON.stringify({ text, was, recovered }) }); return { status: r.status, ...await r.json() as { at: string; kept?: string; left?: boolean } }; };
const disk = (path: string) => readFileSync(join(dir, `${path}.md`), "utf8");

test("keeps notes as Markdown files in folders", async () => {
  expect((await tend({ do: "make", what: "folder", path: "", name: "Go" })).folders).toEqual(["Go"]);
  expect((await tend({ do: "make", what: "folder", path: "", name: "Go" })).path).toBe("Go 2");
  expect((await tend({ do: "delete", what: "folder", path: "Go 2" })).folders).toEqual(["Go"]);
  expect((await tend({ do: "make", what: "note", path: "Go", name: "Untitled" })).path).toBe("Go/Untitled");
  expect((await tend({ do: "make", what: "note", path: "Go", name: "Untitled" })).path).toBe("Go/Untitled 2");
  await write("Go/Untitled", "# Testing", (await get<{ at: string }>(at("Go/Untitled"))).at);
  expect(disk("Go/Untitled")).toBe("# Testing");
  writeFileSync(join(dir, "ከውጭ (1).md"), "From another editor");
  expect((await get<Vault>("vault")).notes.sort()).toEqual(["Go/Untitled", "Go/Untitled 2", "ከውጭ (1)"]);
});

test("stays inside its folder", async () => {
  for (const path of ["../superbooks", "Go/../../x", "/etc/x", ".trash/x", "Go//x", "a\\b", ""]) {
    if (path) expect((await write(path, "x")).status).toBe(400);
    expect((await tend({ do: "make", what: "note", path: "", name: path })).status).toBe(400);
  }
  expect((await tend({ do: "move", what: "note", path: "Go/Untitled", to: "../out" })).status).toBe(400);
  expect((await tend({ do: "move", what: "folder", path: "Go", to: "Go/Go" })).status).toBe(400);
  expect((await tend({ do: "delete", what: "folder", path: "" })).status).toBe(400);
  expect((await fetch(`${base}/${at("../books/one/book")}`)).status).toBe(404);
});

test("doesn't write over what another editor wrote", async () => {
  const first = await write("Shared", "one");
  expect((await write("Shared", "one two", first.at)).kept).toBeUndefined();
  expect((await write("Shared", "one two three", [first.at, mark("one two")])).kept).toBeUndefined();      // sent before the last answer came
  writeFileSync(join(dir, "Shared.md"), "theirs");
  expect((await write("Shared", "mine", first.at)).kept).toBe("Shared (other copy)");
  expect([disk("Shared"), disk("Shared (other copy)")]).toEqual(["mine", "theirs"]);
  expect((await write("Shared", "another window", first.at)).kept).toBe("Shared (other copy) 2");
  // What comes back from a closed tab stands aside for what's newer, and once is enough.
  for (let i = 0; i < 2; i++) expect(await write("Shared", "from before", first.at, true)).toMatchObject({ left: true, kept: "Shared (other copy) 3" });
  expect([disk("Shared"), disk("Shared (other copy) 3")]).toEqual(["another window", "from before"]);
});

test("links and pins follow what's renamed or moved", async () => {
  const link = (await get<Target[]>("targets?q=ከውጭ&from=notes/Go/Untitled"))[0]!;
  expect(link).toMatchObject({ kind: "note", label: "ከውጭ (1)" });
  await write("Go/Untitled", `See [that](${link.to}) and [x](#/one/c1.1).`, (await get<{ at: string }>(at("Go/Untitled"))).at);
  await fetch(`${base}/notes/one/c1`, { method: "PUT", body: JSON.stringify({ body: `- [that](${link.to})` }) });
  await tend({ do: "pin", what: "note", path: "ከውጭ (1)", on: true });
  const now = await tend({ do: "move", what: "note", path: "ከውጭ (1)", to: "Go/New name" });
  expect(now.pins).toEqual(["Go/New name"]);
  expect(disk("Go/Untitled")).toBe("See [that](#/notes/Go/New%20name) and [x](#/one/c1.1).");
  await tend({ do: "pin", what: "folder", path: "Go", on: true });
  const then = await tend({ do: "move", what: "folder", path: "Go", to: "go" });      // only the capitals change
  expect([then.folders, then.pins]).toEqual([["go"], ["go/New name", "go/"]]);
  const back = await get<Backlink[]>(`linked/notes/${encodeURIComponent("go/New name")}`);
  expect(back.map((b) => [b.name, b.book, b.line])).toEqual([["Untitled", "go", "See that and x."], ["Start", "One", "that"]]);
  expect((await get<Backlink[]>("linked/one/c1")).map((b) => b.name)).toEqual(["Untitled"]);
  expect((await tend({ do: "move", what: "note", path: "go/Untitled", to: "go/New name" })).status).toBe(409);
});

test("finds notes, and brings back what was deleted", async () => {
  expect((await get<Found>("find?q=window")).notes.map((n) => n.to)).toEqual(["#/notes/Shared"]);
  expect(await get<object[]>("vault?q=untitled")).toHaveLength(2);
  const gone = await tend({ do: "delete", what: "folder", path: "go" });
  expect([gone.folders, existsSync(join(dir, ".trash", gone.trash))]).toEqual([[], true]);
  expect((await get<object[]>("vault?q=untitled"))).toHaveLength(0);
  expect((await tend({ do: "restore", what: "folder", path: "go", trash: gone.trash })).notes).toContain("go/New name");
});

test("colors code by its language", () => {
  const seen = (code: string, lang: string) => colors(code, lang).map(([a, b, k]) => `${k.slice(2)} ${code.slice(a, b)}`);
  expect(seen('func Test(t *testing.T) { x := "a // b" } // done', "go")).toEqual(["kw func", "dt Test", "dt T", 'st "a // b"', "co // done"]);
  expect(seen("def f(x): return 'it' # 12", "Python")).toEqual(["kw def", "fu f", "kw return", "st 'it'", "co # 12"]);
  expect(seen("fn a<'b>(x: &'b str) -> 1.5", "rs")).toEqual(["kw fn", "dv 1.5"]);
  expect(seen("let x' = (* a\nb *) 3", "ocaml")).toEqual(["kw let", "co (* a\nb *)", "dv 3"]);
  expect(seen("let c = 'a' # one\nproc f(x: Table) = 1", "nim")).toEqual(["kw let", "st 'a'", "co # one", "kw proc", "fu f", "dt Table", "dv 1"]);
  for (const lang of ["", "constructor", "klingon"]) expect(colors("let x = 1", lang)).toEqual([]);
});

test("a search finds a diagram's words, without its fences", async () => {
  await write("Drawn", "```mermaid\nflowchart LR\n    A[Gondar] --> B[Magdala]\n```\n");
  const [hit] = await get<{ to: string; text: [string, boolean][] }[]>("vault?q=magdala");
  expect(hit!.text.map(([t]) => t).join("").trim()).toBe("flowchart LR\n    A[Gondar] --> B[Magdala]");
});

test("a search finds an equation as it's typed", async () => {
  await write("Summed", "$$\nsum_(k=1)^n gamma\n$$\n");
  const [hit] = await get<{ to: string; text: [string, boolean][] }[]>("vault?q=gamma");
  expect(hit!.text.map(([t]) => t).join("").trim()).toBe("sum_(k=1)^n gamma");
});

test("a search shows a table's words without its bars", async () => {
  await write("Tabled", "| Ruler | Years |\n| --- | --- |\n| **Tewodros** II | 1855<br>to 1868 |\n|  | a \\| b |\n");
  const [hit] = await get<{ to: string; text: [string, boolean][] }[]>("vault?q=tewodros");
  expect(hit!.text.map(([t]) => t).join("")).toBe("Ruler, Years\n\nTewodros II, 1855 to 1868\na | b\n");
});

test("a note and a folder with the same name are told apart when one is renamed", async () => {
  await tend({ do: "make", what: "folder", path: "", name: "Topic" });
  await write("Topic/Child", "c"); await write("Topic", "t");
  await write("Index", "[c](#/notes/Topic/Child) [t](#/notes/Topic)");
  await tend({ do: "move", what: "note", path: "Topic", to: "Else" });
  expect(disk("Index")).toBe("[c](#/notes/Topic/Child) [t](#/notes/Else)");
  await tend({ do: "move", what: "folder", path: "Topic", to: "Else" });
  expect(disk("Index")).toBe("[c](#/notes/Else/Child) [t](#/notes/Else)");
});

test("undoing a delete keeps what another tab saved there meanwhile", async () => {
  const { at: was } = await write("Gone", "first"), { trash } = await tend({ do: "delete", what: "note", path: "Gone" });
  await write("Gone", "from another tab", was);
  expect(await tend({ do: "restore", what: "note", path: "Gone", trash })).toMatchObject({ status: 200, path: "Gone 2" });
  expect([disk("Gone"), disk("Gone 2")]).toEqual(["from another tab", "first"]);
  expect((await tend({ do: "restore", what: "note", path: "Gone", trash: "../superbooks.db" })).status).toBe(400);
});

test("long names stay short enough to open", async () => {
  const name = "ሀ".repeat(80);
  await tend({ do: "make", what: "note", path: "", name });
  const { path, notes } = await tend({ do: "make", what: "note", path: "", name });
  expect([path, notes.includes(path)]).toEqual([`${"ሀ".repeat(79)} 2`, true]);
  await write(name, "one", (await get<{ at: string }>(at(name))).at); writeFileSync(join(dir, `${name}.md`), "theirs");
  const { kept } = await write(name, "mine", "old");
  expect([kept!.endsWith(" (other copy)"), disk(kept!), disk(name)]).toEqual([true, "theirs", "mine"]);
  const { trash } = await tend({ do: "delete", what: "note", path: name });
  expect((await tend({ do: "restore", what: "note", path: name, trash })).path).toBe(name);
});

test("notes in a book keep what another tab wrote", async () => {
  const put = async (body: object) => (await fetch(`${base}/notes/one/c1`, { method: "PUT", body: JSON.stringify(body) })).json() as Promise<{ kept?: string }>;
  const was = (await get<{ notes: Record<string, string> }>("saved/one")).notes.c1!;
  expect((await put({ body: "a", was: [mark(was)] })).kept).toBeUndefined();
  expect((await put({ body: "ab", was: [mark(was), mark("a")] })).kept).toBeUndefined();      // sent before the last answer came
  expect((await put({ body: "b", was: [mark(was)] })).kept).toBe("Start (other copy)");
  expect([disk("Start (other copy)"), (await get<{ notes: Record<string, string> }>("saved/one")).notes.c1]).toEqual(["ab", "b"]);
  expect((await put({ body: "b, then c", was: "b" })).kept).toBeUndefined();      // as tabs from before an update send it
  expect((await fetch(`${base}/notes/one/c1`, { method: "PUT", body: "{" })).status).toBe(400);
});
