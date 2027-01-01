import { flushSync } from "svelte";
import { tr } from "./lang";
import type { Found, Pages, Paper } from "../../../server/papers";
import type { ByIsbn } from "../../../server/isbn";
import type { ArticleSummary, Book, BookSummary, Chapter, Graph, Highlight, InCourse, Mark, Reading, Saved, Section, Span, Spent } from "../../../server/types";
import type { Word } from "../../../server/words";
import { TAGS } from "../../../server/address";
import { left, nothing, pace } from "../../../server/pace";
import { Clock } from "./clock";
import { guest, half, other, shared } from "./half";
import { passing, Queue } from "./queue";
import { recallKey } from "./recall";

export const COLORS = ["yellow", "blue", "green", "orange"] as const;

/** What stands in for the hidden sentences on slides. */
export type Cover = "bars" | "nothing";
export type Reveal = "sentence" | "line";
/** When a ■ shows where the paragraph ends. "count": only for one split over several slides, instead of the 1/2. */
export type EndMark = "off" | "always" | "last" | "count";
// These were once a single choice.
const was = localStorage.getItem("cover");
if (was === "end" || was === "mark" || was === "box") {
  localStorage.setItem("cover", "nothing");
  if (was === "box") localStorage.setItem("framed", "on"); else localStorage.setItem("endmark", was === "end" ? "always" : "last");
}
function endMark(): EndMark {
  const kept = localStorage.getItem("endmark");
  return kept === "always" || kept === "last" || kept === "count" ? kept : "off";
}

/** How much to read before a stop. "done" counts paragraphs or seconds. */
export interface Goal { unit: "paragraphs" | "minutes"; of: number; done: number; met: boolean }
function goal(): Goal | null {
  const [, of, unit] = localStorage.getItem("goal")?.match(/^(\d+) (paragraphs|minutes)$/) ?? [];
  return of ? { unit: unit as Goal["unit"], of: Number(of), done: 0, met: false } : null;
}

class App {
  route = $state<string[]>(parse());
  shelf = $state.raw<BookSummary[] | null>(null);
  reading = $state.raw<Reading[]>([]);      // what to pick up again, the latest first
  gone = $state.raw<{ title: string; trash: string } | null>(null);      // the book that was just deleted
  folders = $state.raw<string[]>([]);      // "Fiction/Russian Literature" is inside "Fiction"
  all = $state.raw<Spent>(nothing());      // time spent on everything
  book = $state.raw<Book | null>(null);
  course = $state.raw<InCourse[]>([]);      // what's in its course, with the book itself
  saved = $state<Saved>({ highlights: [], notes: {}, answers: {}, graphs: {}, marks: {}, done: [], last: null, at: null, star: false, tags: [], bookmarks: [], time: nothing(), all: nothing() });
  /** The book on the screen isn't on the shelf yet. */
  preview = $derived(!!this.book?.id.startsWith("import-"));
  /** Takes sections out of a preview, or makes one page of them. The bar over it does the work. */
  recast = async (_what: "cut" | "join", _sections: string[]): Promise<void> => {};
  into = "";      // the folder it was brought to
  /** What Calibre's catalogue is showing. */
  /** What the highlights page shows, kept while one of them is looked at. */
  marked = $state({ query: "", by: "newest", book: "", colors: [] as string[], tags: [] as string[], room: 50, y: 0 });
  catalogue = $state({ epub: { query: "", fresh: false, by: "added", page: 1, y: 0 }, pdf: { query: "", fresh: false, by: "added", page: 1, y: 0 } });
  error = $state("");
  unsaved = $state(false);
  stuck = $state(false);      // the server won't take something you wrote
  refused = $state(false);      // the server said no to a change, and would again
  /** Where another tab's version of a note went, when both had changed. */
  kept = $state.raw<{ url: string; path: string; left?: boolean } | null>(null);
  /** Where what closed tabs left behind went, until it's been seen. */
  recovered = $state.raw<string[]>([]);
  /** Counts up when notes on the screen have to be replaced. */
  turns = $state.raw<Record<string, number>>({});
  told = $state.raw<{ url: string; step: "saving" | "saved" } | null>(null);      // what the page of a note says about it
  theme = $state(localStorage.getItem("theme") ?? "auto");
  paper = $state(localStorage.getItem("paper") ?? "plain");      // the background
  accent = $state(localStorage.getItem("accent") ?? "plum");
  font = $state(localStorage.getItem("font") ?? "");      // of the books' text; empty for the one it comes with
  size = $state(Number(localStorage.getItem("size")) || 1);
  editing = $state<string | null>(null);
  focusing = $state(false);      // one sentence lit at a time
  big = $state(localStorage.getItem("big") !== "off");      // with larger text there
  stops = $state(localStorage.getItem("stops") !== "off");      // where a paragraph is looked back on before the next
  slides = $state(false);      // the same, full screen, with one paragraph at a time
  full = $state(false);      // the same, full screen, with the whole page to scroll
  clear = $state(false);      // nothing is lit there, so all of it can be read
  redacted = $state(localStorage.getItem("redacted") === "on");      // with the sentences that aren't lit out of sight
  cover = $state<Cover>(localStorage.getItem("cover") === "nothing" ? "nothing" : "bars");      // and this in their place
  reveal = $state<Reveal>(localStorage.getItem("reveal") === "line" ? "line" : "sentence");      // how much of it shows at a time
  framed = $state(localStorage.getItem("framed") === "on");      // with a box around the paragraph
  endMark = $state<EndMark>(endMark());
  countRests = $state(localStorage.getItem("count") === "moving");      // the 1/2 shows only while the mouse moves
  trail = $state(localStorage.getItem("trail") === "on");      // hiding only the sentences still to come
  tint = $state(localStorage.getItem("tint") === "on");      // a color behind the sentence that's read aloud
  slide = $state.raw<{ id: string; s: number; e: number } | null>(null);      // the part of a long paragraph that's on the screen
  goal = $state<Goal | null>(goal());
  recall = $state(false);      // asks what each section of this book was about
  recalling = $state(false);      // and is asking now, with the text out of sight
  passed = new Set<string>();      // paragraphs counted towards it
  from: string | null = null;      // the paragraph at the top of the page when the full screen began or ended

