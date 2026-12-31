/** PowerPoint decks on their way into a course. Each waits in imports/slides-<id>/ until it's looked over, and then becomes a chapter of the course's slides.
 *
 *  imports/slides-<id>/state.json   its name, and which file it was
 *                      deck.json    what's on each slide, and fig/ with the pictures there
 *                      pages/       a picture of each slide, out of a PDF of the deck
 *
 *  The work is done by importer/slides.py. */
import { existsSync, mkdirSync, readdirSync, readFileSync, rmSync, statSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { Problem, Pythons, run } from "./python";
import type { Block, Book, Deck, SlideCourse } from "./types";

const IMPORTER = join(import.meta.dir, "..", "importer", "slides.py");
const LARGEST = 500 * 2 ** 20, PICTURE = 20 * 2 ** 20, LIMIT = 4 * 60_000, KEPT = 7 * 24 * 3600_000;
const TERM = /^(Spring|Summer|Fall) (20\d\d)$/;

interface Read { slides: (Deck["slides"][number] & { blocks: Block[] })[] }
/** Which decks go where: into the course's slides, each as a new chapter or in place of one. */
export interface Order { code: string; term: string; decks: { id: string; name: string; chapter: string | null; keep: number[] }[] }
export const validOrder = (o: any): o is Order => o && typeof o.code === "string" && !!o.code.trim() && o.code.length <= 40 && TERM.test(o.term) && Array.isArray(o.decks) && o.decks.length > 0 && o.decks.length <= 100
  && o.decks.every((d: any) => typeof d?.id === "string" && typeof d.name === "string" && !!d.name.trim() && d.name.length <= 200 && (d.chapter === null || typeof d.chapter === "string") && Array.isArray(d.keep) && d.keep.length > 0 && d.keep.every(Number.isInteger))
  && new Set(o.decks.map((d: any) => d.id)).size === o.decks.length && new Set(o.decks.map((d: any) => d.chapter).filter(Boolean)).size === o.decks.filter((d: any) => d.chapter).length;

const read = <T>(file: string): T => JSON.parse(readFileSync(file, "utf8")) as T;

/** The section each paragraph is in, with the ones inside boxes. */
export function places(book: Book): Map<string, string> {
  const at = new Map<string, string>();
  const put = (section: string, blocks: Block[]) => { for (const b of blocks) { at.set(b.id, section); if (b.t === "box") put(section, b.blocks); } };
  for (const c of book.chapters) for (const s of c.sections) put(s.id, s.blocks);
  return at;
}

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

  /** The slides that a course already has. */
  static course(b: Pick<Book, "id" | "course" | "slides"> & { chapters: (Pick<Book["chapters"][number], "id" | "title" | "deck">)[] }): SlideCourse {
    return { ...b.course!, ...(b.slides ? { book: b.id, chapters: b.chapters.flatMap(({ id, title, deck }) => (deck ? [{ id, title, ...deck }] : [])) } : { chapters: [] }) };
  }

  /** Puts decks in the course's book, which is made if there's none. "moved" is told of the new book before anything else is asked of it. */
  add(order: Order, book: string, file: string, moved: (book: Book) => void): Promise<void> {
    return this.next(async () => {
      const fresh = !existsSync(join(file, "book.json")), said = join(this.root, `.order-${crypto.randomUUID().slice(0, 8)}.json`);
      const code = order.code.trim();
      if (order.decks.some((d) => !this.has(d.id))) throw new Problem("gone");
      try {
        writeFileSync(said, JSON.stringify({
          home: file, facts: { id: book, title: `${code} Lecture slides`, author: "", edition: "", course: { code, term: order.term } },
          decks: order.decks.map((d) => {
            const { name, sha, slides } = this.deck(d.id);
            return { dir: this.dir(d.id), name: d.name.trim(), chapter: d.chapter, keep: d.keep, sha, file: name, pages: Object.fromEntries(slides.filter((s) => s.page).map((s) => [s.n, `${s.n}.png`])) };
          }),
        }));
        mkdirSync(file, { recursive: true });
        await this.python(this.stopped.signal, this.root, "add", said);
        moved(read<Book>(join(file, "book.json")));
        for (const d of order.decks) this.drop(d.id);
      } catch (e) { if (fresh && !existsSync(join(file, "book.json"))) rmSync(file, { recursive: true, force: true }); throw e; }
      finally { rmSync(said, { force: true }); }
    });
  }
  stop() { this.stopped.abort(); }
}
