/** The halves of a window each time what's read in them, and between them they count the time once. */
import { afterAll, beforeEach, expect, test } from "bun:test";
import { Clock } from "../web/src/lib/clock";
import type { Shared } from "../web/src/lib/half";

const kept = { add: globalThis.addEventListener, now: Date.now, document: (globalThis as any).document };
let on: Record<string, (() => void)[]>, at: number, hidden: boolean, saved: Map<string, number>;
beforeEach(() => {
  at = 1e12; hidden = false; saved = new Map();
  Date.now = () => at;
  (globalThis as any).document = { get hidden() { return hidden; }, addEventListener: (_: string, f: () => void) => { on.visibilitychange = [...on.visibilitychange ?? [], f]; } };
});
afterAll(() => { globalThis.addEventListener = kept.add; Date.now = kept.now; (globalThis as any).document = kept.document; });

/** A clock with a window of its own to hear from. */
function page(shared: Shared) {
  const mine: Record<string, (() => void)[]> = on = {};
  globalThis.addEventListener = ((e: string, f: () => void) => { mine[e] = [...mine[e] ?? [], f]; }) as typeof addEventListener;
  const clock = new Clock((s) => { saved.set(s.id, s.seconds); }, shared);
  return { clock, move: () => mine.pointermove!.forEach((f) => f()), tell: (e: string) => mine[e]!.forEach((f) => f()) };
}
const total = () => [...saved.values()].reduce((a, b) => a + b, 0);
const later = (s: number) => { at += s * 1000; };

test("a page by itself counts from move to move", () => {
  const a = page({});
  a.clock.begin("a");
  for (let i = 0; i < 6; i++) { later(10); a.move(); }
  later(200); a.move();      // you were away
  later(5); a.clock.end();
  expect(total()).toBe(65);
  expect(a.clock.breaks).toBe(1);
});

test("going from half to half counts the time once", () => {
  const shared: Shared = {}, a = page(shared), b = page(shared);
  a.clock.begin("a"); b.clock.begin("b");
  for (let i = 0; i < 30; i++) { later(2); (i % 2 ? a : b).move(); }
  a.clock.end(); b.clock.end();
  expect(total()).toBe(60);
});

test("hiding the window or closing it doesn't count the still half", () => {
  const shared: Shared = {}, a = page(shared), b = page(shared);
  a.clock.begin("a"); b.clock.begin("b");
  later(40); b.move(); later(10);
  hidden = true; a.tell("visibilitychange"); b.tell("visibilitychange");
  expect(total()).toBe(50);
  later(1000); hidden = false; a.tell("visibilitychange"); b.tell("visibilitychange");
  later(20); a.tell("pagehide"); b.tell("pagehide");
  expect(total()).toBe(70);
});

test("writing a note beside a chapter keeps the chapter's clock going", () => {
  const shared: Shared = {}, a = page(shared), note = page(shared);
  a.clock.begin("a");
  for (let i = 0; i < 5; i++) { later(100); note.move(); }
  a.clock.end();
  expect(total()).toBe(500);
});

test("when one half leaves its book, the other's clock goes on", () => {
  const shared: Shared = {}, a = page(shared), b = page(shared);
  a.clock.begin("a"); b.clock.begin("b");
  later(30); b.clock.end();
  later(30); b.move(); a.clock.end();
  expect(total()).toBe(60);
});
