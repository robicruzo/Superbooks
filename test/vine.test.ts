import { expect, test } from "bun:test";
import { isVine, vine } from "../web/src/lib/vine";

test("the vine has a leaf for every finished book, each in a place of its own", () => {
  for (const width of [375, 1280, 2560]) for (const n of [0, 1, 7, 60, 201]) {
    const { leaves } = vine(n, width);
    expect(new Set(leaves.map((l) => `${l.x} ${l.turn}`)).size).toBe(n);
    expect(leaves.every((l) => l.x > 0 && l.x < width)).toBe(true);
  }
});

test("only its name grows it", () => {
  for (const yes of ["ሐረግ", " ሀረግ ", "Harag", "hareg"]) expect(isVine(yes)).toBe(true);
  for (const no of ["", "ሐረጎች", "haraga", "the harag"]) expect(isVine(no)).toBe(false);
});
