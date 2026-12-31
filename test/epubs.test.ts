import { afterAll, afterEach, beforeAll, expect, test } from "bun:test";
import { chmodSync, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, utimesSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { crc32, deflateSync } from "node:zlib";
import { Epubs } from "../server/epubs";
import { serve } from "../server/index";
import type { Book, Imported } from "../server/types";
import { zip } from "../server/zip";

/** A plain picture, 200 across and 260 down. */
const PNG = (() => {
  const part = (name: string, data: Buffer) => { const body = Buffer.concat([Buffer.from(name), data]), out = Buffer.alloc(body.length + 8); out.writeUInt32BE(data.length); body.copy(out, 4); out.writeUInt32BE(crc32(body), body.length + 4); return out; };
  const head = Buffer.from([0, 0, 0, 200, 0, 0, 1, 4, 8, 0, 0, 0, 0]);
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), part("IHDR", head), part("IDAT", deflateSync(Buffer.alloc(201 * 260, 0).map((_, i) => (i % 201 ? 120 : 0)))), part("IEND", Buffer.alloc(0))]);
})();
const page = (body: string, head = "") => `<?xml version="1.0"?><html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops"><head><title>x</title>${head}</head><body>${body}</body></html>`;

/** An EPUB with these pages, in this order. */
async function epub(pages: Record<string, string>, { title = "Small Book", author = "Ann Reader", toc = true, more = {} as Record<string, string | Uint8Array> } = {}): Promise<Blob> {
  const names = Object.keys(pages), item = (n: string) => `<item id="${n.replace(/\W/g, "")}" href="${n}" media-type="application/xhtml+xml"/>`;
  const files: [string, string | Uint8Array][] = [
    ["META-INF/container.xml", `<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="OEBPS/book.opf"/></rootfiles></container>`],
    ["OEBPS/book.opf", `<package xmlns="http://www.idpf.org/2007/opf" xmlns:dc="http://purl.org/dc/elements/1.1/"><metadata><dc:title>${title}</dc:title><dc:creator>${author}</dc:creator><dc:language>en</dc:language></metadata><manifest>${names.map(item).join("")}${toc ? `<item id="nav" href="nav.xhtml" properties="nav" media-type="application/xhtml+xml"/>` : ""}<item id="pic" href="a.png" media-type="image/png"/></manifest><spine>${names.map((n) => `<itemref idref="${n.replace(/\W/g, "")}"/>`).join("")}</spine></package>`],
    ...(toc ? [["OEBPS/nav.xhtml", page(`<nav epub:type="toc"><ol>${names.map((n, i) => `<li><a href="${n}">Chapter ${i + 1}</a></li>`).join("")}</ol></nav>`)] as [string, string]] : []),
    ...names.map((n) => [`OEBPS/${n}`, pages[n]!] as [string, string]), ...Object.entries(more),
  ];
  const parts = await new Response(zip((async function* () { for (const f of files) yield f; })())).blob();
  return parts;
}

const home = mkdtempSync(join(tmpdir(), "superbooks-"));
let app: ReturnType<typeof serve>, base: string;
const start = () => { app = serve(0, home); base = `http://127.0.0.1:${app.server.port}`; };
const get = async (path: string) => (await fetch(base + path)).json() as any;
const put = (path: string, body?: unknown) => fetch(base + path, { method: "PUT", body: JSON.stringify(body ?? {}) });
const drop = (id: string) => fetch(`${base}/api/imports/${id}`, { method: "DELETE" });
async function send(file: Blob, name = "book.epub"): Promise<string> { return ((await (await fetch(`${base}/api/imports?name=${name}`, { method: "PUT", body: file })).json()) as any).id; }
async function bring(file: Blob): Promise<Imported> { return get(`/api/imports/${await send(file)}`); }
const blocks = (b: Book) => b.chapters.flatMap((c) => c.sections.flatMap((s) => s.blocks)) as any[];
const said = (b: any) => Array.isArray(b.r) && b.r.map(([t]: string[]) => t).join("") as string;
const find = (b: Book, text: string) => blocks(b).find((x) => said(x) && said(x).includes(text));

/** A classifier that calls every "p.cap" a caption, and says so in the way the real one does. */
function model(name: string, predict = "") {
  const dir = join(home, "models", name);
  mkdirSync(join(dir, "datasets"), { recursive: true });
  writeFileSync(join(dir, "about.json"), JSON.stringify({ weights: "w.bin", sha: "abc123", added: Date.now() }));
  writeFileSync(join(dir, "datasets", "fields.json"), JSON.stringify({ features: ["words", "size"] }));
  writeFileSync(join(dir, "predict.py"), predict || `import json\nfor n in range(1,4): print(json.dumps({"spine":0,"path":f"/html/body/p[{n}]","label":"verse","semantic_note":False,"hanging_indent":False}))`);
  writeFileSync(join(dir, "emit.py"), `import json\nfor n in range(1,4): print(json.dumps([0,n,f"/html/body/p[{n}]","k",-1,[n,1.5]]))`);
}

