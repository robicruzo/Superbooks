import { expect, test } from "bun:test";
import { markdownLanguage } from "@codemirror/lang-markdown";
import type { MarkdownParser } from "@lezer/markdown";
import { equation, tidy } from "../server/math";
import { math, opens } from "../web/src/lib/math";

const parser = (markdownLanguage.parser as MarkdownParser).configure(math);
const found = (text: string) => { const out: string[] = []; parser.parse(text).iterate({ enter(n) { if (/^Math(Block)?$/.test(n.name)) out.push(text.slice(n.from, n.to)); } }); return out; };

test("finds math in a sentence, and leaves money alone", () => {
  expect(found("Say $x^2$, *$a_1$* and [$y$](#/x).")).toEqual(["$x^2$", "$a_1$", "$y$"]);
  for (const money of ["From $5 to $10.", "$5/$6 each", "US$ 7 or US$ 8", "$1,200 and then $3.50", "5$ or 6$", "\\$x$", "`$x$`", "Only $$ here", "$x\ny$"]) expect(found(money)).toEqual([]);
  expect(found("$x$")).toEqual(["$x$"]);
  expect(found("$2 x$ costs $5")).toEqual(["$2 x$"]);
});

test("finds math on lines of its own", () => {
  expect(found("Words\n$$\nx\n\n= 1\n$$\nmore $y$")).toEqual(["$$\nx\n\n= 1\n$$", "$y$"]);
  expect(found("$$ x + y $$\n\n- item\n\n  $$\n  z\n  $$\n- next")).toEqual(["$$ x + y $$", "$$\n  z\n  $$"]);
  expect(found("- item\n\n  $$\n  z\n\nafter $y$").map((s) => s.trim())).toEqual(["$$\n  z", "$y$"]);
});

test("takes a drawing apart: its size, how deep it goes, and no links", () => {
  const mark = '<path fill="#010203" fill-rule="nonzero" d="M 0 0v 1h 2.5v -1Z "/>';
  const d = tidy(`<svg viewBox="0 0 20 10" width="20pt">${mark}<a href="javascript:1"><rect fill="#000000"/></a><use xlink:href="#g1" x="1" y="0" fill="#000000"/><use xlink:href="#g1" x="2" y="0"/><defs><symbol id="g1" overflow="visible"><path d="M 1"/></symbol></defs></svg>`)!;
  expect([d.width, d.height, d.depth]).toEqual([2, 1, .25]);
  expect(d.svg).not.toMatch(/<a|script|symbol|#010203|#000000/);
  expect(d.svg).toContain('<g transform="translate(1 0)" fill="currentColor"><path d="M 1"/></g><g transform="translate(2 0)"><path d="M 1"/></g>');
});

test.skipIf(!Bun.which("typst"))("draws with Typst, which can't read files or fetch packages", async () => {
  const [x, y, half] = await Promise.all((["x", "y", "a/b"] as const).map((s) => equation([s, false]))) as { depth: number; svg: string }[];
  expect(x!.depth).toBeLessThan(.03);
  expect(y!.depth).toBeGreaterThan(.15);
  expect(half!.depth).toBeGreaterThan(.2);
  expect(await equation(['"a \\" b" \\\n x', true])).toHaveProperty("svg");
  expect(await equation(["a + foo", false])).toEqual({ error: "unknown variable: foo" });
  expect(await equation(['#read("/etc/hosts")', false])).toHaveProperty("error");
  expect(await equation(['#import "@preview/superbooks-has-no-such-package:0.0.1"', false])).toEqual({ error: "package" });
});

test("a selection that takes in a whole equation leaves it drawn", () => {
  const at = (from: number, to = from) => opens({ from, to, empty: from === to }, 10, 15);
  expect([at(10), at(12), at(15), at(12, 20), at(11, 14)]).toEqual([true, true, true, true, true]);
  expect([at(9), at(5, 20), at(10, 15), at(5, 10), at(15, 20)]).toEqual([false, false, false, false, false]);
});
