/** The vocab list: what a word is, and when it comes back. Used by the server and the page alike. */
export interface Word {
  id: string; word: string; def: string; pos: string; say: string;
  /** Where it was met, and how it looked there: "ran" for "run". */
  sentence: string; form: string;
  /** The book's title, and the way back to the place when it's in the library: "meadows/c5.3/c5.3.7". */
  from: string; at: string;
  created: number;
  /** How far along it is: 0 is new, then one for each of STEPS. */
  step: number;
  /** The day it's due and the day it was first studied, counted as in `today`. 0 for never. */
  due: number; began: number;
  known: boolean;
}

/** Days until a word comes back, after each time it's remembered. */
export const STEPS = [1, 3, 7, 14, 30, 90];
export const SITTING = 10, FRESH = 5;

/** Days since 1970 where the reader is. Before 4 in the morning it's still the night before. */
export function today(now = Date.now()): number {
  const d = new Date(now - 4 * 3600e3);
  return Math.round(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()) / 864e5);
}

/** A word met while reading comes back tomorrow. An imported one waits its turn as new. */
export const blank = (word: string, day?: number): Word => ({
  id: crypto.randomUUID(), word, def: "", pos: "", say: "", sentence: "", form: "", from: "", at: "", created: Date.now(),
  step: day ? 1 : 0, due: day ? day + 1 : 0, began: day ?? 0, known: false,
});

export function judged(w: Word, right: boolean, day: number): Word {
  const step = right ? Math.min(w.step + 1, STEPS.length) : 1;
  return { ...w, step, due: day + STEPS[step - 1]!, began: w.began || day };
}

export const ready = (w: Word) => !w.known && !!w.def.trim();
/** The next sitting: what's due, longest overdue first, then a few new words. "more" gives new ones even after today's. */
export function sitting(words: Word[], day: number, more = false): Word[] {
  const due = words.filter((w) => ready(w) && w.step > 0 && w.due <= day).sort((a, b) => a.due - b.due || a.created - b.created).slice(0, SITTING);
  // Words saved from a book also begin on the day they're saved, but only ones that began as new count here.
  const begun = words.filter((w) => w.began === day && w.due > day && !w.at).length;
  const fresh = words.filter((w) => ready(w) && w.step === 0).sort((a, b) => a.created - b.created);
  return [...due, ...fresh.slice(0, Math.min(more ? FRESH : Math.max(0, FRESH - begun), SITTING - due.length))];
}

export const same = (a: string, b: string) => a.trim().toLowerCase().replace(/’/g, "'") === b.trim().toLowerCase().replace(/’/g, "'");

const escape = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
/** A sentence in three parts, with the word in the middle, in whatever form it takes there. */
export function around(sentence: string, ...forms: string[]): [string, string, string] | null {
  for (const f of forms.filter((x) => x.trim())) {
    const stem = f.length > 4 ? f.replace(/(e|y|ed|ing|s)$/, "") : f;
    for (const p of [`(?<![\\p{L}])${escape(f)}(?![\\p{L}])`, `(?<![\\p{L}])${escape(stem)}\\p{L}{0,5}(?![\\p{L}])`]) {
      const m = sentence.match(new RegExp(p, "iu"));
      if (m) return [sentence.slice(0, m.index), m[0], sentence.slice(m.index! + m[0].length)];
    }
  }
  return null;
}
