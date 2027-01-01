import { afterAll, afterEach, beforeAll, expect, test } from "bun:test";
import { existsSync, mkdirSync, mkdtempSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { crc32, deflateSync } from "node:zlib";
import { serve } from "../server/index";
import type { Book, Deck } from "../server/types";
import { zip } from "../server/zip";

/** A plain picture, 200 across and 100 down, of one gray. */
const png = (gray = 120) => {
  const part = (name: string, data: Buffer) => { const body = Buffer.concat([Buffer.from(name), data]), out = Buffer.alloc(body.length + 8); out.writeUInt32BE(data.length); body.copy(out, 4); out.writeUInt32BE(crc32(body), body.length + 4); return out; };
  const head = Buffer.from([0, 0, 0, 200, 0, 0, 0, 100, 8, 0, 0, 0, 0]);
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), part("IHDR", head), part("IDAT", deflateSync(Buffer.alloc(201 * 100, 0).map((_, i) => (i % 201 ? gray : 0)))), part("IEND", Buffer.alloc(0))]);
};
const NS = `xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"`;
const REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships";
const rels = (all: [string, string, string, boolean?][]) => `<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">${all.map(([id, kind, to, out]) => `<Relationship Id="${id}" Type="${REL}/${kind}" Target="${to}"${out ? ` TargetMode="External"` : ""}/>`).join("")}</Relationships>`;
const para = (text: string, how = "", run = "") => `<a:p>${how}<a:r><a:rPr lang="en-US"${run.startsWith(" ") ? run : ""}>${run.startsWith("<") ? run : ""}</a:rPr><a:t>${text}</a:t></a:r></a:p>`;
const bullet = (text: string) => para(text, `<a:pPr><a:buChar char="•"/></a:pPr>`);
const code = (text: string) => para(text, "", `<a:latin typeface="Courier New"/>`);
let shape = 1;
const box = (kind: string, body: string, y = 2000000) => `<p:sp><p:nvSpPr><p:cNvPr id="${++shape}" name="x"/><p:cNvSpPr/><p:nvPr>${kind && `<p:ph type="${kind}"/>`}</p:nvPr></p:nvSpPr><p:spPr><a:xfrm><a:off x="500000" y="${y}"/><a:ext cx="8000000" cy="900000"/></a:xfrm></p:spPr><p:txBody><a:bodyPr/>${body}</p:txBody></p:sp>`;
const tree = (inside: string) => `<p:cSld><p:spTree><p:nvGrpSpPr/><p:grpSpPr/>${inside}</p:spTree></p:cSld>`;

interface Slide { title?: string; body?: string; more?: string; notes?: string; hidden?: boolean; pic?: string }
const line = `<p:cxnSp><p:nvCxnSpPr><p:cNvPr id="90" name="l"/><p:cNvCxnSpPr/><p:nvPr/></p:nvCxnSpPr><p:spPr><a:xfrm><a:off x="1" y="1"/><a:ext cx="900000" cy="900000"/></a:xfrm><a:prstGeom prst="line"/></p:spPr></p:cxnSp>`;
const picture = `<p:pic><p:nvPicPr><p:cNvPr id="80" name="p" descr="A gray square"/><p:cNvPicPr/><p:nvPr/></p:nvPicPr><p:blipFill><a:blip r:embed="pic"/></p:blipFill><p:spPr><a:xfrm><a:off x="500000" y="4000000"/><a:ext cx="4000000" cy="2000000"/></a:xfrm></p:spPr></p:pic>`;

