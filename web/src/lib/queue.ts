/** What's waiting to be saved. Nothing here knows of the page, so that tests can run it in any order of events. */
import { mark } from "../../../server/address";

/** What a browser still sends when its page closes is 64 KB in all. */
const LAST = 60_000;
/** Notes: in a book, on a paper, or outside them. They're guarded against other tabs, and a draft is kept of them. */
const NOTE = /^\/api\/(?:notes\/[^/]+\/[^/]+|papers\/[^/]+\/note|vault\/[^/]+)$/;
/** Everything you write. */
const TEXT = /^\/api\/(?:notes|vault|papers|answers|highlights)\//;
/** What can be let go of when the server won't have it. */
const SMALL = /^\/api\/(?:(?:tags|star|bookmarks|last|time|done|marks)\/|papers\/[^/]+\/(?:groups|last)$)/;
/** These can move to another address. */
const MOVES = /^\/api\/vault\/./;
/** What's looked at before it's on the shelf goes by a name like this. A note can begin with the same word. */
const PREVIEW = /^\/api\/(?!vault\/)\w+\/import-[\da-f]{8}-[\da-f]{4}(?:\/|$)/;
/** Nothing is kept about a book that isn't on the shelf yet. */
export const passing = (url: string) => PREVIEW.test(url);
const field = (url: string) => (url.startsWith("/api/vault/") ? "text" : "body");
/** Where a draft goes when the server no longer knows what it was written on. */
const LOST = "/api/vault/Recovered%20notes";

/** "n" counts what this tab writes, so that the server can tell an older one that comes late. "of" is the paper it was written for, since another can come to have its address. */
interface Write { n: number; body: any; of?: string }
interface Draft { text: string; was: string[]; n: number; of?: string }
export interface Drafts { get(key: string): string | null; set(key: string, value: string): void; remove(key: string): void; keys(): string[] }
export interface Hooks {
  /** What's waiting has changed. "unsaved": it will be tried again. "stuck": the server won't take it. */
  state(now: { saving: boolean; unsaved: boolean; stuck: boolean }): void;
  /** A setting was refused, and dropped. */
  refused(): void;
  step(url: string, step: "typing" | "saving" | "saved"): void;
  /** Two versions of a note had both changed, and one is now at this path. */
  kept(url: string, path: string, left: boolean): void;
  /** What a closed tab left behind is now at this path, since it couldn't go where it was written. */
  recovered(path: string): void;
  /** The server may have something newer than what's on the screen. */
  stale(): void;
}

/** Whether something was written for this one, as far as that's known. */
const mine = (w: Write, of?: string) => !of || !w.of || w.of === of;
const meant = (of?: string): Record<string, string> => (of ? { "x-paper": of } : {});

export class Queue {
  private pending = new Map<string, Write>();      // the newest per address, until the server confirms it
  private timers = new Map<string, ReturnType<typeof setTimeout>>();
  private landed = new Map<string, (answer: any) => void>();
  private busy = new Map<string, Promise<void>>();      // one at a time per address
  /** The version each note was written from, then what was sent since. The server has one of them, unless someone else wrote. */
  private sent = new Map<string, { n: number; mark: string }[]>();
  private failed = new Set<string>();
  private stuck = new Set<string>();
  private undrafted = new Set<string>();
  private n = 0;
  private gate: Promise<void> | null = null;      // while notes move
  private ready: Promise<void> = Promise.resolve();
  /** Counts what's written and what's confirmed. What was read from the server while it changed may be old. */
  edits = 0;

  constructor(private o: { by: string; fetch: (url: string, init: RequestInit) => Promise<Response>; drafts: Drafts; on: Hooks; retry?: number; of?: (url: string) => string | undefined }) {}

  /** What's still to be saved at an address. Null: that it's deleted. */
  waiting = (url: string, of?: string): any => { const w = this.pending.get(url); return w && mine(w, of) ? w.body : undefined; };
  /** All of it, under an address that begins like this. */
  under = (start: string, of?: string): [string, any][] => [...this.pending].filter(([u, w]) => u.startsWith(start) && mine(w, of)).map(([u, w]) => [u, w.body]);
  /** Whether anything you wrote isn't confirmed yet. */
  get writing() { return [...this.pending.keys(), ...this.busy.keys()].some((u) => TEXT.test(u)); }