afterEach(async () => {
  for (const f of existsSync(join(home, "imports")) ? readdirSync(join(home, "imports")) : []) await drop(f);
  rmSync(join(home, "models"), { recursive: true, force: true });
});
beforeAll(() => { mkdirSync(join(home, "books"), { recursive: true }); start(); });
afterAll(async () => { await app.stop(); rmSync(home, { recursive: true }); });

const FULL = {
  "one.xhtml": page(`<h1>Chapter 1</h1><p>Plain, <i>slanted</i> and <b>bold</b> words.<a href="#n1" epub:type="noteref" id="r1">1</a></p><p class="q">Set apart</p>
    <blockquote><p>Someone else’s words.</p></blockquote><p>See <a href="two.xhtml#there">the other part</a> or <a href="https://example.org/a?b=1">a page</a>.</p>
    <ol><li>First</li><li>Second</li></ol><table><tr><th>A</th><th>B</th></tr><tr><td>1</td><td>2</td></tr></table>
    <figure><img src="a.png" alt="A square"/><figcaption>Figure 1. A square.</figcaption></figure>
    <aside epub:type="footnote" id="n1"><p><a href="#r1">1</a> What the note says.</p></aside>`, `<style>.q { text-align: center }</style>`),
  "two.xhtml": page(`<h1>Chapter 2</h1><p>Before.</p><p id="there">The place. ሰላም ለዓለም፤ እንዴት ነህ።</p><h2>A heading</h2><p>After.</p>`),
};

test("brings in the words, their look, and what hangs together", async () => {
  const now = await bring(await epub(FULL, { more: { "OEBPS/a.png": PNG } }));
  expect(now).toMatchObject({ state: "ready", title: "Small Book", author: "Ann Reader", text: { same: true, missing: 0, added: 0 }, lost: 0, plain: true, twin: null });
  const b = await get(`/api/books/${now.id}`) as Book;
  expect(b.id).toBe(now.id);
  expect(b.chapters.map((c) => c.title)).toEqual(["Chapter 1", "Chapter 2"]);
  const first = find(b, "Plain");
  expect(first.r.slice(0, 5)).toEqual([["Plain, ", ""], ["slanted", "i"], [" and ", ""], ["bold", "b"], [" words.", ""]]);
  const term = first.r.at(-1)[1].match(/term:(\w+)/)[1];
  expect(b.terms![term]).toMatchObject({ term: "1", def: [["What the note says.", ""]] });
  expect(find(b, "What the note says").fn).toBe(1);
  expect(find(b, "What the note says").r[0]).toEqual(["1", expect.stringContaining(`to:c1.1/${first.id}`)]);
  expect(find(b, "Someone else").in).toBe(1);
  expect(find(b, "the other part").r).toContainEqual(["the other part", `to:c2.1/${find(b, "The place").id}`]);
  expect(find(b, "the other part").r).toContainEqual(["a page", "out:https://example.org/a?b=1"]);
  expect([find(b, "First").mk, find(b, "Second").mk]).toEqual(["1.", "2."]);
  expect(blocks(b).find((x) => x.t === "table")).toMatchObject({ hd: 1, rows: [[[["A", ""]], [["B", ""]]], [[["1", ""]], [["2", ""]]]] });
  expect(find(b, "Figure 1").t).toBe("cap");
  expect(find(b, "ሰላም").r).toEqual([["The place. ሰላም ለዓለም፤ እንዴት ነህ።", ""]]);
  const fig = blocks(b).find((x) => x.t === "fig");
  expect(fig.alt).toBe("A square");
  expect((await fetch(`${base}/api/fig/${now.id}/${fig.src}`)).status).toBe(200);
  expect((await fetch(`${base}/api/fig/${now.id}/cover.png`)).status).toBe(200);
  // It isn't on the shelf, and nothing is kept about it.
  expect(await get("/api/books")).toEqual([]);
  expect((await put(`/api/done/${now.id}/c1.1`, { done: true })).status).toBe(200);
  expect((await get(`/api/saved/${now.id}`)).done).toEqual([]);
  await drop(now.id);
  expect(readdirSync(join(home, "imports"))).toEqual([]);
});

