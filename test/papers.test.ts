import { cited } from "../web/src/lib/quote";
import { afterAll, beforeAll, expect, test } from "bun:test";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { serve } from "../server/index";
import { bibtex, blankPaper, citedIn, doiIn, fromRecord, inText, keyFor, readCitation, plainCite, readAuthors, richCite, type Paper } from "../server/papers";

const record = {
  type: "journal-article", title: "Don’t Believe What You Read (Only Once)", subtitle: ["Comprehension &amp; <i>Regressions</i>"], "container-title": "Psychological Science",
  volume: "25", issue: "6", page: "1218-1226", publisher: "SAGE Publications", "published-print": { "date-parts": [[2014, 6]] }, issued: { "date-parts": [[2013, 4, 18]] },
  author: [{ given: "Elizabeth R.", family: "Schotter" }, { given: "Randy", family: "Tran" }, { given: "Jean-Luc", family: "Rayner" }],
  abstract: "<jats:title>Abstract</jats:title><jats:sec><jats:title>Method</jats:title><jats:p>One  &lt; two.</jats:p></jats:sec><jats:p>Then more.</jats:p>",
};
const doi = "10.1177/0956797614531148", found = fromRecord(record, doi)!;

test("finds the DOI in what's pasted", () => {
  const all: [string, string | null][] = [
    [doi, doi], [`doi: ${doi}.`, doi], [`https://doi.org/${doi}`, doi], [`(see https://dx.doi.org/${doi}).`, doi],
    [`https://journals.sagepub.com/doi/abs/${doi}?journalCode=pssa`, doi],
    ["https://www.frontiersin.org/articles/10.3389/fpsyg.2023.1301726/full", "10.3389/fpsyg.2023.1301726"],
    ["https://doi.org/10.1002/(SICI)1097-0258(19980815)17:15%3C1661::AID-SIM968%3E3.0.CO;2-2", "10.1002/(sici)1097-0258(19980815)17:15<1661::aid-sim968>3.0.co;2-2"],
    ["10.1016/S0140-6736(05)17709-5", "10.1016/s0140-6736(05)17709-5"],
    ["https://arxiv.org/pdf/1706.03762v7", "10.48550/arxiv.1706.03762"], ["arXiv:1706.03762", "10.48550/arxiv.1706.03762"],
    ["https://www.jstor.org/stable/2708342", "10.2307/2708342"], ["https://example.com/a", null], ["10.5", null], ["", null]];
  for (const [text, want] of all) expect(doiIn(text)).toBe(want);
});

test("reads a record", () => {
  expect(found).toMatchObject({ kind: "article", title: "Don’t Believe What You Read (Only Once): Comprehension & Regressions", year: "2014", within: "Psychological Science", abstract: "Method: One < two.\n\nThen more." });
  expect(fromRecord({ type: "article", title: "T", publisher: "arXiv", author: [{ literal: "A Group" }], URL: "https://arxiv.org/abs/1" }, "10.1/x")).toMatchObject({ kind: "other", authors: [{ family: "A Group", given: "" }], url: "https://arxiv.org/abs/1", year: "" });
  for (const bad of [null, "x", {}, { title: [] }]) expect(fromRecord(bad, "10.1/x")).toBeNull();
});

test("cites in each style", () => {
  const p = { ...found, title: "Don’t Believe What You Read" };
  expect(plainCite(p, "apa")).toBe(`Schotter, E. R., Tran, R., & Rayner, J.-L. (2014). Don’t Believe What You Read. Psychological Science, 25(6), 1218–1226. https://doi.org/${doi}`);
  expect(plainCite(p, "chicago")).toBe(`Schotter, Elizabeth R., Randy Tran, and Jean-Luc Rayner. “Don’t Believe What You Read.” Psychological Science 25, no. 6 (2014): 1218–1226. https://doi.org/${doi}.`);
  expect(plainCite(p, "mla")).toBe(`Schotter, Elizabeth R., et al. “Don’t Believe What You Read.” Psychological Science, vol. 25, no. 6, 2014, pp. 1218–1226, https://doi.org/${doi}.`);
  expect(richCite({ ...p, within: "A & B" }, "apa")).toContain("<i>A &amp; B, </i><i>25</i>(6)");
  const chapter = { ...blankPaper(), kind: "chapter" as const, title: "Why?", within: "The Book", authors: readAuthors("Bevir, Mark"), year: "2011", pages: "3-9", publisher: "Oxford" };
  expect(plainCite(chapter, "apa")).toBe("Bevir, M. (2011). Why? In The Book (pp. 3–9). Oxford.");
  expect(plainCite(chapter, "chicago")).toBe("Bevir, Mark. “Why?” In The Book, 3–9. Oxford, 2011.");
  expect(plainCite(chapter, "mla")).toBe("Bevir, Mark. “Why?” The Book, Oxford, 2011, pp. 3–9.");
  const bare = { ...blankPaper(), kind: "book" as const, title: "Untold" };
  expect(plainCite(bare, "apa")).toBe("Untold. (n.d.).");
  expect(plainCite(bare, "mla")).toBe("Untold. n.d.");
});