/** A deck with these slides, in this order. */
async function pptx(slides: Slide[], more: Record<string, string | Uint8Array> = {}): Promise<Blob> {
  const files: [string, string | Uint8Array][] = [
    ["ppt/presentation.xml", `<p:presentation ${NS}><p:sldIdLst>${slides.map((_, i) => `<p:sldId id="${256 + i}" r:id="s${i}"/>`).join("")}</p:sldIdLst><p:sldSz cx="12192000" cy="6858000"/></p:presentation>`],
    ["ppt/_rels/presentation.xml.rels", rels(slides.map((_, i) => [`s${i}`, "slide", `slides/slide${i + 1}.xml`]))],
    ["ppt/media/a.png", png()],
    ...slides.flatMap((s, i): [string, string][] => [
      [`ppt/slides/slide${i + 1}.xml`, `<p:sld ${NS}${s.hidden ? ` show="0"` : ""}>${tree(`${s.title ? box("title", para(s.title), 300000) : ""}${s.body ? box("body", s.body) : ""}${s.more ?? ""}`)}</p:sld>`],
      [`ppt/slides/_rels/slide${i + 1}.xml.rels`, rels([["pic", "image", s.pic ?? "../media/a.png"], ["web", "hyperlink", "https://example.org/a", true], ["bad", "hyperlink", "javascript:alert(1)", true], ...(s.notes ? [["n", "notesSlide", `../notesSlides/notesSlide${i + 1}.xml`] as [string, string, string]] : [])])],
      ...(s.notes ? [[`ppt/notesSlides/notesSlide${i + 1}.xml`, `<p:notes ${NS}>${tree(box("body", para(s.notes)))}</p:notes>`] as [string, string]] : []),
    ]),
  ];
  return new Response(zip((async function* () { for (const f of files) if (!(f[0] in more)) yield f; for (const f of Object.entries(more)) yield f; })())).blob();
}

const home = mkdtempSync(join(tmpdir(), "superbooks-"));
let app: ReturnType<typeof serve>, base: string;
const start = () => { app = serve(0, home); base = `http://127.0.0.1:${app.server.port}`; };
const get = async (path: string) => (await fetch(base + path)).json() as any;
const put = (path: string, body?: unknown) => fetch(base + path, { method: "PUT", body: JSON.stringify(body ?? {}) });
const send = async (file: Blob, name = "Week 1.pptx") => (await fetch(`${base}/api/slides?name=${encodeURIComponent(name)}`, { method: "PUT", body: file })).json() as Promise<{ deck: Deck; problem?: string }>;
const order = (deck: Deck, { replaces = null as string | null, keep = deck.slides.map((s) => s.n), name = "Week 1", code = "TEST 101", term = "Fall 2026" } = {}) => ({ code, term, decks: [{ id: deck.id, name, replaces, keep }] });
const add = async (o: unknown) => { const r = await put("/api/slides/add", o); return { status: r.status, ...(await r.json() as { ids: string[] }) }; };
/** Adds one deck, and says what it's called. */
const enter = async (o: unknown) => (await add(o)).ids[0]!;
const words = (b: any): string => (b.r ?? []).map(([t]: string[]) => t).join("");
const blocks = (b: Book) => b.chapters.flatMap((c) => c.sections.flatMap((s) => s.blocks.map((x) => ({ ...x, section: s.id })))) as any[];
const find = (b: Book, text: string) => blocks(b).find((x) => words(x).includes(text));

const LONG = "Enough words to be a section of its own, so that it isn’t taken for a slide that only announces what comes after it, which would put it together with the one beside it, and that is not what is being looked at here at all, since each of these is a topic.";
const FULL: Slide[] = [
  { title: "Sorting", body: bullet("Compare two at a time") + bullet("Swap them if needed") + para(LONG), notes: "Ask them to guess first." },
  { title: "Sorting (cont.)", body: code("for i in range(3):") + code("    print(i)") + para("What the loop prints, one number to a line, until it is done."), more: picture },
  { title: "Searching", body: para(LONG.replace("Enough", "Many")) + `<a:p><a:r><a:rPr><a:hlinkClick r:id="web"/></a:rPr><a:t>a page</a:t></a:r><a:r><a:rPr><a:hlinkClick r:id="bad"/></a:rPr><a:t> a trick</a:t></a:r></a:p>` },
  { title: "Left out", body: para("Nobody sees this slide in class, because it is hidden."), hidden: true },
];

beforeAll(() => { mkdirSync(join(home, "books"), { recursive: true }); start(); });
afterEach(async () => {
  for (const d of (await get("/api/slides")).decks) await fetch(`${base}/api/slides/${d.id}`, { method: "DELETE" });
  for (const b of existsSync(join(home, "books")) ? readdirSync(join(home, "books")) : []) rmSync(join(home, "books", b), { recursive: true });
});
afterAll(async () => { await app.stop(); rmSync(home, { recursive: true }); });

