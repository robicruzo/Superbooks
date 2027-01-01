/** Coursework: what's due, when classes meet, and the calendar that some of it comes from. */
import { chmodSync, readFileSync, renameSync, unlinkSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { mark } from "./address";
import { follow, outside, read } from "./articles";
import { entries, type Entry } from "./calendar";
import type { Outline } from "./outline";
import { before, pace } from "./pace";
import type { Store } from "./store";
import type { Course, Coursework, Due, DueKind, Meeting, Problem } from "./types";

export const KINDS: DueKind[] = ["homework", "reading", "quiz", "exam", "other"];
/** What something seems to be, by its name. */
export const kindOf = (title: string): DueKind => (/\b(survey|poll|evaluations?|cats)\b/i.test(title) ? "other" : /\bcorrections?\b/i.test(title) ? "homework" : /\b(exam|midterm|final)\b(?! (project|paper|report|draft))/i.test(title) ? "exam"
  : /\bquiz\b/i.test(title) ? "quiz" : /\b(read|reading|readings|annotations?)\b/i.test(title) ? "reading" : "homework");
/** The term that a day is in, as courses name theirs. */
export const termOf = (at: number) => { const d = new Date(at), m = d.getMonth(); return `${m < 5 ? "Spring" : m < 7 ? "Summer" : "Fall"} ${d.getFullYear()}`; };
export const sameCourse = (a: Course | null, b: Course | null) => !!a && !!b && a.term === b.term && a.code.toLowerCase() === b.code.toLowerCase();

const flat = (s: string) => s.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();
/** Which course a calendar means by a name such as "Probability Section 001". Null when none fits, or more than one does. */
export function courseFor(name: string, courses: { code: string; title: string }[]): string | null {
  const said = flat(name.replace(/[\s,(-]*\b(section|sec)\b\.?\s*\w+\)?\s*$/i, "")), tight = said.replaceAll(" ", "");
  if (!said) return null;
  const one = (fits: (title: string, code: string) => boolean) => { const all = new Set(courses.filter((c) => fits(flat(c.title), flat(c.code).replaceAll(" ", ""))).map((c) => c.code)); return all.size === 1 ? [...all][0]! : null; };
  return one((t) => t === said) ?? one((_, c) => c.length > 3 && tight.includes(c)) ?? one((t) => !!t && (t.startsWith(`${said} `) || said.startsWith(`${t} `)));
}

type Kept = Omit<Due, "course"> & { course?: Course | null };
/** A calendar's entries, put with what's kept. Your ticks, chapters and kinds stay as they are. With "linked" it's the whole calendar, so what's still to come and isn't in it anymore was taken out. */
export function taken(had: Kept[], all: Entry[], linked: boolean, now: number): { put: Kept[]; drop: string[] } {
  const by = new Map(had.map((d) => [d.id, d])), put: Kept[] = [], seen = new Set<string>();
  for (const e of all) {
    const id = `feed-${mark(e.uid)}`, old = by.get(id);
    seen.add(id);
    const feed = { from: e.from, url: e.url, ...(linked || old?.feed?.linked ? { linked: true as const } : {}) };
    const facts = { id, title: e.title, at: e.at, allDay: e.allDay, about: e.about, feed };
    if (!old) put.push({ ...facts, kind: kindOf(e.title), covers: [], ...(e.at < now ? { done: true, past: true as const } : { done: null }) });
    // It was only done because it was over, and now it isn't.
    else put.push({ ...old, ...facts, ...(old.past && e.at > now ? { done: null, past: undefined } : {}) });
  }
  const gone = linked && all.length ? had.filter((d) => d.feed?.linked && d.at > now && !seen.has(d.id)) : [];
  const yours = (d: Kept) => !d.hidden && (d.done || d.covers.length > 0);
  return { put: [...put, ...gone.filter(yours).map((d) => ({ ...d, feed: { ...d.feed!, gone: true as const } }))], drop: gone.filter((d) => !yours(d)).map((d) => d.id) };
}

const text = (x: unknown, most: number): x is string => typeof x === "string" && x.length <= most;
const validCourse = (c: any): c is Course | null => c === null || !!c && text(c.code, 40) && !!c.code.trim() && /^(Spring|Summer|Fall) 20\d\d$/.test(c.term);
const validCovers = (c: any) => Array.isArray(c) && c.length <= 200 && c.every((x) => /^[\w-]{1,200}$/.test(x?.book) && text(x.chapter, 200));
const validTime = (at: unknown) => Number.isInteger(at) && Math.abs(at as number) < 8e15;
const yoursIn = (b: any) => [true, false, null].includes(b?.done) && validCovers(b.covers) && KINDS.includes(b.kind);
const validDay = (d: unknown) => d === "" || typeof d === "string" && /^\d{4}-\d\d-\d\d$/.test(d);
const validMeeting = (m: any): m is Meeting => !!m && validCourse(m.course) && !!m.course && Array.isArray(m.days) && m.days.length > 0 && m.days.length <= 7 && m.days.every((d: unknown) => Number.isInteger(d) && (d as number) >= 0 && (d as number) < 7)
  && /^\d\d:\d\d$/.test(m.from) && /^(\d\d:\d\d)?$/.test(m.to) && text(m.room, 100) && validDay(m.first) && validDay(m.last);

interface Link { link: string; at: number; tried: number; problem?: Problem }

export class Coursebook {
  private file: string;
  private asking?: Promise<Problem | null>;
  constructor(home: string, private store: Store, private outlines: () => Promise<Outline[]>) { this.file = join(home, "calendar.json"); }

  /** The link works like a password, so it's in a file of its own that only you can read, and is never sent to the page or written to the log. */
  private link(): Link | null { try { const l = JSON.parse(readFileSync(this.file, "utf8")); return typeof l?.link === "string" ? l : null; } catch { return null; } }
  private keep(l: Link) {
    const to = `${this.file}.new`;
    writeFileSync(to, JSON.stringify(l), { mode: 0o600 });
    chmodSync(to, 0o600);
    renameSync(to, this.file);
  }
  unlink() { try { unlinkSync(this.file); } catch { /* there was none */ } }

  private take(all: Entry[], linked: boolean) {
    const { put, drop } = taken(this.store.coursework("due"), all, linked, Date.now());
    this.store.putCoursework("due", put, drop);
  }
  /** Adds what's in a file. It may be one course's, so nothing is taken out. */
  fromFile(body: string): boolean {
    const all = entries(body);
    if (all) this.take(all, false);
    return !!all;
  }

  private async fetch(address: string): Promise<Entry[] | Problem> {
    const url = URL.parse(address.trim().replace(/^webcals?:/i, "https:")), safe = (u: URL | null): u is URL => outside(u) && u.protocol === "https:";
    if (!safe(url)) return "address";
    try {
      const r = (await follow(url, "text/calendar", safe))?.r;
      if (!r) return "refused";
      if (!r.ok) { await r.body?.cancel(); return r.status >= 500 ? "unreachable" : "refused"; }
      const data = await read(r);
      return data && entries(new TextDecoder().decode(data)) || "kind";
    } catch { return "unreachable"; }
  }
  /** Keeps a link, once it has been seen to work. */
  async connect(address: string): Promise<Problem | null> {
    const all = await this.fetch(address);
    if (typeof all === "string") return all;
    this.keep({ link: address.trim(), at: Date.now(), tried: Date.now() });
    this.take(all, true);
    return null;
  }
  /** Asks the link for what's new. Two that ask at once get the same answer. */
  refresh(): Promise<Problem | null> {
    return this.asking ??= (async () => {
      const l = this.link();
      if (!l) return null;
      const all = await this.fetch(l.link), now = Date.now();
      if (this.link()?.link !== l.link) return null;      // it was changed or forgotten meanwhile
      if (typeof all === "string") { this.keep({ ...l, tried: now, problem: all }); return all; }
      this.take(all, true);
      this.keep({ link: l.link, at: now, tried: now });
      return null;
    })().finally(() => { this.asking = undefined; });
  }

  async list(): Promise<Coursework> {
    const books = await this.outlines(), { done, last } = this.store.progress(), all = this.store.spentInAll(), spent = this.store.spent();
    const courses: Coursework["courses"] = [];
    for (const b of books) {
      let c = courses.find((c) => sameCourse(c, b.course!));
      if (!c) courses.push(c = { code: b.course!.code, term: b.course!.term, title: "", books: [] });
      if (!b.slides) c.title ||= b.title.replace(`${c.code} `, "");
      const read = new Set(done(b.id)), at = last(b.id), rate = pace(all, spent.get(b.id));
      c.books.push({ id: b.id, title: b.title, ...(b.slides && { slides: true as const }), chapters: b.chapters.flatMap((ch) => {
        const ids = ch.sections.filter((s) => !s.extra).map((s) => s.id), left = ids.filter((id) => !read.has(id));
        const words = left.reduce((n, id) => n + (b.size.sections.get(id) ?? []).reduce((k, [, w]) => k + w, 0) - (id === at?.section ? before(b.size, id, at.block) : 0), 0);
        return ids.length ? [{ id: ch.id, title: [ch.label, ch.title].filter(Boolean).join(": "), sections: ids.length, done: ids.length - left.length, next: left[0] ?? ids[0]!, minutes: words / rate }] : [];
      }) });
    }
    const chosen = new Map(this.store.coursework<{ id: string; course: Course | null }>("match").map((m) => [m.id, m.course])), names = new Map<string, Coursework["names"][number]>();
    const items = this.store.coursework<Kept>("due").map((d): Due => {
      if (!d.feed) return { ...d, course: d.course ?? null };
      const term = termOf(d.at), id = `${term}: ${d.feed.from}`;
      let n = names.get(id);
      if (!n) {
        const code = chosen.has(id) ? null : courseFor(d.feed.from, courses.filter((c) => c.term === term));
        names.set(id, n = { id, name: d.feed.from, term, course: chosen.has(id) ? chosen.get(id)! : code ? { code, term } : null });
      }
      return { ...d, course: n.course };
    });
    const l = this.link();
    return { items, courses, meetings: this.store.coursework<Meeting>("meeting"), names: [...names.values()].filter((n) => n.name),
      link: l && { host: URL.parse(l.link.replace(/^webcals?:/i, "https:"))?.hostname ?? "", at: l.at, tried: l.tried, ...(l.problem && { problem: l.problem }) } };
  }

  /** Every change answers with all of it as it is now. Null when what was sent makes no sense. */
  async change(method: string, kind: string, id: string, req: Request): Promise<Coursework | { problem: Problem } | null> {
    const body = async () => await req.json().catch(() => null) as any;
    if (kind === "due" && method === "PUT") {
      const b = await body(), old = this.store.coursework<Kept>("due").find((d) => d.id === id);
      if (!yoursIn(b)) return null;
      const yours = { done: b.done, covers: b.covers.map((c: any) => ({ book: c.book, chapter: c.chapter })), kind: b.kind };
      // What the calendar says can't be changed here, since it would be changed back.
      if (old?.feed) this.store.putCoursework("due", [{ ...old, ...yours, past: old.past && b.done ? true : undefined, hidden: b.hidden === true ? true : undefined }]);
      else {
        if (!/^own-[\w-]{8,60}$/.test(id) || !text(b.title, 300) || !b.title.trim() || !text(b.about, 4000) || !validTime(b.at) || !validCourse(b.course)) return null;
        this.store.putCoursework("due", [{ id, title: b.title.trim(), at: b.at, allDay: b.allDay === true ? true : undefined, about: b.about.trim(), course: b.course && { code: b.course.code.trim(), term: b.course.term }, ...yours }]);
      }
    } else if (kind === "due" && method === "DELETE" && id.startsWith("own-")) this.store.putCoursework("due", [], [id]);
    else if (kind === "meetings" && method === "PUT") {
      const m = await body();
      if (!/^[\w-]{8,60}$/.test(id) || !validMeeting(m)) return null;
      this.store.putCoursework("meeting", [{ id, course: m.course, days: [...new Set(m.days)].sort(), from: m.from, to: m.to, room: m.room.trim(), first: m.first, last: m.last }]);
    } else if (kind === "meetings" && method === "DELETE") this.store.putCoursework("meeting", [], [id]);
    else if (kind === "calendar" && method === "PUT" && id === "file") { if (!this.fromFile(await req.text())) return { problem: "kind" }; }
    else if (kind === "calendar" && method === "PUT" && id === "link") {
      const b = await body();
      if (!text(b?.link, 3000)) return null;
      const problem = await this.connect(b.link);
      if (problem) return { problem };
    } else if (kind === "calendar" && method === "DELETE" && id === "link") this.unlink();
    else if (kind === "calendar" && method === "PUT" && id === "refresh") await this.refresh();
    else if (kind === "calendar" && method === "PUT" && id === "match") {
      const b = await body();
      if (!text(b?.id, 300) || !validCourse(b.course)) return null;
      this.store.putCoursework("match", [{ id: b.id, course: b.course }]);
    } else return null;
    return this.list();
  }
}