  setStops(on: boolean) { this.stops = on; if (on) localStorage.removeItem("stops"); else localStorage.setItem("stops", "off"); }
  setBig(on: boolean) { this.big = on; if (on) localStorage.removeItem("big"); else localStorage.setItem("big", "off"); }
  setRedacted(on: boolean) { this.redacted = on; if (on) localStorage.setItem("redacted", "on"); else localStorage.removeItem("redacted"); }
  setTrail(on: boolean) { this.trail = on; if (on) localStorage.setItem("trail", "on"); else localStorage.removeItem("trail"); }
  setTint(on: boolean) { this.tint = on; if (on) localStorage.setItem("tint", "on"); else localStorage.removeItem("tint"); }
  setCover(to: Cover) { this.cover = to; localStorage.setItem("cover", to); }
  setReveal(to: Reveal) { this.reveal = to; localStorage.setItem("reveal", to); }
  setFramed(on: boolean) { this.framed = on; localStorage.setItem("framed", on ? "on" : "off"); }
  setCountRests(on: boolean) { this.countRests = on; localStorage.setItem("count", on ? "moving" : "always"); }
  setEndMark(to: EndMark) { this.endMark = to; localStorage.setItem("endmark", to); }

  private held = false;      // the full screen, as far as the page has been told
  private leaving = false;      // it, which takes a moment
  private fill() { document.documentElement.requestFullscreen?.().catch(() => { /* it then fills the window */ }); }
  /** Esc leaves the slides or the page with the full screen, unless there's something open that it was meant for. */
  private get left() { return !document.fullscreenElement && (this.slides || this.full) && !document.querySelector(".pace form, .goals, .pop"); }
  /** The full screen has begun or ended. By then you may have asked for the opposite. */
  filled() {
    const on = this.slides || this.full, again = this.leaving;
    this.held = !!document.fullscreenElement;
    if (this.held) { if (on) this.leaving = false; else if (!again) void document.exitFullscreen(); return; }
    this.leaving = false;
    if (on && again) this.fill();
    else if (this.left) this.present(false);
  }
  /** Before a key is read. The browser keeps the Esc that ends the full screen to itself, and a key can come before word of it. */
  caughtUp() {
    if (!this.held || !this.left) return;
    this.held = false;
    this.leaving = true;
    flushSync(() => this.present(false));
  }

  /** Full screen: as slides, or the whole page. */
  present(on: boolean, full = false) {
    if (!on) this.from = null;
    if (on ? !this.focusing : this.clear) {
      const top = !on || scrollY > 200 ? [...document.querySelectorAll("article .text[data-b]")].find((el) => el.getBoundingClientRect().bottom > 90) : undefined;
      this.from = top?.closest<HTMLElement>("[data-id]")?.dataset.id ?? null;
    }
    if (on) {
      if (!document.fullscreenElement) this.fill();
    } else if (document.fullscreenElement) { this.leaving = true; document.exitFullscreen().catch(() => { this.leaving = false; }); }
    if (!on && this.goal?.met) this.setGoal(this.goal);
    this.clear = on && full && !this.redacted && !this.focusing;
    this.slides = on && !full;
    this.full = on && full;
    this.focusing = on;
  }

  articles = $state.raw<ArticleSummary[] | null>(null);      // newest first
  papers = $state.raw<Paper[] | null>(null);      // the catalogue, newest first
  words = $state.raw<Word[] | null>(null);      // the vocab list, newest first