test("puts a deck in its course, by topic", async () => {
  const { deck } = await send(await pptx(FULL));
  expect(deck.slides.map((s) => [s.n, s.part, s.hidden])).toEqual([[1, "Sorting", false], [2, "Sorting", false], [3, "Searching", false], [4, "Searching", true]]);      // too short for a section of its own
  // Nothing is in the course before it's told to.
  expect((await get("/api/books")).length).toBe(0);
  expect((await get("/api/slides")).decks.map((d: Deck) => d.name)).toEqual(["Week 1.pptx"]);
  const said = await add(order(deck, { keep: [1, 2, 3] }));
  expect(said).toEqual({ status: 200, ids: ["slides-test-101-week-1"] });
  const b = await get(`/api/books/${said.ids[0]}`) as Book;
  expect(b).toMatchObject({ title: "Week 1", author: "TEST 101", course: { code: "TEST 101", term: "Fall 2026" }, slides: true });
  expect(b.chapters.map((c) => [c.title, c.sections.map((s) => s.id)])).toEqual([["Week 1", ["deck.sorting", "deck.searching"]]]);
  expect(await get("/api/books")).toMatchObject([{ id: b.id, slides: true, course: { code: "TEST 101" } }]);
  expect(find(b, "Compare two").mk).toBe("•");
  expect(blocks(b).find((x) => x.t === "code")).toMatchObject({ r: [["for i in range(3):\n    print(i)", expect.any(String)]] });
  expect(blocks(b).find((x) => x.t === "box")).toMatchObject({ title: "Speaker notes", blocks: [{ r: [["Ask them to guess first.", ""]] }] });
  expect(find(b, "a page").r).toContainEqual(["a page", "out:https://example.org/a"]);
  expect(JSON.stringify(b)).not.toContain("javascript:");
  expect(JSON.stringify(b)).not.toContain("Nobody sees");
  const fig = blocks(b).find((x) => x.t === "fig");
  expect(fig.alt).toBe("A gray square");
  expect((await fetch(`${base}/api/fig/${b.id}/${fig.src}`)).status).toBe(200);
  expect(readdirSync(join(home, "imports"))).toEqual([]);
});

test("a newer version keeps notes and highlights, also on what moved and was reworded", async () => {
  const id = await enter(order((await send(await pptx(FULL))).deck, { keep: [1, 2, 3] }));
  const old = await get(`/api/books/${id}`) as Book, kept = find(old, "Many words"), gone = find(old, "Swap them");
  for (const [h, b] of [["a", kept], ["b", gone]] as const) expect((await put(`/api/highlights/${id}/${h}`, { id: h, section: b.section, spans: [{ b: b.id, s: 0, e: 4, q: words(b).slice(0, 4) }], color: "yellow", note: "", created: 1 })).status).toBe(200);
  await put(`/api/notes/${id}/deck`, { body: "Mine" });
  // Searching comes first now and says a little more, and a bullet is gone.
  const newer: Slide[] = [{ ...FULL[2], body: FULL[2]!.body!.replace("Many words", "Many more words") }, { ...FULL[0], body: bullet("Compare two at a time") + para(LONG) }, FULL[1]!];
  const { deck } = await send(await pptx(newer));
  expect((await get("/api/slides")).courses).toMatchObject([{ code: "TEST 101", decks: [{ id, file: "Week 1.pptx" }] }]);
  expect(await enter(order(deck, { replaces: id }))).toBe(id);
  const b = await get(`/api/books/${id}`) as Book, saved = await get(`/api/saved/${id}`);
  expect(b.chapters.length).toBe(1);
  expect(b.chapters[0]!.sections.map((s) => s.title)).toEqual(["Searching", "Sorting"]);
  expect(find(b, "Many more").id).toBe(kept.id);
  expect(saved.notes).toEqual({ deck: "Mine" });
  expect(saved.highlights.map((h: any) => h.id).sort()).toEqual(["a", "b"]);
  expect(saved.highlights.find((h: any) => h.id === "a").section).toBe(find(b, "Many more").section);
  expect(blocks(b).some((x) => x.id === gone.id)).toBe(false);
  expect(new Set(blocks(b).map((x) => x.id)).size).toBe(blocks(b).length);
});

