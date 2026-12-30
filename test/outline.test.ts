import { expect, test } from "bun:test";
import { EditorState } from "@codemirror/state";
import { headings, writing } from "../web/src/lib/markdown";
import { nest, readingLine } from "../web/src/lib/outline";

const read = (doc: string) => headings(EditorState.create({ doc, extensions: [writing()] }))!;

test("a note's headings, without their marks", () => {
  expect(read("Intro\n\n# One\ntext\n## **Two** and `three`\n### [A link](https://a.b) \\$5 #\n#\n#no")).toEqual([
    { level: 1, name: "One", from: 7 }, { level: 2, name: "Two and three", from: 18 }, { level: 3, name: "A link $5", from: 41 },
  ]);
  expect(read("```\n# code\n```\n> # quoted\n\nline\n---\n# Last").map((h) => h.name)).toEqual(["Last"]);
  expect(read("")).toEqual([]);
});

test("headings go under the ones before them", () => {
  const all = nest(read("## Day\n#### Skipped\n### Terms\n#### Same\n#### Same\n# Top\n### Terms"));
  expect(all.map((h) => [h.name, h.up.length, h.has])).toEqual([["Day", 0, true], ["Skipped", 1, false], ["Terms", 1, true], ["Same", 2, false], ["Same", 2, false], ["Top", 0, true], ["Terms", 1, false]]);
  expect(new Set(all.map((h) => h.key)).size).toBe(7);
  // Something new above doesn't change which is which.
  expect(nest(read("# New\n## Day\n### Terms").slice(1))[1]!.key).toBe(all[2]!.key);
});

test("the last headings can be reached, and a note that fits is at its first", () => {
  expect(readingLine(100, 900, 0, 5000)).toBe(100);
  expect(readingLine(100, 900, 4000, 5000)).toBe(100);
  expect(readingLine(100, 900, 5000, 5000)).toBe(900);
  expect(readingLine(100, 900, 5100, 5000)).toBe(900);
  expect(readingLine(100, 900, 0, 300)).toBe(100);
  expect(readingLine(100, 900, 0, 0)).toBe(100);
});