  /** A note as the server has it. */
  base(url: string, text: string) { if (!this.pending.has(url) && !this.busy.has(url)) this.sent.set(url, [{ n: 0, mark: mark(text) }]); }
  /** Lets nothing go to a note until it's known where it will be. What's typed meanwhile waits, with a draft. Returns what ends it. */
  hold(): () => void {
    let open!: () => void;
    const gate = this.gate = new Promise<void>((go) => { open = go; });
    return () => { if (this.gate === gate) this.gate = null; open(); };
  }
  get held() { return !!this.gate; }
  /** Notes have new addresses. */
  moved(to: (url: string) => string) {
    this.sent = new Map([...this.sent].map(([url, s]) => [to(url), s]));
    for (const [from, w] of [...this.pending]) {
      const url = to(from);
      if (url === from) continue;
      const landed = this.landed.get(from);
      clearTimeout(this.timers.get(from));
      for (const m of [this.pending, this.timers, this.landed, this.failed, this.stuck]) m.delete(from);
      this.draft(from);
      this.pending.set(url, w);
      if (landed) this.landed.set(url, landed);
      this.draft(url);
      this.timers.set(url, setTimeout(() => this.send(url), 0));
    }
  }

  save(url: string, body: unknown, wait = 500, then?: (answer: any) => void) {
    if (then) this.landed.set(url, then);
    this.pending.set(url, { n: ++this.n, body, of: this.o.of?.(url) });
    this.stuck.delete(url);
    if (TEXT.test(url)) this.edits++;
    this.draft(url);
    this.tell();
    clearTimeout(this.timers.get(url));
    this.timers.set(url, setTimeout(() => this.send(url), wait));
    this.o.on.step(url, "typing");
  }
  /** Whether something you wrote still isn't saved, at an address like this. */
  owes = (at: (url: string) => boolean): boolean => [...this.pending.keys()].some((url) => TEXT.test(url) && at(url));
  /** What it was written on is being deleted, and this goes with it. */
  forget(gone: (url: string) => boolean) {
    for (const url of new Set([...this.pending.keys(), ...this.sent.keys()])) if (gone(url)) {
      clearTimeout(this.timers.get(url));
      for (const m of [this.pending, this.timers, this.landed, this.sent, this.failed, this.stuck]) m.delete(url);
      this.draft(url);
    }
    this.tell();
  }
  private tell() { this.o.on.state({ saving: this.pending.size > 0, unsaved: this.failed.size > 0, stuck: this.stuck.size > 0 }); }

  /** One that nothing is known of was empty. */
  private was = (url: string) => this.sent.get(url) ?? [{ n: 0, mark: mark("") }];
  private marks = (url: string) => this.was(url).map((s) => s.mark);
  private key = (url: string) => `draft:${this.o.by}:${url}`;
  /** Kept in the browser until the note is confirmed, in case the tab or the server goes. */
  private draft(url: string) {
    if (!NOTE.test(url)) return;
    const w = this.pending.get(url);
    try {
      if (w) this.o.drafts.set(this.key(url), JSON.stringify({ text: w.body[field(url)], was: this.marks(url), n: w.n, of: w.of } satisfies Draft)); else this.o.drafts.remove(this.key(url));
      this.undrafted.delete(url);
    } catch { this.undrafted.add(url); }      // there's no room for it
  }
  /**
   * Saves what tabs that are gone left behind. "alive" has the ones that aren't, or is null if that can't be known.
   * It goes past the queue, so that it can't take the place of what's being typed here, or the other way around.
   */
  recover(alive: () => Promise<Set<string> | null>): Promise<void> {
    return this.ready = this.ready.then(async () => {
      const left = this.o.drafts.keys().filter((k) => k.startsWith("draft:") && !k.startsWith(`draft:${this.o.by}:`));
      const there = left.length ? await alive() : null;
      if (!there) return;
      let any = false;
      for (const key of left) {
        const [, by, url] = key.match(/^draft:([^:]+):(.+)$/) ?? [], kept = this.o.drafts.get(key);
        if (!url || there.has(by!) || kept === null) continue;
        let d: Draft;
        try { d = JSON.parse(kept); } catch { this.o.drafts.remove(key); continue; }
        const put = (to: string, was: string[]) => this.o.fetch(to, { method: "PUT", headers: meant(d.of), body: JSON.stringify({ [field(to)]: d.text, was, recovered: true, by, n: d.n }) });
        let r = await put(url, d.was), lost = false;
        // What it was written on is gone. The text isn't.
        if (r.status >= 400 && r.status < 500 && d.text.trim()) { lost = true; r = await put(LOST, []); }
        else if (r.status === 404) { this.o.drafts.remove(key); continue; }
        if (!r.ok) continue;
        const answer = await r.json();
        this.o.drafts.remove(key);
        if (answer.kept || lost) this.o.on.recovered(answer.kept ?? decodeURIComponent(LOST.slice(11)));
        any = true;
      }
      if (any) this.o.on.stale();
    }).catch(() => { /* they wait for the next time */ });
  }