test("adds it to the shelf once it's told to, under a name of its own", async () => {
  await put("/api/folders", { do: "make", folder: "", name: "Fiction" });
  const file = await epub(FULL, { more: { "OEBPS/a.png": PNG } }), first = await bring(file);
  expect((await put(`/api/imports/${first.id}/add`, { title: "Small Book", author: "Ann Reader", folder: "Nowhere" })).status).toBe(400);
  const { id } = await (await put(`/api/imports/${first.id}/add`, { title: " Small Book: A Tale ", author: "Ann Reader", folder: "Fiction" })).json() as any;
  expect(id).toBe("reader-small-book");
  expect((await get("/api/books"))[0]).toMatchObject({ id, title: "Small Book: A Tale", folder: "Fiction" });
  expect(readdirSync(join(home, "books", id)).sort()).toEqual(["book.json", "fig"]);
  expect(readdirSync(join(home, "imports"))).toEqual([]);
  expect((await put(`/api/highlights/${id}/h`, { id: "h", section: "c1.1", spans: [{ b: "c1.1.1", s: 0, e: 5, q: "Plain" }], color: "yellow", note: "", created: 1 })).status).toBe(200);
  const before = readFileSync(join(home, "books", id, "book.json"), "utf8");
  // The same file, then another book with the same name.
  const again = await bring(file);
  expect(again.twin).toMatchObject({ id, same: true });
  expect(await (await put(`/api/imports/${again.id}/add`, { title: "Small Book", author: "Ann Reader", folder: "" })).json()).toEqual({ id: `${id}-2` });
  expect(readFileSync(join(home, "books", id, "book.json"), "utf8")).toBe(before);
  const other = await bring(await epub({ "a.xhtml": page("<h1>Other</h1><p>Words.</p>") }, { title: "The Small Book", author: "Reader, Ann" }));
  expect(other.twin).toMatchObject({ same: false });
  await drop(other.id);
  const apart = await bring(await epub({ "a.xhtml": page("<p>Words.</p>") }, { title: "Small Book", author: "Bob Writer" }));
  expect(apart.twin).toBeNull();
  await drop(apart.id);
});

test("does nothing an EPUB asks for by itself", async () => {
  const evil = await bring(await epub({ "one.xhtml": `<!DOCTYPE html [<!ENTITY x SYSTEM "file:///etc/passwd">]>` + page(`<h1>Chapter 1</h1><p onclick="alert(1)">Safe <script>alert(2)</script>words &lt;img src=x onerror=alert(3)&gt; <a href="javascript:alert(4)">click</a> <a href="https://x.org/ math:0 go:a/b">odd</a> &x;</p>
    <img src="https://tracker.example/p.png"/><img src="../../../../etc/passwd"/><iframe src="https://x.org"></iframe>
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9" onload="alert(5)"><script>alert(6)</script><rect width="9" height="9" onclick="alert(7)"/><image href="https://x.org/a.png"/></svg>
    <img src="v.svg"/>`) }, { more: { "OEBPS/v.svg": `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9" onload="alert(8)"><script>alert(9)</script><foreignObject><p>hi</p></foreignObject><a href="javascript:alert(1)"><use href="https://x.org/a#b"/></a><rect width="9" height="9"/></svg>`, "../../escaped.txt": "out", "/tmp/superbooks-escaped.txt": "out" } }));
  expect(evil.state).toBe("ready");
  const text = readFileSync(join(home, "imports", evil.id, "book", "book.json"), "utf8"), b = JSON.parse(text) as Book;
  expect(said(find(b, "Safe"))).toBe("Safe words <img src=x onerror=alert(3)> click odd &x;");
  expect(text).not.toMatch(/javascript:|root:|tracker|alert\([1245679]\)/);
  for (const [, marks] of find(b, "Safe").r) for (const m of marks.split(" ")) expect(m).toMatch(/^(|out:https:\/\/x\.org\/\S*)$/);
  expect(existsSync(join(home, "imports", "escaped.txt")) || existsSync(join(home, "escaped.txt")) || existsSync("/tmp/superbooks-escaped.txt")).toBe(false);
  const svg = readdirSync(join(home, "imports", evil.id, "book", "fig")).filter((f) => f.endsWith(".svg"));
  expect(svg.length).toBe(1);
  const r = await fetch(`${base}/api/fig/${evil.id}/${svg[0]}`), drawn = await r.text();
  expect(drawn).toContain("<rect");
  expect(drawn).not.toMatch(/script|onload|foreignObject|https:\/\/x\.org|javascript/);
  expect(r.headers.get("content-security-policy")).toContain("sandbox");
  await drop(evil.id);
});

test("turns down what it can't read, and says why", async () => {
  const why = async (f: Blob) => (await bring(f)).problem;
  expect(await why(new Blob(["not a zip at all"]))).toBe("kind");
  expect(await why(await new Response(zip((async function* () { yield ["a.txt", "hello"] as [string, string]; })())).blob())).toBe("kind");
  expect(await why(await epub({ "a.xhtml": page("<p>Words</p>") }, { more: { "META-INF/encryption.xml": `<encryption><EncryptedData><EncryptionMethod Algorithm="http://www.w3.org/2001/04/xmlenc#aes128-cbc"/></EncryptedData></encryption>` } }))).toBe("locked");
  expect(await why(await epub({ "a.xhtml": page("") }))).toBe("empty");
  expect(await why(await epub({ "a.xhtml": page(`<p>${"a".repeat(31 * 2 ** 20)}</p>`) }))).toBe("size");
  expect(readdirSync(join(home, "imports"))).toEqual([]);
  // Another site can't send one.
  expect((await fetch(`${base}/api/imports`, { method: "PUT", body: "x", headers: { origin: "https://evil.example" } })).status).toBe(403);
});

