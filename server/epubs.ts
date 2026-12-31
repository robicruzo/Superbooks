/** EPUBs on their way to the shelf. Each is turned into a book in imports/<id>/, where it can be read and corrected, and only then moved to books/.
 *
 *  imports/<id>/book.epub    a copy of what was chosen, gone once the book is added
 *               state.json   what's needed to go on after a restart
 *               given.json   what Calibre calls it, with its cover in cover.jpg
 *               rows.jsonl   what each paragraph is likely to be. Asked for once
 *               book/        the book, as it would be on the shelf, with source.json: where each block came from
 *
 *  The work is done by importer/epub.py and a classifier in models/<name>/, in processes that end with it. */
import { existsSync, mkdirSync, readdirSync, readFileSync, renameSync, rmSync, statSync, utimesSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { basename, dirname, join, relative } from "node:path";
import { COLORS, DESIGNS } from "./covers";
import type { Book, Imported, Kind } from "./types";

export const KINDS: Kind[] = ["body", "heading", "subheading", "quote", "verse", "attribution", "list", "caption", "note", "reference"];
const CONVERTER = join(import.meta.dir, "..", "importer", "epub.py"), COVERS = join(import.meta.dir, "..", "importer", "covers.py");
const LARGEST = 500 * 2 ** 20;
/** One whole import may take this long, and one that's left alone is kept this long. */
const LIMIT = 4 * 60_000, KEPT = 7 * 24 * 3600_000;

type Place = [spine: number, path: string];
interface Fix { at: Place[]; kind: Kind }
type Span = [from: number, to: number];
/** A section that was removed, or some that were joined: where that begins and ends among the pieces of the EPUB, and how many of those there were. */
type Cut = { cut: Span; of: number } | { join: Span; of: number };
const isCut = (s: Fix | Cut): s is Cut => "of" in s;
interface Source {
  blocks: Record<string, { at: Place[]; kind: Kind; was: Kind; said: string | null; sig: string }>;
  text: { same: boolean; missing: number; added: number }; pictures: { name: string; alt: string }[]; look: [string, string][]; language: string;
  /** Where each section begins and ends. */
  parts: Record<string, [number, number]>; items: number;
  /** Files of the EPUB that weren't there or couldn't be read, and pictures that stood among the words of a paragraph. */
  unread?: number; moved?: number;
  /** "own", or the design and color it was given. */
  cover: string;
}
interface Kept { name: string; sha: string; model: string | null; plain: boolean; steps: (Fix | Cut)[][]; /** When each step was taken. */ times: number[]; /** The book in Calibre it came from. */ calibre?: string }
/** An EPUB on this computer, and what's known of it already. */
export interface Given { file: string; title: string; author: string; cover: string | null; calibre: string }
interface Import extends Kept { id: string; state: "working" | "ready" | "failed"; problem?: string; job: Promise<void>; stop: AbortController }
/** A classifier that was copied here: predict.py and what it needs. */
interface Model { name: string; dir: string; weights: string; sha: string }
class Problem extends Error {}

const sha = (bytes: Uint8Array | ArrayBuffer) => new Bun.CryptoHasher("sha256").update(bytes).digest("hex");
const read = <T>(file: string): T | null => { try { return JSON.parse(readFileSync(file, "utf8")) as T; } catch { return null; } };
/** Written beside it first, so that it's never half there. */
function write(file: string, what: unknown) { mkdirSync(dirname(file), { recursive: true }); writeFileSync(`${file}.part`, typeof what === "string" ? what : JSON.stringify(what)); renameSync(`${file}.part`, file); }
const slug = (s: string) => s.normalize("NFKD").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
/** The address of a block, or of the section whose title it is. */
const holder = (block: string) => (block.split(".").length > 2 ? `${block.slice(0, block.lastIndexOf("."))}/${block}` : block);

export class Epubs {
  private all = new Map<string, Import>();
  private line: Promise<unknown> = Promise.resolve();      // one conversion at a time
  private pythons: { reads?: string; counts?: string } = {};
  private sources = new Map<string, { at: number; source: Source }>();

  /** "taken" has names that a new book can't have, though they aren't on the shelf. */
  constructor(private home: string, private taken: () => Set<string> = () => new Set(), private limit = LIMIT) {
    // What a restart left: a finished one can be gone on with, a saved one gets its log, and the rest goes.
    for (const id of existsSync(this.root) ? readdirSync(this.root) : []) {
      if (!/^import-[\w-]+$/.test(id)) continue;
      const dir = join(this.root, id), kept = read<Kept>(join(dir, "state.json"));
      if (existsSync(join(dir, "book", "book.json")) && existsSync(join(dir, "book", "source.json")) && existsSync(join(dir, "book.epub")) && kept && !this.old(id)) this.all.set(id, { ...kept, id, state: "ready", job: Promise.resolve(), stop: new AbortController() });
      else this.clean(id);
    }
  }

  private get root() { return join(this.home, "imports"); }
  private dir = (id: string) => join(this.root, id);
  file = (id: string) => join(this.dir(id), "book", "book.json");
  fig = (id: string, name: string) => join(this.dir(id), "book", "fig", name);
  /** Whether it was left alone for too long. */
  private old = (id: string) => Date.now() - statSync(join(this.dir(id), "state.json")).mtimeMs > KEPT;
  /** All of them, the ones that failed until that's been told. */
  list() {
    for (const { id, state } of [...this.all.values()]) if (state === "ready" && this.old(id)) this.drop(id);
    return [...this.all.values()].map(({ id, name, state }) => ({ id, name, state }));
  }
  /** Which version of a preview this is. Taking a change back leads to the one from before. */
  private version = ({ steps, times }: Import) => `${steps.length}.${times.at(-1) ?? 0}`;
  /** The ones that can be opened. */
  has = (id: string) => this.all.get(id)?.state === "ready";

  /** Takes in a file, sent here or already on this computer, and starts on it. */
  async begin(from: Request | Given, name: string): Promise<string> {
    const id = `import-${crypto.randomUUID().slice(0, 13)}`, epub = join(this.dir(id), "book.epub");
    const given = from instanceof Request ? null : from;
    if ((from instanceof Request ? Number(from.headers.get("content-length")) : statSync(from.file).size) > LARGEST) throw new Problem("size");
    mkdirSync(this.dir(id), { recursive: true });
    try {
      await (from instanceof Request ? Bun.write(epub, new Response(from.body)) : Bun.write(epub, Bun.file(from.file)));
      if (given) {
        const cover = !!given.cover && statSync(given.cover).size < 50 * 2 ** 20;
        if (cover) await Bun.write(join(this.dir(id), "cover.jpg"), Bun.file(given.cover!));
        write(join(this.dir(id), "given.json"), { title: given.title.slice(0, 300), author: given.author.slice(0, 300), cover: cover ? join(this.dir(id), "cover.jpg") : null });
      }
    } catch (e) { this.clean(id); throw e; }
    const it: Import = { id, name, sha: "", model: null, plain: false, steps: [], times: [], calibre: given?.calibre, state: "working", job: Promise.resolve(), stop: new AbortController() };
    this.all.set(id, it);
    it.job = this.next(it, async () => {
      it.sha = sha(await Bun.file(epub).arrayBuffer());
      await this.convert(it, true);
    });
    return id;
  }

  /** Waits for the one before. What goes wrong is told to whoever asks. */
  private next(it: Import, work: () => Promise<void>): Promise<void> {
    const now = this.line.then(async () => {
      if (it.stop.signal.aborted) return;
      try { await work(); if (!it.stop.signal.aborted) it.state = "ready"; }
      catch (e) {
        if (!(e instanceof Problem) && !it.stop.signal.aborted) console.error("Import:", e);
        it.state = "failed"; it.problem = e instanceof Problem ? e.message : "broken";
      }
      if (it.state !== "ready") this.clean(it.id);
    });
    this.line = now.catch(() => { /* it has told */ });
    return now;
  }

  /** Runs one program to its end, or ends it and what it started. */
  private async run(it: Import, cmd: string[], more: { cwd?: string; env?: Record<string, string>; to?: string; until?: number } = {}): Promise<string> {
    const p = Bun.spawn(cmd, {
      cwd: more.cwd ?? this.dir(it.id), detached: true, stdin: "ignore", stderr: "pipe", stdout: more.to ? Bun.file(more.to) : "pipe",
      env: { PATH: process.env.PATH ?? "", HOME: homedir(), PYTHONDONTWRITEBYTECODE: "1", PYTHONIOENCODING: "utf-8", ...more.env },
    });
    let late = false;
    const end = () => { try { process.kill(-p.pid, "SIGKILL"); } catch { /* it has ended */ } };
    const timer = setTimeout(() => { late = true; end(); }, Math.max(0, (more.until ?? Date.now() + this.limit) - Date.now()));
    it.stop.signal.addEventListener("abort", end);
    try {
      const [said, errors, code] = await Promise.all([more.to ? "" : new Response(p.stdout as ReadableStream).text(), new Response(p.stderr).text(), p.exited]);
      if (it.stop.signal.aborted) throw new Problem("stopped");
      if (late) throw new Problem("size");
      if (code !== 0) throw new Error(`${basename(cmd.at(-1)!)}: ${errors.slice(-600)}`);
      return said;
    } finally { clearTimeout(timer); it.stop.signal.removeEventListener("abort", end); }
  }

  /** The Pythons on this computer: one that can read an EPUB, and one that can do the sums. They needn't be the same. */
  private async python(what: "reads" | "counts"): Promise<string | undefined> {
    if (this.pythons[what] && existsSync(this.pythons[what]!)) return this.pythons[what];
    const said = read<{ reads?: string; counts?: string }>(join(this.home, "import.json"))?.[what];
    const dirs = [...new Set([...(process.env.PATH ?? "").split(":"), "/opt/homebrew/bin", "/usr/local/bin", join(homedir(), ".local/bin"), "/usr/bin"])].filter(Boolean);
    const names = ["python3", "python3.15", "python3.14", "python3.13", "python3.12", "python3.11"];
    for (const at of said ? [said] : dirs.flatMap((d) => names.map((n) => join(d, n)))) {
      if (!existsSync(at)) continue;
      const p = Bun.spawn([at, ...(what === "reads" ? ["-I"] : []), "-c", what === "reads" ? "import lxml.etree, PIL.Image" : "import numpy"], { stdin: "ignore", stdout: "ignore", stderr: "ignore", timeout: 20_000 });
      if (await p.exited === 0) return (this.pythons[what] = at);
    }
    return undefined;
  }

  /** The classifier added last. Without one, the EPUB's own markup has to do. */
  model(): Model | null {
    const dir = join(this.home, "models"), all = (existsSync(dir) ? readdirSync(dir) : []).flatMap((name) => {
      const m = read<{ weights: string; sha: string; added: number }>(join(dir, name, "about.json"));
      return m && existsSync(join(dir, name, "predict.py")) ? [{ name, dir: join(dir, name), weights: m.weights, sha: m.sha, added: m.added }] : [];
    });
    return all.sort((a, b) => b.added - a.added)[0] ?? null;
  }

  private async convert(it: Import, first = false) {
    const dir = this.dir(it.id), epub = join(dir, "book.epub"), rows = join(dir, "rows.jsonl"), given = join(dir, "given.json"), next = join(dir, "next");
    const reads = await this.python("reads");
    if (!reads) throw new Problem("python");
    // All of it together has this long. The classifier has to leave some for the rest, which can do without it.
    const until = Date.now() + this.limit;
    const python = async (...args: string[]) => { const { problem } = JSON.parse(await this.run(it, [reads, "-I", CONVERTER, ...args], { until })) as { problem?: string }; if (problem) throw new Problem(problem); };
    if (first) {
      await python("check", epub);
      const model = this.model(), counts = model && await this.python("counts");
      it.plain = true;
      if (model && counts) try {
        await this.run(it, [counts, join(model.dir, "predict.py"), epub, "--rows"], { cwd: model.dir, env: { LXML_PYTHON: reads }, to: rows, until: until - this.limit / 4 });
        it.model = model.name; it.plain = false;
      } catch (e) {
        if (it.stop.signal.aborted) throw e;
        console.error("Import: reading this one by its markup alone.", e instanceof Error ? e.message : e);
        rmSync(rows, { force: true });
      }
    }
    writeFileSync(join(dir, "fixes.json"), JSON.stringify(it.steps.flat().flatMap((f): object[] => (isCut(f) ? [f] : f.at.map(([spine, path]) => ({ spine, path, kind: f.kind }))))));
    rmSync(next, { recursive: true, force: true });
    await python("make", epub, next, existsSync(rows) ? rows : "/dev/null", join(dir, "fixes.json"), ...existsSync(given) ? [given] : []);
    rmSync(join(dir, "book"), { recursive: true, force: true });
    renameSync(next, join(dir, "book"));
    this.keep(it);
  }
  private keep(it: Import) { const { name, sha, model, plain, steps, times, calibre } = it; write(join(this.dir(it.id), "state.json"), { name, sha, model, plain, steps, times, calibre } satisfies Kept); }

  private source(id: string): Source {
    const file = join(this.dir(id), "book", "source.json"), at = statSync(file).mtimeMs, hit = this.sources.get(id);
    if (hit?.at === at) return hit.source;
    const source = read<Source>(file)!;
    this.sources.clear(); this.sources.set(id, { at, source });
    return source;
  }

  /** How it's going. Waits a while for it to be done. */
  async info(id: string, twin: (b: Book, sha: string) => Promise<Imported["twin"]>, wait = 20_000): Promise<Imported | null> {
    const it = this.all.get(id);
    if (!it) return null;
    await Promise.race([it.job, new Promise((r) => setTimeout(r, wait))]);
    if (it.state !== "ready") {
      if (it.state === "failed") this.all.delete(id);
      return { id, name: it.name, state: it.state, problem: it.problem };
    }
    const b = await Bun.file(this.file(id)).json() as Book, s = this.source(id), today = new Date();
    try { utimesSync(join(this.dir(id), "state.json"), today, today); } catch { /* it has just gone */ }      // it isn't left alone
    return { id, name: it.name, state: "ready", title: b.title === "Untitled" ? it.name.replace(/\.epub$/i, "") : b.title, author: b.author, start: b.start, look: s.look, text: s.text, lost: s.pictures.length, unread: s.unread ?? 0, moved: s.moved ?? 0, seen: this.version(it), plain: it.plain, titles: Object.keys(s.blocks).filter((k) => holder(k) === k), steps: it.steps.length, cover: s.cover, calibre: !!it.calibre, twin: await twin(b, it.sha) };
  }

  /** What a block is taken for, and the others that look like it in the EPUB. */
  async block(id: string, block: string) {
    const { blocks } = this.source(id), b = blocks[block];
    if (!b) return null;
    const like = Object.entries(blocks).filter(([k, x]) => k !== block && x.sig === b.sig && x.kind === b.kind && b.sig);
    // The book's ordinary paragraphs aren't a kind to change all at once.
    const others = like.length > Object.keys(blocks).length / 3 ? [] : like.map(([k]) => k), text = new Map<string, string>();
    if (others.length) {
      const wanted = new Set(others);
      for (const c of (await Bun.file(this.file(id)).json() as Book).chapters) for (const s of c.sections) { if (wanted.has(s.id)) text.set(s.id, s.title); for (const x of s.blocks) if (wanted.has(x.id) && "r" in x) text.set(x.id, x.r.map(([t]) => t).join("").slice(0, 160)); }
    }
    return { kind: b.kind, others: others.map((k) => ({ at: holder(k), text: text.get(k) ?? "" })) };
  }

  /** Changes what a block is, with the ones like it, or removes or joins sections, or takes back the last change. Says where that block is now,
   *  or for sections the one to go on from. */
  async correct(id: string, change: { block: string; kind: Kind; all: boolean } | { what: "cut" | "join"; sections: string[] } | "undo", seen?: string): Promise<{ at: string | null; sections?: boolean } | "changed" | null> {
    const it = this.all.get(id);
    if (!it || it.state !== "ready") return null;
    const all = "kind" in Object(change) && (change as { all: boolean }).all ? (await this.block(id, (change as { block: string }).block))?.others ?? [] : [];
    if (seen !== undefined && seen !== this.version(it)) return "changed";
    let moved: Place | undefined, from: number | undefined;
    const before = [...it.steps], times = [...it.times];
    if (change === "undo") {
      const last = it.steps.at(-1)?.[0];
      if (!last) return null;
      if (isCut(last)) from = ("cut" in last ? last.cut : last.join)[0]; else moved = last.at[0];
      it.steps = it.steps.slice(0, -1); it.times = it.times.slice(0, -1);
    } else if ("what" in change) {
      const { parts, items } = this.source(id), cut = [...new Set(change.sections)];
      if (!cut.length || !cut.every((s) => Object.hasOwn(parts, s))) return null;
      from = Math.min(...cut.map((s) => parts[s]![0]));
      const to = Math.max(...cut.map((s) => parts[s]![1])), start = from;
      if (change.what === "join") {
        // They have to follow each other, so that the text stays in its order.
        if (cut.length < 2 || Object.entries(parts).some(([s, [at]]) => at >= start && at < to && !cut.includes(s))) return null;
        it.steps = [...it.steps, [{ join: [from, to], of: items }]];
      } else {
        // Something has to be left.
        if (cut.length >= Object.keys(parts).length) return null;
        it.steps = [...it.steps, cut.map((s) => ({ cut: parts[s]!, of: items }))];
      }
      it.times = [...it.times, Date.now()];
    } else {
      const { blocks } = this.source(id), b = blocks[change.block];
      if (!b) return null;
      moved = b.at[0]!;
      it.steps = [...it.steps, [b, ...all.map((o) => blocks[o.at.split("/").at(-1)!]!)].map((x) => ({ at: x.at, kind: change.kind }))]; it.times = [...it.times, Date.now()];
    }
    // The book from before stays until there's another, so a change that can't be made changes nothing.
    const now = this.line.then(() => (it.stop.signal.aborted ? undefined : this.convert(it)));
    this.line = now.catch(() => { /* told below */ });
    try { await now; } catch (e) { it.steps = before; it.times = times; throw e; }
    if (!this.has(id)) return null;
    if (from !== undefined) {
      const parts = Object.entries(this.source(id).parts).sort(([, a], [, b]) => a[0] - b[0]);
      return { at: (parts.find(([, [, end]]) => end > from!) ?? parts.at(-1))?.[0] ?? null, sections: true };
    }
    const found = Object.entries(this.source(id).blocks).find(([, b]) => b.at.some(([s, p]) => s === moved![0] && p === moved![1]))?.[0];
    return { at: found ? holder(found) : null };
  }

  /** Whether a cover can be drawn in this way. */
  static look = (s: unknown): s is string => typeof s === "string" && DESIGNS.some((d) => COLORS.some((c) => s === `${d}-${c}`));
  /** Draws a cover. The same words and look give the same one. */
  async draw(look: string, title: string, author: string, width = 800): Promise<ArrayBuffer> {
    const reads = await this.python("reads"), plain = (s: string) => s.replaceAll("\0", "");
    if (!reads) throw new Problem("python");
    const p = Bun.spawn([reads, "-I", COVERS, look, `${width}`, plain(title), plain(author)], { stdin: "ignore", stderr: "pipe", timeout: 20_000, env: { PATH: process.env.PATH ?? "", HOME: homedir(), PYTHONDONTWRITEBYTECODE: "1", PYTHONUTF8: "1" } });
    const [png, errors, code] = await Promise.all([new Response(p.stdout).arrayBuffer(), new Response(p.stderr).text(), p.exited]);
    if (code !== 0) throw new Error(`covers.py: ${errors.slice(-600)}`);
    return png;
  }

  /** Puts it on the shelf under a name of its own. It's there whole or not at all. */
  async add(id: string, as: { title: string; author: string; folder: string; cover: string }, seen?: string): Promise<{ id: string } | "changed" | null> {
    const it = this.all.get(id);
    if (!it || it.state !== "ready") return null;
    await this.line;
    if (!this.has(id)) return null;
    if (seen !== undefined && seen !== this.version(it)) return "changed";
    const now = this.version(it);
    const dir = this.dir(id), shelf = join(this.home, "books"), log = await this.log(it).catch((e) => { console.error("Import:", e); return null; });
    if (!this.has(id)) return null;
    const last = as.author.split(/, | and /)[0]!.trim().split(" ").at(-1) ?? "";
    const base = [slug(last), slug(as.title.split(":")[0]!)].filter(Boolean).join("-").slice(0, 60).replace(/-$/, "") || `book-${it.sha.slice(0, 8)}`;
    const free = /^(import|article)-/.test(base) ? `book-${base}` : base;
    const taken = this.taken();
    let to = free;
    for (let n = 2; taken.has(to) || existsSync(join(shelf, to)); n++) to = `${free}-${n}`;
    const book = read<Book>(this.file(id))!;
    // Everything that can fail comes before the one step that puts it there.
    const cover = this.fig(id, "cover.png"), was = readFileSync(cover);
    if (as.cover !== "own") {
      const png = await this.draw(as.cover, as.title, as.author);
      if (!this.has(id)) return null;
      if (now !== this.version(it)) return "changed";
      writeFileSync(cover, new Uint8Array(png));
    }
    if (log) write(join(dir, "log.json"), { ...log, book: to, title: as.title });
    write(this.file(id), { ...book, id: to, title: as.title, author: as.author, folder: as.folder || null, epub: it.sha, calibre: it.calibre } satisfies Book);
    mkdirSync(shelf, { recursive: true });
    renameSync(join(dir, "book", "source.json"), join(dir, "source.json"));
    try { renameSync(join(dir, "book"), join(shelf, to)); }
    catch (e) { renameSync(join(dir, "source.json"), join(dir, "book", "source.json")); rmSync(join(dir, "log.json"), { force: true }); write(this.file(id), book); writeFileSync(cover, was); throw e; }
    this.all.delete(id); this.sources.delete(id);
    this.clean(id);
    return { id: to };
  }

  /** What was corrected, with what the classifier had to go by. Kept apart from it, for whoever wants to learn from it later. */
  private async log(it: Import) {
    const last = new Map<string, { place: Place; kind: Kind; when: number }>();
    it.steps.forEach((step, n) => { for (const f of step) if (!isCut(f)) for (const place of f.at) last.set(place.join(" "), { place, kind: f.kind, when: it.times[n]! }); });
    if (!last.size) return null;
    const { blocks } = this.source(it.id), was = new Map(Object.values(blocks).flatMap((b) => b.at.map((p) => [p.join(" "), b] as const)));
    const changed = [...last].filter(([k, f]) => was.get(k)?.was !== f.kind);
    if (!changed.length) return null;
    const model = it.model ? this.model() : null, same = model?.name === it.model ? model : null, reads = await this.python("reads"), measured = new Map<string, number[]>();
    let names: string[] = [];
    if (same && reads) {
      const out = join(this.dir(it.id), "features.jsonl");
      await this.run(it, [reads, join(same.dir, "emit.py"), join(this.dir(it.id), "book.epub")], { cwd: same.dir, to: out });
      names = read<{ features: string[] }>(join(same.dir, "datasets", "fields.json"))?.features ?? [];
      const wanted = new Set(changed.map(([k]) => k)), text = new TextDecoder();
      let rest = "";
      const take = (l: string) => { if (!l) return; const row = JSON.parse(l) as [number, number, string, unknown, unknown, number[]]; if (wanted.has(`${row[0]} ${row[2]}`)) measured.set(`${row[0]} ${row[2]}`, row[5]); };
      for await (const part of Bun.file(out).stream()) { const lines = (rest + text.decode(part, { stream: true })).split("\n"); rest = lines.pop()!; lines.forEach(take); }
      take(rest);
    }
    return {
      version: 1, epub: it.sha, model: same && { name: same.name, weights: same.sha }, features: names,
      corrections: changed.map(([k, { place: [spine, element], kind, when }]) => ({ spine, element, predicted: was.get(k)?.said ?? null, shown: was.get(k)?.was ?? null, corrected: kind, features: measured.get(k) ?? null, at: new Date(when).toISOString() })),
    };
  }

  /** Lets go of one that isn't wanted, whatever it's doing. */
  drop(id: string) {
    const it = this.all.get(id);
    if (!it) return;
    it.stop.abort(); this.all.delete(id); this.sources.delete(id); this.clean(id);
  }
  /** Removes what an import left behind. If its book is on the shelf, its log goes where logs are kept. */
  private clean(id: string) {
    const log = read<{ book: string }>(join(this.dir(id), "log.json"));
    if (log && !existsSync(join(this.dir(id), "book")) && existsSync(join(this.home, "books", log.book))) write(join(this.home, "corrections", `${log.book}.json`), log);
    rmSync(this.dir(id), { recursive: true, force: true });
  }
  stop() { for (const it of this.all.values()) if (it.state === "working") it.stop.abort(); }
}

export const problemOf = (e: unknown) => (e instanceof Problem ? e.message : "broken");

/** Copies a classifier here, so that the folder it was made in can change. Only what it takes to use it. */
export async function addModel(from: string, home: string): Promise<string> {
  const own = read<{ files: string[]; weights: string }>(join(from, "superbooks.json"));
  const weights = own?.weights ?? "models/500k-701/all.bin";
  const files = own?.files ?? ["predict.py", "emit.py", "extract.py", "structure.py", "manifest.json", "datasets/fields.json", weights, weights.replace(/\.bin$/, ".json")];
  for (const f of files) if (relative(from, join(from, f)).startsWith("..") || !existsSync(join(from, f))) throw new Error(`There’s no ${f} in ${from}.`);
  const name = basename(from).replace(/[^\w-]+/g, "-"), dir = join(home, "models"), part = join(dir, `.${name}.${process.pid}`);
  try {
    for (const f of files) { mkdirSync(dirname(join(part, f)), { recursive: true }); await Bun.write(join(part, f), Bun.file(join(from, f))); }
    write(join(part, "about.json"), { weights, sha: sha(await Bun.file(join(part, weights)).arrayBuffer()), added: Date.now() });
    let to = name;
    for (let n = 2; existsSync(join(dir, to)); n++) to = `${name}-${n}`;
    renameSync(part, join(dir, to));
    return to;
  } finally { rmSync(part, { recursive: true, force: true }); }
}
