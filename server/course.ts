/** Courses and their terms. Used by the server and the page alike. */
import type { Course } from "./types";

/** The terms of a year in order, with the days they begin and end. */
const TERMS = [["Spring", "01-01", "05-31"], ["Summer", "06-01", "07-31"], ["Fall", "08-01", "12-31"]] as const;
const two = (n: number) => String(n).padStart(2, "0");

/** The term that a day is in, as courses name theirs. */
export const termOf = (at: number) => { const d = new Date(at), day = `${two(d.getMonth() + 1)}-${two(d.getDate())}`; return `${TERMS.find(([, , last]) => day <= last)![0]} ${d.getFullYear()}`; };
/** The first and last day of a term, as "2027-01-01". */
export const span = (term: string): [string, string] => { const [name, year] = term.split(" "), t = TERMS.find(([n]) => n === name)!; return [`${year}-${t[1]}`, `${year}-${t[2]}`]; };
/** Puts terms in order of time. */
export const rank = (term: string) => { const [name, year] = term.split(" "); return Number(year) * 10 + TERMS.findIndex(([n]) => n === name); };
export const isTerm = (term: unknown): term is string => typeof term === "string" && /^\w+ 20\d\d$/.test(term) && TERMS.some(([n]) => term.startsWith(`${n} `));
/** The term before, if a day is in the first three weeks of its own. What's due then may still be for a course that's ending. */
export function termEnding(at: number): string | null {
  const first = new Date(`${span(termOf(at))[0]}T00:00`), end = new Date(first);
  end.setDate(end.getDate() + 21);
  return at < end.getTime() ? termOf(first.getTime() - 1) : null;
}

/** A course by its code and term, however the code is written. */
export const courseKey = (c: Course) => `${c.code.toLowerCase()}, ${c.term}`;
export const sameCourse = (a: Course | null, b: Course | null) => !!a && !!b && courseKey(a) === courseKey(b);
/** A course as it's shown. */
export const courseName = (c: Course) => `${c.code}, ${c.term}`;
