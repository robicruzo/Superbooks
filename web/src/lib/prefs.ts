/** The choices about how things look and are read: how each is kept in the browser, and read back. Nothing here knows of the page, so that it can be tested. */

/** What stands in for the hidden sentences on slides. */
export type Cover = "bars" | "nothing";
export type Reveal = "sentence" | "line";
/** When a ■ shows where the paragraph ends. "count": only for one split over several slides, instead of the 1/2. */
export type EndMark = "off" | "always" | "last" | "count";
export type NoteWindow = "small" | "medium" | "large";
export const NOTE_SIZES = [1, 1.2, 1.4, 1.65];
export const SPEEDS = [0.8, 0.9, 1, 1.1, 1.25, 1.5, 1.75, 2];

export interface Prefs {
  theme: string;
  paper: string;      // the background
  accent: string;
  font: string;      // of the books' text; empty for the one it comes with
  size: number;
  big: boolean;      // larger text by sentence
  stops: boolean;      // where a paragraph is looked back on before the next
  redacted: boolean;      // with the sentences that aren't lit out of sight
  cover: Cover;      // and this in their place
  reveal: Reveal;      // how much of it shows at a time
  framed: boolean;      // with a box around the paragraph
  endMark: EndMark;
  countRests: boolean;      // the 1/2 shows only while the mouse moves
  trail: boolean;      // hiding only the sentences still to come
  contents: boolean;      // beside the page, in a wide window
  tint: boolean;      // a color behind the sentence that's read aloud
  speed: number;      // of the voice
  noteWindow: NoteWindow;      // for a note opened by its number
  noteSize: number;      // of the text in it
}
/** "write" gives null for what it is anyway, which isn't kept. */
interface Pref<T> { key: string; read(kept: string | null): T; write(to: T): string | null }

const text = (key: string, usual: string): Pref<string> => ({ key, read: (kept) => kept || usual, write: (to) => (to === usual ? null : to) });
const number = (key: string, read: (n: number) => number): Pref<number> => ({ key, read: (kept) => read(Number(kept)), write: (to) => (to === 1 ? null : String(to)) });
const one = <T extends string>(key: string, usual: T, ...rest: T[]): Pref<T> => ({ key, read: (kept) => rest.find((r) => r === kept) ?? usual, write: (to) => (to === usual ? null : to) });
const either = (key: string, usual: boolean, on = "on", off = "off"): Pref<boolean> => ({ key, read: (kept) => (kept === on || kept !== off && usual), write: (to) => (to === usual ? null : to ? on : off) });

/** The page's own script, in index.html, reads the first five of these before anything is drawn. */
export const PREFS: { [K in keyof Prefs]: Pref<Prefs[K]> } = {
  theme: text("theme", "auto"), paper: text("paper", "plain"), accent: text("accent", "plum"), font: text("font", ""), size: number("size", (n) => n || 1),
  big: either("big", true), stops: either("stops", true), redacted: either("redacted", false), trail: either("trail", false), tint: either("tint", false), framed: either("framed", false),
  contents: either("contents", true), noteWindow: one("note-window", "small", "medium", "large"), noteSize: number("note-size", (n) => NOTE_SIZES.find((s) => s === n) ?? 1),
  cover: one("cover", "bars", "nothing"), reveal: one("reveal", "sentence", "line"), endMark: one("endmark", "off", "always", "last", "count"),
  countRests: either("count", false, "moving", "always"), speed: number("speed", (n) => SPEEDS.find((s) => s === n) ?? 1),
};
type Name = keyof Prefs;
type Kept = { getItem(key: string): string | null; setItem(key: string, to: string): void; removeItem(key: string): void };

export const pref = <K extends Name>(name: K, kept: Kept = localStorage): Prefs[K] => PREFS[name].read(kept.getItem(PREFS[name].key));
export function keep<K extends Name>(name: K, to: Prefs[K], kept: Kept = localStorage) {
  const said = PREFS[name].write(to);
  if (said === null) kept.removeItem(PREFS[name].key); else kept.setItem(PREFS[name].key, said);
}
/** Which choices another window has changed, by the key it says. Without one, everything was cleared. */
export const changed = (key: string | null) => (Object.keys(PREFS) as Name[]).filter((name) => key === null || PREFS[name].key === key);
