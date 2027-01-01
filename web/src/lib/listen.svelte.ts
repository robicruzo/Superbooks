/** Reading aloud: a sentence after another, each a sound of its own, on to the next section. It goes on while you're on other pages. */
import { following, places, preceding, rejoin, script, timed, type Line, type Said, type Timed, type VoiceName, type VoiceState } from "../../../server/listen";
import type { Book } from "../../../server/types";
import { shared } from "./half";
import { tr } from "./lang";
import { changed, keep, pref, SPEEDS } from "./prefs";
import { app, go, save } from "./state.svelte";

/** Fetched before they're needed, so that one follows the other without a gap. */
const READY = 3;
/** Safari only lets a page play sounds on an element that began to play at a click. This one is played then, and can't be heard. */
const HUSH = "data:audio/wav;base64,UklGRiwAAABXQVZFZm10IBAAAAABAAEAQB8AAIA+AAACABAAZGF0YQgAAAAAAAAAAAAAAA==";
class Skip extends Error {}
const heard = (said: string | null): unknown => { try { return JSON.parse(decodeURIComponent(said ?? "")); } catch { return []; } };

/** A pause after which you may have lost the thread. */
const LONG = 30_000;
/** This far into a sentence, going back is to its beginning. */
const INTO = 2;
/** Letters the voice says in a second, until it's been heard. */
const PACE = 16;
/** Where the reading was, as it's kept: the sentence by its place and its words, in case the book has changed, and how far into it. */
interface Spot { on: boolean; book: string; section: string; n: number; b: string; s: number; say: string; at: number; when: number; sleep: number | "section" | null; asked: string }
const KEPT = "listening";

class Listener {
  voice = $state.raw<VoiceState | null>(null);
  book = $state.raw<Book | null>(null);      // the one that's being read
  section = $state("");
  n = $state(0);
  playing = $state(false);
  waiting = $state(false);      // for a sentence that isn't made yet
  problem = $state("");
  held = $state(false);      // while you look at a word
  /** It was reading then, and goes on after. */
  going = false;
  speed = $state(pref("speed"));
  /** When to stop: at a time, or at the section's end. */
  sleep = $state.raw<number | "section" | null>(null);
  /** What was picked for that. */
  asked = $state("");
  /** You've scrolled away from the sentence, so the page keeps still. */
  away = $state(false);
  lines = $derived<Line[]>(this.book && this.section ? script(this.book, this.section) : []);
  line = $derived<Line | undefined>(this.lines[this.n]);
  title = $derived(this.book?.chapters.flatMap((c) => c.sections).find((s) => s.id === this.section)?.title ?? "");

  private audio: HTMLAudioElement | undefined;
  private clip: HTMLAudioElement | undefined;
  private sounds = new Map<string, { sound: Promise<{ url: string; words: Timed }>; ask: AbortController }>();
  private from: { key: string; at: number } | undefined;      // where in a sentence to begin
  private pace = $state(PACE);
  /** What's left of the section, in minutes at this speed. */
  left = $derived(this.lines.slice(this.n).reduce((sum, l) => sum + l.say.length / this.pace + l.rest, 0) / this.speed / 60);
  private turn = 0;
  private paused = 0;      // when it was
  private skipped = 0;
  private hushed = false;      // paused here, to go on with another sentence

  /** Whether the voice is set up. */
  async look() { this.voice = await fetch("/api/voice").then((r) => (r.ok ? r.json() : null)).catch(() => null); }
  /** Another voice, or how some words are said from now on. With nothing given, a word is said as it was before. */
  async choose(to: { voice?: VoiceName; say?: Said[] }): Promise<boolean> {
    const r = await fetch("/api/voice", { method: "PUT", body: JSON.stringify(to), keepalive: true }).catch(() => null);
    if (!r?.ok) return false;
    this.voice = await r.json();
    if (this.held && this.going) this.sounds.delete(this.on);      // it goes on from where it stopped, and is said anew the next time
    this.forget();
    if (!(this.held && this.going)) this.on = "";      // going on after a pause, the sentence is said anew
    return true;
  }
  /** There's something in it to read. */
  can(section: string) { return !!this.voice?.on && !!app.book && !app.preview && script(app.book, section).length > 0; }
  /** This section of the book on the screen is the one being read. */
  at(section: string) { return !!this.book && this.book.id === app.book?.id && this.section === section; }

