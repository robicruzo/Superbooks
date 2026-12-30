import { flushSync } from "svelte";
import { tr } from "./lang";
import type { Found, Pages, Paper } from "../../../server/papers";
import type { ArticleSummary, Book, BookSummary, Chapter, Graph, Highlight, Mark, Reading, Saved, Section, Span, Spent } from "../../../server/types";
import type { Word } from "../../../server/words";
import { TAGS } from "../../../server/address";
import { left, nothing, pace } from "../../../server/pace";
import { Clock } from "./clock";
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
  folders = $state.raw<string[]>([]);      // "Fiction/Russian Literature" is inside "Fiction"
  all = $state.raw<Spent>(nothing());      // time spent on everything
  book = $state.raw<Book | null>(null);
  saved = $state<Saved>({ highlights: [], notes: {}, answers: {}, graphs: {}, marks: {}, done: [], last: null, at: null, star: false, tags: [], bookmarks: [], time: nothing(), all: nothing() });
  error = $state("");
  unsaved = $state(false);
  saving = $state(false);
  refused = $state(false);      // the server said no to a change, and would again
  /** Where another tab's version of a note went, when both had changed. */
  kept = $state.raw<{ url: string; path: string } | null>(null);
  /** Counts up when notes on the screen have to be replaced. */
  turn = $state(0);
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
    await flush();
    const [book, saved] = await Promise.all([get<Book>(`/api/books/${id}`), get<Saved>(`/api/saved/${id}`)]);
    if (this.wanted !== id) return;
    this.saved = known(id, saved); this.book = book;
    this.recall = localStorage.getItem(recallKey(book)) === "on";
  }
  /** Takes in what another tab has written, unless there's something here that isn't saved yet. */
  async look() {
    const { papers } = this, here = this.route[0] === "papers", book = here ? null : this.book;
    if (pending.size || this.editing) return;
    if (book) {
      const now = await get<Saved>(`/api/saved/${book.id}`).catch(() => null);
      if (!now || this.book !== book || this.route[0] === "papers" || pending.size || this.editing) return;
      const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b), { notes, answers, highlights } = known(book.id, now);
      if (!same(highlights, this.saved.highlights)) this.saved.highlights = highlights;
      if (!same(answers, this.saved.answers)) this.saved.answers = answers;
      if (!same(notes, this.saved.notes)) { this.saved.notes = notes; this.turn++; }
    } else if (papers && here) {
      const now = await get<Paper[]>("/api/papers").catch(() => null);
      if (!now || this.papers !== papers || pending.size) return;
      const changed = now.some((p) => p.note !== papers.find((x) => x.id === p.id)?.note);
      this.papers = knownPapers(now);
      if (changed) this.turn++;
    }
  }
  async loadShelf() {
    this.wanted = "";
    await flush();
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
      await flush();
      const r = await fetch(papers ? "/api/groups" : "/api/tags", { method: "PUT", body: JSON.stringify(change) });
      if (r.status === 422) return papers ? tr`A paper can be in up to ${TAGS} groups.` : tr`A book can have up to ${TAGS} tags.`;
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
  setBookmark(chapter: string, on: boolean) {
    this.saved.bookmarks = on ? [...this.saved.bookmarks, chapter] : this.saved.bookmarks.filter((c) => c !== chapter);
    save(`/api/bookmarks/${this.book!.id}/${chapter}`, { on }, 0);
  }
  setTags(tags: string[]) {
    this.saved.tags = tags;
    save(`/api/tags/${this.book!.id}`, { tags }, 0);
  }
  /** Every tag in use, to suggest. */
  tagNames = async () => { await flush(); return get<string[]>("/api/tags"); };

  /** Leaves the book, so that it's read afresh: links in its notes may follow what's renamed. */
  async leave() { this.wanted = ""; await flush(); if (!this.wanted) this.book = null; }

  async loadArticles() {
    await flush();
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
    save(`/api/articles/${id}`, null, 0);
  }

  async loadWords() {
    await flush();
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
    await flush();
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
  /** The details that go with a DOI, or why there are none. */
  async findPaper(doi: string): Promise<Found | string> {
    try {
      const r = await fetch(`/api/doi?${new URLSearchParams({ q: doi })}`);
      return refused(r.status) ?? (r.ok ? await r.json() : tr`This couldn’t be saved. Check that Superbooks is running, then try again.`);
    } catch { return tr`This couldn’t be saved. Check that Superbooks is running, then try again.`; }
  }
  /** Saves a change to a paper, or puts back one that was deleted. */
  putPaper(p: Paper) {
    const at = this.papers!.findIndex((x) => x.id === p.id);
    this.papers = at < 0 ? [p, ...this.papers!] : this.papers!.with(at, p);
    save(`/api/papers/${p.id}`, p, 0);
  }
  /** Keeps a PDF with a paper, and its text for the search: both, or neither. False if they couldn't be saved. */
  async attachPdf(id: string, file: File, text: Pages): Promise<boolean> {
    try {
      await flush();
      const both = new FormData();
      both.set("pdf", file); both.set("text", JSON.stringify(text));
      const r = await fetch(`/api/papers/${id}/pdf`, { method: "PUT", body: both });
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
  dropPaper(id: string) {
    this.papers = this.papers!.filter((p) => p.id !== id);
    save(`/api/papers/${id}`, null, 0);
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
  async settle() { await flush(); return !this.unsaved; }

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
    save(`/api/last/${this.book!.id}/${section}`, {}, 0);
  }
  /** The paragraph being read, or "" at the top of the section. */
  place(section: string, block: string) {
    const at = `${this.book!.id}/${section}/${block}`;
    if (this.placed === at) return;
    this.placed = at;
    this.saved.last = section; this.saved.at = block || null;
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

function parse() { return location.hash.replace(/^#\/?/, "").split("/").filter(Boolean).map(decodeURIComponent); }
/** A title without its subtitle. An article's colon is part of its headline. */
export const short = (b: Book) => (b.article ? b.title : b.title.split(":")[0]!);
/** What a tag is called when it's typed: no commas or stray spaces, and one that's in use keeps its spelling. */
export const tagName = (typed: string, known: string[]) => {
  const t = typed.replace(/[\s,]+/g, " ").trim().slice(0, 40).trim();
  return known.find((k) => k.normalize().toLowerCase() === t.normalize().toLowerCase()) ?? t;
};
/** The address of a folder, which may be inside others. */
export const folderPath = (folder: string) => `#/folder/${folder.split("/").map(encodeURIComponent).join("/")}`;

export const go = (path: string) => { location.hash = `#/${path}`; };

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

// Unsaved writes wait here, newest per address, until the server confirms them.
const pending = new Map<string, unknown>();
const timers = new Map<string, ReturnType<typeof setTimeout>>();
const landed = new Map<string, (answer: any) => void>();
const busy = new Map<string, Promise<void>>();      // one at a time per address, so that an older one can't land last
const bases = new Map<string, string>();      // the text each note was written from
const BY = crypto.randomUUID();      // this tab, so its own saves aren't taken for another's
/** What a browser still sends when its page closes, in all. */
const LAST = 60_000;
/** Notes in a book or on a paper. Those outside them say themselves what they were written from. */
const NOTE = /^\/api\/(notes\/|papers\/[^/]+\/note$)/;
/** What can be let go of when the server won't have it. Anything you wrote stays. */
const SMALL = /^\/api\/(tags|star|bookmarks|last|time|done|marks)\/|\/(groups|last)$/;

/** What's still to be saved at an address. */
export const waiting = (url: string): any => pending.get(url);
/** What's saved in a book, with what couldn't be saved yet over it. */
function known(id: string, saved: Saved): Saved {
  for (const [c, body] of Object.entries(saved.notes)) if (!pending.has(`/api/notes/${id}/${c}`)) bases.set(`/api/notes/${id}/${c}`, body);
  for (const [url, body] of pending as Map<string, any>) {
    const [, , kind, book, item = ""] = url.split("/");
    if (book !== id) continue;
    if (kind === "notes") saved.notes[item] = body.body;
    else if (kind === "answers") saved.answers[decodeURIComponent(item)] = body.body;
    else if (kind === "highlights") saved.highlights = [...saved.highlights.filter((h) => h.id !== item), ...(body ? [body as Highlight] : [])].sort((a, b) => a.created - b.created);
  }
  return saved;
}
const knownPapers = (all: Paper[]) => all.map((p) => {
  const url = `/api/papers/${p.id}/note`;
  if (pending.has(url)) return { ...p, note: waiting(url).body as string };
  bases.set(url, p.note);
  return p;
});

export function save(url: string, body: unknown, wait = 500, then?: (answer: any) => void) {
  if (then) landed.set(url, then);
  pending.set(url, body);
  app.saving = true;
  if (app.told?.url === url) tell(null);      // still typing
  clearTimeout(timers.get(url));
  timers.set(url, setTimeout(() => send(url), wait));
}

let telling: ReturnType<typeof setTimeout> | undefined;
function tell(now: typeof app.told) { clearTimeout(telling); app.told = now; }

function send(url: string): Promise<void> {
  clearTimeout(timers.get(url));
  const going = busy.get(url);
  if (going) return going.then(() => (pending.has(url) ? send(url) : undefined));
  if (!pending.has(url)) return Promise.resolve();
  const now = put(url).finally(() => busy.delete(url));
  busy.set(url, now);
  return now;
}
async function put(url: string, keepalive = false) {
  const body = pending.get(url) as any, note = /^\/api\/(notes|vault|papers)\//.test(url), began = Date.now();
  const whole = NOTE.test(url) ? { ...body, was: bases.get(url) ?? "", by: BY } : body;
  let no = false;
  if (note) tell({ url, step: "saving" });
  try {
    const r = await fetch(url, body === null ? { method: "DELETE", keepalive } : { method: "PUT", body: JSON.stringify(whole), keepalive });
    no = r.status >= 400 && r.status < 500;
    if (!r.ok) throw new Error(String(r.status));
    const answer = await r.json();
    if (NOTE.test(url)) { bases.set(url, body.body); if (answer.kept) app.kept = { url, path: answer.kept }; }
    landed.get(url)?.(answer);
    if (pending.get(url) === body) {
      pending.delete(url);
      // Saving takes a few milliseconds, so the word stays up long enough to read.
      if (note && app.told?.url === url) telling = setTimeout(() => {
        tell({ url, step: "saved" });
        telling = setTimeout(() => tell(null), 1500);
      }, Math.max(0, 600 - (Date.now() - began)));
    }
  } catch {
    // Asking again wouldn't help. What you wrote waits for your next change, or for the page to be left.
    if (no && SMALL.test(url)) { if (pending.get(url) === body) pending.delete(url); app.refused = true; }
    else {
      app.unsaved = true;
      if (!keepalive && !no) { clearTimeout(timers.get(url)); timers.set(url, setTimeout(() => send(url), 3000)); }
    }
  }
  if (!pending.size) app.saving = app.unsaved = false;
}
const flush = () => Promise.all([...new Set([...pending.keys(), ...busy.keys()])].map(send));

/** Kept on a page of its own, Courses or Programming, and off the shelves. */
export const apart = (b: { course?: object; programming?: object }) => !!(b.course || b.programming);

export const app = new App();
addEventListener("hashchange", () => { app.route = parse(); app.refused = false; });
addEventListener("focus", () => void app.look());
addEventListener("pagehide", () => { for (const u of pending.keys()) void put(u, true); });
addEventListener("beforeunload", (e) => {
  // More than fits in a last request is sent now, and the question whether to leave gives it the time.
  const long = [...pending.values()].reduce((n: number, b) => n + new Blob([JSON.stringify(b)]).size, 0) > LAST;
  if (long) void flush();
  if (app.unsaved || long) e.preventDefault();
});
