import { afterAll, expect, test } from "bun:test";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { parse, tidy } from "../server/entries";
import { serve } from "../server/index";
import { around, blank, judged, sitting, today, type Word } from "../server/words";
import { read } from "../web/src/lib/table";

const home = mkdtempSync(join(tmpdir(), "superbooks-vocab-"));
const app = serve(0, home), base = `http://127.0.0.1:${app.server.port}/api/words`;
afterAll(async () => { await app.stop(); rmSync(home, { recursive: true }); });

test("takes a dictionary entry apart", () => {
  const f = parse("widget wid·get | ˈwijət | noun (plural widgets) 1 a small device: turn the widget. | a loose widget. • Computing a part of a screen: [as modifier] : a widget library. 2 (of a person) one who fidgets. verb [no object] fit widgets: he widgeted all day. ORIGIN 1920s: perhaps from gadget.")!;
  expect(f.word).toBe("widget");
  expect(f.say).toBe("ˈwijət");
  expect(f.senses).toEqual([
    { pos: "noun", def: "a small device", eg: "turn the widget" },
    { pos: "noun", def: "Computing a part of a screen", eg: "a widget library" },
    { pos: "noun", def: "(of a person) one who fidgets", eg: "" },
    { pos: "verb", def: "fit widgets", eg: "he widgeted all day" },
  ]);
  expect(parse("zip | zip | verb (zips) (past; zipped | zipt |) move fast: it zipped by.")!.senses[0]!.def).toBe("move fast");
  expect(parse("ad hoc ad hoc | ˌad ˈhäk | adverb for this case.")!.word).toBe("ad hoc");
});

test("reads the ways a card can give its meaning", () => {
  expect(tidy("rift", "(noun) a crack in the ground : cleft; a falling-out")).toEqual({ say: "", pos: "noun", def: "a crack in the ground : cleft; a falling-out", eg: "" });
  expect(tidy("rift", "| rift |\u00a0noun1 (also rifts) a crack: the rift widened. • a falling-out. verb split.")).toEqual({ say: "rift", pos: "noun", def: "a crack; a falling-out; (verb) split", eg: "the rift widened" });
  expect(tidy("hunch", "an uncertain belief: they were working on a hunch.")).toMatchObject({ def: "an uncertain belief", eg: "they were working on a hunch" });
  expect(tidy("rift", "a crack : cleft | (verb) to split")).toMatchObject({ pos: "", def: "a crack : cleft; (verb) to split" });
  expect(tidy("rifts", "rift 1 | rift | verb (, rifting | ˈrift(i)NG |) 1 split slowly.")).toMatchObject({ say: "rift", pos: "verb", def: "split slowly" });
  expect(tidy("x", "[not found; suggestions: y]").def).toBe("");
});

test("brings words back at growing intervals, and soon after a miss", () => {
  let w = blank("x", 100);
  const gaps: number[] = [];
  for (let day = w.due; gaps.length < 7; day = w.due) { w = judged(w, true, day); gaps.push(w.due - day); }
  expect(gaps).toEqual([3, 7, 14, 30, 90, 90, 90]);
  expect(judged(w, false, 500)).toMatchObject({ due: 501, step: 1 });
  expect(judged(blank("y"), true, 100)).toMatchObject({ due: 101, began: 100 });
});

test("keeps a sitting short", () => {
  const make = (n: number, o: Partial<Word>) => Array.from({ length: n }, (_, i) => ({ ...blank(`w${i}`), def: "d", created: i, ...o }));
  expect(sitting(make(30, {}), 100)).toHaveLength(5);
  expect(sitting([...make(30, {}), ...make(3, { step: 1, due: 101, began: 100 })], 100)).toHaveLength(2);
  expect(sitting([...make(30, {}), ...make(3, { step: 1, due: 101, began: 100, at: "b/s/p" })], 100)).toHaveLength(5);
  expect(sitting([...make(30, {}), ...make(30, { step: 2, due: 90 })], 100).map((w) => w.step)).toEqual(Array(10).fill(2));
  expect(sitting([...make(30, {}), ...make(15, { step: 1, due: 101, began: 100 })], 100, true)).toHaveLength(5);
  expect(sitting([...make(3, { def: "" }), ...make(3, { known: true })], 100)).toEqual([]);
  expect(today(new Date(2026, 0, 2, 3).getTime())).toBe(today(new Date(2026, 0, 1, 12).getTime()));
});

test("finds a word in its sentence, in another form too", () => {
  expect(around("The fallacies multiply.", "fallacy")?.[1]).toBe("fallacies");
  expect(around("They ran home.", "ran", "run")).toEqual(["They ", "ran", " home."]);
  expect(around("A rant.", "ran")).not.toBeNull();
  expect(around("Nothing here.", "obdurate")).toBeNull();
});

test("reads Anki's plain text and CSV", () => {
  const anki = read('#separator:tab\n#html:true\n#guid column:1\n#tags column:5\nab1\t<b>obdurate</b>\t"stubborn;&nbsp;""hard"""\tHe was obdurate about<br>the matter.\tkindle\nab2\tlaconic\tof few words\tA laconic man said very little.\t\n');
  expect(anki.guess).toEqual({ word: 1, def: 2, sentence: 3 });
  expect(anki.rows[0]!.slice(1, 4)).toEqual(["obdurate", 'stubborn; "hard"', "He was obdurate about\nthe matter."]);
  expect(anki.names[4]).toBe("tags");
  const csv = read('Word,Context,Definition\r\nterse,"A terse, dry reply.",brief\r\n');
  expect(csv.guess).toEqual({ word: 0, sentence: 1, def: 2 });
  expect(csv.rows).toEqual([["terse", "A terse, dry reply.", "brief"]]);
  expect(read("terse\nwan\n")).toMatchObject({ guess: { word: 0 }, rows: [["terse"], ["wan"]] });
});

test("saves, imports and deletes words", async () => {
  const put = (path: string, body: unknown) => fetch(base + path, { method: "PUT", body: JSON.stringify(body) });
  const w = { ...blank("terse", 100), def: "brief" };
  expect((await put(`/${w.id}`, w)).status).toBe(200);
  expect((await put(`/${w.id}`, { ...w, step: -1 })).status).toBe(400);
  expect((await put("/other", w)).status).toBe(400);
  expect((await put("", [{ ...blank("qqzzx") }])).status).toBe(200);
  const all = await (await fetch(base)).json() as Word[];
  expect(all.map((x) => x.word).sort()).toEqual(["qqzzx", "terse"]);
  await fetch(`${base}/${w.id}`, { method: "DELETE" });
  expect(await (await fetch(base)).json()).toHaveLength(1);
});