  clock = new Clock((s, more) => {
    const { book, id, ...body } = s;
    if (this.book?.id === book) for (const t of [this.saved.time, this.saved.all]) {
      t.seconds += more.seconds; t.words += more.words; t.paced += more.paced; t.days ||= 1;
    }
    save(`/api/time/${book}/${id}`, body, 0);
  });
  /** Minutes until the end of the open book, at your pace. */
  minutesLeft = $derived(this.book ? left(this.book, new Set(this.saved.done), this.saved.last, this.saved.at) / pace(this.saved.all, this.saved.time) : 0);

  sections = $derived(this.book?.chapters.flatMap((c) => c.sections) ?? []);
  done = $derived(new Set(this.saved.done));
  missed = $derived(Object.keys(this.saved.marks).filter((k) => this.saved.marks[k] === "missed" && !k.startsWith("card:")));

  chapterOf = (section: string): Chapter | undefined => this.book?.chapters.find((c) => section.startsWith(c.id + "."));
  section = (id: string): Section | undefined => this.sections.find((s) => s.id === id);

  private wanted = "";      // the book asked for last, since a slow one can arrive after it
  async open(id: string) {
    this.wanted = id;
    if (this.book?.id === id) return;
    await queue.flush();
    const [book, saved, course] = await Promise.all([get<Book>(`/api/books/${id}`), get<Saved>(`/api/saved/${id}`), get<InCourse[]>(`/api/course/${id}`).catch(() => [])]);
    if (this.wanted !== id) return;
    this.saved = known(id, saved); this.book = book; this.course = course; this.gone = null;
    this.recall = localStorage.getItem(recallKey(book)) === "on";
  }
  /** Reads the book on the screen again, once it's been corrected. */
  async reopen(id: string) { const book = await get<Book>(`/api/books/${id}`); if (this.book?.id === id) this.book = book; }
  /** Gives a deck another name, or puts it in another course. Returns what went wrong, if anything did. */
  async placeDeck(id: string, to: { title: string; code: string; term: string }): Promise<string> {
    try {
      if (!(await fetch(`/api/books/${id}`, { method: "PUT", body: JSON.stringify(to) })).ok) throw new Error();
      const course = await get<InCourse[]>(`/api/course/${id}`);
      await this.reopen(id);
      if (this.book?.id === id) this.course = course;
      return "";
    } catch { return tr`This couldn’t be saved. Check that Superbooks is running, then try again.`; }
  }
  /** Takes in what another tab has written, unless something was written here meanwhile. Only the notes that changed are read afresh. */
  async look() {
    const { papers } = this, here = this.route[0] === "papers", book = here ? null : this.book, { edits } = queue;
    const busy = () => queue.writing || queue.edits !== edits || !!this.editing;
    if (busy()) return;
    const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);
    if (book) {
      const ticks = $state.snapshot([this.saved.done, this.saved.bookmarks]);
      const now = await get<Saved>(`/api/saved/${book.id}`).catch(() => null);
      if (!now || this.book !== book || busy()) return;
      const { notes, answers, highlights } = known(book.id, now), old = this.saved.notes;
      if (same(ticks, [this.saved.done, this.saved.bookmarks]) && !queue.under(`/api/done/${book.id}/`).length && !queue.under(`/api/bookmarks/${book.id}/`).length) {
        if (!same(now.done, this.saved.done)) this.saved.done = now.done;
        if (!same(now.bookmarks, this.saved.bookmarks)) this.saved.bookmarks = now.bookmarks;
      }
      if (!same(highlights, this.saved.highlights)) this.saved.highlights = highlights;
      if (!same(answers, this.saved.answers)) this.saved.answers = answers;
      const changed = [...new Set([...Object.keys(notes), ...Object.keys(old)])].filter((c) => (notes[c] ?? "") !== (old[c] ?? ""));
      for (const c of changed) this.saved.notes[c] = notes[c] ?? "";
      this.turned(changed.map((c) => `/api/notes/${book.id}/${c}`));
    } else if (papers && here) {
      const now = await get<Paper[]>("/api/papers").catch(() => null);
      if (!now || this.papers !== papers || busy()) return;
      const old = new Map(papers.map((p) => [p.id, p.note]));
      this.papers = knownPapers(now);
      this.turned(now.filter((p) => old.has(p.id) && old.get(p.id) !== p.note).map((p) => `/api/papers/${p.id}/note`));
    }
  }
  private turned(urls: string[]) { if (urls.length) this.turns = { ...this.turns, ...Object.fromEntries(urls.map((u) => [u, (this.turns[u] ?? 0) + 1])) }; }
  async loadShelf() {
    this.wanted = "";
    await queue.flush();
    if (!this.wanted) this.book = null;
    [this.shelf, this.folders, this.reading, this.all] = await Promise.all([get<BookSummary[]>("/api/books"), get<string[]>("/api/folders"), get<Reading[]>("/api/reading"), get<Spent>("/api/time")]);
  }
  /** Changes the folders. Returns what went wrong, if anything did. */
  async arrange(change: { do: "make" | "rename"; folder: string; name: string } | { do: "delete"; folder: string } | { do: "move"; books: Record<string, string> }): Promise<string> {
    try {
      const r = await fetch("/api/folders", { method: "PUT", body: JSON.stringify(change) });
      if (r.status === 409) return tr`There’s already a folder with this name here.`;
      if (!r.ok) throw new Error();
      const now = await r.json();
      this.shelf = now.books; this.folders = now.folders;
      return "";
    } catch { return tr`This couldn’t be saved. Check that Superbooks is running, then try again.`; }
  }

  /** Puts a tag on several books, renames it or takes it away. The same for a group of papers. */
  async retag(change: { do: "set"; tag: string; books: string[] } | { do: "rename"; tag: string; name: string } | { do: "delete"; tag: string }, papers = false): Promise<string> {
    try {
      await queue.flush();
      const r = await fetch(papers ? "/api/groups" : "/api/tags", { method: "PUT", body: JSON.stringify(change) });
      if (r.status === 422) return papers ? tr`Each can be in up to ${TAGS} groups.` : tr`A book can have up to ${TAGS} tags.`;
      if (r.status === 409) return papers ? tr`There’s already a group with this name.` : tr`There’s already a tag with this name.`;
      if (!r.ok) throw new Error();
      if (papers) this.papers = await r.json(); else this.shelf = await r.json();
      return "";
    } catch { return tr`This couldn’t be saved. Check that Superbooks is running, then try again.`; }
  }
  /** Makes a book a favorite, from its cover or its own page. */
  setStar(id: string, on: boolean) {
    this.shelf = this.shelf?.map((b) => (b.id === id ? { ...b, star: on } : b)) ?? null;
    if (this.book?.id === id) this.saved.star = on;
    save(`/api/star/${id}`, { on }, 0);
  }
  /** Deletes the open book with everything written in it, and goes to the library or Courses, where it can be undone. Returns what went wrong, if anything did. */
  dropBook = (id: string): Promise<string> => still(async () => {
    const mine = (url: string) => url.split("/")[3] === id && !/^\/api\/(papers|vault)\//.test(url);
    const title = short(this.book!), home = this.book!.course ? "courses" : "", failed = tr`This couldn’t be deleted. Check that Superbooks is running, then try again.`;
    try {
      this.clock.end();
      await queue.flush();      // so that undoing it brings back the last of it too
      if (this.unsaved) return failed;
      if (queue.owes(mine)) return tr`Something you wrote in this book couldn’t be saved, so the book wasn’t deleted. Shorten it or copy it elsewhere, then try again.`;
      const r = await fetch(`/api/books/${id}`, { method: "DELETE" });
      if (!r.ok) return failed;
      const { trash } = await r.json();
      this.clock.drop();
      flushSync(() => { history.pushState(null, "", `#/${home}`); this.route = home ? [home] : []; });
      queue.forget(mine);
      this.gone = { title, trash };
      return "";
    } catch { return failed; }
  });
  async undrop(): Promise<string> {
    try {
      const r = await fetch("/api/books", { method: "PUT", body: JSON.stringify({ restore: this.gone!.trash }) });
      if (r.status === 409) return tr`Another book has taken its place since, so it can’t be brought back.`;
      if (!r.ok) throw new Error();
      this.gone = null;
      await this.loadShelf();
      return "";
    } catch { return tr`This couldn’t be undone. Check that Superbooks is running, then try again.`; }
  }
  setBookmark(chapter: string, on: boolean) {
    this.saved.bookmarks = on ? [...this.saved.bookmarks, chapter] : this.saved.bookmarks.filter((c) => c !== chapter);
    save(`/api/bookmarks/${this.book!.id}/${chapter}`, { on }, 0);
  }
  setTags(tags: string[]) {
    this.saved.tags = tags;
    save(`/api/tags/${this.book!.id}`, { tags }, 0);
  }
  /** Every tag in use, to suggest. */
  tagNames = async () => { await queue.flush(); return get<string[]>("/api/tags"); };

  /** Leaves the book, so that it's read afresh: links in its notes may follow what's renamed. */
  async leave() { this.wanted = ""; await queue.flush(); if (!this.wanted) this.book = null; }

  async loadArticles() {
    await queue.flush();
    this.articles = await get<ArticleSummary[]>("/api/articles");
  }
  /** Finished articles are the archive. */
  archive(id: string, done: boolean) {
    this.articles = this.articles!.map((a) => (a.id === id ? { ...a, done } : a));
    if (this.book?.id === id) this.book = null;      // so its page is read afresh
    save(`/api/done/${id}/a.1`, { done }, 0);
  }
  dropArticle(id: string) {
    this.articles = this.articles!.filter((a) => a.id !== id);
    if (this.book?.id === id) this.book = null;
    queue.forget((url) => url.split("/")[3] === id && !url.startsWith("/api/papers/"));
    save(`/api/articles/${id}`, null, 0);
  }

  async loadWords() {
    await queue.flush();
    this.words = await get<Word[]>("/api/words");
  }
  /** Adds a word, or saves a change to one. */
  putWord(w: Word) {
    const at = this.words!.findIndex((x) => x.id === w.id);
    this.words = at < 0 ? [w, ...this.words!] : this.words!.with(at, w);
    save(`/api/words/${w.id}`, w, 0);
  }
  dropWord(id: string) {
    this.words = this.words!.filter((w) => w.id !== id);
    save(`/api/words/${id}`, null, 0);
  }

  async loadPapers() {
    await queue.flush();
    this.papers = knownPapers(await get<Paper[]>("/api/papers"));
  }
  /** Adds a paper by its DOI or by hand. Returns it, the one that was already there, or what went wrong. */
  async addPaper(what: { doi: string } | { dois: string[]; page: string } | Found): Promise<{ paper: Paper } | { had: Paper } | string> {
    try {
      const r = await fetch("/api/papers", { method: "PUT", body: JSON.stringify(what) });
      const no = refused(r.status);
      if (no) return no;
      if (!r.ok) throw new Error();
      const now = await r.json(), had = now.had && this.papers!.find((p) => p.id === now.had);
      if (had) return { had };
      if (now.had) { await this.loadPapers(); return { had: this.papers!.find((p) => p.id === now.had)! }; }      // added in another window
      this.papers = [now.paper, ...this.papers!];
      return now;
    } catch { return tr`This couldn’t be saved. Check that Superbooks is running, then try again.`; }
  }
  /** Puts a PDF of Calibre's in your documents, with the text that was read from it. Its address, "changed" if the file isn't the one that was read, or null. */
  async bringPdf(book: number, text: Pages, version: string): Promise<{ id: string } | "changed" | null> {
    try {
      const r = await fetch(`/api/calibre/${book}/pdf`, { method: "PUT", headers: { "if-match": version }, body: JSON.stringify(text) });
      if (!r.ok) return r.status === 409 ? "changed" : null;
      const now = await r.json();
      await this.loadPapers();
      return { id: now.had ?? now.paper.id };
    } catch { return null; }
  }
  /** The details that go with a DOI, or why there are none. */
  async findPaper(doi: string): Promise<Found | string> {
    try {
      const r = await fetch(`/api/doi?${new URLSearchParams({ q: doi })}`);
      return refused(r.status) ?? (r.ok ? await r.json() : tr`This couldn’t be saved. Check that Superbooks is running, then try again.`);
    } catch { return tr`This couldn’t be saved. Check that Superbooks is running, then try again.`; }
  }
  /** The book with an ISBN, or why there's none. Nothing is changed by it. */
  async findIsbn(isbn: string): Promise<ByIsbn | string> {
    try {
      const r = await fetch(`/api/isbn?${new URLSearchParams({ q: isbn })}`);
      return r.ok ? await r.json() : r.status === 404 ? tr`Open Library has no book with that ISBN. You can fill in its details by hand.` : r.status === 502 ? tr`Open Library isn’t answering. Check your internet connection, then try again.` : tr`That ISBN has a mistake in it. Check its numbers.`;
    } catch { return tr`Superbooks isn’t running. Start it from your terminal, then reload.`; }
  }
  /** Saves a change to a paper. */
  putPaper(p: Paper) {
    const at = this.papers!.findIndex((x) => x.id === p.id);
    if (at < 0) return;
    this.papers = this.papers!.with(at, p);
    save(`/api/papers/${p.id}`, p, 0);
  }
  /** Keeps a PDF with a paper, and its text for the search: both, or neither. False if they couldn't be saved. */
  async attachPdf(id: string, file: File, text: Pages): Promise<boolean> {
    try {
      await queue.flush();
      const both = new FormData();
      both.set("pdf", file); both.set("text", JSON.stringify(text));
      const r = await fetch(`/api/papers/${id}/pdf`, { method: "PUT", headers: whose(`/api/papers/${id}`), body: both });
      if (!r.ok) return false;
      const { pdf } = await r.json();
      this.papers = this.papers!.map((p) => (p.id === id ? { ...p, pdf } : p));
      return true;
    } catch { return false; }
  }
  notePaper(id: string, note: string) {
    this.papers = this.papers!.map((p) => (p.id === id ? { ...p, note } : p));
    save(`/api/papers/${id}/note`, { body: note });
  }
  /** Replaces the groups a paper is in. */
  groupPaper(id: string, groups: string[]) {
    this.papers = this.papers!.map((p) => (p.id === id ? { ...p, groups } : p));
    save(`/api/papers/${id}/groups`, { groups }, 0);
  }
  /** Deletes a paper with everything written on it. Returns what brings it back, null if it was gone already, or what went wrong. */
  dropPaper = (id: string): Promise<{ trash: string | null } | string> => still(async () => {
    const at = `/api/papers/${id}`, mine = (url: string) => url === at || url.startsWith(`${at}/`), failed = tr`This couldn’t be deleted. Check that Superbooks is running, then try again.`;
    try {
      await queue.flush();      // so that undoing it brings back the last of it too
      if (this.unsaved) return failed;
      if (queue.owes(mine)) return tr`Something you wrote about this couldn’t be saved, so it wasn’t deleted. Shorten it or copy it elsewhere, then try again.`;
      const r = await fetch(at, { method: "DELETE", headers: whose(at) });
      if (!r.ok && r.status !== 404) return failed;
      const trash = r.ok ? (await r.json()).trash as string : null;
      this.papers = this.papers!.filter((p) => p.id !== id);
      queue.forget(mine);
      if (!trash) await this.loadPapers();      // another may have its address by now
      return { trash };
    } catch { return failed; }
  });
  /** Brings it back as the server last had it, whatever this page knew. Returns what went wrong, if anything did. */
  async undropPaper(title: string, trash: string): Promise<string> {
    try {
      const r = await fetch("/api/papers", { method: "PUT", body: JSON.stringify({ restore: trash }) });
      if (r.status === 409) return tr`“${title}” has been added again since. To bring back the first one, delete that one.`;
      if (!r.ok) throw new Error();
      const { paper } = await r.json() as { paper: Paper };
      queue.base(`/api/papers/${paper.id}/note`, paper.note);
      this.papers = [paper, ...this.papers!.filter((p) => p.id !== paper.id)];
      return "";
    } catch { return tr`This couldn’t be undone. Check that Superbooks is running, then try again.`; }
  }

  /** The first block on each PDF page. */
  pages = $derived.by(() => {
    const at = new Map<number, string>();
    for (const s of this.sections) for (const b of s.blocks) if (!at.has(b.page)) at.set(b.page, `${s.id}/${b.id}`);
    return at;
  });
  /** The section and block holding a printed page. */
  page(n: number): string | null {
    const want = n + (this.book?.pageOffset ?? 0);
    return this.pages.get(want) ?? this.sections.findLast((s) => s.page <= want)?.id ?? null;
  }

  /** Where a "section 4.3" reference leads. */
  numbered = (n: string): string | null => this.sections.find((s) => s.title.startsWith(`${n} `))?.id ?? null;

  /** Numbered headings, tables, figures, maps and chapters, and where each one is. */
  places = $derived.by(() => {
    const at = new Map<string, string>();
    const note = (key: string | undefined, to: string) => { if (key && !at.has(key)) at.set(key, to); };
    if (this.book?.reference || this.book?.links) for (const c of this.book.chapters) {
      note(c.label, c.sections[0]!.id);
      for (const s of c.sections) {
        note(s.title.match(/^\d+(\.\d+)+/)?.[0], s.id);
        for (const b of s.blocks) {
          if (b.t !== "h2" && b.t !== "h3" && b.t !== "cap") continue;
          const text = b.r.map(([t]) => t).join("").trim();
          note(b.t === "cap" ? text.match(/^\w+ (?:A\.?)?\d+(\.\d+)?/)?.[0].replace(/^./, (l) => l.toUpperCase()) : text.match(/^\d+(\.\d+)+/)?.[0], `${s.id}/${b.id}`);
        }
      }
    }
    return at;
  });

  /** Saves what's waiting. False if it couldn't be. */
  settle = () => queue.flush();

  addHighlight(section: string, spans: Span[], color: string): Highlight {
    const h = { id: crypto.randomUUID(), section, spans, color, note: "", created: Date.now() };
    this.saved.highlights.push(h);
    this.saveHighlight(h, 0);
    return h;
  }
  saveHighlight(h: Highlight, wait = 500) { save(`/api/highlights/${this.book!.id}/${h.id}`, $state.snapshot(h), wait); }
  removeHighlight(id: string) {
    this.saved.highlights = this.saved.highlights.filter((h) => h.id !== id);
    if (this.editing === id) this.editing = null;
    save(`/api/highlights/${this.book!.id}/${id}`, null, 0);
  }
  setNote(chapter: string, body: string) {
    this.saved.notes[chapter] = body;
    save(`/api/notes/${this.book!.id}/${chapter}`, { body });
  }
  setAnswer(key: string, body: string) {
    this.saved.answers[key] = body;
    save(`/api/answers/${this.book!.id}/${encodeURIComponent(key)}`, { body });
  }
  setGraph(key: string, graph: Graph | null) {
    if (graph) this.saved.graphs[key] = graph; else delete this.saved.graphs[key];
    save(`/api/graphs/${this.book!.id}/${encodeURIComponent(key)}`, { graph });
  }
  setMark(key: string, mark: Mark | null) {
    if (mark) this.saved.marks[key] = mark; else delete this.saved.marks[key];
    save(`/api/marks/${this.book!.id}/${encodeURIComponent(key)}`, { mark }, 0);
  }
  setDone(section: string, done: boolean) {
    this.saved.done = done ? [...new Set([...this.saved.done, section])] : this.saved.done.filter((s) => s !== section);
    save(`/api/done/${this.book!.id}/${section}`, { done }, 0);
  }
  visit(section: string) {
    if (this.saved.last === section) return;
    this.saved.last = section; this.saved.at = null;
    if (guest(this.book!.id)) return;
    save(`/api/last/${this.book!.id}/${section}`, {}, 0);
  }
  /** The paragraph being read, or "" at the top of the section. */
  place(section: string, block: string) {
    const at = `${this.book!.id}/${section}/${block}`;
    if (this.placed === at) return;
    this.placed = at;
    this.saved.last = section; this.saved.at = block || null;
    if (guest(this.book!.id)) return;
    save(`/api/last/${this.book!.id}/${section}`, { block });
  }
  private placed = "";

  /** Starts a goal afresh, or takes it away. It comes back each time you read by sentence. */
  setGoal(goal: Pick<Goal, "unit" | "of"> | null) {
    this.goal = goal && { unit: goal.unit, of: goal.of, done: 0, met: false };
    if (goal) localStorage.setItem("goal", `${goal.of} ${goal.unit}`); else localStorage.removeItem("goal");
  }
  setRecall(on: boolean) {
    this.recall = on;
    if (on) localStorage.setItem(recallKey(this.book!), "on"); else localStorage.removeItem(recallKey(this.book!));
  }
  setFont(font: string) {
    this.font = font;
    if (font) { localStorage.setItem("font", font); document.documentElement.dataset.font = font; }
    else { localStorage.removeItem("font"); delete document.documentElement.dataset.font; }
  }
  setSize(size: number) {
    this.size = size;
    if (size !== 1) { localStorage.setItem("size", String(size)); document.documentElement.style.setProperty("--size", String(size)); }
    else { localStorage.removeItem("size"); document.documentElement.style.removeProperty("--size"); }
  }
  /** The background, or the color of titles, buttons and marks. */
  setShade(which: "paper" | "accent", to: string) {
    this[which] = to;
    if (to === (which === "paper" ? "plain" : "plum")) { localStorage.removeItem(which); delete document.documentElement.dataset[which]; }
    else { localStorage.setItem(which, to); document.documentElement.dataset[which] = to; }
  }
  setTheme(theme: string) {
    this.theme = theme;
    if (theme === "auto") { localStorage.removeItem("theme"); delete document.documentElement.dataset.theme; }
    else { localStorage.setItem("theme", theme); document.documentElement.dataset.theme = theme; }
  }
}