test("writes BibTeX, with keys of its own", () => {
  const p: Paper = { ...found, title: "A & B_{x}", id: "schotter-2014", added: 1, note: "" };
  expect(bibtex(p)).toContain("@article{schotter-2014,\n  title = {{A \\& B\\_\\{x\\}}},\n  author = {Schotter, Elizabeth R. and Tran, Randy and Rayner, Jean-Luc},\n  journal = {Psychological Science}");
  expect(bibtex(p)).toContain("pages = {1218--1226}");
  expect(bibtex({ ...p, authors: readAuthors("World Bank") })).toContain("author = {{World Bank}}");
  expect(keyFor({ authors: readAuthors("Müller-Løv, A"), year: "1999", title: "" }, (id) => id === "mullerlov-1999")).toBe("mullerlov-1999-2");
  expect(keyFor({ authors: readAuthors("ታደሰ ታምራት"), year: "", title: "ታሪክ" }, () => false)).toBe("paper");
});

test("reads citations in notes", () => {
  expect(readCitation("[@schotter-2014]")).toEqual([{ key: "schotter-2014", before: "", after: "", bare: false }]);
  expect(readCitation("[see @a-1, p. 12; -@b_2.]")).toEqual([{ key: "a-1", before: "see", after: ", p. 12", bare: false }, { key: "b_2", before: "", after: ".", bare: true }]);
  for (const no of ["[@]", "[me@site.com]", "[@a; and b]", "[@a@b]"]) expect(readCitation(no)).toBeNull();
  expect(citedIn("One [@b; @a], [@b, p. 2].\n\n`[@c]` \\[@d] [@e](#/x)\n\n```\n[@f]\n```\n[@g]\n\n~~~\n[@h]")).toEqual(["b", "a", "g"]);
  expect(inText(found)).toBe("Schotter et al., 2014");
  expect(inText(found, { bare: true })).toBe("2014");
  expect(inText({ authors: readAuthors("Bevir, M\nRhodes, R"), year: "", title: "" })).toBe("Bevir & Rhodes, n.d.");
  expect(inText({ authors: [], year: "1990", title: "Untold: A story" })).toBe("“Untold”, 1990");
});

const home = mkdtempSync(join(tmpdir(), "superbooks-")), real = globalThis.fetch;
let app: ReturnType<typeof serve>, base: string, asked = 0;
beforeAll(() => {
  app = serve(0, home); base = `http://127.0.0.1:${app.server.port}`;
  globalThis.fetch = (async (u: any, o: any) => {
    if (!String(u).startsWith("https://doi.org/")) return real(u, o);
    asked++;
    if (String(u).endsWith("/down")) throw new TypeError("offline");
    if (String(u).endsWith("/page")) return new Response("<html>", { headers: { "content-type": "text/html" } });
    return String(u).endsWith(doi) ? Response.json(record) : new Response("", { status: 404 });
  }) as any;
});
afterAll(async () => { globalThis.fetch = real; await app.stop(); rmSync(home, { recursive: true }); });
const put = (path: string, body: unknown) => fetch(base + path, { method: "PUT", body: JSON.stringify(body) });
const get = (path: string) => fetch(base + path).then((r) => r.json() as any);

