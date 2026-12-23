import { expect, test } from "bun:test";
import type { Section } from "../server/types";
import { HEADING_REF, INDEX_REF, pieces, PLACE_REF, texts } from "../web/src/lib/text";

const links = (text: string, re: RegExp) => pieces("x", [[text, ""]], [], re).filter((p) => p.ref).map((p) => p.ref);

test("finds cross-references in a reference book", () => {
  expect(links("see §11.4.1 and Table 27.7, or Map 3 in Chapter 12", HEADING_REF)).toEqual(["11.4.1", "Table 27.7", "Map 3", "Chapter 12"]);
  expect(links("(§§7.2 and 7.3) but Section 7.5", HEADING_REF)).toEqual(["7.2", "7.3", "7.5"]);
  expect(links("(Hetzron 1978: 124), 0.5 million, 7.70%", HEADING_REF)).toEqual([]);
});

test("links index pages, not note numbers", () => {
  expect(links("Afar 7t, 8, 119–20, 113n.4, 402m", INDEX_REF)).toEqual(["7", "8", "119–20", "113", "402"]);
});

test("text inside a plate can be searched and highlighted line by line", () => {
  const s: Section = { id: "a.1", title: "", page: 1, blocks: [{ t: "plate", id: "a.1.1", page: 1, w: 10, h: 10, lines: [
    { x: 0, y: 0, w: 5, r: [["aqa", "i"], ["-da", "i"]] }, { x: 0, y: 5, w: 5, r: [["woman", ""]] }] }] };
  expect(texts(s)).toEqual([["a.1.1.l0", "aqa-da"], ["a.1.1.l1", "woman"]]);
});

test("finds figures, tables and chapters in a textbook", () => {
  expect(links("Figure 3.6, Figure A5.1 and Table 14.2; see Chapter 4. In 2014, 3.6 million", PLACE_REF)).toEqual(["Figure 3.6", "Figure A5.1", "Table 14.2", "Chapter 4"]);
});
