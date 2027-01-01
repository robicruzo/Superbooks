/** What's open: books, primers, articles and notes, one tab each. A tab remembers the page it's on and the paragraph at the top of it. */
import { address, nameOf } from "../../../server/address";
import { guest, half, shared } from "./half";
import { app, go, short } from "./state.svelte";

/** Where a note was left: the ends of its selection, whether it was being written in, and the line at the top of the screen, with how far down it was. */
export interface Place { anchor: number; head: number; on: boolean; line?: number; y?: number }
/** b: the block at the top of the screen, and how far down it was. A note has its place instead. */
export interface Tab { id: string; title: string; path: string; at?: { b: string; y: number }; place?: Place }

/** The pages of a book gone through in this window: the one on the screen, those before it, and those gone back from. The nearest is last. */
interface Stop { page: string; at?: Tab["at"] }
interface Trail { page: string; back: Stop[]; on: Stop[] }
const TRAILS = `trails${half}`;      // the halves of a window each have theirs
const trod = (): Record<string, Trail> => { try { return JSON.parse(sessionStorage.getItem(TRAILS) ?? "{}"); } catch { return {}; } };

const PAGES = new Set(["folder", "vocab", "time", "articles", "papers", "courses", "programming", "settings", "notes", "highlights", "calibre"]);
const read = (): Tab[] => { try { return JSON.parse(localStorage.getItem("tabs") ?? "[]"); } catch { return []; } };
/** The tab of an address. A note's is its whole address, and a paper's begins with "papers/". */
export const tabOf = (route: string[]) => (route[0] === "notes" ? route.join("/") : route[0] === "papers" ? route.slice(0, 2).join("/") : route[0] ?? "");
/** How much of the screen the strip covers. */
const strip = () => document.querySelector<HTMLElement>(".strip")?.offsetHeight ?? 0;

class Tabs {
  list = $state.raw<Tab[]>(read());
  /** The tab being gone back to, which opens where it was left. */
  private returning: string | null = app.route[0] === "notes" ? app.route.join("/") : app.route.length < 3 ? app.route[0] ?? null : null;

  /** Other windows and the other half write to the same list, so it's changed as it is now, not as it was here. */
  private set(change: (list: Tab[]) => Tab[]) { const list = change(read()); this.list = list; localStorage.setItem("tabs", JSON.stringify(list)); }
  reread() { this.list = read(); }
  /** The tab on the screen. */
  here = $derived(tabOf(app.route));
  get = (id: string) => this.list.find((t) => t.id === id);

  /** What the left half shows too keeps its place there, and this is the right one's. */
  private own: Tab | null = null;
  private now = (id: string) => (guest(id) ? (this.own?.id === id ? this.own : undefined) : this.get(id));
  /** Changes a tab, or adds it. */
  private put(tab: Tab) {
    if (guest(tab.id)) { this.own = tab; return; }
    this.set((list) => (list.some((t) => t.id === tab.id) ? list.map((t) => (t.id === tab.id ? tab : t)) : [...list, tab]));
  }
  private left = false;
  /** This half is closing. Its place is the one that stays, unless the other half has the last word. */
  leave() {
    this.mark();
    const tab = this.own?.id === this.here ? this.own : null;
    if (tab) this.set((list) => list.map((t) => (t.id === tab.id ? tab : t)));
    this.left = true;
  }
  /** Where this page is, to open it again there. */
  path(): string { this.mark(); return this.now(this.here)?.path ?? location.hash.slice(2); }
  /** Goes to an address, and to where it was left if that's its tab's. */
  arrive(path: string) {
    this.mark();
    const tab = this.list.find((t) => t.path === path);
    if (tab) this.to(tab); else go(path);
  }
  private to(tab: Tab) {
    if (tab.id.startsWith("notes/")) this.note = tab.id;
    this.returning = tab.id;
    go(tab.path);
  }

