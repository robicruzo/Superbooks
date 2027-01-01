/** PowerPoint decks on their way into a course. Each waits in imports/slides-<id>/ until it's looked over, and then has a folder of its own in books/, beside the course's primer.
 *
 *  imports/slides-<id>/state.json   its name, and which file it was
 *                      deck.json    what's on each slide, and fig/ with the pictures there
 *                      pages/       a picture of each slide, out of a PDF of the deck
 *
 *              .adding.json     the decks that are ready and are being put in their places, so that a restart can go on with it
 *
 *  The work is done by importer/slides.py. */
import { existsSync, mkdirSync, readdirSync, readFileSync, renameSync, rmSync, statSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { Problem, Pythons, run } from "./python";
import { every, texts } from "./texts";
import type { Block, Book, Deck, Span } from "./types";

const IMPORTER = join(import.meta.dir, "..", "importer", "slides.py");
const LARGEST = 500 * 2 ** 20, PICTURE = 20 * 2 ** 20, LIMIT = 4 * 60_000, KEPT = 7 * 24 * 3600_000;
const TERM = /^(Spring|Summer|Fall) (20\d\d)$/;

interface Read { slides: (Deck["slides"][number] & { blocks: Block[] })[] }
/** What a deck is called, and the course it's in. */
export interface Place { title: string; code: string; term: string }
const validCourse = (o: any) => typeof o?.code === "string" && !!o.code.trim() && o.code.length <= 40 && typeof o.term === "string" && TERM.test(o.term), validName = (n: unknown) => typeof n === "string" && !!n.trim() && n.length <= 200;
export const validPlace = (o: any): o is Place => validCourse(o) && validName(o.title);
/** The decks that go into a course, each as a new one or in place of one that's there. "was" is which version of that one you were looking at. */
export interface Order { code: string; term: string; decks: { id: string; name: string; replaces: string | null; was?: string; keep: number[] }[] }
export const validOrder = (o: any): o is Order => validCourse(o) && Array.isArray(o.decks) && o.decks.length > 0 && o.decks.length <= 100
  && o.decks.every((d: any) => typeof d?.id === "string" && validName(d.name) && (d.replaces === null || typeof d.replaces === "string" && typeof d.was === "string") && Array.isArray(d.keep) && d.keep.length > 0 && d.keep.every(Number.isInteger))
  && new Set(o.decks.map((d: any) => d.id)).size === o.decks.length && new Set(o.decks.map((d: any) => d.replaces).filter(Boolean)).size === o.decks.filter((d: any) => d.replaces).length;

const read = <T>(file: string): T => JSON.parse(readFileSync(file, "utf8")) as T;

/** What a deck's sections are called, if it's there. */
const topics = (file: string): Record<string, string> => (existsSync(file) ? Object.fromEntries(read<Book>(file).chapters.flatMap((c) => c.sections.map((s) => [s.id, s.title]))) : {});

/** The section each paragraph is in, with the ones inside boxes. */
export function places(book: Book): Map<string, string> {
  const at = new Map<string, string>();
  const put = (section: string, blocks: Block[]) => { for (const b of blocks) { at.set(b.id, section); if (b.t === "box") put(section, b.blocks); } };
  for (const c of book.chapters) for (const s of c.sections) put(s.id, s.blocks);
  return at;
}

/** Finds the section a highlight is in by its words, wherever they are by now. Null if they aren't in the deck anymore. */
export function finds(book: Book): (spans: Span[]) => string | null {
  const at = new Map(book.chapters.flatMap((c) => c.sections.flatMap((s) => texts(s).map(([b, text]) => [b, { section: s.id, text }] as const))));
  return (spans) => spans.map((s) => at.get(s.b)).find((x, i) => x?.text.includes(spans[i]!.q))?.section ?? null;
}
/** Told of a deck that has just come to its place, with what its sections were called before. */
export type Moved = (book: Book, topics: Record<string, string>) => void;

export class Slides {
  private line: Promise<unknown> = Promise.resolve();      // one at a time
  private stopped = new AbortController();
  private pythons: Pythons;

  constructor(private home: string, private limit = LIMIT) { this.pythons = new Pythons(home); this.list(); }

  private get root() { return join(this.home, "imports"); }
  private dir = (id: string) => join(this.root, id);
  has = (id: string) => /^slides-[\w-]+$/.test(id) && existsSync(join(this.dir(id), "state.json"));
  fig = (id: string, name: string) => join(this.dir(id), "fig", name);
  page = (id: string, n: string) => join(this.dir(id), "pages", `${n}.png`);

  /** The ones that wait. What a restart cut short, or was left alone for a week, goes. */
  list(): Deck[] {
    const out: { at: number; deck: Deck }[] = [];
    for (const id of existsSync(this.root) ? readdirSync(this.root) : []) {
      if (!/^slides-[\w-]+$/.test(id) || this.coming.has(id)) continue;
      const state = join(this.dir(id), "state.json");
      try {
        const at = statSync(state).mtimeMs;
        if (Date.now() - at > KEPT) throw new Error("old");
        out.push({ at, deck: this.deck(id) });
      } catch { rmSync(this.dir(id), { recursive: true, force: true }); }
    }
    return out.sort((a, b) => a.at - b.at).map((x) => x.deck);
  }
  private coming = new Set<string>();

  deck(id: string): Deck {
    const { name, sha } = read<{ name: string; sha: string }>(join(this.dir(id), "state.json")), pages = join(this.dir(id), "pages");
    const { slides } = read<Read>(join(this.dir(id), "deck.json")), drawn = new Set(existsSync(pages) ? readdirSync(pages) : []);
    return { id, name, sha, slides: slides.map(({ n, title, text, part, hidden, lacks, key, same, blocks }) => {
      const fig = blocks.find((b) => b.t === "fig");
      return { n, title, text, part, hidden: !!hidden, lacks: !!lacks, key, same, ...(drawn.has(`${n}.png`) ? { page: true as const } : {}), ...(fig?.t === "fig" ? { fig: fig.src } : {}) };
    }) };
  }

  private next<T>(work: () => Promise<T>): Promise<T> {
    const now = this.line.then(work);
    this.line = now.catch(() => { /* whoever asked is told */ });
    return now;
  }
  private async python(signal: AbortSignal, cwd: string, ...args: string[]) {
    const at = await this.pythons.find("reads");
    if (!at) throw new Problem("python");
    const { problem } = JSON.parse(await run([at, "-I", IMPORTER, ...args], { cwd, signal, until: Date.now() + this.limit })) as { problem?: string };
    if (problem) throw new Problem(problem);
  }

  /** Takes in a deck and reads it. If whoever sent it goes away, so does the deck. */
  async begin(req: Request, name: string): Promise<Deck> {
    if (Number(req.headers.get("content-length")) > LARGEST) throw new Problem("size");
    const id = `slides-${crypto.randomUUID().slice(0, 13)}`, dir = this.dir(id), file = join(dir, "deck.pptx");
    this.coming.add(id);
    mkdirSync(dir, { recursive: true });
    try {
      await Bun.write(file, new Response(req.body));
      const sha = new Bun.CryptoHasher("sha256").update(await Bun.file(file).arrayBuffer()).digest("hex");
      await this.next(() => this.python(AbortSignal.any([req.signal, this.stopped.signal]), dir, "read", file, dir));
      rmSync(file);
      writeFileSync(join(dir, "state.json"), JSON.stringify({ name, sha }));
      return this.deck(id);
    } catch (e) { rmSync(dir, { recursive: true, force: true }); throw e; } finally { this.coming.delete(id); }
  }
  drop(id: string) { if (this.has(id)) rmSync(this.dir(id), { recursive: true, force: true }); }

  /** Keeps a picture of a slide. */
  async draw(id: string, n: string, req: Request): Promise<boolean> {
    if (Number(req.headers.get("content-length")) > PICTURE || !this.deck(id).slides.some((s) => String(s.n) === n)) return false;
    const bytes = new Uint8Array(await req.arrayBuffer());
    if (bytes.length > PICTURE || Buffer.from(bytes.subarray(0, 8)).toString("latin1") !== "\x89PNG\r\n\x1a\n" || !this.has(id)) return false;
    mkdirSync(join(this.dir(id), "pages"), { recursive: true });
    await Bun.write(this.page(id, n), bytes);
    return true;
  }

  private get shelf() { return join(this.home, "books"); }
  private get record() { return join(this.root, ".adding.json"); }
  /** Puts each deck in its own folder, and says what those are called. "plan" chooses them when nothing else is being added, so that no two decks get the same one. */
  add(order: Order, plan: () => Promise<{ code: string; term: string; to: string[] }>, moved: Moved): Promise<string[]> {
    return this.next(async () => {
      this.finish(moved);
      const { code, term, to } = await plan(), homes = to.map((id) => join(this.shelf, id)), fresh = homes.filter((h) => !existsSync(join(h, "book.json")));
      if (order.decks.some((d) => !this.has(d.id))) throw new Problem("changed");
      const said = join(this.root, `.order-${crypto.randomUUID().slice(0, 8)}.json`);
      try {
        writeFileSync(said, JSON.stringify({
          course: { code, term },
          decks: order.decks.map((d, i) => {
            const { name, sha, slides } = this.deck(d.id);
            return { id: to[i], home: homes[i], dir: this.dir(d.id), name: d.name.trim(), keep: d.keep, sha, file: name, pages: Object.fromEntries(slides.filter((s) => s.page).map((s) => [s.n, `${s.n}.png`])) };
          }),
        }));
        for (const h of homes) mkdirSync(h, { recursive: true });
        await this.python(this.stopped.signal, this.root, "add", said);
        // From here on they're all added, even if Superbooks stops in between.
        writeFileSync(`${this.record}.new`, JSON.stringify(order.decks.map((d, i) => ({ from: d.id, id: to[i], topics: topics(join(homes[i]!, "book.json")) }))));
        renameSync(`${this.record}.new`, this.record);
      } catch (e) { for (const h of homes) if (fresh.includes(h)) rmSync(h, { recursive: true, force: true }); else rmSync(join(h, "book.json.new"), { force: true }); throw e; }
      finally { rmSync(said, { force: true }); }
      this.finish(moved);
      return to;
    });
  }
  /** Puts the decks that are ready in their places. It can be done again from the start if it's cut off. */
  private finish(moved: Moved) {
    if (!existsSync(this.record)) return;
    for (const { from, id, topics } of read<{ from: string; id: string; topics: Record<string, string> }[]>(this.record)) {
      const home = join(this.shelf, id), file = join(home, "book.json"), fig = join(home, "fig");
      if (existsSync(`${file}.new`)) renameSync(`${file}.new`, file);
      if (existsSync(file)) {
        const book = read<Book>(file), used = new Set(book.chapters.flatMap((c) => c.sections.flatMap((s) => every(s.blocks).flatMap((b) => (b.t === "fig" ? [b.src] : [])))));
        moved(book, topics);
        for (const f of existsSync(fig) ? readdirSync(fig) : []) if (!used.has(f)) rmSync(join(fig, f));
      }
      this.drop(from);
    }
    rmSync(this.record);
  }
  /** Finishes or clears up what was going on when Superbooks last stopped. This has to come before a deck is read. */
  recover(moved: Moved) {
    try { this.finish(moved); } catch (e) { console.error("Slides:", e); return; }
    for (const f of existsSync(this.root) ? readdirSync(this.root) : []) if (/^\.order-|^\.adding\.json\.new$/.test(f)) rmSync(join(this.root, f), { force: true });
    for (const id of existsSync(this.shelf) ? readdirSync(this.shelf) : []) {
      if (!id.startsWith("slides-")) continue;
      const home = join(this.shelf, id), inside = readdirSync(home);
      if (!inside.includes("book.json") && inside.every((f) => f === "fig" || f === "book.json.new")) rmSync(home, { recursive: true }); else rmSync(join(home, "book.json.new"), { force: true });
    }
  }
  /** Does something to a deck while none is being added or moved. */
  alone<T>(what: () => T): Promise<T> { return this.next(async () => what()); }
  /** Gives a deck that's in a course another name, or another course. */
  place(home: string, { title, code, term }: Place): Promise<void> {
    return this.next(async () => {
      const file = join(home, "book.json");
      if (!existsSync(file)) throw new Problem("gone");
      const book = read<Book>(file);
      book.title = book.chapters[0]!.title = title;
      Object.assign(book, { author: code, edition: `${code}, ${term}`, course: { code, term } });
      writeFileSync(`${file}.new`, JSON.stringify(book));
      renameSync(`${file}.new`, file);
    });
  }
  stop() { this.stopped.abort(); }
}