test("isn't held up by a page made to be slow", async () => {
  const began = Date.now(), cell = `<td colspan="1000" rowspan="1000">x</td>`;
  const now = await bring(await epub({ "a.xhtml": page(`<h1>Chapter 1</h1><table>${`<tr>${cell.repeat(3)}</tr>`.repeat(3000)}</table>${"<div>".repeat(5000)}deep`, `<style>${"/*".repeat(200_000)}</style><style>${"a".repeat(500_000)}</style>`) }));
  expect(now.state).toBe("ready");
  expect(Date.now() - began).toBeLessThan(10_000);
  await drop(now.id);
});

test("finds the chapters of an EPUB without contents", async () => {
  const now = await bring(await epub({ "a.xhtml": page("<h1>Morning</h1><p>One.</p><h1>Evening</h1><p>Two.</p>") }, { toc: false }));
  expect(((await get(`/api/books/${now.id}`)) as Book).chapters.map((c) => c.title)).toEqual(["Morning", "Evening"]);
  await drop(now.id);
});

const LINES = { "a.xhtml": page(`<p class="l">First line</p><p class="l">Second line</p><p class="l">Third line</p>${"<p>An ordinary paragraph.</p>".repeat(9)}`) };

test("makes a section of each numbered piece, and one chapter of the front matter", async () => {
  const piece = (n: string) => `<div><h2>${n}</h2><p>What piece ${n} says.</p></div>`;
  const it = await bring(await epub({
    "a.xhtml": page(`<h1>Title Page</h1><p>Small Book</p>`), "b.xhtml": page(`<h1>Copyright</h1><p>Nobody’s.</p>`),
    "c.xhtml": page(`<h1>Part One: Small Things</h1><p>Before them.</p>${["1", "2", "2a", "3"].map(piece).join("")}`),
    "d.xhtml": page(`<h1>Part Two: Years</h1><h2>1914</h2><p>War.</p><h2>1807</h2><p>Peace.</p><h2>1950</h2><p>Neither.</p>`),
  }, { toc: false }));
  const b = await get(`/api/books/${it.id}`) as Book;
  expect(b.chapters.map((c) => [c.label, c.title, c.sections.map((s) => s.title)])).toEqual([
    ["", "Front matter", ["Title Page", "Copyright"]],
    ["Part One", "Small Things", ["Small Things", "1", "2", "2a", "3"]],
    ["Part Two", "Years", ["Years"]],
  ]);
  expect(b.chapters[0]!.sections.every((s) => s.extra)).toBe(true);
  expect(it.start).toBe("c2.1");
  expect(it.text.same).toBe(true);
});

test("keeps a poem whole, and paragraphs that look alike the same, whatever the classifier says of each", async () => {
  const lines = ["Is this still German?", "Of German body this?", "German this reeling,", "This muddy booming!"];
  const names = ["One", "Two", "Three", "Four", "Five"];
  model("m", `import json
def say(spine,path,label): print(json.dumps({"spine":spine,"path":path,"label":label,"semantic_note":False,"hanging_indent":False}))
for n,l in enumerate(["verse","hanging","verse","body"]): say(0,f"/html/body/div/p[{n+1}]",l)
for n in range(1,8): say(0,f"/html/body/p[{n}]","hanging" if n==4 else "body")
for n in range(1,6): say(1,f"/html/body/p[{n}]","heading")`);
  const it = await bring(await epub({
    "a.xhtml": page(`<h1>A</h1><div class="poem">${lines.map((l) => `<p class="line">${l}</p>`).join("")}</div>${[1, 2, 3, 4, 5, 6, 7].map((n) => `<p>Plain ${n}.</p>`).join("")}`),
    "b.xhtml": page(`<h1>What is in it</h1>${names.map((n) => `<p><a href="a.xhtml#${n}">${n}</a></p>`).join("")}`),
  }));
  expect(it.plain).toBeFalsy();
  const b = await get(`/api/books/${it.id}`) as Book, poem = find(b, "Is this still");
  expect(said(poem)).toBe(lines.join("\n"));
  expect(poem.verse).toBe(1);
  expect(find(b, "Plain 4").hang).toBeUndefined();
  for (const n of names) expect(find(b, n).t).toBe("p");
});

