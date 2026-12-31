/** Books are found by their ISBN, and nothing is added or changed by looking. */
import { afterAll, beforeAll, expect, test } from "bun:test";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { serve } from "../server/index";
import { fromLibrary, isbnGoneWrong, isbnIn, nameOf } from "../server/isbn";
import { bibtex, blankPaper } from "../server/papers";

const isbn = "9780688085995", record = {
  title: "Unfinished business", subtitle: "Ethiopia and Eritrea at war", authors: [{ name: "Dominique Jacquin-Berdal" }, { name: "Plaut, Martin" }, { name: "Plaut, Martin" }],
  publishers: [{ name: "Red Sea Press" }, { name: "Red Sea Pr" }], publish_date: "June 9, 2006", by_statement: "edited by Dominique Jacquin-Berdal and Martin Plaut ; with others.",
};

test("tells an ISBN from other text", () => {
  for (const s of [isbn, "978-0-688-08599-5", "ISBN 978 0 688 08599 5", "isbn-13: 9780688085995", "ISBN-10: 0-688-08599-7", "0688085997", " 978–0–688–08599–5 "]) expect(isbnIn(s)).toBe(isbn);
  expect(isbnIn("080442957x")).toBe("9780804429573");
  for (const s of ["", "1984", "9780688085996", "0688085998", "9770688085995", "war 9780688085995", "10.1177/0956797614531148", "1234567890123"]) expect(isbnIn(s)).toBeNull();
  expect(["9780688085996", "0688085998", isbn, "1984", "1990-2000", "1234567890123"].map(isbnGoneWrong)).toEqual([true, true, false, false, false, false]);
});

test("reads what Open Library sends", () => {
  const { found, by } = fromLibrary(record, isbn)!;
  expect(found).toEqual({ ...blankPaper(), kind: "book", isbn, title: "Unfinished business: Ethiopia and Eritrea at war", year: "2006", publisher: "Red Sea Press", authors: [{ family: "Jacquin-Berdal", given: "Dominique" }, { family: "Plaut", given: "Martin" }] });
  expect(by).toBe("edited by Dominique Jacquin-Berdal and Martin Plaut; with others.");
  expect(["September 1996", "2014-12-07", "c1976", "19960101", ""].map((d) => fromLibrary({ title: "x", publish_date: d }, isbn)!.found.year)).toEqual(["1996", "2014", "1976", "", ""]);
  for (const bad of [null, {}, { title: 3 }, "x"]) expect(fromLibrary(bad, isbn)).toBeNull();
  expect(fromLibrary({ title: "x", authors: "y", publishers: [null, { name: 4 }] }, isbn)!.found).toMatchObject({ authors: [], publisher: "" });
  expect([nameOf("Alexis de Tocqueville"), nameOf("World Bank"), nameOf("Plato")]).toEqual([{ family: "de Tocqueville", given: "Alexis" }, { family: "World Bank", given: "" }, { family: "Plato", given: "" }]);
  // A comma says where the surname ends.
  expect(["García Márquez, Gabriel", "Vargas Llosa, Mario", "Plaut, Martin", "de Tocqueville, Alexis"].map(nameOf)).toEqual([{ family: "García Márquez", given: "Gabriel" }, { family: "Vargas Llosa", given: "Mario" }, { family: "Plaut", given: "Martin" }, { family: "de Tocqueville", given: "Alexis" }]);
  expect(nameOf("Martin Luther King, Jr.").family).not.toBe("Martin Luther King");
  expect(bibtex({ ...found, id: "a", added: 1, note: "" })).toContain(`  isbn = {${isbn}}`);
});

const home = mkdtempSync(join(tmpdir(), "superbooks-")), real = globalThis.fetch, sent: string[] = [];
let app: ReturnType<typeof serve>, base: string;
beforeAll(() => {
  app = serve(0, home); base = `http://127.0.0.1:${app.server.port}`;
  globalThis.fetch = (async (u: any, o: any) => {
    if (String(u).startsWith(base)) return real(u, o);
    sent.push(String(u));
    if (String(u).includes("9780804429573")) throw new TypeError("offline");
    return Response.json(String(u).includes(isbn) ? { [`ISBN:${isbn}`]: record } : {});
  }) as any;
});
afterAll(async () => { globalThis.fetch = real; await app.stop(); rmSync(home, { recursive: true }); });
const ask = (q: string) => fetch(`${base}/api/isbn?${new URLSearchParams({ q })}`);
const put = async (path: string, body: unknown) => (await fetch(base + path, { method: "PUT", body: JSON.stringify(body) })).json() as any;
const papers = async () => (await fetch(`${base}/api/papers`)).json() as any;

test("looks one up without adding it, and keeps the ISBN of one that's added", async () => {
  const { found } = await (await ask("0-688-08599-7")).json() as any;
  expect(sent).toEqual([`https://openlibrary.org/api/books?bibkeys=ISBN:${isbn}&format=json&jscmd=data`]);
  expect(await papers()).toEqual([]);
  expect([(await ask("9780688085996")).status, (await ask("9789994437597")).status, (await ask("9780804429573")).status]).toEqual([400, 404, 502]);

  const { paper } = await put("/api/papers", found);
  expect(paper).toMatchObject({ kind: "book", isbn });
  await put(`/api/papers/${paper.id}`, { ...paper, doc: true, title: "Corrected" });
  expect((await papers())[0]).toMatchObject({ title: "Corrected", doc: true, isbn });
  await put(`/api/papers/${paper.id}`, { ...paper, isbn: "nonsense" });
  expect((await papers())[0].isbn).toBeUndefined();
  expect(sent).toHaveLength(3);      // only when asked
});
