/** Coursework: calendars read as Brightspace writes them, and what's yours kept when they change. */
import { afterAll, expect, spyOn, test } from "bun:test";
import { mkdirSync, mkdtempSync, readFileSync, rmSync, statSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { BIGGEST, entries } from "../server/calendar";
import { rank, sameCourse, span, termEnding, termOf } from "../server/course";
import { courseFor, kindOf, taken } from "../server/due";
import { serve } from "../server/index";
import type { Coursework } from "../server/types";

const event = (uid: string, name: string, at: string, more = "") => `BEGIN:VEVENT\r\nUID:${uid}@school.example\r\nDTSTART${/^[;:]/.test(at) ? at : `:${at}`}\r\nSUMMARY:${name}\r\nLOCATION:Ports and Harbors Section 001\r\n${more}END:VEVENT\r\n`;
const calendar = (...events: string[]) => `BEGIN:VCALENDAR\r\nVERSION:2.0\r\n${events.join("")}END:VCALENDAR\r\n`;
/** A time so many days from now, as a calendar writes it. */
const stamp = (days: number) => new Date(Date.now() + days * 864e5).toISOString().replace(/[-:]|\.\d+/g, "");

test("what opens and closes is left out, and names are cleaned", () => {
  const all = entries(calendar(event("1", "Week 1 Quiz - Due", "20260902T221500Z"), event("2", "Slides - Available", "20260902T221500Z"), event("3", "Slides - Availability Ends", "20260902T221500Z"),
    event("4", "Question\\, Audience\\, Predic\r\n tion", "20260902T221500Z"), event("5", "Submission Folder Special Access: Homework 5 - Due", "20260902T221500Z")))!;
  expect(all.map((e) => e.title)).toEqual(["Week 1 Quiz", "Question, Audience, Prediction", "Homework 5"]);
  expect(all[0]).toMatchObject({ at: Date.UTC(2026, 8, 2, 22, 15), from: "Ports and Harbors Section 001" });
});
test("a description is only ever words, with the page it's about", () => {
  const [e] = entries(calendar(event("1", "Exam 2 - Due", "20261118T231500Z", "DESCRIPTION:<h2>Exam 2</h2>\\n<ul><li>Covers 3.4 &ndash\\; 3.9\\, 3.11</li></ul><script>alert(1)</script>\\n\\nAssignments:\\nExam 2 - https://school.example/folder?db=1&ou=2\\n\\n\\nView event - https://school.example/event/9\r\n")))!;
  expect(e!.about).toBe("• Covers 3.4 – 3.9, 3.11");
  expect(e!.url).toBe("https://school.example/folder?db=1&ou=2");
  expect(entries(calendar(event("1", "A", "20261118T231500Z", "DESCRIPTION:x - https://127.0.0.1/a\r\n")))![0]!.url).toBe("");
});
test("times in a zone, and days without one", () => {
  const at = (when: string) => entries(calendar(event("1", "A", when)))![0]!;
  expect(at(";TZID=America/New_York:20261101T233000").at).toBe(Date.UTC(2026, 10, 2, 4, 30));      // the day the clocks go back
  expect(at(";TZID=America/New_York:20260701T120000").at).toBe(Date.UTC(2026, 6, 1, 16));
  expect(at(";VALUE=DATE:20260701")).toMatchObject({ at: new Date(2026, 6, 1, 23, 59).getTime(), allDay: true });
});
test("something else, or half a calendar, isn't one", () => {
  expect(entries("<html>Sign in</html>")).toBeNull();
  expect(entries(calendar(event("1", "A", "20260701T120000Z")).slice(0, -20))).toBeNull();
  expect(entries(calendar())).toEqual([]);
});
test("a description made to be slow isn't, and one that's too big isn't read", () => {
  const big = (s: string) => calendar(event("1", "A", "20260701T120000Z", `DESCRIPTION:${s.repeat(300_000 / s.length)}\r\n`));
  const began = performance.now();
  for (const s of ["<a", "<li ", "<br ", "<script>", "<", "\\n", "&a", " - https://"]) expect(entries(big(s))).toHaveLength(1);
  expect(performance.now() - began).toBeLessThan(1000);
  // Not one long thing, but many that are as long as they can be.
  const many = performance.now();
  expect(entries(calendar(...Array.from({ length: 90 }, (_, i) => event(String(i), "A", "20260701T120000Z", `DESCRIPTION:${"<a".repeat(10_000)}\r\n`))))).toHaveLength(90);
  expect(performance.now() - many).toBeLessThan(1000);
  expect(entries(calendar(event("1", "A", "20260701T120000Z", `DESCRIPTION:${"a".repeat(BIGGEST)}\r\n`)))).toBeNull();
});
test("terms, and the one that's ending", () => {
  const at = (y: number, m: number, d: number) => new Date(y, m - 1, d, 12).getTime();
  expect([at(2027, 5, 31), at(2027, 6, 1), at(2027, 7, 31), at(2027, 8, 1), at(2027, 12, 31)].map(termOf)).toEqual(["Spring 2027", "Summer 2027", "Summer 2027", "Fall 2027", "Fall 2027"]);
  expect([at(2027, 1, 4), at(2027, 1, 21), at(2027, 1, 22), at(2027, 6, 3), at(2027, 8, 2), at(2027, 10, 1)].map(termEnding)).toEqual(["Fall 2026", "Fall 2026", null, "Spring 2027", "Summer 2027", null]);
  expect(span("Fall 2026")).toEqual(["2026-08-01", "2026-12-31"]);
  expect(["Spring 2027", "Fall 2026", "Summer 2026"].sort((a, b) => rank(a) - rank(b))).toEqual(["Summer 2026", "Fall 2026", "Spring 2027"]);
  expect(sameCourse({ code: "port 1", term: "Fall 2026" }, { code: "PORT 1", term: "Fall 2026" })).toBe(true);
});
test("finds the course that's meant, or none", () => {
  const all = [{ code: "ST 7", title: "Statistical Programming in R and Python" }, { code: "ST 8", title: "Statistical Methods" }, { code: "MATH 84", title: "Probability" }];
  expect(courseFor("Statistical Programming Section 001", all)).toBe("ST 7");
  expect(courseFor("Probability (Section 2)", all)).toBe("MATH 84");
  expect(courseFor("MATH-84-001 Chance", all)).toBe("MATH 84");
  expect(courseFor("Statistical", all)).toBeNull();      // it could be two
  expect(courseFor("", all)).toBeNull();
});
test("kinds by name", () => {
  expect(["Exam 1", "Exam Corrections", "Week 1 Quiz", "Midsemester Survey", "Annotations 03", "R HW 02", "Final Project", "Final Exam: Dec 16"].map(kindOf)).toEqual(["exam", "homework", "quiz", "other", "reading", "homework", "homework", "exam"]);
});

const entry = (uid: string, at: number, title = uid) => ({ uid, title, at, from: "Ports", about: "", url: "" });
test("what you did stays when a date moves, and what was taken out goes", () => {
  const first = taken([], [entry("a", 50), entry("b", 200), entry("c", 300), entry("d", 400)], true, 100).put;
  expect(first.map((d) => d.done)).toEqual([true, null, null, null]);      // the first was over when it came
  const b = { ...first[1]!, done: true, covers: [{ book: "x", chapter: "1" }] };
  const now = taken([first[0]!, b, first[2]!, first[3]!], [entry("a", 500), entry("b", 250, "B, moved")], true, 120);
  expect(now.put.find((d) => d.id === first[0]!.id)).toMatchObject({ at: 500, done: null });      // it's due after all
  expect(now.put.find((d) => d.id === b.id)).toMatchObject({ title: "B, moved", at: 250, done: true, covers: b.covers });
  expect(now.drop).toEqual([first[2]!.id, first[3]!.id]);
  const without = taken([b, first[2]!], [entry("c", 300)], true, 120);
  expect(without.put.find((d) => d.id === b.id)!.feed!.gone).toBe(true);      // you had ticked it
  expect(taken([b, first[2]!], [], true, 120)).toEqual({ put: [], drop: [] });      // an empty one takes nothing out
  expect(taken([b, first[2]!], [entry("z", 300)], false, 120).drop).toEqual([]);      // nor does a file
});

const home = mkdtempSync(join(tmpdir(), "superbooks-due-"));
const now = new Date(), term = `${now.getMonth() < 5 ? "Spring" : now.getMonth() < 7 ? "Summer" : "Fall"} ${now.getFullYear()}`;
mkdirSync(join(home, "books", "ports"), { recursive: true });
writeFileSync(join(home, "books", "ports", "book.json"), JSON.stringify({ id: "ports", title: "PORT 101 Ports and Harbors", author: "A", edition: "", pageOffset: 0, answers: {}, answersIntro: [], course: { code: "PORT 101", term },
  chapters: [{ id: "one", label: "Week 1", title: "Rope", part: null, epigraph: null, sections: [1, 2].map((n) => ({ id: `one.${n}`, title: `Part ${n}`, page: 1, blocks: [{ t: "p", id: `one.${n}.1`, page: 1, r: [[Array(238).fill("rope").join(" "), ""]] }] })) }] }));
const app = serve(0, home), base = `http://127.0.0.1:${app.server.port}/api`;
afterAll(async () => { await app.stop(); rmSync(home, { recursive: true }); });
const send = async (path: string, body?: unknown, method = "PUT") => { const r = await fetch(`${base}/${path}`, { method, body: typeof body === "string" ? body : JSON.stringify(body) }); return { status: r.status, said: await r.json() as Coursework & { problem?: string } }; };
const list = async () => await (await fetch(`${base}/due`)).json() as Coursework;
const own = { title: "Read the ledger", at: Date.now() + 1e8, kind: "reading", course: { code: "PORT 101", term }, about: "", done: null, covers: [{ book: "ports", chapter: "one" }] };

test("your own items, and what's left of their chapters", async () => {
  await send("due/own-12345678", own);
  await fetch(`${base}/done/ports/one.1`, { method: "PUT", body: JSON.stringify({ done: true }) });
  const { items, courses } = await list();
  expect(items).toMatchObject([{ id: "own-12345678", title: "Read the ledger" }]);
  expect(courses[0]!.title).toBe("Ports and Harbors");
  const [chapter] = courses[0]!.books[0]!.chapters;
  expect(chapter).toMatchObject({ title: "Week 1: Rope", sections: 2, done: 1, next: "one.2" });
  expect(chapter!.minutes).toBeCloseTo(1, 1);
  for (const bad of [{ ...own, title: " " }, { ...own, at: "soon" }, { ...own, kind: "nap" }, { ...own, course: { code: "A", term: "Someday" } }, { ...own, covers: [{ book: "../x", chapter: "" }] }, null]) expect((await send("due/own-12345679", bad)).status).toBe(400);
  expect((await send("due/feed-made-up", own)).status).toBe(400);
  expect((await send("due/own-12345678", undefined, "DELETE")).said.items).toEqual([]);
});
test("a file's items find their course, and only what's yours can be changed", async () => {
  const { said } = await send("calendar/file", calendar(event("1", "Homework 1 - Due", stamp(40 / 24))));
  expect(said.items).toMatchObject([{ title: "Homework 1", course: { code: "PORT 101" }, done: null }]);
  const [d] = said.items;
  const after = (await send(`due/${d!.id}`, { ...d, title: "Mine now", at: 5, done: true })).said.items[0]!;
  expect(after).toMatchObject({ title: "Homework 1", at: d!.at, done: true });
  expect((await send("calendar/match", { id: said.names[0]!.id, course: null })).said.items[0]!.course).toBeNull();
  expect((await send("calendar/file", "hello")).said.problem).toBe("kind");
});
test("what's due in January can be for a course from the fall", async () => {
  const add = (id: string, code: string, title: string) => { mkdirSync(join(home, "books", id)); writeFileSync(join(home, "books", id, "book.json"), JSON.stringify({ id, title: `${code} ${title}`, author: "A", edition: "", pageOffset: 0, answers: {}, answersIntro: [], chapters: [], course: { code, term: "Fall 2031" } })); };
  add("quays", "PORT 301", "Quays"); add("ropes", "PORT 302", "Ropes");
  const due = (uid: string, where: string, at: string) => event(uid, `Essay ${uid}`, at).replace("Ports and Harbors", where);
  const { said } = await send("calendar/file", calendar(due("71", "Quays", "20320104T200000Z"), due("72", "Ropes", "20320104T200000Z"), due("73", "Ropes", "20320305T200000Z")));
  const of = (n: string, all = said) => all.items.find((d) => d.title === `Essay ${n}`)!.course;
  expect(of("71")).toEqual({ code: "PORT 301", term: "Fall 2031" });
  expect([of("72"), of("73")]).toEqual([null, null]);      // it goes on into March, so it's another course
  const name = said.names.find((n) => n.name.startsWith("Ropes"))!;
  expect(of("72", (await send("calendar/match", { id: name.id, course: { code: "PORT 302", term: "Fall 2031" } })).said)).toEqual({ code: "PORT 302", term: "Fall 2031" });
});
test("when classes meet", async () => {
  const m = { course: { code: "PORT 101", term }, days: [4, 2, 2], from: "18:15", to: "", room: "Dock 2", first: "", last: "" };
  expect((await send("meetings/12345678", m)).said.meetings).toEqual([{ ...m, id: "12345678", days: [2, 4] }]);
  expect((await send("meetings/12345678", { ...m, days: [9] })).status).toBe(400);
  expect((await send("meetings/12345678", undefined, "DELETE")).said.meetings).toEqual([]);
});
test("the link is kept to itself", async () => {
  const real = globalThis.fetch, asked: string[] = [], secret = "https://school.example/feed.ics?token=hush";
  let answer = () => new Response(calendar(event("9", "Exam 1 - Due", stamp(9))));
  const web = spyOn(globalThis, "fetch").mockImplementation((async (to: any, init: any) => { if (String(to).startsWith(base)) return real(to, init); asked.push(String(to)); return answer(); }) as any);
  try {
    for (const bad of ["http://school.example/a", "https://localhost/a", "https://192.168.1.4/a", "feed"]) expect((await send("calendar/link", { link: bad })).said.problem).toBe("address");
    expect(asked).toEqual([]);
    const { said } = await send("calendar/link", { link: secret.replace("https", "webcal") });
    expect(asked).toEqual([secret]);
    expect(said.link!.host).toBe("school.example");
    expect(JSON.stringify(said)).not.toContain("hush");
    expect(statSync(join(home, "calendar.json")).mode & 0o777).toBe(0o600);
    expect(said.items.some((d) => d.title === "Exam 1" && d.kind === "exam")).toBe(true);
    // A link that sends you somewhere closer to home isn't followed.
    answer = () => new Response(null, { status: 302, headers: { location: "https://127.0.0.1/x" } });
    expect((await send("calendar/refresh")).said.link!.problem).toBe("refused");
    answer = () => new Response("<html>Sign in</html>");
    const after = (await send("calendar/refresh")).said;
    expect(after.link!.problem).toBe("kind");
    expect(after.items).toHaveLength(said.items.length);      // nothing is lost over it
    expect(readFileSync(join(home, "calendar.json"), "utf8")).toContain("hush");
    expect((await send("calendar/link", undefined, "DELETE")).said.link).toBeNull();
  } finally { web.mockRestore(); }
});
