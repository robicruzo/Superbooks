import { afterAll, beforeAll, expect, test } from "bun:test";
import { chmodSync, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { serve } from "../server/index";
import { following, pronounced, script, spoken } from "../server/listen";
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
});

test("words are made fit to be said", () => {
  expect(spoken("See pp. 12–14 and § 3, at https://example.com/a?b now")).toBe("See pages 12–14 and section 3, at now");
  expect(spoken("Şihāb al-Dīn’s ʿulamāʾ")).toBe("Sihab al-Din’s ulama");
  expect(spoken("NATO")).toBe("NATO");
  expect(spoken("an old .22 rifle")).toBe("an old .22 rifle");
  expect(spoken("■ … —")).toBe("");
});

test("names are said as they're written in the list", () => {
  const said: [string, string][] = [["Argobba", "Argo bah"], ["Argobba Gate", "the gate"], ["Dīn", "deen"], ["A+", "$& plus"]];
  expect(pronounced("ARGOBBA, Argobbas and the Argobba gate. Din dined. A+", said)).toBe("Argo bah, Argobbas and the the gate. deen dined. $& plus");
  expect(pronounced("As it was", [])).toBe("As it was");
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
const kept = () => { try { return readdirSync(join(home, "audio", "demo")).length; } catch { return 0; } };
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
  if (q.text.includes("MUTE")) { console.log(JSON.stringify({ id: q.id, error: "nothing to say" })); continue; }
  writeFileSync(q.to, q.voice + ": " + q.text);
  console.log(JSON.stringify({ id: q.id, seconds: 1 }));
}
`);
  chmodSync(join(bin, "python"), 0o755);
  writeFileSync(join(home, "voice", "ready.json"), "{}");
  const r = await get("/api/listen/demo/c1.1/3");
  expect(r.headers.get("content-type")).toBe("audio/mpeg");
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
  expect((await put("/api/voice", { said: [["Argobba", ""]] })).status).toBe(400);
  expect(await (await put("/api/voice", { voice: "bm_fable" })).json()).toMatchObject({ voice: "bm_fable", said: [] });
  expect(await (await put("/api/voice", { said: [["argobba", "Argo bah"]] })).json()).toMatchObject({ voice: "bm_fable", said: [["argobba", "Argo bah"]] });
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