  start(section: string, n: number) {
    this.book = app.book; this.section = section;
    this.skipped = 0;
    this.away = false;
    this.wake();
    this.to(n);
  }
  /** What's being read, to go on with it in another frame, or "". */
  now(): string {
    const { book, line, audio: a } = this;
    if (!book || !line) return "";
    const key = this.key(this.section, this.n), at = a && this.on === key ? a.ended ? 0 : a.currentTime : this.from?.key === key ? this.from.at : 0;
    return JSON.stringify({ on: this.playing, book: book.id, section: this.section, n: this.n, b: line.b, s: line.s, say: line.say, at, when: this.playing ? Date.now() : this.paused, sleep: this.sleep, asked: this.asked } satisfies Spot);
  }
  /** Goes on with it, or waits there if it was paused. */
  async take(what: string) {
    let spot: Spot;
    try { spot = JSON.parse(what); } catch { return; }
    if (this.book || this.taking) return;
    this.taking = true;
    const book: Book | null = await fetch(`/api/books/${spot.book}`).then((r) => (r.ok ? r.json() : null)).catch(() => null);
    this.taking = false;
    if (!book || this.book) return;
    const lines = script(book, spot.section), same = (l: Line | undefined) => l?.b === spot.b && l.say === spot.say;
    let n = same(lines[spot.n]) ? spot.n : lines.findIndex(same);
    const exact = n >= 0;
    if (!exact) n = Math.max(0, lines.findLastIndex((l) => l.b === spot.b && l.s <= spot.s));
    if (!lines.length) return;
    this.book = book; this.section = spot.section; this.n = n;
    this.sleep = typeof spot.sleep === "number" && spot.sleep <= Date.now() && !spot.on ? null : spot.sleep; this.asked = this.sleep === null ? "" : spot.asked;
    this.paused = spot.when;
    this.from = exact ? { key: this.key(spot.section, n), at: spot.at } : undefined;
    this.mine();
    this.store();
    if (spot.on) { this.wake(); void this.play(); }
  }
  private taking = false;
  /** When Superbooks is opened again: where you were, paused. Another tab that's reading keeps it. */
  async again() {
    const kept = localStorage.getItem(KEPT);
    if (!kept || !this.voice?.on || this.book || (await navigator.locks?.query())?.held?.some((l) => l.name === KEPT)) return;
    try { await this.take(JSON.stringify({ ...JSON.parse(kept) as Spot, on: false })); } catch { localStorage.removeItem(KEPT); }
  }
  private done: (() => void) | undefined;
  private has = false;
  private mine() { if (this.has) return; this.has = true; void navigator.locks?.request(KEPT, { mode: "shared" }, () => new Promise<void>((done) => { this.done = done; if (!this.book) this.letGo(); })); }
  private letGo() { if (!this.done) return; this.done(); this.done = undefined; this.has = false; }
  /** Kept at each sentence, at a pause, and when the page goes. */
  store() { const now = this.now(); if (now) localStorage.setItem(KEPT, now); }
  /** Only one half of a window is heard. */
  private claim() { if (shared.voice !== this) { shared.voice?.hush(); shared.voice = this; } }
  hush() { this.pause(); this.quiet(); }
  private wake() {
    this.mine();
    if (this.audio) return;
    const a = (this.audio = new Audio(HUSH));
    a.onended = () => { if (a.src !== HUSH) this.next(); };
    // Paused from outside, as when headphones are taken off.
    a.onpause = () => { if (this.hushed) this.hushed = false; else if (!a.ended && this.playing && !this.waiting) this.pause(); };
    void a.play().catch(() => { /* it's asked again with the first sentence */ });
    // The keys of a keyboard or of headphones.
    const keys = navigator.mediaSession;
    keys?.setActionHandler("play", () => this.toggle());
    keys?.setActionHandler("pause", () => this.pause());
    keys?.setActionHandler("previoustrack", () => this.back());
    keys?.setActionHandler("nexttrack", () => this.forward());
  }
  to(n: number) { this.n = Math.min(Math.max(n, 0), this.lines.length - 1); this.from = undefined; void this.play(); }
  /** To the sentence's beginning, or from there to the one before, even in the section before. */
  back() {
    if (!this.book) return;
    this.away = false;
    const a = this.audio, key = this.key(this.section, this.n), at = a && this.on === key ? a.currentTime : this.from?.key === key ? this.from.at : 0;
    if (at > INTO) { this.to(this.n); return; }
    const before = this.n ? undefined : preceding(this.book, this.section);
    if (before) { this.turnTo(before.id, script(this.book, before.id).length - 1); this.to(this.n); } else this.to(this.n - 1);
  }
  forward() { this.away = false; this.from = undefined; this.next(); }
  faster(by: 1 | -1) { const to = SPEEDS[SPEEDS.indexOf(this.speed) + by]; if (to) this.setSpeed(to); }
  /** To another section, along with the page if it was showing this one. */
  private turnTo(section: string, n: number) {
    const along = this.at(app.route[1] ?? "") && !(app.focusing ? app.clear : this.away);
    this.section = section; this.n = n;
    if (along) go(`${this.book!.id}/${section}`);
  }
  /** After a long pause it goes a few words back, unless it's to be "exact". */
  toggle(exact = false) {
    if (this.playing) { this.pause(); return; }
    this.away = false;
    this.quiet();
    if (typeof this.sleep === "number" && Date.now() >= this.sleep) this.sleep = null;
    this.wake();
    const a = this.audio;
    if (a && a.src.startsWith("blob:") && !a.ended && !this.problem && this.on === this.key(this.section, this.n)) {
      this.claim(); this.playing = true;
      if (!exact && Date.now() - this.paused >= LONG) a.currentTime = rejoin(this.words, a.currentTime);
      void a.play().catch(() => this.pause());
    } else void this.play();
  }
  /** Waits where it is, even in the middle of a sentence. */
  hold() { if (this.held) return; this.going = this.playing; this.held = true; this.pause(); }
  release() {
    if (!this.held) return;
    this.held = false;
    if (this.going && this.book && !this.playing) this.toggle(true);
    this.going = false;
  }
  pause() { if (this.playing) this.paused = Date.now(); this.turn++; const was = this.playing; this.playing = this.waiting = false; this.audio?.pause(); if (was) this.store(); }
  close() {
    this.pause();
    this.going = false;
    this.quiet();
    this.audio?.removeAttribute("src");
    this.audio = undefined;
    this.forget();
    localStorage.removeItem(KEPT);
    this.letGo();
    void fetch("/api/listen", { method: "DELETE", keepalive: true }).catch(() => { /* then there's nothing to stop */ });
    this.on = ""; this.from = undefined;
    this.book = null; this.section = ""; this.n = 0; this.sleep = null; this.asked = ""; this.problem = ""; this.away = false;
    if (navigator.mediaSession) navigator.mediaSession.metadata = null;
  }
  setSpeed(to: number) { this.hasten(to); keep("speed", to); }
  /** Goes at a speed, picked here or in another window. */
  hasten(to: number) {
    this.speed = to;
    if (this.audio) this.audio.playbackRate = to;
  }