/** A primer, as it's imported. */
const primer = (id: string, code: string) => { mkdirSync(join(home, "books", id)); writeFileSync(join(home, "books", id, "book.json"), JSON.stringify({ id, title: "A primer", author: code, edition: "", course: { code, term: "Fall 2026" }, pageOffset: 0, chapters: [{ id: "one", label: "1", title: "One", part: null, epigraph: null, sections: [{ id: "one.a", title: "A", page: 1, blocks: [{ id: "one.p.1", t: "p", page: 1, r: [["Words.", ""]] }] }] }], answers: {}, answersIntro: [] })); };

test("decks stand beside the primer in their course, each by itself", async () => {
  primer("test101", "TEST 101"); primer("other", "TEST 102");
  const one = (await send(await pptx(FULL))).deck, two = (await send(await pptx([FULL[0]!, { title: "Trees", body: para(LONG) }]), "Week 2.pptx")).deck;
  // Together, and with the course as it's written there already.
  const { ids } = await add({ code: " test 101", term: "Fall 2026", decks: [{ id: one.id, name: "Week 1", replaces: null, keep: [1, 2] }, { id: two.id, name: "Week 2: Trees", replaces: null, keep: [2] }] });
  expect(ids).toEqual(["slides-test-101-week-1", "slides-test-101-week-2-trees"]);
  const courses = (await get("/api/slides")).courses, { decks } = courses.find((c: any) => c.code === "TEST 101");
  expect(courses.map((c: any) => [c.code, c.decks.length]).sort()).toEqual([["TEST 101", 2], ["TEST 102", 0]]);
  expect(decks[0].keys).toContain(two.slides[0]!.key);
  expect(decks[0].keys).not.toContain(two.slides[1]!.key);
  expect(decks[0].left).toContain(one.slides[2]!.key);
  const beside = [{ id: ids[0], title: "Week 1", slides: true }, { id: ids[1], title: "Week 2: Trees", slides: true }, { id: "test101", title: "A primer" }];
  for (const id of ["test101", ids[0]]) expect(await get(`/api/course/${id}`)).toEqual(beside);
  // Each has notes of its own, and one that's deleted takes only those with it.
  for (const id of ids) await put(`/api/notes/${id}/deck`, { body: `On ${id}` });
  expect((await get("/api/find?q=topic")).books.map((b: any) => [b.title, b.author]).sort()).toEqual([["Week 1", "TEST 101"], ["Week 2: Trees", "TEST 101"]]);
  const { trash } = await (await fetch(`${base}/api/books/${ids[0]}`, { method: "DELETE" })).json() as { trash: string };
  expect((await get("/api/course/test101")).map((b: any) => b.id)).toEqual([ids[1], "test101"]);
  expect((await get(`/api/saved/${ids[1]}`)).notes).toEqual({ deck: `On ${ids[1]}` });
  await put("/api/books", { restore: trash });
  expect((await get(`/api/saved/${ids[0]}`)).notes).toEqual({ deck: `On ${ids[0]}` });
  // Without the primer they're still there.
  await fetch(`${base}/api/books/test101`, { method: "DELETE" });
  expect((await get(`/api/course/${ids[0]}`)).map((b: any) => b.id)).toEqual(ids);
});

test("a deck can be renamed and moved, and keeps what's in it", async () => {
  primer("other", "TEST 102");
  const id = await enter(order((await send(await pptx(FULL))).deck)), was = await get(`/api/books/${id}`) as Book;
  await put(`/api/notes/${id}/deck`, { body: "Mine" });
  expect((await put(`/api/books/${id}`, { title: " Sorting: an intro ", code: "test 102", term: "Fall 2026" })).status).toBe(200);
  const now = await get(`/api/books/${id}`) as Book;
  expect(now).toMatchObject({ title: "Sorting: an intro", author: "TEST 102", edition: "TEST 102, Fall 2026", course: { code: "TEST 102", term: "Fall 2026" } });
  expect(now.chapters[0]).toEqual({ ...was.chapters[0]!, title: "Sorting: an intro" });
  expect((await get(`/api/saved/${id}`)).notes).toEqual({ deck: "Mine" });
  expect((await get("/api/course/other")).map((b: any) => b.id)).toEqual(["other", id]);
  // A newer version can't take its place in the course it has left.
  const { deck } = await send(await pptx(FULL));
  expect((await add(order(deck, { replaces: id }))).status).toBe(409);
  expect((await add(order(deck, { replaces: id, code: "TEST 102" }))).status).toBe(200);
  for (const bad of [{ title: " ", code: "A", term: "Fall 2026" }, { title: "A", code: "", term: "Fall 2026" }, { title: "A", code: "A", term: "Winter 2026" }, null]) expect((await put(`/api/books/${id}`, bad)).status).toBe(400);
  for (const not of ["other", "nowhere"]) expect((await put(`/api/books/${not}`, { title: "A", code: "A", term: "Fall 2026" })).status).toBe(404);
});

