/** The week on the Courses page. */
import { expect, test } from "bun:test";
import type { Coursework, Due, Meeting } from "../server/types";
import { chaptersOf, isDone, meets, plan, soon } from "../web/src/lib/agenda";

const at = (day: number, hour = 12, min = 0) => new Date(2027, 1, day, hour, min).getTime();      // in February 2027, whose first is a Monday
const due = (id: string, when: number, more: Partial<Due> = {}): Due => ({ id, title: id, at: when, kind: "homework", course: null, about: "", done: null, covers: [], ...more });
const chapter = (id: string, done: number) => ({ id, title: id, sections: 2, done, next: `${id}.1`, minutes: 5 });
const courses: Coursework["courses"] = [{ code: "A", term: "Spring 2027", title: "", books: [{ id: "b", title: "B", chapters: [chapter("one", 2), chapter("two", 1)] }, { id: "deck", title: "Deck", slides: true, chapters: [chapter("x", 2), chapter("y", 0)] }] }];
const all = (items: Due[], meetings: Meeting[] = []): Coursework => ({ items, meetings, courses, names: [], link: null });
const now = at(3, 15);

test("late, this week, exams, later and done each have their place", () => {
  const p = plan(all([due("late", at(2, 23, 59)), due("earlier today", at(3, 9)), due("last minute", at(3, 23, 59)), due("sixth", at(9)), due("seventh", at(10)), due("exam", at(20), { kind: "exam" }), due("old", at(1), { done: true }), due("hidden", at(1), { hidden: true }), due("ticked", at(3, 18), { done: true })]), now);
  const ids = (l: Due[]) => l.map((d) => d.id);
  expect(ids(p.late)).toEqual(["late"]);
  expect(p.days.map((d) => ids(d.items))).toEqual([["earlier today", "ticked", "last minute"], [], [], [], [], [], ["sixth"]]);
  expect([ids(p.exams), ids(p.later), ids(p.done)]).toEqual([["exam"], ["seventh"], ["old"]]);
});
test("reading is done with its chapters, an exam when it's over, and you have the last word", () => {
  const read = (chapters: string[], more = {}) => isDone(due("r", at(5), { kind: "reading", covers: chapters.map((chapter) => ({ book: "b", chapter })), ...more }), courses, now);
  expect([read(["one"]), read(["one", "two"]), read([]), read(["gone"]), read(["one"], { done: false }), read(["two"], { done: true })]).toEqual([true, false, false, false, false, true]);
  expect([isDone(due("e", at(2), { kind: "exam" }), courses, now), isDone(due("e", at(5), { kind: "exam" }), courses, now), isDone(due("h", at(2), { covers: [{ book: "b", chapter: "one" }] }), courses, now)]).toEqual([true, false, false]);
});
test("a deck counts as one, and opens at what isn't read", () => {
  expect(chaptersOf(due("d", at(5), { covers: [{ book: "deck", chapter: "" }, { book: "gone", chapter: "one" }] }), courses)).toMatchObject([{ title: "Deck", sections: 4, done: 2, minutes: 10, next: "y.1" }]);
});
test("classes meet in their term, or between their own days", () => {
  const m = (id: string, more = {}): Meeting => ({ id, course: { code: "A", term: "Spring 2027" }, days: [3], from: "18:15", to: "", room: "", first: "", last: "", ...more });
  const list = [m("late"), m("early", { from: "09:00" }), m("starts later", { first: "2027-02-04" }), m("fall", { course: { code: "A", term: "Fall 2027" } })];
  expect(meets(list, "2027-02-03").map((x) => x.id)).toEqual(["early", "late"]);
  expect(meets(list, "2027-02-04")).toEqual([]);
});
test("the library's line leaves out what's done, and surveys", () => {
  const s = soon(all([due("a", at(3, 23, 59)), due("b", at(4)), due("c", at(4), { done: true }), due("d", at(3, 20), { kind: "other" }), due("e", at(5))]), now);
  expect([s.today.map((d) => d.id), s.tomorrow.map((d) => d.id)]).toEqual([["a"], ["b"]]);
});