test("corrects a paragraph and the ones like it, takes it back, and keeps a log apart", async () => {
  model("one");
  const now = await bring(await epub(LINES, { title: "Lines" }));
  expect(now.plain).toBe(false);
  const book = async () => (await get(`/api/books/${now.id}`)) as Book;
  expect(find(await book(), "First")).toMatchObject({ verse: 1, r: [["First line\nSecond line\nThird line", ""]] });
  // Taken apart, they're three paragraphs. Then one of them is a heading, and so are the others.
  const block = blocks(await book())[0].id;
  const one = await (await put(`/api/imports/${now.id}/fix`, { block, kind: "body", all: false })).json() as any;
  expect(one.at).toBe("c1.1/c1.1.1");
  expect(one.now.steps).toBe(1);
  expect(blocks(await book())).toHaveLength(12);
  const like = await get(`/api/imports/${now.id}/block/c1.1.1`);
  expect(like).toEqual({ kind: "body", others: [{ at: "c1.1/c1.1.2", text: "Second line" }, { at: "c1.1/c1.1.3", text: "Third line" }] });
  expect((await get(`/api/imports/${now.id}/block/c1.1.9`)).others).toEqual([]);      // ordinary text isn't offered all at once
  const two = await (await put(`/api/imports/${now.id}/fix`, { block: "c1.1.2", kind: "quote", all: true })).json() as any;
  expect(two.now.steps).toBe(2);
  expect(blocks(await book()).slice(0, 4).map((b) => b.in)).toEqual([1, 1, 1, undefined]);
  const back = await (await put(`/api/imports/${now.id}/undo`)).json() as any;
  expect(back).toMatchObject({ at: "c1.1/c1.1.2", now: { steps: 1 } });
  expect(blocks(await book())[0].in).toBeUndefined();
  expect((await put(`/api/imports/${now.id}/fix`, { block: "c1.1.2", kind: "nonsense", all: true })).status).toBe(400);
  await put(`/api/imports/${now.id}/fix`, { block: "c1.1.2", kind: "quote", all: false });
  expect(existsSync(join(home, "corrections"))).toBe(false);
  const { id } = await (await put(`/api/imports/${now.id}/add`, { title: "Lines", author: "", folder: "" })).json() as any;
  const log = JSON.parse(readFileSync(join(home, "corrections", `${id}.json`), "utf8"));
  expect(log).toMatchObject({ version: 1, book: id, model: { name: "one", weights: "abc123" }, features: ["words", "size"] });
  expect(log.epub).toMatch(/^[0-9a-f]{64}$/);
  expect(log.corrections.map((c: any) => [c.element, c.predicted, c.shown, c.corrected, c.features])).toEqual([
    ["/html/body/p[1]", "verse", "verse", "body", [1, 1.5]], ["/html/body/p[2]", "verse", "verse", "quote", [2, 1.5]], ["/html/body/p[3]", "verse", "verse", "body", [3, 1.5]]]);
  expect(JSON.stringify(log)).not.toContain("Second line");
});

test("takes back a title that isn't one", async () => {
  const now = await bring(await epub({ "a.xhtml": page("<h2>Not a title at all</h2><p>One.</p>"), "b.xhtml": page("<h2>Evening</h2><p>Two.</p>") }, { toc: false }));
  const titles = async () => ((await get(`/api/books/${now.id}`)) as Book).chapters.map((c) => c.title);
  expect(await titles()).toEqual(["Not a title at all", "Evening"]);
  expect(await get(`/api/imports/${now.id}/block/c1.1`)).toEqual({ kind: "heading", others: [{ at: "c2.1", text: "Evening" }] });
  const done = await (await put(`/api/imports/${now.id}/fix`, { block: "c1.1", kind: "body", all: false })).json() as any;
  expect(done.at).toMatch(/^c1\.1\/c1\.1\.\d$/);
  expect(find(await get(`/api/books/${now.id}`), "Not a title")).toBeDefined();
  expect(await titles()).toContain("Small Book");
});

test("goes by the markup when the classifier fails", async () => {
  model("two", "raise SystemExit(3)");
  const now = await bring(await epub(LINES, { title: "Alone" }));
  expect(now).toMatchObject({ state: "ready", plain: true });
  await drop(now.id);
});

test("stops what's running when it's cancelled", async () => {
  model("three", `import subprocess,os,time\nopen(${JSON.stringify(join(home, "pids"))},"w").write(f"{os.getpid()} {subprocess.Popen(['sleep','60']).pid}")\ntime.sleep(60)`);
  const id = await send(await epub(LINES, { title: "Slow" }));
  for (let n = 0; n < 200 && !existsSync(join(home, "pids")); n++) await Bun.sleep(25);
  await Bun.sleep(50);
  await drop(id);
  await Bun.sleep(300);
  const runs = (pid: string) => { try { process.kill(Number(pid), 0); return true; } catch { return false; } };
  expect(readFileSync(join(home, "pids"), "utf8").split(" ").map(runs)).toEqual([false, false]);
  expect((await fetch(`${base}/api/imports/${id}`)).status).toBe(404);
  expect(readdirSync(join(home, "imports"))).toEqual([]);
});

test("goes on after a restart, and clears away what was never finished", async () => {
  const now = await bring(await epub(LINES, { title: "Later" }));
  await put(`/api/imports/${now.id}/fix`, { block: "c1.1.1", kind: "quote", all: false });
  mkdirSync(join(home, "imports", "import-half"));
  writeFileSync(join(home, "imports", "import-half", "book.epub"), "half");
  await app.stop(); start();
  expect(readdirSync(join(home, "imports"))).toEqual([now.id]);
  expect(await get("/api/imports")).toEqual([{ id: now.id, name: "book.epub", state: "ready", title: "Later" }]);
  expect((await get(`/api/imports/${now.id}`)).steps).toBe(1);
  expect((await put(`/api/imports/${now.id}/undo`)).status).toBe(200);
  await drop(now.id);
});

