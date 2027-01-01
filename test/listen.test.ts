import { afterAll, beforeAll, expect, test } from "bun:test";
import { chmodSync, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { serve } from "../server/index";
import { replace, settle } from "../server/voice";
import { following, places, preceding, pronounced, rejoin, script, spoken, timed } from "../server/listen";
import type { Book } from "../server/types";

const p = (id: string, r: unknown[], more = {}) => ({ t: "p", id, page: 1, r, ...more });
const book = {
  id: "demo", title: "Demo", folder: null, author: "A", edition: "", pageOffset: 0, answers: {}, answersIntro: [],
  chapters: [
    { id: "c1", label: "Chapter 1", title: "Émile’s Way", part: null, epigraph: [{ q: [["Know thyself.", ""]], by: [["Anon", ""]] }], sections: [
      { id: "c1.1", title: "Émile’s Way", page: 1, blocks: [
        p("a", [["The Argobba came first.", ""], ["12", "sup"], [" Then others came", ""]]),
        { t: "h2", id: "b", page: 1, r: [["THE LONG ROAD", ""]] },
        p("c", [["A footnote.", ""]], { fn: 1 }),
        p("d", [["x+1", "math:x+1"]]),
        { t: "box", id: "e", page: 1, kind: "exercise", title: "Exercise 1", blocks: [p("f", [["Do it.", ""]])] },
        { t: "box", id: "g", page: 1, kind: "note", title: "Aside", blocks: [p("h", [["In a box.", ""]])] },
        p("i", [["ሰላም", ""]]),
      ] },
      { id: "c1.2", title: "Only a picture", page: 2, blocks: [] },
      { id: "c1.3", title: "More", page: 3, blocks: [p("j", [["Say BREAK now. Say MUTE now. The end.", ""]])] },
    ] },
    { id: "in", label: "", title: "Introduction", part: null, epigraph: null, sections: [{ id: "in.1", title: "Introduction", page: 5, extra: 1, blocks: [p("l", [["Welcome.", ""]])] }] },
    { id: "ix", label: "", title: "Index", part: null, epigraph: null, sections: [{ id: "ix.1", title: "Index", page: 9, extra: 1, blocks: [p("k", [["Abbey, 4", ""]])] }] },
  ],
} as unknown as Book;

test("a section is read sentence by sentence, without what can't be said", () => {
  const lines = script(book, "c1.1");
  expect(lines.map((l) => [l.b, l.say])).toEqual([
    ["", "Chapter 1. Emile’s Way."], ["epigraph", "Know thyself."], ["epigraph", "Anon."],
    ["a", "The Argobba came first."], ["a", "Then others came."], ["b", "The Long Road."], ["g:title", "Aside."], ["h", "In a box."],
  ]);
  const text = "The Argobba came first.12 Then others came";
  expect(text.slice(lines[4]!.s, lines[4]!.e)).toBe("Then others came");      // the places are the page's own
  expect(script(book, "c1.2")).toEqual([]);
  expect(script(book, "nowhere")).toEqual([]);
});

test("the next section is one with something to read, and not an index", () => {
  expect(following(book, "c1.1")?.id).toBe("c1.3");
  expect(following(book, "c1.3")?.id).toBe("in.1");
  expect(following(book, "in.1")).toBeUndefined();
  expect([preceding(book, "in.1")?.id, preceding(book, "c1.3")?.id, preceding(book, "c1.1")?.id]).toEqual(["c1.3", "c1.1", undefined]);
  const after = (title: string, chapter = title) => following({ ...book, chapters: [book.chapters[1]!, { ...book.chapters[2]!, title: chapter, sections: [{ ...book.chapters[2]!.sections[0]!, title }] }] }, "in.1")?.title;
  expect(["Translator’s Note", "Introduction: Notes from Underground", "Afterword"].map((t) => after(t))).toEqual(["Translator’s Note", "Introduction: Notes from Underground", "Afterword"]);
  expect(["Translator’s Notes", "Notes to the Introduction", "Preface Bibliography"].map((t) => after(t))).toEqual([undefined, undefined, undefined]);
  expect(after("Notes", "Introduction")).toBeUndefined();
});

test("words are made fit to be said", () => {
  expect(spoken("See pp. 12–14 and § 3, at https://example.com/a?b now")).toBe("See pages 12 to 14 and section 3, at now");
  expect(spoken("Şihāb al-Dīn’s ʿulamāʾ")).toBe("Sihab al-Din’s ulama");
  expect(spoken("NATO")).toBe("NATO");
  expect(spoken("an old .22 rifle")).toBe("an old .22 rifle");
  expect(spoken("■ … —")).toBe("");
});

test("what's written short is said in full", () => {
  for (const [is, said] of [
    ["World War II and World War I", "World War 2 and World War 1"], ["Henry VIII’s debts", "Henry the Eighth’s debts"], ["Haile Selassie I ruled (r. 1930–74)", "Haile Selassie the First ruled (reigned 1930 to 74)"],
    ["CHAPTER IV", "Chapter 4"], ["In the reign of Charles I.", "In the reign of Charles the First."], ["THE REIGN OF LOUIS XIV", "The Reign Of Louis The Fourteenth"], ["II. The War", "2. The War"], ["Vols. II–III, ch. iv", "Volumes 2 to 3, chapter 4"], ["the XIX century", "the Nineteenth century"],
    ["c. 1850, cf. Smith", "about 1850, compare Smith"], ["1914–18, 1904–05, 1939-1945", "1914 to 18, 1904 to 1905, 1939 to 1945"], ["5 km, 1 kg, 40 km/h", "5 kilometres, 1 kilogram, 40 kilometres an hour"], ["p < 0.05", "p less than 0.05"], ["47mm guns, Mark IV, 75n.7", "47 millimetre guns, Mark 4, 75n.7"],
  ]) expect(spoken(is!)).toBe(said!);
  for (const same of ["When I saw them", "William I love very much", "The sociologist William I.", "Clines, Francis X.", "For my part I think so", "Malcolm X and John V. Lindsay", "I. A. Richards", "Vitamin C", "Size XL", "555-1234", "I said no.", "A mix of civil law"]) expect(spoken(same)).toBe(same);
});

test("names are said as they're written in the list", () => {
  const said: [string, string][] = [["Argobba", "Argo bah"], ["Argobba Gate", "the gate"], ["Dīn", "deen"], ["A+", "$& plus"]];
  expect(pronounced("ARGOBBA, Argobbas and the Argobba gate. Din dined. A+", said)).toBe("Argo bah, Argo bahs and the the gate. deen dined. $& plus");
  expect(pronounced("As it was", [])).toBe("As it was");
  expect(pronounced("The US told us. As is, NGOs", [["US", "you ess"], ["A", "ay"], ["NGO", "en gee oh"]])).toBe("The you ess told us. As is, en gee ohs");
});

test("the words that are heard are found on the page", () => {
  const at = (text: string, words: string[]) => places(text, words.map((w, i) => [w, i])).map(([s, i]) => [text.slice(s).match(/^[^\s,.]+/)![0], i]);
  expect(at("As the ʿulamāʾ of Dīn, don’t ask a tale.", ["As", "the", "ulama", "of", "deen", ",", "do", "n’t", "ask", "a", "tale", "."]))
    .toEqual([["As", 0], ["the", 1], ["ʿulamāʾ".slice(1), 2], ["of", 3], ["Dīn", 4], ["don’t", 6], ["n’t", 7], ["ask", 8], ["a", 9], ["tale", 10]]);
  expect(at("Argobba bahar sea", ["Argo", "bah", "bahar", "sea"])).toEqual([["Argobba", 0], ["bahar", 2], ["sea", 3]]);
  // Said in another way than they're written, and words that come more than once.
  expect(at("Mekonnen met Henry VIII at the gate, the old gate.", ["meh", "koh", "nen", "met", "Henry", "the", "8th", "at", "the", "gate", ",", "the", "old", "gate", "."]))
    .toEqual([["Mekonnen", 0], ["met", 3], ["Henry", 4], ["VIII", 5], ["at", 7], ["the", 8], ["gate", 9], ["the", 11], ["old", 12], ["gate", 13]]);
  expect(at("About 45% of them", ["About", "45", "percent", "of", "them"]).map(([w]) => w)).toEqual(["About", "45%", "of", "them"]);
  expect(places("", [["a", 0]])).toEqual([]);
  expect(places("a", [])).toEqual([]);
  expect(places("ሰላም", [["peace", 0]])).toEqual([]);
});

test("after a long pause it goes a few words back, within the sentence", () => {
  const said: [string, number][] = [["One", 0], ["two", 1], [",", 1.5], ["three", 1.8], ["four", 3.4]];
  expect([0.5, 2.5, 3.45, 9].map((t) => rejoin(said, t))).toEqual([0, 1, 1.8, 9]);
  expect(rejoin([], 3)).toBe(3);
});

test("words like \"denied\" are made from the ones the dictionary has", async () => {
  // Stands in for the library's dictionary: it knows two words, and adds an ending as the library does.
  const p = Bun.spawn(["python3", "-I", "-c", `
import importlib.util, sys
s = importlib.util.spec_from_file_location("voice", sys.argv[1]); v = importlib.util.module_from_spec(s); s.loader.exec_module(v)
class L:
    words = {"deny": "dɪnˈI", "die": "dˈI", "deni": "dˈɛniː"}
    def is_known(self, w, tag): return w in self.words
    def lookup(self, w, *a): return self.words[w], 4
    def _ed(self, s): return s + "d"
    def stem_ed(self, w, *a): 
        s = next((s for s in (w[:-1], w[:-2]) if s in self.words), None)
        return (self._ed(self.words[s]), 4) if s else (None, None)
l = L(); v.teach(l)
print([l.stem_ed(w, None, None, None)[0] for w in ("denied", "died", "zied", "defied", "red")])
`, join(import.meta.dir, "..", "importer", "voice.py")], { stdout: "pipe", stderr: "inherit", env: { ...process.env, PYTHONUTF8: "1" } });
  expect((await new Response(p.stdout).text()).trim()).toBe("['dɪnˈId', 'dˈId', None, None, None]");
});

const home = mkdtempSync(join(tmpdir(), "superbooks-")), bin = join(home, "voice", "env", "bin");
let app: ReturnType<typeof serve>, base: string;
const get = (path: string, init?: RequestInit) => fetch(base + path, init);
const put = (path: string, body: unknown) => get(path, { method: "PUT", body: JSON.stringify(body) });
const until = async (yes: () => boolean) => { for (let i = 0; i < 200 && !yes(); i++) await Bun.sleep(10); expect(yes()).toBe(true); };
const kept = () => { try { return readdirSync(join(home, "audio", "demo")).filter((f) => f.endsWith(".mp3")).length; } catch { return 0; } };
const asked = () => { try { return readFileSync(join(home, "asked"), "utf8").trim().split("\n").map((l) => JSON.parse(l)); } catch { return []; } };

beforeAll(() => {
  mkdirSync(join(home, "books", "demo"), { recursive: true });
  writeFileSync(join(home, "books", "demo", "book.json"), JSON.stringify(book));
  app = serve(0, home); base = `http://127.0.0.1:${app.server.port}`;
});
afterAll(async () => { await app.stop(); rmSync(home, { recursive: true }); });

test("without the voice there's nothing to hear", async () => {
  expect(await (await get("/api/voice")).json()).toMatchObject({ on: false, voice: "bf_emma", said: [] });
  expect((await get("/api/listen/demo/c1.1/0")).status).toBe(404);
});

test("makes a sentence, then the ones after it, and keeps them", async () => {
  // Stands in for the voice: it writes down what it's asked, and "speaks" the words as text.
  mkdirSync(bin, { recursive: true });
  writeFileSync(join(bin, "python"), `#!${process.execPath}
import { appendFileSync, writeFileSync } from "node:fs";
console.log(JSON.stringify({ ready: true }));
for await (const line of console) {
  const q = JSON.parse(line);
  appendFileSync(${JSON.stringify(join(home, "asked"))}, line + "\\n");
  if (q.text.includes("BREAK")) { console.error("out of breath"); process.exit(1); }
  if (q.text.includes("SLOW")) await Bun.sleep(150);
  if (q.text.includes("MUTE")) { console.log(JSON.stringify({ id: q.id, error: "nothing to say" })); continue; }
  writeFileSync(q.to, q.voice + ": " + q.text);
  console.log(JSON.stringify({ id: q.id, seconds: 1, words: [["Émile", 0.5]] }));
}
`);
  chmodSync(join(bin, "python"), 0o755);
  writeFileSync(join(home, "voice", "ready.json"), "{}");
  const r = await get("/api/listen/demo/c1.1/3");
  expect(r.headers.get("content-type")).toBe("audio/mpeg");
  expect(JSON.parse(decodeURIComponent(r.headers.get("x-words")!))).toEqual([["Émile", 0.5]]);
  expect(await r.text()).toBe("bf_emma: The Argobba came first.");
  await until(() => asked().some((q) => q.text === "Say BREAK now."));      // as far as the next section, where it stops
  expect(asked().map((q) => q.text)).toEqual(["The Argobba came first.", "Then others came.", "The Long Road.", "Aside.", "In a box.", "More.", "Say BREAK now."]);
  expect(kept()).toBe(6);
  const before = asked().length;
  expect((await get("/api/listen/demo/c1.1/4")).status).toBe(200);
  expect(asked().slice(before).some((q) => q.text === "Then others came.")).toBe(false);
  expect((await get("/api/listen/demo/c1.1/99")).status).toBe(404);
  expect((await get("/api/listen/none/c1.1/0")).status).toBe(404);
});

test("says when the voice stopped, and when a sentence can't be said, and then goes on", async () => {
  const stopped = await get("/api/listen/demo/c1.3/1");
  expect([stopped.status, (await stopped.json() as any).problem]).toEqual([503, "stopped"]);
  const mute = await get("/api/listen/demo/c1.3/2");
  expect([mute.status, (await mute.json() as any).problem]).toEqual([422, "silent"]);
  expect(await (await get("/api/listen/demo/c1.3/3")).text()).toBe("bf_emma: The end.");
});

test("another voice and other sounds make the sentence anew", async () => {
  expect((await put("/api/voice", { voice: "somebody" })).status).toBe(400);
  expect((await put("/api/voice", { say: [["", "Argo bah"]] })).status).toBe(400);
  expect((await put("/api/voice", { said: [["Argobba", "Argo bah"]] })).status).toBe(400);      // a page from before, which would think it was saved
  expect(await (await put("/api/voice", { voice: "bm_fable" })).json()).toMatchObject({ voice: "bm_fable", said: [] });
  expect(await (await put("/api/voice", { say: [["argobba", "Argo bah"]] })).json()).toMatchObject({ voice: "bm_fable", said: [["argobba", "Argo bah"]] });
  expect(await (await get("/api/listen/demo/c1.1/3")).text()).toBe("bm_fable: The Argo bah came first.");
  const n = kept();
  expect(await (await put("/api/voice/try", { text: "Argo bah" })).text()).toBe("bm_fable: Argo bah");
  expect((await put("/api/voice/try", { text: "…" })).status).toBe(422);
  expect((await put("/api/voice/try", { text: "a".repeat(301) })).status).toBe(400);
  expect((await get("/api/voice/sample/..%2F..%2Fready")).status).toBe(404);
  expect(kept()).toBeGreaterThanOrEqual(n);
});

test("what's kept can be measured and cleared", async () => {
  expect((await (await get("/api/voice/kept")).json() as any).bytes).toBeGreaterThan(0);
  expect(await (await get("/api/voice/kept", { method: "DELETE" })).json()).toEqual({ bytes: 0 });
  expect(existsSync(join(home, "audio"))).toBe(false);
  expect(existsSync(join(home, "voice", "ready.json"))).toBe(true);
});

test("two tabs add words without losing each other's", async () => {
  const say = async (...say: [string, string][]) => (await (await put("/api/voice", { say })).json() as any).said;
  await say(["argobba", ""]);
  await Promise.all([say(["Alpha", "Aaaa"]), say(["Beta", "Bee"])]);
  expect(await say(["Gāma", "Gama"])).toHaveLength(3);
  // One that's changed keeps its place, whatever its accents. One without a sound goes.
  const now = await say(["GAMA", "Gamma"], ["alpha", ""]);
  expect(now.find(([n]: string[]) => n === "Beta")).toEqual(["Beta", "Bee"]);
  expect(now.at(-1)).toEqual(["GAMA", "Gamma"]);
  expect(now).toHaveLength(2);
  expect((await put("/api/voice", { say: Array.from({ length: 999 }, (_, i) => [`n${i}`, "x"]) })).status).toBe(400);
  expect((await (await get("/api/voice")).json() as any).said).toEqual(now);
  await say(["Beta", ""], ["Gama", ""]);
});

test("audio that's cleared while it's made is heard, but doesn't come back", async () => {
  const slow = structuredClone(book), dir = join(home, "books", "slow"), audio = () => { try { return readdirSync(join(home, "audio", "slow")).filter((f) => f.endsWith(".mp3")).length; } catch { return 0; } };
  slow.id = "slow";
  slow.chapters = [{ ...slow.chapters[0]!, epigraph: null, sections: [{ id: "c1.1", title: "SLOW one", page: 1, blocks: [p("a", [["SLOW two. SLOW three. SLOW four. SLOW five.", ""]])] as any }] }];
  mkdirSync(dir); writeFileSync(join(dir, "book.json"), JSON.stringify(slow));
  const r = get("/api/listen/slow/c1.1/0");
  await Bun.sleep(60);
  expect(await (await get("/api/voice/kept", { method: "DELETE" })).json()).toEqual({ bytes: 0 });
  expect((await r).status).toBe(200);
  await Bun.sleep(400);
  expect(audio()).toBe(0);
  // One that's being made ahead when the book goes.
  expect((await get("/api/listen/slow/c1.1/0")).status).toBe(200);
  await Bun.sleep(60);
  expect(audio()).toBe(1);
  expect((await get("/api/books/slow", { method: "DELETE" })).status).toBe(200);
  await Bun.sleep(400);
  expect(audio()).toBe(0);
});

test("a sentence that's been jumped away from isn't made, and nothing is once nobody listens", async () => {
  const far = structuredClone(book), dir = join(home, "books", "far"), said = () => asked().map((q) => q.text).filter((t: string) => t.startsWith("SLOW number"));
  far.id = "far";
  far.chapters = [{ ...far.chapters[0]!, epigraph: null, sections: [{ id: "c1.1", title: "Far", page: 1, blocks: [p("a", [[Array.from({ length: 20 }, (_, i) => `SLOW number ${i}.`).join(" "), ""]])] as any }] }];
  mkdirSync(dir); writeFileSync(join(dir, "book.json"), JSON.stringify(far));
  const ask = new AbortController(), first = get("/api/listen/far/c1.1/1");
  await Bun.sleep(40);
  const left = [5, 8, 11].map((n) => get(`/api/listen/far/c1.1/${n}`, { signal: ask.signal }).catch(() => null));
  await Bun.sleep(30);
  ask.abort();
  expect(await (await get("/api/listen/far/c1.1/15")).text()).toContain("SLOW number 14.");
  await Promise.all([first, ...left]);
  expect(said().slice(0, 2)).toEqual(["SLOW number 0.", "SLOW number 14."]);
  expect(await (await get("/api/listen", { method: "DELETE" })).json()).toEqual({ ok: true });
  await Bun.sleep(200);
  const then = said().length;
  await Bun.sleep(350);
  expect(said().length).toBe(then);
  expect(then).toBeLessThan(6);
});

test("a voice that's set up anew takes the place of the old one, or the old one stays", () => {
  const at = mkdtempSync(join(tmpdir(), "superbooks-")), next = join(at, "voice.part"), is = () => readFileSync(join(at, "voice", "ready.json"), "utf8");
  const make = (dir: string, what: string) => { mkdirSync(dir); writeFileSync(join(dir, "ready.json"), what); };
  make(join(at, "voice"), "old"); make(next, "new");
  replace(at, next);
  expect([is(), readdirSync(at)]).toEqual(["new", ["voice"]]);
  expect(() => replace(at, next)).toThrow();      // there's nothing to put there
  expect(is()).toBe("new");
  renameSync(join(at, "voice"), join(at, "voice.was"));      // as if it had stopped in between
  settle(at);
  expect(is()).toBe("new");
  rmSync(at, { recursive: true });
});

test("Superbooks takes its voice along when it's stopped, even one that hangs", async () => {
  const at = mkdtempSync(join(tmpdir(), "superbooks-")), to = join(at, "voice", "env", "bin");
  mkdirSync(to, { recursive: true }); mkdirSync(join(at, "calibre"));
  writeFileSync(join(at, "import.json"), JSON.stringify({ calibre: join(at, "calibre") }));
  writeFileSync(join(at, "voice", "ready.json"), "{}");
  writeFileSync(join(to, "python"), `#!${process.execPath}\nawait Bun.write(${JSON.stringify(join(at, "pid"))}, String(process.pid)); setInterval(() => {}, 1000);\n`);
  chmodSync(join(to, "python"), 0o755);
  const probe = Bun.serve({ port: 0, fetch: () => new Response() }), free = String(probe.port);
  await probe.stop(true);
  const p = Bun.spawn([process.execPath, join(import.meta.dir, "..", "bin", "superbooks.ts"), "--port", free, "--no-open"], { env: { ...process.env, SUPERBOOKS_HOME: at }, stdout: "pipe", stderr: "ignore" });
  // Whatever happens here, neither of the two is left running.
  let voice = 0;
  const runs = () => { try { process.kill(voice, 0); return true; } catch { return false; } };
  try {
    const port = new TextDecoder().decode((await p.stdout.getReader().read()).value).match(/localhost:(\d+)/)![1];
    void fetch(`http://127.0.0.1:${port}/api/voice/try`, { method: "PUT", body: JSON.stringify({ text: "Hello" }) }).catch(() => { /* it's stopped */ });
    await until(() => existsSync(join(at, "pid")) && !!readFileSync(join(at, "pid"), "utf8"));
    voice = Number(readFileSync(join(at, "pid"), "utf8"));
    expect(runs()).toBe(true);
    p.kill("SIGTERM");
    expect(await p.exited).toBe(0);
    await until(() => !runs());
  } finally {
    p.kill("SIGKILL");
    await p.exited;
    voice ||= Number(existsSync(join(at, "pid")) && readFileSync(join(at, "pid"), "utf8"));
    if (voice && runs()) process.kill(voice, "SIGKILL");
    rmSync(at, { recursive: true });
  }
});

test("times that aren't times are left out", () => {
  expect(timed([["Émile", 0.5], ["ran", 1]])).toEqual([["Émile", 0.5], ["ran", 1]]);
  expect(timed([["a", -1], ["b", 1], ["c", 90], ["d", 2], ["e", 1.5], ["f", 3]]).map(([w]) => w).join("")).toBe("bef");
  for (const no of [null, {}, "words", [["a"]], [["a", "1"]], [["a", null]], [["a", NaN]], [[1, 2]], [["a", 1], 5]]) expect(timed(no)).toEqual([]);
});