  private trails = $state.raw(trod());
  private setTrail(id: string, trail?: Trail) {
    const { [id]: _, ...rest } = this.trails;
    this.trails = trail ? { ...rest, [id]: trail } : rest;
    sessionStorage.setItem(TRAILS, JSON.stringify(this.trails));
  }
  private trail = $derived(this.trails[app.route[0] ?? ""]);
  /** The pages that the arrows lead to. */
  before = $derived(this.trail?.back.at(-1)?.page);
  after = $derived(this.trail?.on.at(-1)?.page);
  /** Goes back to the page before in this book, to the same place on it, or forward again. */
  step(way: "back" | "on") {
    this.mark();
    const id = app.route[0]!, trail = this.trails[id], to = trail?.[way].at(-1), tab = this.now(id);
    if (!trail || !to) return;
    clearTimeout(settled);
    const other = way === "back" ? "on" : "back";
    this.setTrail(id, { ...trail, page: to.page, [way]: trail[way].slice(0, -1), [other]: [...trail[other], { page: trail.page, at: tab?.at }] });
    if (tab) this.put({ ...tab, path: `${id}/${to.page}`, at: to.at });
    this.returning = id;
    go(`${id}/${to.page}`);
  }

  /** A page of a book is on the screen. */
  visit(page: string) {
    const book = app.book!, path = `${book.id}/${page}`, was = this.now(book.id), trail = this.trails[book.id];
    // Another window can have the same tab on another page, so what was here comes from this window first.
    const from = trail?.page ?? was?.path.slice(book.id.length + 1) ?? page;
    if (from !== page) this.setTrail(book.id, { page, back: [...trail?.back ?? [], { page: from, at: was?.path === `${book.id}/${from}` ? was.at : undefined }].slice(-50), on: [] });
    else if (!trail) this.setTrail(book.id, { page, back: [], on: [] });
    if (was?.path === path && was.title === short(book)) return;
    this.put({ id: book.id, title: short(book), path, at: was?.path === path ? was.at : undefined });
  }
  /** A note is on the screen. It takes the place of the note before it. ⌘-click opens one beside it. */
  visitNote(path: string) {
    const id = `notes/${path}`, tab = { id, title: nameOf(path), path: address(path).slice(2) };
    const from = shared.split?.on && half && shared.split.tab(half === "left" ? "right" : "left") === this.note ? "" : this.note;      // the other half still has that one
    if (guest(id)) this.own ??= tab;
    if (!this.get(id)) this.set((list) => (list.some((t) => t.id === from) ? list.map((t) => (t.id === from ? tab : t)) : [...list, tab]));
    this.note = id;
  }
  note = "";
  /** A paper's PDF is on the screen. */
  visitPaper(paper: string, title: string) {
    const id = `papers/${paper}`, was = this.get(id);
    if (was?.title !== title) this.set((list) => (was ? list.map((t) => (t.id === id ? { ...t, title } : t)) : [...list, { id, title, path: id }]));
  }
  /** Tabs follow notes that moved, or close with ones that are gone. */
  moved(to: (id: string) => string | null) {
    this.set((list) => list.flatMap((t) => { const id = to(t.id); return id === null ? [] : id === t.id ? t : { ...t, id, title: nameOf(id), path: address(id.slice(6)).slice(2) }; }));
    this.note = to(this.note) ?? "";
  }
  /** Says where the reader is in the note that's open, given what the strip covers. */
  where: ((top: number) => Place) | null = null;
  /** Notes where the reader is. */
  mark() {
    if (this.left || !half && shared.split?.on) return;      // the halves know where they are, and the window around them doesn't
    const note = this.where && app.route[0] === "notes" && this.now(this.here);
    if (note) {
      const place = this.where!(strip());
      if (JSON.stringify(place) !== JSON.stringify(note.place)) this.put({ ...note, place });
      return;
    }
    const tab = this.now(app.route[0] ?? ""), path = app.route.slice(0, 2).join("/");
    if (!tab || !app.route[1] || app.focusing || app.book?.id !== tab.id) return;
    const top = strip(), el = scrollY > 60 ? [...document.querySelectorAll<HTMLElement>("article [data-id]")].find((x) => x.getBoundingClientRect().bottom > top + 8) : undefined;
    const at = el && { b: el.dataset.id!, y: Math.round(el.getBoundingClientRect().top) };
    if (at?.b !== tab.at?.b || at?.y !== tab.at?.y || path !== tab.path) this.put({ ...tab, path, at });
  }
  /** Goes to a tab, or back to where a book was left. */
  open(id: string) {
    if (shared.split?.on) { shared.split.pick(id); return; }
    const tab = this.get(id);
    if (!tab || this.here === id) return;
    this.mark();
    this.to(tab);
  }
  /** The page to open a book on, if it has a tab. */
  last(id: string): string | null {
    const page = this.get(id)?.path.split("/")[1] ?? null;
    if (page) this.returning = id;
    return page;
  }
  /** The note opens where it was left, if it has a tab. */
  resume(id: string) { if (this.get(id)) this.returning = id; }
  /** Where the note on the screen was left, if this is a return to it. */
  place(): Place | undefined {
    const back = this.returning === this.here;
    this.returning = null;
    return back ? this.now(this.here)?.place : undefined;
  }
  /** Scrolls to where the tab was left. False if this isn't a return to one. */
  restore(): boolean {
    const tab = this.now(app.route[0] ?? ""), back = this.returning === tab?.id;
    this.returning = null;
    if (!tab?.at || !back || tab.path !== app.route.slice(0, 2).join("/")) return false;
    const el = document.querySelector<HTMLElement>(`article [data-id="${CSS.escape(tab.at.b)}"]`);
    if (!el) return false;
    scrollTo(0, scrollY + el.getBoundingClientRect().top - tab.at.y);
    return true;
  }
  close(id: string) {
    const i = this.list.findIndex((t) => t.id === id);
    if (i < 0) return;
    const at = this.here;
    if (id === `notes/${localStorage.getItem("note")}`) localStorage.removeItem("note");
    const home = id.startsWith("notes/") ? "notes" : id.startsWith("papers/") ? (app.papers?.find((p) => `papers/${p.id}` === id)?.doc ? "papers/documents" : "papers") : app.book?.id !== id ? "" : app.book.course ? "courses" : app.book.programming ? "programming" : "";
    this.set((list) => list.filter((t) => t.id !== id));
    this.setTrail(id);
    if (at !== id) return;
    const next = this.list[i] ?? this.list[i - 1];
    if (next) this.to(next); else go(home);
  }
  /** Opens a book behind the page that's on the screen. */
  async behind(path: string, said: string) {
    const id = path.split("/")[0]!;
    if (this.get(id)) return;
    const all: { id: string; title: string; slides?: true }[] = id.startsWith("article-") ? app.articles ?? [] : app.shelf ?? await fetch("/api/books").then((r) => r.json()).catch(() => []);
    const book = all.find((b) => b.id === id), title = book?.title ?? said;
    if (!this.get(id)) this.set((list) => [...list, { id, title: id.startsWith("article-") || book?.slides ? title : title.split(":")[0]!, path }]);
  }
  /** ⌘-click or a click of the wheel on a link to another book. ⌥-click opens any link in the other half. */
  click = (e: MouseEvent) => {
    const a = (e.target as HTMLElement).closest?.<HTMLAnchorElement>('a[href^="#/"]');
    if (a && e.button === 0 && e.altKey && !e.metaKey && !e.shiftKey && !e.ctrlKey) {
      e.preventDefault(); e.stopPropagation();
      shared.split?.beside(a.getAttribute("href")!.slice(2), half);
      return;
    }
    if (!a || !(e.button === 1 || e.button === 0 && e.metaKey && !e.shiftKey)) return;
    const path = decodeURIComponent(a.getAttribute("href")!.slice(2));
    if (path.startsWith("notes/")) {
      e.preventDefault();
      if (!this.get(path)) this.set((list) => [...list, { id: path, title: nameOf(path), path: a.getAttribute("href")!.slice(2) }]);
      return;
    }
    const paper = path.match(/^papers\/([^/]+)/)?.[1], kept = paper && app.papers?.find((p) => p.id === paper);
    if (kept && kept.pdf && paper !== app.route[1]) {
      e.preventDefault();
      if (!this.get(`papers/${paper}`)) this.set((list) => [...list, { id: `papers/${paper}`, title: kept.title, path }]);
      return;
    }
    const id = path.split("/")[0]!;
    if (!id || PAGES.has(id) || id === app.route[0]) return;
    e.preventDefault();
    void this.behind(path, (a.querySelector("strong") ?? a).textContent!.trim());
  };
  key = (e: KeyboardEvent) => {
    const n = e.altKey && !e.metaKey && !e.ctrlKey && !e.shiftKey && e.code.match(/^Digit([1-9])$/)?.[1];
    const tab = n && this.list[Number(n) - 1];
    if (!tab || app.focusing) return;
    e.preventDefault();
    this.open(tab.id);
  };
}

export const tabs = new Tabs();
let settled: ReturnType<typeof setTimeout>;
addEventListener("scroll", () => { clearTimeout(settled); settled = setTimeout(() => tabs.mark(), 250); }, { passive: true });
addEventListener("pagehide", () => tabs.mark());
// Another window of the reader changed them.
addEventListener("storage", (e) => { if (e.key === "tabs") tabs.list = read(); });