  /** Saves what waits at an address, after what's already on its way there. */
  private send(url: string): Promise<void> {
    clearTimeout(this.timers.get(url));
    if (this.gate && MOVES.test(url)) return this.gate.then(() => (this.pending.has(url) ? this.send(url) : undefined));
    const going = this.busy.get(url);
    if (going) return going.then(() => (this.pending.has(url) ? this.send(url) : undefined));
    if (!this.pending.has(url)) return Promise.resolve();
    const now = this.ask(url).finally(() => { this.busy.delete(url); });
    this.busy.set(url, now);
    return now;
  }
  private payload(url: string, w: Write): string | undefined {
    if (w.body === null) return undefined;
    return JSON.stringify(NOTE.test(url) ? { ...w.body, was: this.marks(url) } : w.body);
  }
  private async ask(url: string, keepalive = false) {
    const w = this.pending.get(url)!, note = NOTE.test(url), body = this.payload(url, w);
    if (note) {
      const text = mark(w.body[field(url)]), sent = this.was(url);
      if (!sent.some((s) => s.n === w.n)) this.sent.set(url, [...sent.slice(-500), { n: w.n, mark: text }]);
      this.draft(url);
    }
    this.o.on.step(url, "saving");
    let status = 0;
    try {
      const r = await this.o.fetch(url, { method: body === undefined ? "DELETE" : "PUT", body, keepalive, headers: { "x-tab": this.o.by, "x-turn": String(w.n), ...meant(w.of) } });
      status = r.status;
      if (!r.ok) throw new Error(String(status));
      this.took(url, w, await r.json());
    } catch { this.lost(url, w, status >= 400 && status < 500, keepalive); }
    this.tell();
  }
  private took(url: string, w: Write, answer: any) {
    const sent = this.sent.get(url);
    if (sent) this.sent.set(url, sent.filter((s) => s.n >= w.n || !sent.some((x) => x.n === w.n)));
    if (TEXT.test(url)) this.edits++;
    this.failed.delete(url);
    if (this.pending.get(url)?.n === w.n) {
      this.pending.delete(url);
      this.stuck.delete(url);
      this.draft(url);
      this.o.on.step(url, "saved");
    }
    if (answer?.kept) this.o.on.kept(url, answer.kept, !!answer.left);
    if (answer?.left) { this.sent.delete(url); this.o.on.stale(); }      // something else is there
    if (!answer?.late) this.landed.get(url)?.(answer);
  }
  private lost(url: string, w: Write, no: boolean, keepalive: boolean) {
    const newest = this.pending.get(url)?.n === w.n;
    if (!no) {
      this.failed.add(url);
      if (!keepalive) { clearTimeout(this.timers.get(url)); this.timers.set(url, setTimeout(() => this.send(url), this.o.retry ?? 3000)); }
      return;
    }
    // Asking again wouldn't help. What you wrote waits for your next change.
    this.failed.delete(url);
    if (!newest) return;
    if (SMALL.test(url)) { this.pending.delete(url); this.o.on.refused(); }
    else this.stuck.add(url);
  }

  /** Saves everything that waits. False if some of it couldn't be. */
  async flush(): Promise<boolean> {
    await this.ready;
    await this.gate;
    await Promise.all([...new Set([...this.pending.keys(), ...this.busy.keys()])].map((u) => this.send(u)));
    return !this.failed.size && !this.stuck.size;
  }

  /** The page is about to close. True if it should ask first. */
  leaving(): boolean {
    const size = [...this.pending].reduce((n, [u, w]) => n + new TextEncoder().encode(this.payload(u, w) ?? "").length, 0), long = size > LAST;
    if (long) void this.flush();      // the question gives it the time
    return long || this.failed.size > 0 || this.stuck.size > 0 || this.undrafted.size > 0;
  }
  /** It closes now. This doesn't wait for what's on its way: the server puts them in order. A note that's moving has its draft. */
  left() { for (const u of this.pending.keys()) if (!this.gate || !MOVES.test(u)) void this.ask(u, true); }
}