export function parse(hash = location.hash) { return hash.replace(/^#\/?/, "").split("/").filter(Boolean).map(decodeURIComponent); }
/** A title without its subtitle. An article's colon is part of its headline. */
export const short = (b: { title: string; article?: object; slides?: true }) => (b.article || b.slides ? b.title : b.title.split(":")[0]!);
/** What a tag is called when it's typed: no commas or stray spaces, and one that's in use keeps its spelling. */
export const tagName = (typed: string, known: string[]) => {
  const t = typed.replace(/[\s,]+/g, " ").trim().slice(0, 40).trim();
  return known.find((k) => k.normalize().toLowerCase() === t.normalize().toLowerCase()) ?? t;
};
/** The address of a folder, which may be inside others. */
export const folderPath = (folder: string) => `#/folder/${folder.split("/").map(encodeURIComponent).join("/")}`;

export const go = (path: string) => { location.hash = `#/${path}`; };

/** Nothing can be typed or clicked until this is done, or it would be lost with what's being deleted. */
async function still<T>(what: () => Promise<T>): Promise<T> {
  const at = document.activeElement as HTMLElement | null, quiet = (e: Event) => e.stopImmediatePropagation();
  document.body.inert = true;
  window.addEventListener("keydown", quiet, true);      // the keys that highlight, or turn the page
  try { return await what(); }
  finally { document.body.inert = false; window.removeEventListener("keydown", quiet, true); if (at?.isConnected) at.focus({ preventScroll: true }); }
}

const refused = (status: number): string | undefined => ({
  400: tr`There’s no DOI in that. They begin with “10.”, and are usually on the paper’s first page.`,
  404: tr`doi.org has no details for that DOI. Check it for typing mistakes, or add the paper by hand.`,
  502: tr`doi.org isn’t answering. Check your internet connection, then try again.`,
})[status];

async function get<T>(url: string): Promise<T> {
  const r = await fetch(url);
  if (!r.ok) throw new Error(r.status === 404 ? tr`That book isn’t in your library.` : tr`Superbooks couldn’t load this page.`);
  return r.json();
}

const BY = crypto.randomUUID();      // this tab
let telling: ReturnType<typeof setTimeout> | undefined, began = 0;
function tell(now: typeof app.told) { clearTimeout(telling); app.told = now; }

/** Which paper is meant. If it was deleted elsewhere and added again, the new one has the same address. A note has its own way of telling. */
function whose(url: string): Record<string, string> {
  const id = url.match(/^\/api\/papers\/([^/]+)/)?.[1], p = id && app.papers?.find((p) => p.id === id);
  return p ? { "x-paper": String(p.added) } : {};
}

export const queue: Queue = new Queue({
  by: BY, of: (url) => whose(url)["x-paper"], fetch: (url, init) => fetch(url, init),
  drafts: {
    get: (k) => localStorage.getItem(k), set: (k, v) => localStorage.setItem(k, v), remove: (k) => localStorage.removeItem(k),
    keys: () => Object.keys(localStorage),
  },
  on: {
    state: (now) => { app.unsaved = now.unsaved; app.stuck = now.stuck; },
    refused: () => { app.refused = true; },
    step(url, step) {
      if (half && step === "saved" && /^\/api\/(notes|vault|papers|answers|highlights|done|bookmarks)\/(?!.*\/last$)/.test(url)) shared[other(half)]?.look();
      if (!/^\/api\/(notes|vault|papers)\//.test(url)) return;
      if (step === "typing") { if (app.told?.url === url) tell(null); }
      else if (step === "saving") { began = Date.now(); tell({ url, step }); }
      // Saving takes a few milliseconds, so the word stays up long enough to read.
      else if (app.told?.url === url) telling = setTimeout(() => {
        tell({ url, step });
        telling = setTimeout(() => tell(null), 1500);
      }, Math.max(0, 600 - (Date.now() - began)));
    },
    kept: (url, path, left) => { app.kept = { url, path, left }; },
    recovered: (path) => { app.recovered = [...new Set([...app.recovered, path])]; },
    stale: () => { setTimeout(() => dispatchEvent(new Event("stale"))); },
  },
});
export const save = (url: string, body: unknown, wait?: number, then?: (answer: any) => void) => {
  if (!passing(url)) queue.save(url, body, wait, then);
};
/** What's still to be saved at an address. */
export const waiting = queue.waiting;
/** Highlights with what couldn't be saved yet over them. */
export function laid(highlights: Highlight[], at: string): Highlight[] {
  for (const [url, body] of queue.under(`${at}/`, whose(at)["x-paper"])) { const id = url.split("/").at(-1); highlights = [...highlights.filter((h) => h.id !== id), ...(body ? [body as Highlight] : [])]; }
  return highlights.sort((a, b) => a.created - b.created);
}
/** What's saved in a book, with what couldn't be saved yet over it. */
function known(id: string, saved: Saved): Saved {
  for (const [c, body] of Object.entries(saved.notes)) queue.base(`/api/notes/${id}/${c}`, body);
  for (const [url, body] of queue.under(`/api/notes/${id}/`)) saved.notes[url.split("/").at(-1)!] = body.body;
  for (const [url, body] of queue.under(`/api/answers/${id}/`)) saved.answers[decodeURIComponent(url.split("/").at(-1)!)] = body.body;
  saved.highlights = laid(saved.highlights, `/api/highlights/${id}`);
  return saved;
}
const knownPapers = (all: Paper[]) => all.map((p) => {
  const url = `/api/papers/${p.id}/note`, mine = waiting(url, String(p.added));
  if (mine) return { ...p, note: mine.body as string };
  queue.base(url, p.note);
  return p;
});

/** Kept on a page of its own, Courses or Programming, and off the shelves. */
export const apart = (b: { course?: object; programming?: object }) => !!(b.course || b.programming);

export const app = new App();
addEventListener("hashchange", () => { app.route = parse(); app.refused = false; });
// Each tab holds a lock while it's open, so that the others know whose drafts are left behind.
void navigator.locks?.request(`tab:${BY}`, () => new Promise(() => { /* until it's closed */ }));
const recover = () => queue.recover(async () => (navigator.locks ? new Set((await navigator.locks.query()).held!.flatMap((l) => (l.name?.startsWith("tab:") ? [l.name.slice(4)] : []))) : null));
void recover();
addEventListener("focus", () => { void recover(); void app.look(); });
addEventListener("stale", () => void app.look());
// How it looks was changed in the other half, or in another window.
addEventListener("storage", ({ key, newValue: to }) => {
  if (key === "theme") app.setTheme(to ?? "auto");
  else if (key === "paper" || key === "accent") app.setShade(key, to ?? (key === "paper" ? "plain" : "plum"));
  else if (key === "font") app.setFont(to ?? "");
  else if (key === "size") app.setSize(Number(to) || 1);
});
addEventListener("pagehide", () => queue.left());
addEventListener("beforeunload", (e) => { if (queue.leaving()) e.preventDefault(); });
