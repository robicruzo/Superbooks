import { afterAll, beforeAll, beforeEach, expect, test } from "bun:test";
import { existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { serve } from "../server/index";
import { blankPaper } from "../server/papers";
import { passing, Queue } from "../web/src/lib/queue";

// The page's queue and the real server, with a network between them that can be slow, lose things or go down.
const home = mkdtempSync(join(tmpdir(), "superbooks-")), dir = join(home, "notes");
let app: ReturnType<typeof serve>, base: string;
const start = () => { app = serve(0, home); base = `http://127.0.0.1:${app.server.port}`; };
beforeAll(() => {
  mkdirSync(join(home, "books", "one"), { recursive: true });
  const chapter = (id: string) => ({ id, label: "", title: `Chapter ${id}`, part: null, epigraph: null, sections: [{ id: `${id}.1`, title: "Start", page: 1, blocks: [] }] });
  writeFileSync(join(home, "books", "one", "book.json"), JSON.stringify({ id: "one", title: "One", author: "", edition: "", pageOffset: 0, answers: {}, answersIntro: [], chapters: Array.from({ length: 40 }, (_, i) => chapter(`c${i}`)) }));
  start();
});
afterAll(async () => { await app.stop(); rmSync(home, { recursive: true }); });

const drafts = new Map<string, string>();      // the browser's storage, which its tabs share
let n = 0, url = "", chapter = "";
beforeEach(() => { drafts.clear(); chapter = `c${++n}`; url = `/api/notes/one/${chapter}`; });
const there = async () => ((await (await fetch(`${base}/api/saved/one`)).json()) as any).notes[chapter] ?? "";
const copies = () => (existsSync(dir) ? readdirSync(dir) : []).filter((f) => f.startsWith(`Chapter ${chapter} (`)).map((f) => readFileSync(join(dir, f), "utf8"));
const until = async (ok: () => unknown) => { for (let i = 0; i < 400; i++) { if (await ok()) return; await Bun.sleep(5); } throw new Error("It never happened"); };

type Way = "" | "held" | "unanswered" | "lost" | "refused";
let tabs = 0;
/** A tab. "way" says what becomes of its next requests, and "let" lets go of the first that's held. */
function tab(room = Infinity, of?: (url: string) => string | undefined) {
  const said = { refused: 0, stale: 0, unsaved: false, stuck: false, kept: [] as string[], recovered: [] as string[] }, sizes: number[] = [], held: (() => void)[] = [];
  const t = { way: "" as Way, said, sizes, held, by: `t${++tabs}`, q: null as unknown as Queue };
  t.q = new Queue({
    by: t.by, retry: 20, of,
    async fetch(to, init) {
      const { way } = t;
      sizes.push(String(init.body ?? "").length);
      if (way === "lost") throw new TypeError("offline");
      if (way === "refused") return new Response("{}", { status: 400 });
      if (way === "held") await new Promise<void>((go) => held.push(go));
      const r = await fetch(base + to, init);
      if (way === "unanswered") throw new TypeError("the answer was lost");
      return r;
    },
    drafts: { get: (k) => drafts.get(k) ?? null, set: (k, v) => { if (v.length > room) throw new Error("full"); drafts.set(k, v); }, remove: (k) => void drafts.delete(k), keys: () => [...drafts.keys()] },
    on: { state: (s) => Object.assign(said, s), refused: () => { said.refused++; }, step() {}, kept: (_, path) => { said.kept.push(path); }, recovered: (path) => { said.recovered.push(path); }, stale: () => { said.stale++; } },
  });
  return t;
}
const alive = (...ts: { by: string }[]) => async () => new Set(ts.map((t) => t.by));
/** What's written in this chapter to begin with, and tabs that have it open. */
async function opened(text: string, ...ts: ReturnType<typeof tab>[]) {
  await fetch(base + url, { method: "PUT", body: JSON.stringify({ body: text }) });
  for (const t of ts) t.q.base(url, text);
}

test("what's typed during a save is saved after it", async () => {
  const a = tab();
  await opened("", a);
  a.way = "held";
  a.q.save(url, { body: "one" }, 0);
  await until(() => a.held.length);
  a.q.save(url, { body: "one two" }, 0);
  await Bun.sleep(20);
  expect(a.held).toHaveLength(1);      // the second waits for the first
  a.way = ""; a.held[0]!();
  await until(() => !a.q.writing);
  expect([await there(), copies(), drafts.size]).toEqual(["one two", [], 0]);
});

test("a save that's late can't undo the one sent as the page closed", async () => {
  const a = tab();
  await opened("", a);
  a.way = "held";
  a.q.save(url, { body: "older" }, 0);
  await until(() => a.held.length);
  a.q.save(url, { body: "newer" });
  a.way = ""; a.q.left();
  await until(async () => await there() === "newer");
  a.held[0]!();
  await Bun.sleep(30);
  expect([await there(), copies()]).toEqual(["newer", []]);
});

test("what another tab wrote is kept", async () => {
  const a = tab(), b = tab();
  await opened("base", a, b);
  a.q.save(url, { body: "from a" }, 0); await a.q.flush();
  b.q.save(url, { body: "from b" }, 0); await b.q.flush();
  expect([await there(), copies(), b.said.kept, a.said.kept]).toEqual(["from b", ["from a"], [`Chapter ${chapter} (other copy)`], []]);
  b.q.save(url, { body: "from b, more" }, 0); await b.q.flush();
  expect(copies()).toEqual(["from a"]);
});

test("one tab makes no copies of its own, whatever happens to the answers or the server", async () => {
  const a = tab();
  await opened("base", a);
  a.way = "unanswered";
  a.q.save(url, { body: "one" }, 0); await a.q.flush();
  expect([await there(), a.said.unsaved, a.q.leaving()]).toEqual(["one", true, true]);
  await app.stop(); start();
  a.q.save(url, { body: "one two" }, 0); await a.q.flush();
  a.way = "";
  a.q.save(url, { body: "one two three" }, 0);
  await until(() => !a.q.writing);
  expect([await there(), copies(), a.said.unsaved, a.q.leaving()]).toEqual(["one two three", [], false, false]);
});

test("tries again by itself once the server is back", async () => {
  const a = tab();
  await opened("base", a);
  a.way = "lost";
  a.q.save(url, { body: "kept" }, 0);
  expect(await a.q.flush()).toBe(false);
  expect([a.said.unsaved, a.q.waiting(url).body]).toEqual([true, "kept"]);
  a.way = "";
  await until(async () => await there() === "kept");
  await until(() => !a.said.unsaved);
});

test("a tab or browser that goes leaves its draft for the next one", async () => {
  const a = tab();
  await opened("base", a);
  a.way = "lost";
  a.q.save(url, { body: "never sent" }, 0); await a.q.flush();
  const b = tab();
  await b.q.recover(alive(a));      // it's still open
  expect(await there()).toBe("base");
  await b.q.recover(async () => null);      // it can't be known
  expect(await there()).toBe("base");
  a.q.forget(() => true); drafts.set(`draft:${a.by}:${url}`, JSON.stringify({ text: "never sent", was: [] }));
  a.q.base(url, "base"); a.q.save(url, { body: "never sent" }, 1e6);
  await b.q.recover(alive());
  expect([await there(), copies(), drafts.size, b.said.stale]).toEqual(["never sent", [], 0, 1]);
});

test("a draft doesn't take the place of something newer", async () => {
  const a = tab(), b = tab();
  await opened("base", a, b);
  a.q.save(url, { body: "from a" }, 1e6);
  b.q.save(url, { body: "from b" }, 0); await b.q.flush();
  await b.q.recover(alive(b));
  expect([await there(), copies(), b.said.recovered, drafts.size]).toEqual(["from b", ["from a"], [`Chapter ${chapter} (other copy)`], 0]);
});

test("a draft that was saved as its tab closed isn't kept twice", async () => {
  const a = tab(), b = tab();
  await opened("base", a);
  a.way = "unanswered";
  a.q.save(url, { body: "from a" }); a.q.left();
  await until(async () => await there() === "from a");
  b.q.base(url, "from a");
  b.q.save(url, { body: "from a, then b" }, 0); await b.q.flush();
  await b.q.recover(alive(b));
  expect([await there(), copies(), drafts.size]).toEqual(["from a, then b", [], 0]);
});

test("going back to an earlier wording survives a crash too", async () => {
  const a = tab();
  await opened("", a);
  for (const body of ["A", "AB"]) { a.q.save(url, { body }, 0); await a.q.flush(); }
  a.q.save(url, { body: "A" }, 1e6);
  await tab().q.recover(alive());
  expect(await there()).toBe("A");
});

test("a draft that's recovered can't replace what's being typed, or the other way around", async () => {
  const a = tab(), b = tab();
  await opened("base", a, b);
  a.q.save(url, { body: "from a" }, 1e6);
  b.way = "held";
  const done = b.q.recover(alive(b));
  await until(() => b.held.length);
  b.way = "";
  b.q.save(url, { body: "from b" }, 0);
  b.held[0]!();
  await done; await b.q.flush();
  expect([await there(), ...copies()].sort()).toEqual(["from a", "from b"]);
});

test("a draft on a paper that's gone becomes a note", async () => {
  const add = await (await fetch(`${base}/api/papers`, { method: "PUT", body: JSON.stringify({ ...blankPaper(), title: "Gone", year: "1999" }) })).json() as any, at = `/api/papers/${add.paper.id}`;
  const a = tab();
  a.q.base(`${at}/note`, ""); a.q.save(`${at}/note`, { body: "on the paper" }, 1e6);
  await fetch(base + at, { method: "DELETE" });
  const b = tab();
  await b.q.recover(alive());
  expect([readFileSync(join(dir, "Recovered notes.md"), "utf8"), drafts.size, b.said.recovered]).toEqual(["on the paper", 0, ["Recovered notes"]]);
});

test("a note on a paper doesn't go to another that has its address now", async () => {
  const add = async () => (await (await fetch(`${base}/api/papers`, { method: "PUT", body: JSON.stringify({ ...blankPaper(), title: "Same", year: "2001" }) })).json() as any).paper;
  const old = await add(), at = `/api/papers/${old.id}`, note = async () => ((await (await fetch(`${base}/api/papers`)).json()) as any[]).find((p) => p.id === old.id).note;
  let list = old;
  const a = tab(Infinity, () => String(list.added)), b = tab(Infinity, () => String(list.added));
  for (const t of [a, b]) t.q.base(`${at}/note`, "");
  a.q.save(`${at}/note`, { body: "typed before" }, 1e6); b.q.save(`${at}/note`, { body: "left behind" }, 1e6);
  await fetch(base + at, { method: "DELETE" });
  await Bun.sleep(5);
  const now = await add();
  expect(now.id).toBe(old.id);
  list = now;      // the page has read the list again
  expect([a.q.waiting(`${at}/note`, String(now.added)), a.q.waiting(`${at}/note`)?.body]).toEqual([undefined, "typed before"]);
  expect(await a.q.flush()).toBe(true);
  expect([await note(), a.said.kept.length, a.said.stale]).toEqual(["", 1, 1]);
  expect(readFileSync(join(dir, `${a.said.kept[0]}.md`), "utf8")).toBe("typed before");
  const c = tab();
  await c.q.recover(alive(a));
  expect([await note(), c.said.recovered.map((p) => readFileSync(join(dir, `${p}.md`), "utf8")), drafts.size]).toEqual(["", ["left behind"], 0]);
  // What's written from now on is for the one that's there.
  a.q.base(`${at}/note`, ""); a.q.save(`${at}/note`, { body: "for this one" });
  await a.q.flush();
  expect(await note()).toBe("for this one");
});

test("a refused setting is dropped, and refused writing stays", async () => {
  const a = tab();
  a.way = "refused";
  for (const small of ["/api/star/one", "/api/last/one/c1.1", "/api/papers/x/groups"]) a.q.save(small, {}, 0);
  await a.q.flush();
  expect([a.said.refused, a.said.stuck, a.q.leaving()]).toEqual([3, false, false]);
  // Notes can have any name, "last" and "groups" too.
  for (const note of ["/api/vault/last", "/api/vault/groups"]) a.q.save(note, { text: "mine" }, 0);
  expect(await a.q.flush()).toBe(false);
  expect([a.said.refused, a.said.stuck, a.said.unsaved, a.q.leaving(), a.q.waiting("/api/vault/last").text]).toEqual([3, true, false, true, "mine"]);
  const tries = a.sizes.length;
  await Bun.sleep(60);
  expect(a.sizes).toHaveLength(tries);      // not over and over
  a.way = "";
  for (const note of ["/api/vault/last", "/api/vault/groups"]) a.q.save(note, { text: "mine" }, 0);
  expect([await a.q.flush(), a.said.stuck]).toEqual([true, false]);
});

test("a long note sends no more than itself, and asks before it's too much for a last request", async () => {
  const a = tab(), long = "x".repeat(38_000);
  await opened(long, a);
  a.q.save(url, { body: `${long}y` });
  expect(a.q.leaving()).toBe(false);
  a.q.left();
  await until(async () => (await there()).length === 38_001);
  expect(a.sizes[0]).toBeLessThan(39_000);
  // Together they count too.
  a.q.save(url, { body: `${long}z` }); a.q.save("/api/vault/Long", { text: long });
  expect(a.q.leaving()).toBe(true);
  await a.q.flush();
  expect(a.q.leaving()).toBe(false);
});

test("asks before the page closes if there was no room for a draft", async () => {
  const a = tab(100);
  await opened("", a);
  a.q.save(url, { body: "x".repeat(200) });
  expect(a.q.leaving()).toBe(true);
  await a.q.flush();
  expect(a.q.leaving()).toBe(false);
});

test("says when what was read may be older than what was saved", async () => {
  const a = tab();
  await opened("base", a);
  const { edits } = a.q;
  a.q.save(url, { body: "newer" }, 0); await a.q.flush();
  expect([a.q.writing, a.q.edits === edits]).toEqual([false, false]);
  const after = a.q.edits;
  a.q.save("/api/star/one", { on: true }, 0); await a.q.flush();
  expect(a.q.edits).toBe(after);      // a setting isn't writing
});

test("a note that moves is still written from the same version", async () => {
  const a = tab(), put = (body: object) => fetch(`${base}/api/vault`, { method: "PUT", body: JSON.stringify(body) });
  a.q.save("/api/vault/Before", { text: "one" }, 0); await a.q.flush();
  await put({ do: "move", what: "note", path: "Before", to: "After" });
  a.q.moved((u) => (u === "/api/vault/Before" ? "/api/vault/After" : u));
  a.q.save("/api/vault/After", { text: "one two" }, 0); await a.q.flush();
  expect([readFileSync(join(dir, "After.md"), "utf8"), existsSync(join(dir, "Before.md")), existsSync(join(dir, "After (other copy).md"))]).toEqual(["one two", false, false]);
});

const tend = async (body: object) => (await fetch(`${base}/api/vault`, { method: "PUT", body: JSON.stringify(body) })).json() as Promise<any>;
const file = (name: string) => (existsSync(join(dir, `${name}.md`)) ? readFileSync(join(dir, `${name}.md`), "utf8") : null);

test("something undone while the server was away isn't taken for an old save", async () => {
  const a = tab(), b = tab();
  await opened("", a);
  for (const body of ["A", "AB"]) { a.q.save(url, { body }, 0); await a.q.flush(); }
  a.way = "lost";
  a.q.save(url, { body: "A" }, 1e6);
  b.q.base(url, "AB"); b.q.save(url, { body: "C" }, 0); await b.q.flush();
  await b.q.recover(alive(b));
  expect([await there(), copies(), b.said.recovered.length, drafts.size]).toEqual(["C", ["A"], 1, 0]);
});

test("the same save twice doesn't put back an older text", async () => {
  const a = tab(), b = tab();
  await opened("", a);
  a.way = "unanswered";
  a.q.save(url, { body: "from a" }); a.q.left();
  await until(async () => await there() === "from a");
  await until(() => a.said.unsaved);
  b.q.base(url, "from a"); b.q.save(url, { body: "from a, then b" }, 0); await b.q.flush();
  a.way = ""; a.q.left();
  await until(() => !a.q.writing);
  expect([await there(), copies(), a.said.unsaved]).toEqual(["from a, then b", [], false]);
});

test("a draft doesn't fill a note that was cleared, or bring back one that's gone, and says where it is", async () => {
  const at = "/api/vault/Cleared", a = tab(), b = tab();
  a.q.save(at, { text: "words" }, 0); await a.q.flush();
  b.q.base(at, "words"); b.q.save(at, { text: "" }, 0); await b.q.flush();
  a.q.save(at, { text: "words, more" }, 1e6);
  await b.q.recover(alive(b));
  expect([file("Cleared"), file("Cleared (other copy)"), b.said.recovered]).toEqual(["", "words, more", ["Cleared (other copy)"]]);
  a.q.save("/api/vault/Gone", { text: "body" }, 0); await a.q.flush();
  a.q.save("/api/vault/Gone", { text: "body, more" }, 1e6);
  await tend({ do: "move", what: "note", path: "Gone", to: "Newer" });
  const c = tab();
  await c.q.recover(alive(c));
  expect([file("Gone"), file("Newer"), file("Gone (other copy)"), c.said.recovered.includes("Gone (other copy)")]).toEqual([null, "body", "body, more", true]);
});

test("a chapter's first notes come back where they were written", async () => {
  const a = tab(), b = tab();
  a.way = "lost";
  a.q.save(url, { body: "first" }, 0); await a.q.flush();
  await b.q.recover(alive(b));
  expect([await there(), copies(), b.said.recovered, drafts.size]).toEqual(["first", [], [], 0]);
  a.q.forget(() => true);      // or it would go on trying
});

test("what's typed while a note is renamed has a draft, and follows it", async () => {
  const a = tab(), from = "/api/vault/Early", to = "/api/vault/Late";
  a.q.save(from, { text: "one" }, 0); await a.q.flush();
  const release = a.q.hold(), sent = a.sizes.length;
  a.q.save(from, { text: "one two" }, 0);
  await Bun.sleep(20);
  a.q.left();
  expect([a.sizes.length, drafts.size, JSON.parse([...drafts.values()][0]!).text]).toEqual([sent, 1, "one two"]);
  await tend({ do: "move", what: "note", path: "Early", to: "Late" });
  a.q.moved((u) => (u === from ? to : u));
  expect([...drafts.keys()]).toEqual([`draft:${a.by}:${to}`]);
  release();
  expect(await a.q.flush()).toBe(true);
  expect([file("Early"), file("Late"), file("Late (other copy)"), drafts.size]).toEqual([null, "one two", null, 0]);
});

test("a refused note is still owed to its book, and nothing to another", async () => {
  const kept = new Map<string, string>();
  const q = new Queue({ by: "t", fetch: async () => new Response("{}", { status: 400 }), drafts: { get: (k) => kept.get(k) ?? null, set: (k, v) => void kept.set(k, v), remove: (k) => void kept.delete(k), keys: () => [...kept.keys()] },
    on: { state() {}, refused() {}, step() {}, kept() {}, recovered() {}, stale() {} } });
  q.save("/api/notes/a/1", { body: "typed" }, 0);
  q.save("/api/last/b/1", {}, 0);
  expect(await q.flush()).toBe(false);
  expect(["a", "b"].map((id) => q.owes((url) => url.split("/")[3] === id))).toEqual([true, false]);
});

test("only a book that's being previewed keeps nothing", () => {
  const id = `import-${crypto.randomUUID().slice(0, 13)}`;
  expect([`/api/notes/${id}/c1`, `/api/last/${id}/1.1`, `/api/star/${id}`].map(passing)).toEqual([true, true, true]);
  expect(["/api/vault/import-notes", `/api/vault/${id}`, "/api/vault/import-x%2Fa", "/api/notes/book-import-x/1", "/api/papers/import-2020/note"].map(passing)).toEqual([false, false, false, false, false]);
});
