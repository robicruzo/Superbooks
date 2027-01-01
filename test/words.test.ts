import { afterAll, expect, test } from "bun:test";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { serve } from "../server/index";
import { blankPaper } from "../server/papers";
import { flat, fold, hasAll, wordsOf } from "../server/texts";

const home = mkdtempSync(join(tmpdir(), "superbooks-words-"));
const app = serve(0, home), base = `http://127.0.0.1:${app.server.port}/api`;
afterAll(async () => { await app.stop(); rmSync(home, { recursive: true }); });
const put = (path: string, body: unknown) => fetch(base + path, { method: "PUT", body: JSON.stringify(body) });
const get = async (path: string) => (await fetch(base + path)).json() as Promise<any>;

const TITLE = "Café Society and L’Étranger in ኃይል";
const SAME = ["cafe society", "society cafe", "CAFÉ", "cafe\u0301", "l'etranger", "l’étranger", "ሀይል", "ኃይል", "society, café!"], NOT = ["cafe tea", "ሰላም"];

test("words are found however they're written, in any order", () => {
  const has = (text: string, query: string) => hasAll(flat(text), wordsOf(query));
  for (const q of SAME) expect([q, has(TITLE, q), has(TITLE.normalize("NFD"), q)]).toEqual([q, true, true]);
  for (const q of NOT) expect([q, has(TITLE, q)]).toEqual([q, false]);
  expect(has("10.1017/S0003055414000306", "10.1017/s0003055414000306")).toBe(true);
  expect([has("Effective C++", "c++"), has("Cooking", "c++"), has("C# in Depth", "c#")]).toEqual([true, false, true]);
  // Marks are put where the words were, so nothing can move.
  for (const s of [TITLE, TITLE.normalize("NFD"), "“İstanbul” ǅ ﬁ"]) expect(fold(s)).toHaveLength(s.length);
});

test("the articles, the papers and the library agree on what matches", async () => {
  const { id } = await (await put("/articles", { url: "", title: "Untitled", author: "", site: "", date: "", blocks: [{ t: "p", r: [[TITLE, ""]] }] })).json() as any;
  const { paper } = await (await put("/papers", { ...blankPaper(), title: TITLE })).json() as any;
  for (const [all, found] of [[SAME, true], [NOT, false]] as const) for (const q of all) {
    const at = encodeURIComponent(q), articles = await get(`/articles?q=${at}`), { books, names } = await get(`/find?q=${at}`);
    expect([q, articles.some((a: any) => a.id === id), books.some((b: any) => b.id === id), names.some((n: any) => n.to === `#/papers/${paper.id}`)]).toEqual([q, found, found, found]);
  }
  expect(await get("/articles?q=%20")).toHaveLength(1);
});
