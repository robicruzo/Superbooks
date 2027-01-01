/** Every phrase of the app has its Amharic, with the same gaps to fill. */
import { expect, test } from "bun:test";
import { Glob } from "bun";
import { AMHARIC } from "../web/src/lib/amharic";

/** Words handed to word() rather than written in tr``. */
const WORDS = ["your library", "article", "chapter", "deck", "section", "lesson", "essay", "selection", "yellow", "blue", "green", "orange", "red", "black", "not", "and", "or", "if-then", "if and only if", "therefore", "there exists"];

/** The phrases in a file, as they're looked up: "Part {0} of {1}". */
function phrases(source: string): string[] {
  const out: string[] = [];
  for (const m of source.matchAll(/\btr`/g)) {
    let key = "", n = 0, i = m.index + 3;
    while (source[i] !== "`") {
      if (source.startsWith("${", i)) {
        key += `{${n++}}`;
        let deep = 1;
        for (i += 2; deep; i++) if (source[i] === "{") deep++; else if (source[i] === "}") deep--;
      } else key += source[i++];
    }
    out.push(key);
  }
  return out;
}
const used = new Set(WORDS);
for (const path of new Glob("web/src/**/*.{svelte,ts}").scanSync(".")) if (!/lib\/(amharic)\.ts$/.test(path)) for (const p of phrases((await Bun.file(path).text()).replace(/\/\*\*.*?\*\//gs, ""))) used.add(p);
const gaps = (s: string) => [...new Set(s.match(/\{\d+\}/g) ?? [])].sort().join();

test("nothing is left in English", () => { expect([...used].filter((k) => !AMHARIC[k]?.trim())).toEqual([]); });
test("nothing is translated that isn't there", () => { expect(Object.keys(AMHARIC).filter((k) => !used.has(k))).toEqual([]); });
test("each translation has the gaps of its phrase", () => { expect(Object.entries(AMHARIC).filter(([k, v]) => gaps(k) !== gaps(v)).map(([k]) => k)).toEqual([]); });