test("changes nothing on the shelf when it can't be saved", async () => {
  const now = await bring(await epub(LINES, { title: "Kept Out" })), shelf = join(home, "books"), before = readdirSync(shelf);
  chmodSync(shelf, 0o500);
  try { expect((await put(`/api/imports/${now.id}/add`, { title: "Kept Out", author: "", folder: "" })).status).toBe(500); } finally { chmodSync(shelf, 0o700); }
  expect(readdirSync(shelf)).toEqual(before);
  expect(await (await put(`/api/imports/${now.id}/add`, { title: "Kept Out", author: "", folder: "" })).json()).toEqual({ id: "kept-out" });
});

const cut = (id: string, sections: string[]) => put(`/api/imports/${id}/cut`, { sections });
const sections = (b: Book) => b.chapters.flatMap((c) => c.sections.map((s) => s.id));

test("leaves out sections, keeps the rest where it was, and brings them back", async () => {
  const now = await bring(await epub(FULL, { more: { "OEBPS/a.png": PNG } })), was = await get(`/api/books/${now.id}`) as Book;
  expect(sections(was)).toEqual(["c1.1", "c2.1"]);
  await put(`/api/imports/${now.id}/fix`, { block: "c2.1.1", kind: "quote", all: false });
  const done = await (await cut(now.id, ["c1.1"])).json() as any, b = await get(`/api/books/${now.id}`) as Book;
  expect(done).toMatchObject({ at: "c2.1", sections: true, now: { steps: 2, text: { same: true, missing: 0 }, start: "c2.1" } });
  expect(sections(b)).toEqual(["c2.1"]);
  expect(find(b, "Before.").in).toBe(1);
  // A later correction doesn't bring it back, and something has to stay.
  await put(`/api/imports/${now.id}/fix`, { block: "c2.1.2", kind: "quote", all: false });
  expect(sections(await get(`/api/books/${now.id}`))).toEqual(["c2.1"]);
  for (const bad of [["c2.1"], [], ["c9.9"], ["toString"]]) expect((await cut(now.id, bad)).status).toBe(409);
  expect((await put(`/api/imports/${now.id}/cut`, { sections: "c2.1" })).status).toBe(400);
  // It holds after a restart.
  await app.stop(); start();
  await put(`/api/imports/${now.id}/undo`);
  expect(sections(await get(`/api/books/${now.id}`))).toEqual(["c2.1"]);
  expect(await (await put(`/api/imports/${now.id}/undo`)).json()).toMatchObject({ at: "c1.1", sections: true });
  expect(sections(await get(`/api/books/${now.id}`))).toEqual(["c1.1", "c2.1"]);
});

test("leaves links alone that led to what was removed, and still opens its notes", async () => {
  const now = await bring(await epub({
    "a.xhtml": page(`<h1>Chapter 1</h1><p>See <a href="b.xhtml">the other</a>.<a href="b.xhtml#n" epub:type="noteref">1</a></p>`),
    "b.xhtml": page(`<h1>Chapter 2</h1><p>Going.</p><aside epub:type="footnote" id="n"><p>1 The note.</p></aside>`),
  }));
  await cut(now.id, ["c2.1"]);
  const b = await get(`/api/books/${now.id}`) as Book, p = find(b, "See");
  expect(p.r.map(([, m]: string[]) => m).join(" ")).not.toContain("to:");
  expect(p.r.some(([, m]: string[]) => m!.includes("term:"))).toBe(true);
  expect(Object.values(b.terms!)[0]!.def).toEqual([["The note.", ""]]);
});

test("draws a cover from the title and author, the same each time", async () => {
  const now = await bring(await epub(FULL, { more: { "OEBPS/a.png": PNG } }));
  expect(now.cover).toMatch(/^(label|band|block|lamp|hills|arch)-[a-z]+$/);
  const at = (look: string, title: string) => fetch(`${base}/api/imports/${now.id}/cover/${look}?${new URLSearchParams({ title, author: "Ann" })}`);
  const png = async (r: Response) => Buffer.from(await r.arrayBuffer());
  const one = await png(await at("hills-plum", "ሰላም: a title"));
  expect([one.subarray(1, 4).toString(), one.readUInt32BE(16), one.readUInt32BE(20)]).toEqual(["PNG", 240, 360]);
  expect(one.equals(await png(await at("hills-plum", "ሰላም: a title")))).toBe(true);
  expect(one.equals(await png(await at("hills-plum", "Another")))).toBe(false);
  for (const bad of ["own", "hills", "hills-pink", "..-plum"]) expect((await at(bad, "x")).status).toBe(400);
  expect((await put(`/api/imports/${now.id}/add`, { title: "T", author: "", folder: "", cover: "hills-pink" })).status).toBe(400);
  const { id } = await (await put(`/api/imports/${now.id}/add`, { title: "Drawn", author: "Ann", folder: "", cover: "lamp-teal" })).json() as any;
  const kept = readFileSync(join(home, "books", id, "fig", "cover.png"));
  expect([kept.readUInt32BE(16), kept.readUInt32BE(20)]).toEqual([800, 1200]);
});

