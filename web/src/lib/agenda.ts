import { sameCourse, span } from "../../../server/course";
import type { CourseBook, Coursework, Due, Meeting } from "../../../server/types";

/** A day, as "2027-01-05", on this computer's clock. */
export const dayOf = (at: number | Date) => { const d = new Date(at), two = (n: number) => String(n).padStart(2, "0"); return `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}`; };
/** Noon, so that no change of the clocks moves it to another day. */
export const dated = (day: string) => new Date(`${day}T12:00`);
export const plus = (day: string, n: number) => { const d = dated(day); d.setDate(d.getDate() + n); return dayOf(d); };
export const between = (from: string, to: string) => Math.round((dated(to).getTime() - dated(from).getTime()) / 864e5);

export type Linked = Omit<CourseBook["chapters"][number], "problems"> & { book: string };
/** The chapters something covers, as far as they're still there. A deck counts as one. */
export function chaptersOf(d: Due, courses: Coursework["courses"]): Linked[] {
  return d.covers.flatMap(({ book, chapter }) => {
    const b = courses.flatMap((c) => c.books).find((b) => b.id === book);
    if (!b) return [];
    if (b.slides) return b.chapters.length ? [{ id: "", book, title: b.title, next: (b.chapters.find((c) => c.done < c.sections) ?? b.chapters[0]!).next, sections: b.chapters.reduce((n, c) => n + c.sections, 0), done: b.chapters.reduce((n, c) => n + c.done, 0), minutes: b.chapters.reduce((n, c) => n + c.minutes, 0) }] : [];
    return b.chapters.filter((c) => c.id === chapter).map((c) => ({ ...c, book }));
  });
}

/** Where to rehearse for an exam: its course's primer, if that has any problems. */
export function rehearsal(course: Due["course"], courses: Coursework["courses"]): CourseBook | undefined {
  return course ? courses.filter((c) => sameCourse(c, course)).flatMap((c) => c.books).find((b) => !b.slides && b.chapters.some((c) => c.problems)) : undefined;
}

/** What you said goes first. Reading is done with its chapters, and a quiz or an exam when it's over. */
export function isDone(d: Due, courses: Coursework["courses"], now: number): boolean {
  if (d.done !== null) return d.done;
  if (d.kind === "quiz" || d.kind === "exam") return d.at < now;
  const all = d.kind === "reading" ? chaptersOf(d, courses) : [];
  return all.length > 0 && all.every((c) => c.done === c.sections);
}

/** The classes on a day, the earliest first. */
export function meets(all: Meeting[], day: string): Meeting[] {
  return all.filter((m) => {
    const [first, last] = span(m.course.term);
    return day >= (m.first || first) && day <= (m.last || last) && m.days.includes(dated(day).getDay());
  }).sort((a, b) => a.from.localeCompare(b.from));
}

/** "6:15 – 7:30 PM", or only when it starts. */
export function hours(m: Meeting, locale?: string): string {
  const at = (s: string) => new Date(`2026-01-01T${s}`), clock = new Intl.DateTimeFormat(locale, { hour: "numeric", minute: "2-digit" });
  return m.to > m.from ? clock.formatRange(at(m.from), at(m.to)) : clock.format(at(m.from));
}

export interface Plan { late: Due[]; days: { day: string; meetings: Meeting[]; items: Due[] }[]; exams: Due[]; later: Due[]; done: Due[] }
/** What's due, laid out: what's late, seven days from today, the exams after them, and the rest. */
export function plan(all: Pick<Coursework, "items" | "meetings" | "courses">, now: number): Plan {
  const today = dayOf(now), end = plus(today, 7), over = new Set(all.items.filter((d) => isDone(d, all.courses, now)).map((d) => d.id));
  const items = all.items.filter((d) => !d.hidden).sort((a, b) => a.at - b.at || a.title.localeCompare(b.title, undefined, { numeric: true })), when = new Map(items.map((d) => [d.id, dayOf(d.at)]));
  const open = items.filter((d) => !over.has(d.id)), after = open.filter((d) => when.get(d.id)! >= end);
  return {
    late: open.filter((d) => when.get(d.id)! < today),
    days: Array.from({ length: 7 }, (_, i) => plus(today, i)).map((day) => ({ day, meetings: meets(all.meetings, day), items: items.filter((d) => when.get(d.id) === day) })),
    exams: after.filter((d) => d.kind === "exam"), later: after.filter((d) => d.kind !== "exam"),
    done: items.filter((d) => over.has(d.id) && !(when.get(d.id)! >= today && when.get(d.id)! < end)).reverse(),
  };
}
/** What's due today and tomorrow, for the library. Surveys and the like aren't worth a word there. */
export function soon(all: Coursework, now: number): { today: Due[]; tomorrow: Due[] } {
  const [a, b] = plan(all, now).days.map((d) => d.items.filter((d) => d.kind !== "other" && !isDone(d, all.courses, now)));
  return { today: a!, tomorrow: b! };
}