  private on = "";      // the sentence the sound is of
  private words: Timed = [];
  /** The words of the sentence that's heard, which on the page is "text", and how far into it the voice is. */
  heard(text: string): number {
    const a = this.audio;
    return this.word(text) ?? (a?.duration && !this.found?.at.length ? Math.floor(text.length * Math.min(a.currentTime / a.duration, 0.99)) : 0);
  }
  /** The word that's being said, if that's known. */
  word(text: string): number | undefined {
    const a = this.audio, now = a && this.on === this.key(this.section, this.n) ? a.currentTime : 0;
    if (this.words !== this.found?.words || this.found.text !== text) this.found = { words: this.words, text, at: places(text, this.words) };
    return this.found.at.findLast(([, t]) => t <= now)?.[0];
  }
  private found: { words: Timed; text: string; at: [number, number][] } | undefined;
  private key = (section: string, n: number) => `${this.book?.id}/${encodeURIComponent(section)}/${n}`;
  private sound(section: string, n: number): Promise<{ url: string; words: Timed }> {
    const key = this.key(section, n), kept = this.sounds.get(key);
    if (kept) return kept.sound;
    const ask = new AbortController(), now = fetch(`/api/listen/${key}`, { signal: ask.signal }).then(async (r) => {
      if (r.status === 422) throw new Skip();
      if (!r.ok) throw new Error(String(r.status));
      return { words: timed(heard(r.headers.get("x-words"))), url: URL.createObjectURL(await r.blob()) };
    });
    now.catch(() => { if (this.sounds.get(key)?.sound === now) this.sounds.delete(key); });      // so it's asked for again
    this.sounds.set(key, { sound: now, ask });
    return now;
  }
  private forget(but: string[] = []) {
    for (const [key, { sound, ask }] of this.sounds) if (!but.includes(key)) { this.sounds.delete(key); ask.abort(); void sound.then(({ url }) => URL.revokeObjectURL(url), () => { /* it never came */ }); }
  }
  /** The places after this one. */
  private coming(): [string, number][] {
    const out: [string, number][] = [];
    for (let i = this.n + 1; i < this.lines.length && out.length < READY; i++) out.push([this.section, i]);
    const next = out.length < READY && this.sleep !== "section" ? following(this.book!, this.section) : undefined;
    for (let i = 0; next && out.length < READY && i < script(this.book!, next.id).length; i++) out.push([next.id, i]);
    return out;
  }