test("offers the colors that the covers are drawn in", async () => {
  const { COLORS, DESIGNS, SHADES } = await import("../server/covers"), py = readFileSync(join(import.meta.dir, "..", "importer", "covers.py"), "utf8");
  const there = [...py.match(/^COLORS = \{[\s\S]*?\}/m)![0].matchAll(/"(\w+)": \((\d+), (\d+), (\d+)\)/g)].map(([, name, ...rgb]) => [name, `#${rgb.map((n) => Number(n).toString(16).padStart(2, "0")).join("")}`]);
  expect(there).toEqual(COLORS.map((c) => [c, SHADES[c]]));
  expect([...py.match(/^DESIGNS = \{.*\}/m)![0].matchAll(/"(\w+)":/g)].map((m) => m[1]!)).toEqual([...DESIGNS]);
});

test("makes one page of the sections that are chosen, and takes it apart again", async () => {
  const now = await bring(await epub({
    "a.xhtml": page(`<h1>Chapter 1</h1>${[1, 2, 3, 4, 5].map((n) => `<h2>${n}</h2><p>Words of ${n}.</p>`).join("")}`),
    "b.xhtml": page(`<h1>Chapter 2</h1><p>Another.</p>`), "c.xhtml": page(`<h1>Chapter 3</h1><p>The last.</p>`),
  }));
  const book = () => get(`/api/books/${now.id}`) as Promise<Book>, join = (...sections: string[]) => put(`/api/imports/${now.id}/join`, { sections });
  const shape = (b: Book) => b.chapters.map((c) => [c.title, ...c.sections.map((s) => `${s.id} ${s.title}: ${s.blocks.map((x) => said(x)).join("|")}`)]);
  const was = shape(await book());
  expect(was[0]!.length).toBe(6);
  // Some of a chapter. The others keep their addresses.
  expect(await (await join("c1.4", "c1.2", "c1.3")).json()).toMatchObject({ at: "c1.2", sections: true, now: { text: { same: true }, steps: 1 } });
  expect(shape(await book())[0]).toEqual(["Chapter 1", was[0]![1]!, "c1.2 2–4: 2|Words of 2.|3|Words of 3.|4|Words of 4.", was[0]![5]!]);
  // All of it, over what was joined.
  await join("c1.1", "c1.2", "c1.5");
  expect(shape(await book())[0]).toEqual(["Chapter 1", "c1.1 Chapter 1: 1|Words of 1.|2|Words of 2.|3|Words of 3.|4|Words of 4.|5|Words of 5."]);
  // Chapters too.
  await join("c2.1", "c3.1");
  expect(shape(await book()).slice(1)).toEqual([["Chapter 2", "c2.1 Chapter 2: Another.|Chapter 3|The last."]]);
  for (let n = 0; n < 3; n++) await put(`/api/imports/${now.id}/undo`);
  expect(shape(await book())).toEqual(was);
  // Only what follows each other, unless what was between is gone.
  for (const bad of [["c1.1"], ["c1.1", "c1.3"], ["c1.1", "c7.1"]]) expect((await join(...bad)).status).toBe(409);
  await cut(now.id, ["c1.1"]); await cut(now.id, ["c1.3"]);
  expect((await book()).chapters[0]!.sections.map((s) => s.id)).toEqual(["c1.2", "c1.4", "c1.5"]);
  expect((await (await join("c1.2", "c1.4", "c1.5")).json() as any).now.text.same).toBe(true);
  expect(shape(await book())[0]).toEqual(["Chapter 1", "c1.2 Chapter 1: 2|Words of 2.|4|Words of 4.|5|Words of 5."]);
});

test("says which files are missing, and what moved", async () => {
  const whole = await bring(await epub({ "one.xhtml": page("<h1>Chapter 1</h1><p>Here.</p>") }));
  expect([whole.unread, whole.moved]).toEqual([0, 0]);
  const book = await epub({ "one.xhtml": page(`<h1>Chapter 1</h1><p>Left <img src="a.png" alt="A sign"/> right.</p><p>Last.<img src="a.png" alt="A sign"/></p>`), "two.xhtml": "" }, { more: { "OEBPS/a.png": PNG } });
  const dir = mkdtempSync(join(home, "zip-")), file = join(dir, "a.epub");
  writeFileSync(file, new Uint8Array(await (await epub({ "one.xhtml": page("<p>Here.</p>"), "two.xhtml": page("<p>Gone.</p>") })).arrayBuffer()));
  expect(Bun.spawnSync(["zip", "-dq", file, "OEBPS/two.xhtml"]).exitCode).toBe(0);
  expect((await bring(new Blob([readFileSync(file)]))).unread).toBe(1);
  const i = await bring(book);
  expect([i.unread, i.moved]).toEqual([1, 1]);
});