test("a drawn slide is shown by its picture from a PDF, and says so without one", async () => {
  const drawn = [FULL[0]!, { title: "A tree", body: para(LONG), more: line.repeat(6) }];
  const plain = (await send(await pptx(drawn))).deck;
  expect(plain.slides.map((s) => s.lacks)).toEqual([false, true]);
  const first = await enter(order(plain));
  expect(find(await get(`/api/books/${first}`), "The drawing on this slide isn’t here.")).toBeTruthy();
  const { deck } = await send(await pptx(drawn));
  const page = (n: number | string, body: Uint8Array) => fetch(`${base}/api/slides/${deck.id}/page/${n}`, { method: "PUT", body });
  expect((await page(1, png(10))).status).toBe(200);
  expect((await page(2, png(20))).status).toBe(200);
  expect((await page(3, png(30))).status).toBe(400);
  expect((await page(1, Buffer.from("not a picture"))).status).toBe(400);
  await add(order(deck, { replaces: first }));
  const b = await get(`/api/books/${first}`) as Book, figs = blocks(b).filter((x) => x.slide);
  expect(figs.map((f) => [f.slide, !!f.shut])).toEqual([[1, true], [2, false]]);
  expect(find(b, "isn’t here")).toBeUndefined();
});

test("says why a file can't be read, and keeps nothing of it", async () => {
  const problem = async (file: Blob) => (await send(file)).problem;
  expect(await problem(new Blob(["words"]))).toBe("kind");
  expect(await problem(new Blob([new Uint8Array([0xd0, 0xcf, 0x11, 0xe0, 0xa1, 0xb1, 0x1a, 0xe1]), "rest"]))).toBe("locked");
  expect(await problem(await pptx([]))).toBe("empty");
  expect(await problem(await pptx(FULL, { "ppt/slides/slide1.xml": "<p:sld" }))).toBe("broken");
  expect(await problem(await pptx(FULL, { "ppt/slides/slide1.xml": `<!DOCTYPE x [<!ENTITY e SYSTEM "file:///etc/hosts">]><x>&e;</x>` }))).toBe("kind");
  expect(readdirSync(join(home, "imports"))).toEqual([]);
  // A picture from outside the deck is only a missing one.
  const { deck } = await send(await pptx([{ ...FULL[0], more: picture, pic: "../../../../../../../etc/hosts" }]));
  expect(deck.slides[0]).toMatchObject({ lacks: true });
  expect(deck.slides[0]!.fig).toBeUndefined();
});

test("refuses an order that doesn't hold together", async () => {
  const { deck } = await send(await pptx(FULL));
  for (const bad of [order(deck, { term: "Winter 2026" }), order(deck, { code: " " }), order(deck, { keep: [] }), order(deck, { name: "" }), { ...order(deck), decks: [] }]) expect((await put("/api/slides/add", bad)).status).toBe(400);
  expect((await put("/api/slides/add", order(deck, { replaces: "nowhere" }))).status).toBe(409);
  expect((await put("/api/slides/add", order({ ...deck, id: "slides-gone" }))).status).toBe(409);
  expect((await fetch(`${base}/api/slides/${deck.id}/fig/..%2Fdeck.json`)).status).not.toBe(200);
  expect(readdirSync(join(home, "books"))).toEqual([]);
});

test("a deck that waits is still there after a restart", async () => {
  const { deck } = await send(await pptx(FULL));
  await app.stop(); start();
  expect((await get("/api/slides")).decks).toEqual([deck]);
  expect((await add(order(deck))).status).toBe(200);
});
