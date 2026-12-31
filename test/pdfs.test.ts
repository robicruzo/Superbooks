import { afterAll, beforeAll, expect, test } from "bun:test";
import { existsSync, mkdtempSync, readdirSync, readFileSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { serve } from "../server/index";
import { Pdfs } from "../server/pdfs";
import { Store } from "../server/store";
import { blankPaper, doisIn, inOrder, titled } from "../server/papers";

const home = mkdtempSync(join(tmpdir(), "superbooks-")), real = globalThis.fetch;
let app: ReturnType<typeof serve>, base: string;
const asked: string[] = [];
beforeAll(() => {
  app = serve(0, home); base = `http://127.0.0.1:${app.server.port}`;
  globalThis.fetch = (async (u: any, o: any) => {
    if (!String(u).startsWith("https://doi.org/")) return real(u, o);
    asked.push(String(u));
    if (String(u).endsWith("/cited")) return Response.json({ type: "journal-article", title: "Something Entirely Different", author: [{ family: "Else" }] });
    if (String(u).endsWith("/own")) return Response.json({ type: "journal-article", title: "Memory for Zebras", author: [{ family: "Abebe", given: "A" }], issued: { "date-parts": [[2020]] } });
    return new Response("", { status: 404 });
  }) as any;
});
afterAll(async () => { globalThis.fetch = real; await app.stop(); rmSync(home, { recursive: true }); });
const send = (path: string, body: any, method = "PUT") => fetch(base + path, { method, body: body instanceof Uint8Array ? body as any : JSON.stringify(body) });
const withText = (at: string, pdf: string, text: unknown) => { const f = new FormData(); f.set("pdf", new Blob([pdf])); f.set("text", JSON.stringify(text)); return real(`${base}${at}/pdf`, { method: "PUT", body: f }); };
const get = (path: string) => fetch(base + path).then((r) => r.json() as any);

test("finds the DOIs on a page", () => {
  expect(doisIn("Psych. Sci. doi: 10.1234/a.b.\nSee https://doi.org/10.5678/\ncd, 10.1234/A.B and arXiv:1706.03762v7 [cs.CL]\nhttps://www.jstor.org/stable/2708342"))
    .toEqual(["10.1234/a.b", "10.5678/cd", "10.48550/arxiv.1706.03762", "10.2307/2708342"]);
  expect(titled("Memory for Zebras", "MEMORY FOR ZÉBRAS\nA. Abebe")).toBe(true);
  expect(titled("Something Entirely Different", "Memory for Zebras")).toBe(false);
});

test("puts highlights in reading order", () => {
  const h = (id: string, p: number, x: number, y: number) => ({ id, spans: [{ p, at: [[x, y, 0.3, 0.01]] }] });
  expect(inOrder([h("d", 2, 0.1, 0), h("c", 1, 0.55, 0.1), h("b", 1, 0.1, 0.9), h("a", 1, 0.1, 0.2)]).map((x) => x.id).join("")).toBe("abcd");
});

test("keeps a PDF with what's marked in it", async () => {
  const page = "Memory for Zebras. We cite 10.1234/cited here. doi 10.1234/own";
  const { paper } = await (await send("/api/papers", { dois: ["10.1234/cited", "10.1234/own"], page })).json() as any;
  expect(paper).toMatchObject({ id: "abebe-2020", doi: "10.1234/own" });      // not the one it cites
  expect(await (await send("/api/papers", { dois: ["10.1234/own"], page })).json()).toEqual({ had: "abebe-2020" });
  expect((await send("/api/papers", { dois: ["10.1234/none"], page })).status).toBe(404);
  expect((await send("/api/papers", { dois: [], page })).status).toBe(404);

  const pdf = new TextEncoder().encode("%PDF-1.4 test");
  const at = "/api/papers/abebe-2020";
  expect((await fetch(`${base}${at}/pdf`)).status).toBe(404);
  expect((await send(`${at}/pdf`, new TextEncoder().encode("<html>"))).status).toBe(400);
  expect((await send("/api/papers/nobody/pdf", pdf)).status).toBe(404);
  expect((await (await withText(at, "%PDF-1.4 test", [[[700, "Zebras remember rainfall."], [500, "So do we."]], [[650.4, "Rainfall was measured daily."]]])).json() as any).pdf).toBeGreaterThan(0);
  // Text without its PDF could be of another one.
  expect((await send(`${at}/text`, [[[700, "Of another"]]])).status).toBe(400);
  const file = await fetch(`${base}${at}/pdf`);
  expect([file.headers.get("content-type"), await file.text()]).toEqual(["application/pdf", "%PDF-1.4 test"]);

  const mark = { id: "h1", section: "p.2", color: "blue", note: "Check the gauge", created: 5, spans: [{ b: "h1", s: 0, e: 8, q: "Rainfall", p: 2, at: [[0.1, 0.2, 0.3, 0.02]] }] };
  expect((await send(`${at}/highlights/h1`, mark)).status).toBe(200);
  expect((await send(`${at}/highlights/h2`, { ...mark, id: "h2", spans: [{ ...mark.spans[0], at: [["x"]] }] })).status).toBe(400);
  expect((await send(`${at}/last`, { section: "p.2", block: "y640" })).status).toBe(200);
  expect((await send(`${at}/last`, { section: "nope", block: "y640" })).status).toBe(400);
  expect(await get(`${at}/marks`)).toMatchObject({ highlights: [mark], last: "p.2", at: "y640" });

  // The library's search, the notes' links and the list of what's being read all find it.
  const found = await get("/api/find?q=rainfall");
  expect(found.books).toMatchObject([{ id: "papers/abebe-2020", title: "Memory for Zebras", count: 2, passages: [{ to: "#/papers/abebe-2020/p.1/t700", where: "Page 1" }, { to: "#/papers/abebe-2020/p.2/t650", where: "Page 2" }] }]);
  expect((await get("/api/find?q=gauge")).notes).toMatchObject([{ to: "#/papers/abebe-2020/p.2/h1", where: "Note on Memory for Zebras" }]);
  expect(await get("/api/mention?q=zebras")).toMatchObject([{ kind: "paper", book: "papers/abebe-2020" }]);
  expect((await get("/api/mention/papers/abebe-2020?q=rainfall")).map((t: any) => [t.kind, t.to])).toEqual([["highlight", "#/papers/abebe-2020/p.2/h1"], ["passage", "#/papers/abebe-2020/p.1/t700"], ["passage", "#/papers/abebe-2020/p.2/t650"]]);
  expect(await get("/api/reading")).toMatchObject([{ id: "papers/abebe-2020", section: "p.2", block: "y640", site: "Paper, page 2" }]);
  expect((await get("/api/mention?q=")).map((t: any) => t.kind)).toEqual(["paper"]);
  const zip = Buffer.from(await fetch(`${base}/api/export?what=notes`).then((r) => r.arrayBuffer()));
  expect(zip.includes("Papers/Memory for Zebras.md")).toBe(true);

  // Deleting it and thinking better of it brings all of it back.
  const [whole] = await get("/api/papers");
  expect(whole.pdf).toBeGreaterThan(0);
  const drop = async () => (await (await send(at, undefined, "DELETE")).json() as any).trash as string;
  const trash = await drop();
  expect(existsSync(join(home, "papers", "abebe-2020.pdf"))).toBe(false);
  expect((await get("/api/find?q=rainfall")).books).toEqual([]);
  await send("/api/papers", { restore: trash });
  expect((await get("/api/papers"))[0].pdf).toBe(whole.pdf);
  expect((await get(`${at}/marks`)).highlights).toEqual([mark]);
  expect((await get("/api/find?q=rainfall")).books).toHaveLength(1);

  // Another paper gets an address of its own. The same one, added again, gets the old one, with nothing on it.
  const first = await drop();
  await send("/api/papers", { ...blankPaper(), title: "Another", authors: [{ family: "Abebe", given: "" }], year: "2020" });
  await send("/api/papers", { dois: ["10.1234/own"], page });
  expect((await get("/api/papers")).map((p: any) => [p.id, p.title, p.pdf])).toEqual([["abebe-2020", "Memory for Zebras", 0], ["abebe-2020-2", "Another", 0]]);
  expect((await get(`${at}/marks`)).highlights).toEqual([]);

  // Each deletion has its own PDF, or none.
  const none = await drop();
  await send("/api/papers", { restore: none });
  expect((await get("/api/papers")).find((p: any) => p.id === "abebe-2020").pdf).toBe(0);
  await send(`${at}/pdf`, new TextEncoder().encode("%PDF-1.4 second"));
  const second = await drop();
  for (const [key, text] of [[first, "%PDF-1.4 test"], [second, "%PDF-1.4 second"]] as const) {
    expect((await send("/api/papers", { restore: key })).status).toBe(200);
    expect(await (await fetch(`${base}${at}/pdf`)).text()).toBe(text);
    if (key === first) await drop();
  }

  await Bun.write(join(home, "other.pdf"), "%PDF-");
  await send("/api/papers/..%2Fother", undefined, "DELETE");
  expect(existsSync(join(home, "other.pdf"))).toBe(true);
});

test("a document is read like a paper, but isn't in what's cited", async () => {
  const { paper } = await (await send("/api/papers", { ...blankPaper(), kind: "other", title: "Documents", doc: true })).json() as any, at = `/api/papers/${paper.id}`;
  expect([paper.doc, paper.id]).toEqual([true, "documents-2"]);      // "documents" is the page's own address
  expect((await send("/api/papers", { ...blankPaper(), title: "Odd", doc: "yes" })).status).toBe(400);
  await withText(at, "%PDF-1.4 doc", [[[700, "Turbines need oil."]]]);
  await send(`${at}/last`, { section: "p.1", block: "y700" });
  await send(`${at}/groups`, { groups: ["Machines"] });
  await send(`${at}/note`, { body: "Oil it monthly" });
  const mark = { id: "d1", section: "p.1", color: "blue", note: "", created: 5, spans: [{ b: "d1", s: 0, e: 8, q: "Turbines", p: 1, at: [[0.1, 0.2, 0.3, 0.02]] }] };
  await send(`${at}/highlights/d1`, mark);
  const bib = (q = "") => fetch(`${base}/api/papers/export${q}`).then((r) => r.text()), one = async () => (await get("/api/papers")).find((p: any) => p.id === paper.id);
  expect([(await bib()).includes(paper.id), (await bib("?group=Machines")).includes(paper.id), (await bib(`?key=${paper.id}`)).includes(paper.id)]).toEqual([false, false, true]);
  expect((await get("/api/find?q=turbines")).books).toMatchObject([{ id: `papers/${paper.id}` }]);
  expect((await get("/api/find?q=monthly")).notes).toMatchObject([{ where: "Document" }]);
  expect((await get("/api/mention?q=documents")).map((t: any) => t.kind)).toEqual(["document"]);
  expect((await get("/api/targets?q=documents&from=")).map((t: any) => t.kind)).toContain("document");
  expect((await get("/api/reading")).find((r: any) => r.id === `papers/${paper.id}`).site).toBe("Document, page 1");
  const zip = Buffer.from(await fetch(`${base}/api/export?what=notes`).then((r) => r.arrayBuffer()));
  expect([zip.includes("Documents/Documents.md"), zip.includes("Papers/Documents.md")]).toEqual([true, false]);

  // Moving it to the papers and back keeps everything.
  const was = await one();
  for (const doc of [false, true]) {
    await send(at, { ...was, doc });
    expect(await one()).toEqual(doc ? was : (({ doc: _, ...rest }) => rest)(was));
    expect((await get(`${at}/marks`)).highlights).toEqual([mark]);
    expect((await bib()).includes(paper.id)).toBe(!doc);
  }
  const { trash } = await (await send(at, undefined, "DELETE")).json() as any;
  await send("/api/papers", { restore: trash });
  expect(await one()).toEqual(was);      // Undo leaves it a document
});

test("a PDF comes with its text, or not at all", async () => {
  const { paper } = await (await send("/api/papers", { ...blankPaper(), title: "Whole", year: "2001" })).json() as any, at = `/api/papers/${paper.id}`;
  const both = (pdf: string, text: unknown) => withText(at, pdf, text).then((r) => r.status);
  expect(await both("%PDF-1 first", [[[700, "First words"]]])).toBe(200);
  expect([await both("%PDF-1 second", "no pages"), await both("not one", [[[700, "x"]]])]).toEqual([400, 400]);
  expect([await (await fetch(`${base}${at}/pdf`)).text(), (await get(`${at}/marks`)).letters]).toEqual(["%PDF-1 first", 11]);
  expect(await both("%PDF-1 second", [[[700, "Second"]]])).toBe(200);
  expect([await (await fetch(`${base}${at}/pdf`)).text(), (await get(`${at}/marks`)).letters]).toEqual(["%PDF-1 second", 6]);
});

test("a deletion that was cut off is finished at the next start", async () => {
  const at = mkdtempSync(join(tmpdir(), "superbooks-")), dir = join(at, "papers");
  let one = serve(0, at), here = `http://127.0.0.1:${one.server.port}`;
  const ask = (path: string, body?: any, method = "PUT") => real(here + path, { method, body: body instanceof Uint8Array ? body as any : JSON.stringify(body) });
  const { paper } = await (await ask("/api/papers", { ...blankPaper(), title: "Cut off", year: "2003" })).json() as any;
  await ask(`/api/papers/${paper.id}/pdf`, new TextEncoder().encode("%PDF-1 cut"));
  const { trash } = await (await ask(`/api/papers/${paper.id}`, undefined, "DELETE")).json() as any;
  await one.stop();
  // As if it had stopped before the PDF was moved. The same goes for one on its way back.
  renameSync(join(dir, ".trash", `${trash}.pdf`), join(dir, `${paper.id}.pdf`));
  one = serve(0, at); here = `http://127.0.0.1:${one.server.port}`;
  expect(existsSync(join(dir, `${paper.id}.pdf`))).toBe(false);
  expect((await ask("/api/papers", { restore: trash })).status).toBe(200);
  expect(await (await real(`${here}/api/papers/${paper.id}/pdf`)).text()).toBe("%PDF-1 cut");
  await one.stop(); rmSync(at, { recursive: true });
});

test("an undo that was cut off gives nothing to another deletion of the same paper", async () => {
  // Stopped before anything moved, after the PDF, or after both. The later deletion had a PDF of its own, or none.
  for (const later of [true, false]) for (const moved of [[], [".pdf"], [".pdf", ".json"]]) {
    const at = mkdtempSync(join(tmpdir(), "superbooks-")), dir = join(at, "papers"), trash = join(dir, ".trash");
    const store = new Store(at), pdfs = new Pdfs(dir), files = () => Object.fromEntries(readdirSync(trash).sort().map((f) => [f, readFileSync(join(trash, f), "utf8")]));
    const drop = async (note: string, pdf: boolean) => {
      store.newPaper({ ...blankPaper(), id: "x", title: "X", note, added: 1 });
      if (pdf) await pdfs.put("x", new TextEncoder().encode(`%PDF-${note}`), [[[1, note]]]);
      const key = store.dropPaper("x")!;
      pdfs.drop("x", key);
      return key;
    };
    const first = await drop("first", true);
    await drop("second", later);
    const before = files();
    store.undoing("x", first);
    for (const end of moved) renameSync(join(trash, first + end), join(dir, `x${end}`));
    for (let i = 0; i < 2; i++) { new Pdfs(dir).recover(() => false, (id) => store.deletionOf(id)); expect(files()).toEqual(before); }
    pdfs.restore("x", first); store.undropPaper(first);
    expect([readFileSync(pdfs.file("x"), "utf8"), store.papers()[0]!.note]).toEqual(["%PDF-first", "first"]);
    // What was noted of that undo doesn't mislead a later deletion that's cut off.
    const last = store.dropPaper("x")!;
    new Pdfs(dir).recover(() => false, (id) => store.deletionOf(id));
    expect(existsSync(join(trash, `${last}.pdf`))).toBe(true);
    store.close(); rmSync(at, { recursive: true });
  }
});

test("two PDFs at once leave one of them, whole", async () => {
  const dir = join(home, "twice"), pdfs = new Pdfs(dir), put = (n: number, wanted?: () => boolean) => pdfs.put("a", new TextEncoder().encode(`%PDF-${n}`), [[[1, `${n}`]]], wanted);
  await put(0);
  expect(await Promise.all([put(1), put(2), put(3)])).toEqual([true, true, true]);
  const now = readFileSync(pdfs.file("a"), "utf8").slice(5);
  expect(JSON.parse(readFileSync(pdfs.text("a"), "utf8"))).toEqual([[[1, now]]]);
  expect(await put(4, () => false)).toBe(false);      // the paper was deleted meanwhile
  expect([readFileSync(pdfs.file("a"), "utf8"), readdirSync(dir).sort()]).toEqual([`%PDF-${now}`, [".trash", "a.json", "a.pdf"]]);
  // When the old one can't be moved away, it stays.
  rmSync(join(dir, ".trash"), { recursive: true }); writeFileSync(join(dir, ".trash"), "in the way");
  expect(put(5)).rejects.toThrow();
  await Bun.sleep(20);
  expect(readdirSync(dir).sort()).toEqual([".trash", "a.json", "a.pdf"]);
  expect(readFileSync(pdfs.file("a"), "utf8")).toBe(`%PDF-${now}`);
});

test("a title of short words has to be there whole", () => {
  expect(titled("The Art of War", "Nothing of the sort in common here")).toBe(false);
  expect(titled("The Art of War", "SUN TZU\nThe Art\nof War")).toBe(true);
  expect(titled("ሰው", "ስለ ሰው ልጅ")).toBe(true);
});
