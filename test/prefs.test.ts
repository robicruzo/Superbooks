import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { changed, keep, pref, PREFS, type Prefs } from "../web/src/lib/prefs";

const names = Object.keys(PREFS) as (keyof Prefs)[];
function browser(start: Record<string, string> = {}) {
  const all = new Map(Object.entries(start));
  return { all, getItem: (k: string) => all.get(k) ?? null, setItem: (k: string, v: string) => void all.set(k, v), removeItem: (k: string) => void all.delete(k) };
}
const read = (from: ReturnType<typeof browser>) => Object.fromEntries(names.map((n) => [n, pref(n, from)]));
const USUAL = { theme: "auto", paper: "plain", accent: "plum", font: "", size: 1, big: true, stops: true, redacted: false, trail: false, tint: false, framed: false, contents: true, cover: "bars", reveal: "sentence", endMark: "off", countRests: false, speed: 1, noteWindow: "small", noteSize: 1 };
const OTHER: Prefs = { theme: "dark", paper: "cream", accent: "teal", font: "georgia", size: 1.15, big: false, stops: false, redacted: true, trail: true, tint: true, framed: true, contents: false, cover: "nothing", reveal: "line", endMark: "count", countRests: true, speed: 1.25, noteWindow: "large", noteSize: 1.4 };

test("what was chosen before is still read", () => {
  expect(read(browser()) as unknown).toEqual(USUAL);
  expect(read(browser({ theme: "dark", paper: "cream", accent: "teal", font: "georgia", size: "1.15", big: "off", stops: "off", redacted: "on", trail: "on", tint: "on", framed: "on", contents: "off", cover: "nothing", reveal: "line", endmark: "count", count: "moving", speed: "1.25", "note-window": "large", "note-size": "1.4" })) as unknown).toEqual(OTHER);
  // The ways some were written for what they are anyway, and what can't be.
  expect(read(browser({ framed: "off", count: "always", cover: "bars", reveal: "sentence", endmark: "off" })) as unknown).toEqual(USUAL);
  expect(read(browser({ size: "huge", speed: "9", cover: "box", reveal: "word", endmark: "maybe", big: "", "note-window": "huge", "note-size": "9" })) as unknown).toEqual(USUAL);
});

test("another window reads each choice as it was made", () => {
  const shared = browser();
  for (const all of [OTHER, USUAL as Prefs]) for (const n of names) {
    const before = new Map(shared.all);
    keep(n, all[n], shared);
    const keys = [...new Set([...before.keys(), ...shared.all.keys()])].filter((k) => before.get(k) !== shared.all.get(k));
    expect(keys).toEqual([PREFS[n].key]);      // the one key that the other window is told of
    expect(changed(keys[0]!)).toEqual([n]);
    expect(pref(n, shared)).toBe(all[n]);
  }
  expect(shared.all.size).toBe(0);
  expect(changed(null)).toEqual(names);
  expect(changed("tabs")).toEqual([]);
});

test("the page draws itself by the same keys", () => {
  const script = readFileSync(join(import.meta.dir, "../web/index.html"), "utf8").match(/<script>(.*?)<\/script>/s)![1]!;
  for (const n of ["theme", "font", "size", "paper", "accent"] as const) expect(script).toContain(`"${PREFS[n].key}"`);
});

test("Dark Reader is told to leave the page's colors alone", async () => {
  const head = (await Bun.file(new URL("../web/index.html", import.meta.url)).text()).split("</head>")[0]!;
  expect(head).toContain('<meta name="darkreader-lock" />');
});