  private async play() {
    const turn = ++this.turn, { section, n } = this, a = this.audio!;
    this.claim();
    this.playing = true; this.problem = "";
    this.quiet();
    if (!a.paused && a.src.startsWith("blob:")) { this.hushed = true; a.pause(); }
    const here = this.key(section, n), coming = this.coming(), from = this.from?.key === here ? this.from.at : 0;
    this.forget([this.on, here, ...coming.map(([s, i]) => this.key(s, i))]);      // what you've jumped away from isn't waited for
    const slow = setTimeout(() => { if (turn === this.turn) this.waiting = true; }, 300);
    try {
      const { url, words } = await this.sound(section, n);
      if (turn !== this.turn) return;
      clearTimeout(slow);
      a.src = url;
      this.on = here;
      this.words = words;
      this.from = undefined;
      if (from) a.currentTime = Date.now() - this.paused >= LONG ? rejoin(words, from) : from;
      a.defaultPlaybackRate = a.playbackRate = this.speed;
      this.waiting = false;
      await a.play();
      if (turn !== this.turn) return;
      this.skipped = 0;
      if (a.duration > 1) this.pace += (this.lines[n]!.say.length / Math.max(0.5, a.duration - this.lines[n]!.rest) - this.pace) * Math.min(a.duration, 15) / 150;   // a short sentence says little
      this.keep();
      this.forget([this.on, ...coming.map(([s, i]) => this.key(s, i))]);
      for (const [s, i] of coming) void this.sound(s, i).catch(() => { /* it's told when its turn comes */ });
      if (navigator.mediaSession) navigator.mediaSession.metadata = new MediaMetadata({ title: this.title, artist: this.book!.title });
    } catch (e) {
      if (turn !== this.turn || (e as Error).name === "AbortError") return;
      // A sentence the voice can't say is passed over, but not a whole page of them.
      if (e instanceof Skip && ++this.skipped < 6) { this.next(); return; }
      this.pause();
      this.problem = e instanceof TypeError ? tr`Superbooks isn’t running, so there’s no voice.` : app.focusing ? tr`The voice stopped. Press L to try again.` : tr`The voice stopped. Press play to try again.`;
    } finally { clearTimeout(slow); }
  }
  /** On to the next sentence, or the next section, and along with it the page if it was showing this one. */
  next() {
    if (!this.book) return;
    const due = typeof this.sleep === "number" && Date.now() >= this.sleep;
    if (this.n + 1 < this.lines.length) this.n++;
    else {
      const next = following(this.book, this.section), ends = this.sleep === "section";
      if (!next) { this.close(); return; }
      this.turnTo(next.id, 0);
      if (ends) { this.sleep = null; this.pause(); return; }
    }
    if (due) { this.sleep = null; this.pause(); return; }
    void this.play();
  }

  /** Where you are, for when you go on reading: the paragraph, and in it the sentence. */
  private keep() {
    const { book, section, line } = this, block = line && line.b !== "epigraph" ? line.b.replace(/:title$/, "") : "";
    if (!book) return;
    this.store();
    if (app.book?.id === book.id) app.place(section, block);
    else if (this.kept !== `${section}/${block}`) save(`/api/last/${book.id}/${section}`, { block });
    this.kept = `${section}/${block}`;
    if (block) localStorage.setItem(`place:${book.id}:${section}`, JSON.stringify([block, line!.s]));
  }
  private kept = "";
  /** After reading on by yourself: the sentence you got to. */
  catchUp() {
    try {
      const [b, s] = JSON.parse(localStorage.getItem(`place:${this.book?.id}:${this.section}`) ?? "") as [string, number];
      const n = this.lines.findLastIndex((l) => l.b === b && l.s <= s);
      if (n >= 0) this.n = n;
    } catch { /* there's no place kept */ }
  }

  /** Ends what "hear" plays, or was about to. */
  quiet() {
    const a = this.clip;
    this.clip = undefined;
    a?.pause();
    if (a?.src.startsWith("blob:")) URL.revokeObjectURL(a.src);
  }
  /** Plays a sample, or a word to try. False if it couldn't be. */
  async hear(what: string | { text: string }): Promise<boolean> {
    this.claim();
    this.pause();
    this.quiet();
    const a = (this.clip = new Audio(HUSH));
    void a.play().catch(() => { /* asked again below */ });
    const r = await (typeof what === "string" ? fetch(`/api/voice/sample/${what}`) : fetch("/api/voice/try", { method: "PUT", body: JSON.stringify(what) })).catch(() => null);
    if (!r?.ok) return false;
    const sound = await r.blob();
    if (this.clip !== a) return true;
    a.src = URL.createObjectURL(sound);
    a.onended = () => { if (this.clip === a) this.quiet(); };
    return a.play().then(() => true, (e: Error) => e.name === "AbortError");
  }
}
export const listener = new Listener();
addEventListener("pagehide", () => listener.store());
addEventListener("storage", ({ key }) => { if (changed(key).includes("speed")) listener.hasten(pref("speed")); });
