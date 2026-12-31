import { plausible } from "../../../server/pace";
import { today } from "../../../server/words";
import { shared as halves, type Shared } from "./half";

/** This long without a key, a scroll or a movement of the mouse, and you've left the book. */
const AWAY = 180_000;
type Sitting = { id: string; book: string; day: number; seconds: number; words: number; paced: number };

/**
 * Times reading. It runs while a section is open and on the screen, and looks back each time something moves.
 * The halves of a window have one each. Only one of them runs, and it changes when you move in the other half.
 */
export class Clock {
  private now: Sitting | null = null;
  private open = false;
  private last = 0;
  private kept = { seconds: 0, words: 0, paced: 0 };
  /** Goes up each time you've been away, so that what was being timed then isn't counted. */
  breaks = 0;

  constructor(private save: (s: Sitting, more: { seconds: number; words: number; paced: number }) => void, private shared: Shared = halves) {
    for (const e of ["keydown", "pointerdown", "pointermove", "wheel", "scroll"]) addEventListener(e, () => this.stir(), { capture: true, passive: true });
    document.addEventListener("visibilitychange", () => { if (document.hidden) { this.count(); this.keep(); } else this.last = Date.now(); });
    addEventListener("pagehide", () => { this.rest(); this.back(); });
  }
  begin(book: string) {
    const day = today();
    if (this.now?.book !== book || this.now.day !== day) { this.now = { id: crypto.randomUUID(), book, day, seconds: 0, words: 0, paced: 0 }; this.kept = { seconds: 0, words: 0, paced: 0 }; }
    this.open = true;
    this.take();
    this.last = Date.now();
  }
  /** What was being read is gone, and the time spent on it isn't saved any more. */
  drop() { this.now = null; this.open = false; this.back(); }
  end() { this.rest(); this.open = false; this.back(); }
  private rest() { if (this.runs) this.stir(); this.keep(); }

  private get runs() { return this.shared.clock === this; }
  private before: Clock | undefined;      // the other half's, which had it until then
  private take() {
    const { clock } = this.shared;
    if (this.runs) return;
    clock?.rest();
    this.before = clock;
    this.shared.clock = this;
    this.last = Date.now();
  }
  /** Nothing is read here any more, so the other half's goes on. */
  private back() {
    if (!this.runs) return;
    const to = this.before?.open ? this.before : undefined;
    if (to) to.last = Date.now();
    this.shared.clock = to; this.before = undefined;
  }

  private stir() {
    // A note beside a chapter is part of reading it.
    if (this.open) this.take(); else if (!this.runs) this.shared.clock?.stir();
    if (!document.hidden) this.count();
    if (this.now && this.now.seconds - this.kept.seconds >= 20) this.keep();
  }
  private count() {
    if (!this.open || !this.now || !this.runs) return;
    const at = Date.now(), gap = at - this.last;
    this.last = at;
    if (gap > AWAY) this.breaks++; else this.now.seconds += gap / 1000;
  }
  /** Seconds read so far. */
  read(): number { if (this.runs) this.stir(); return this.now?.seconds ?? 0; }
  /** Words that were read from start to end, and how long they took. */
  pace(words: number, seconds: number) {
    if (!this.now || !plausible(words, seconds)) return;
    this.now.words += words; this.now.paced += seconds;
  }
  /** A look of a few seconds isn't kept. */
  private keep() {
    const s = this.now;
    if (!s || s.seconds < 15 || s.seconds === this.kept.seconds && s.words === this.kept.words) return;
    const more = { seconds: s.seconds - this.kept.seconds, words: s.words - this.kept.words, paced: s.paced - this.kept.paced };
    this.kept = { seconds: s.seconds, words: s.words, paced: s.paced };
    this.save({ ...s }, more);
  }
}