test("keeps an equation where it stands", async () => {
  const math = `<math xmlns="http://www.w3.org/1998/Math/MathML"><semantics><mrow><mi>x</mi><mo>=</mo><mn>1</mn></mrow><annotation encoding="application/x-tex">x=1</annotation></semantics></math>`;
  const i = await bring(await epub({ "one.xhtml": page(`<h1>Chapter 1</h1><p>If ${math}, then stop.</p><p>${math}</p>`) }));
  expect(i.text!.same).toBe(true);
  expect(blocks(await get(`/api/books/${i.id}`)).filter((b) => b.t === "p").map(said)).toEqual(["If x=1, then stop.", "x=1"]);
});

test("changes and adds only the preview that was seen", async () => {
  const i = await bring(await epub({ "one.xhtml": page("<h1>Chapter 1</h1><p>First.</p>"), "two.xhtml": page("<h1>Chapter 2</h1><p>Second.</p>"), "three.xhtml": page("<h1>Chapter 3</h1><p>Third.</p>") }));
  const last = (await get(`/api/books/${i.id}`)).chapters.at(-1).sections[0].id, as = { title: "Seen", author: "", folder: "", cover: "own" };
  const cut = await (await put(`/api/imports/${i.id}/cut`, { sections: [last], seen: i.seen })).json() as any;
  expect(cut.now.seen).not.toBe(i.seen);
  for (const [what, body] of [["cut", { sections: ["1.1"] }], ["undo", {}], ["add", as]] as const) {
    const r = await put(`/api/imports/${i.id}/${what}`, { ...body, seen: i.seen });
    expect([what, r.status, await r.json()]).toEqual([what, 409, { error: "Changed" }]);
  }
  // Two that are sent at once: the second hasn't seen what the first did.
  const undone = put(`/api/imports/${i.id}/undo`, { seen: cut.now.seen }), added = put(`/api/imports/${i.id}/add`, { ...as, seen: cut.now.seen });
  expect([(await undone).status, (await added).status]).toEqual([200, 409]);
  const now = await get(`/api/imports/${i.id}`);
  expect(now.seen).toBe(i.seen);
  expect((await put(`/api/imports/${i.id}/add`, { ...as, seen: now.seen })).status).toBe(200);
});

test("a book that's added again doesn't get the address of the one that was deleted", async () => {
  const add = async () => { const i = await bring(await epub({ "one.xhtml": page("<h1>Chapter 1</h1><p>First.</p>") })); return ((await (await put(`/api/imports/${i.id}/add`, { title: "Twice", author: "", folder: "" })).json()) as any).id; };
  const first = await add(), ch = (await get(`/api/books/${first}`)).chapters[0].id;
  const { trash } = await (await fetch(`${base}/api/books/${first}`, { method: "DELETE" })).json() as any, second = await add();
  expect(second).not.toBe(first);
  // A tab that's still open.
  expect((await put(`/api/notes/${first}/${ch}`, { body: "Late" })).status).toBe(404);
  expect((await get(`/api/saved/${second}`)).notes).toEqual({});
  expect((await put("/api/books", { restore: trash })).status).toBe(200);
});

test("all of an import has one limit, and the classifier leaves some of it", async () => {
  const home = mkdtempSync(join(tmpdir(), "superbooks-slow-")), dir = join(home, "models", "slow");
  mkdirSync(dir, { recursive: true });
  writeFileSync(join(dir, "about.json"), JSON.stringify({ weights: "w", sha: "s", added: 1 })); writeFileSync(join(dir, "predict.py"), "import time\ntime.sleep(60)");
  const run = async (limit: number) => {
    const all = new Epubs(home, undefined, limit), began = Date.now(), file = new Request("http://x", { method: "PUT", body: await epub({ "one.xhtml": page("<h1>Chapter 1</h1><p>First.</p>") }) });
    const i = await all.info(await all.begin(file, "a.epub"), async () => null);
    return { i: i!, took: Date.now() - began };
  };
  const slow = await run(6000);
  expect([slow.i.state, slow.i.plain]).toEqual(["ready", true]);
  expect(slow.took).toBeLessThan(6000);
  const none = await run(1);
  expect([none.i.state, none.i.problem]).toEqual(["failed", "size"]);
  rmSync(home, { recursive: true });
}, 20_000);

test("one that's left alone for a week goes, without a restart", async () => {
  const [old, looked] = [await bring(await epub({ "one.xhtml": page("<p>First.</p>") })), await bring(await epub({ "one.xhtml": page("<p>Second.</p>") }))];
  const then = new Date(Date.now() - 8 * 24 * 3600_000);
  for (const { id } of [old, looked]) utimesSync(join(home, "imports", id, "state.json"), then, then);
  await get(`/api/imports/${looked.id}`);
  expect((await get("/api/imports")).map((i: any) => i.id)).toEqual([looked.id]);
  expect(existsSync(join(home, "imports", old.id))).toBe(false);
});