test("keeps a catalogue", async () => {
  const { paper } = await (await put("/api/papers", { doi: `https://doi.org/${doi}` })).json() as any;
  expect(paper).toMatchObject({ id: "schotter-2014", doi, note: "" });
  expect(await (await put("/api/papers", { doi })).json()).toEqual({ had: "schotter-2014" });
  expect(asked).toBe(1);
  expect((await put("/api/papers", { doi: "no" })).status).toBe(400);
  for (const [end, status] of [["gone", 404], ["page", 404], ["down", 502]]) expect((await put("/api/papers", { doi: `10.1234/${end}` })).status).toBe(status as number);

  // Its note and its details don't undo each other.
  await put("/api/papers/schotter-2014/note", { body: "About [Two](#/papers/second-1990) and zebras" });
  await put("/api/papers/schotter-2014", { ...paper, title: "Corrected" });
  expect((await get("/api/papers"))[0]).toMatchObject({ title: "Corrected", note: "About [Two](#/papers/second-1990) and zebras" });
  expect((await put("/api/papers/schotter-2014", { ...paper, url: "javascript:alert(1)" })).status).toBe(400);
  expect((await put("/api/papers/schotter-2014", { ...paper, title: " " })).status).toBe(400);

  const second = await (await put("/api/papers", { ...blankPaper(), title: "By hand", authors: [{ family: "Second", given: "" }], year: "1990" })).json() as any;
  expect(second.paper.id).toBe("second-1990");
  expect(await get("/api/linked/papers/second-1990")).toMatchObject([{ to: "#/papers/schotter-2014", line: "About Two and zebras" }]);
  expect((await get("/api/mention?q=hand")).map((t: any) => [t.kind, t.to])).toEqual([["paper", "#/papers/second-1990"]]);
  expect((await get("/api/targets?q=corrected")).map((t: any) => t.to)).toEqual(["#/papers/schotter-2014"]);
  expect((await get("/api/find?q=zebras")).notes.map((n: any) => n.to)).toEqual(["#/papers/schotter-2014"]);
  expect(await fetch(`${base}/api/papers/export`).then((r) => r.text())).toMatch(/^@article\{schotter-2014,[^]*\n\n@article\{second-1990,/);
  expect(Buffer.from(await fetch(`${base}/api/export?what=notes`).then((r) => r.arrayBuffer())).includes("Papers/Corrected.md")).toBe(true);

  const all = await get("/api/papers");
  const { trash } = await (await fetch(`${base}/api/papers/schotter-2014`, { method: "DELETE" })).json() as any;
  expect(await get("/api/papers")).toHaveLength(1);
  expect((await put("/api/papers/schotter-2014", all.find((p: any) => p.id === "schotter-2014"))).status).toBe(404);      // a tab that still has it can't bring it back
  expect((await put("/api/papers", { restore: trash })).status).toBe(200);
  expect((await put("/api/papers", { restore: trash })).status).toBe(404);
  expect((await get("/api/papers")).find((p: any) => p.id === "schotter-2014")).toEqual(all.find((p: any) => p.id === "schotter-2014"));
});

test("keeps papers in groups, and exports one", async () => {
  const groups = async () => Object.fromEntries((await get("/api/papers")).map((p: any) => [p.id, p.groups]));
  expect((await put("/api/papers/schotter-2014/groups", { groups: ["Thesis ch. 2", "Eyes"] })).status).toBe(200);
  expect((await put("/api/groups", { do: "set", tag: "eyes", books: ["schotter-2014", "second-1990"] })).status).toBe(200);
  expect(await groups()).toEqual({ "schotter-2014": ["Eyes", "Thesis ch. 2"], "second-1990": ["Eyes"] });
  expect(await get("/api/tags")).toEqual([]);
  const file = await fetch(`${base}/api/papers/export?group=Thesis+ch.+2`), text = await file.text();
  expect(file.headers.get("content-disposition")).toContain("thesis-ch-2.bib");
  expect([text.includes("{schotter-2014,"), text.includes("{second-1990,")]).toEqual([true, false]);
  expect(await fetch(`${base}/api/papers/export?key=second-1990&name=My+note`).then((r) => r.text())).toMatch(/^@article\{second-1990,[^@]*$/);

  // Correcting a paper, or deleting one and putting it back, leaves it where it was.
  const { trash } = await (await fetch(`${base}/api/papers/schotter-2014`, { method: "DELETE" })).json() as any;
  await put("/api/papers", { restore: trash });
  expect((await groups())["schotter-2014"]).toEqual(["Eyes", "Thesis ch. 2"]);
  expect((await put("/api/groups", { do: "rename", tag: "Eyes", name: "thesis ch. 2" })).status).toBe(409);
  await put("/api/groups", { do: "rename", tag: "Eyes", name: "Reading" });
  await put("/api/groups", { do: "delete", tag: "Thesis ch. 2" });
  expect(await groups()).toEqual({ "schotter-2014": ["Reading"], "second-1990": ["Reading"] });
  for (const bad of [{ do: "set", tag: "x", books: ["nobody"] }, { do: "delete", tag: "None" }]) expect((await put("/api/groups", bad)).status).toBe(400);
  expect((await put("/api/papers/nobody/groups", { groups: ["x"] })).status).toBe(400);
});

test("a note that cites a paper is linked from it", async () => {
  await put("/api/papers/second-1990/note", { body: "As they say [see @schotter-2014, p. 3]." });
  expect(await get("/api/linked/papers/schotter-2014")).toMatchObject([{ to: "#/papers/second-1990", line: "As they say (see Schotter et al., 2014, p. 3)." }]);
});

test("a deleted paper's key isn't given to another", async () => {
  const add = async (title: string, more = {}) => (await (await fetch(`${base}/api/papers`, { method: "PUT", body: JSON.stringify({ ...blankPaper(), title, year: "1999", authors: [{ family: "Kebede", given: "A" }], ...more }) })).json() as any).paper as Paper;
  const first = await add("Rain"), at = `${base}/api/papers/${first.id}`;
  expect(first.id).toBe("kebede-1999");
  await fetch(at, { method: "DELETE" });
  expect((await fetch(`${at}/note`, { method: "PUT", body: JSON.stringify({ body: "late" }) })).status).toBe(404);
  expect((await add("Drought")).id).toBe("kebede-1999-2");
  expect((await add("Rain", { authors: [{ family: "Kebede", given: "Mary" }] })).id).toBe("kebede-1999-3");
  expect((await add("Rain")).id).toBe("kebede-1999");      // the same one again
  // An initial may be the same author. A longer name isn't.
  const written = async (given: string) => (await add("Floods", { year: "2001", authors: [{ family: "Kebede", given }] })).id;
  const drop = (id: string) => fetch(`${base}/api/papers/${id}`, { method: "DELETE" });
  await drop(await written("Ann"));
  const anna = await written("Anna");
  expect(anna).toBe("kebede-2001-2");
  await drop(anna);
  expect([await written("Ann B."), await written("A. B.")].includes("kebede-2001")).toBe(true);
});

test("undoing brings back what the server had last, and never over another paper", async () => {
  const send = (path: string, body: object) => put(`/api/papers${path}`, body), one = async (id: string) => (await get("/api/papers")).find((p: any) => p.id === id);
  const add = async (isbn: string, more = {}) => (await (await send("", { ...blankPaper(), kind: "book", title: "Wells", year: "1988", authors: [{ family: "Tolla", given: "B" }], isbn, ...more })).json() as any).paper.id as string;
  const drop = async (id: string) => (await (await fetch(`${base}/api/papers/${id}`, { method: "DELETE" })).json() as any).trash as string;
  const id = await add("9780688085995");
  await send(`/${id}/note`, { body: "from one tab" });
  await send(`/${id}/note`, { body: "from another, later", was: "from one tab" });
  const first = await drop(id);
  expect((await send("", { restore: first })).status).toBe(200);
  expect((await one(id)).note).toBe("from another, later");

  // Another edition is another book, with an address of its own.
  const again = await drop(id), other = await add("9780804429573");
  expect(other).not.toBe(id);
  // The same one, added again, has the address by now.
  expect(await add("9780688085995")).toBe(id);
  await send(`/${id}/note`, { body: "a new start" });
  expect((await send("", { restore: again })).status).toBe(409);
  expect((await one(id)).note).toBe("a new start");
  await drop(id);
  expect((await send("", { restore: again })).status).toBe(200);
  expect((await one(id)).note).toBe("from another, later");
  for (const bad of ["nothing", 3, null, "../x"]) expect((await send("", { restore: bad })).status).toBe(404);
  expect((await fetch(`${base}/api/papers/nobody`, { method: "DELETE" })).status).toBe(404);
  await drop(id); await drop(other);
});

test("a tab that has a paper from before can't change the one that took its place", async () => {
  const add = async () => (await (await put("/api/papers", { ...blankPaper(), title: "Twice", year: "1977", authors: [{ family: "Lemma", given: "C" }] })).json() as any).paper as Paper;
  const old = await add(), at = `${base}/api/papers/${old.id}`, from = (p: Paper) => ({ "x-paper": String(p.added) });
  await fetch(at, { method: "DELETE" });
  await Bun.sleep(5);
  const now = await add();
  expect(now.id).toBe(old.id);
  const ask = async (p: Paper) => [await put(`/api/papers/${old.id}`, { ...p, title: "Edited" }), ...await Promise.all(([["/groups", "PUT", { groups: ["Late"] }], ["/last", "PUT", { section: "p.1", block: "y1" }], ["/highlights/h", "DELETE"], ["", "DELETE"]] as const)
    .map(([path, method, body]) => fetch(at + path, { method, headers: from(p), body: body && JSON.stringify(body) })))].map((r) => r.status);
  expect(await ask(old)).toEqual([404, 400, 404, 404, 404]);
  expect((await get("/api/papers")).find((p: any) => p.id === now.id)).toMatchObject({ title: "Twice" });
  expect((await fetch(`${at}/groups`, { method: "PUT", headers: from(now), body: JSON.stringify({ groups: ["Now"] }) })).status).toBe(200);
  expect((await put(`/api/papers/${old.id}`, { ...now, title: "Edited" })).status).toBe(200);
  expect((await fetch(at, { method: "DELETE", headers: from(now) })).status).toBe(200);
});

test("a paper's note keeps what another tab wrote", async () => {
  const put = async (body: object) => (await fetch(`${base}/api/papers/kebede-1999/note`, { method: "PUT", body: JSON.stringify(body) })).json() as Promise<{ kept?: string }>;
  await put({ body: "one", was: "" });
  expect((await put({ body: "two", was: "" })).kept).toBe("Rain (other copy)");
});

test("a citation in a code block isn't a link", async () => {
  let was = "";
  const linked = async (text: string) => { was = (await (await fetch(`${base}/api/vault/Fenced`, { method: "PUT", body: JSON.stringify({ text, was }) })).json() as any).at; return (await (await fetch(`${base}/api/linked/papers/kebede-1999`)).json() as any[]).map((l) => l.line); };
  expect(await linked("```\n[@kebede-1999]\n```")).toEqual([]);
  expect(await linked("```\ncode\n```\nSo [@kebede-1999].")).toEqual(["So (Kebede, 1999)."]);
  for (const code of ["> ~~~\n> [@kebede-1999]\n> ~~~", "- ```\n  [@kebede-1999]\n  ```", "> > ```\n> > [@kebede-1999]"]) expect(await linked(code)).toEqual([]);
  expect(await linked("> ```\n> code\n\nSo [@kebede-1999].")).toEqual(["So (Kebede, 1999)."]);      // the quote ends, and its code with it
});

test("a paper is in up to 30 groups", async () => {
  const groups = Array.from({ length: 30 }, (_, i) => `g${i}`), put = async (path: string, body: object) => (await fetch(`${base}/api/${path}`, { method: "PUT", body: JSON.stringify(body) })).status;
  expect(await put("papers/kebede-1999/groups", { groups })).toBe(200);
  expect(await put("groups", { do: "set", tag: "g3", books: ["kebede-1999"] })).toBe(200);
  expect(await put("groups", { do: "set", tag: "more", books: ["kebede-1999"] })).toBe(422);
});

test("a copied quote cites its paper and leads back to its page", () => {
  const h = { id: "h1", section: "p.3", spans: [{ q: "Rain *fell*" }, { q: "all day" }] };
  const text = cited("kebede-1999", h, "Page 3");
  expect(cited("kebede-1999", h, "Page 3", "A_b")).toBe(text.replace("[@kebede-1999]", "A\\_b"));
  expect(text).toBe("> Rain \\*fell\\* all day\n>\n> [@kebede-1999], [Page 3](#/papers/kebede-1999/p.3/h1)\n\n");
  expect(citedIn(text)).toEqual(["kebede-1999"]);
  expect(citedIn("> ~~~\n> > ~~~\n> [@no]\n> ~~~\n[@yes]")).toEqual(["yes"]);
  expect(citedIn("- ~~~\n  [@no]\n- [@yes]")).toEqual(["yes"]);
  expect(citedIn("- a\n\n  ```\n  [@no]\n\n  [@no]\n  ```\n  [@yes]")).toEqual(["yes"]);
});

test("a group's name finds its papers to cite, after those called that", async () => {
  const { citable } = await import("../web/src/lib/citations");
  const paper = (id: string, title: string, more = {}) => ({ ...blankPaper(), id, title, added: 1, note: "", ...more });
  const all = [paper("a", "Erosion", { groups: ["Coast"] }), paper("b", "The coast road"), paper("c", "Coast guide", { doc: true, groups: ["Coast"] }), paper("d", "Rain")];
  expect(citable(all, "coast").map((p) => p.id)).toEqual(["b", "a"]);
  expect(citable(all, "coast eros").map((p) => p.id)).toEqual(["a"]);
  expect(citable(all, "").map((p) => p.id)).toEqual(["a", "b", "d"]);
});
