/** The PDFs of papers, each with the text that was read from it: papers/schotter-2014.pdf and .json. */
import { existsSync, mkdirSync, readdirSync, readFileSync, renameSync, rmSync, statSync, utimesSync } from "node:fs";
import { join } from "node:path";
import { byline, type Pages, type Paper } from "./papers";
import type { Book } from "./types";

const TRASH = ".trash";

export const validPages = (p: any): p is Pages => Array.isArray(p) && p.length > 0 && p.length <= 5000
  && p.every((l) => Array.isArray(l) && l.length <= 5000 && l.every((x) => Array.isArray(x) && x.length === 2 && Number.isFinite(x[0]) && typeof x[1] === "string"));

export class Pdfs {
  constructor(private dir: string) {}
  file = (id: string) => join(this.dir, `${id}.pdf`);
  text = (id: string) => join(this.dir, `${id}.json`);
  /** When it was put here, or 0 without one. */
  at(id: string): number { try { return Math.floor(statSync(this.file(id)).mtimeMs); } catch { return 0; } }

  /** Written in full under a name of its own first, so that two at once can't get in each other's way. */
  private async stage(files: [string, Uint8Array | Blob | string][], then: (parts: string[]) => void) {
    mkdirSync(this.dir, { recursive: true });
    const parts = files.map(([to]) => `${to}.${crypto.randomUUID()}.part`);
    try { for (const [i, [, what]] of files.entries()) await Bun.write(parts[i]!, what as Blob); then(parts); }
    finally { for (const p of parts) rmSync(p, { force: true }); }
  }
  /** One that was already there goes to the trash, once this one is on the disk. False if it's no longer "wanted" by then. */
  async put(id: string, bytes: Uint8Array | Blob, pages?: Pages, wanted = () => true): Promise<boolean> {
    let done = false;
    await this.stage([[this.file(id), bytes], ...(pages ? [[this.text(id), JSON.stringify(pages)] as [string, string]] : [])], ([pdf, text]) => {
      if (!wanted()) return;
      utimesSync(pdf!, new Date(), new Date());      // a copy of a file can come with that file's date
      // Nothing else runs between these.
      this.drop(id);
      try { if (text) renameSync(text, this.text(id)); renameSync(pdf!, this.file(id)); }
      catch (e) { rmSync(this.text(id), { force: true }); this.restore(id); throw e; }
      done = true;
    });
    return done;
  }
  async putText(id: string, pages: Pages) { await this.stage([[this.text(id), JSON.stringify(pages)]], ([text]) => { if (this.at(id)) renameSync(text!, this.text(id)); }); }

  private move(from: string, to: string) {
    for (const end of [".pdf", ".json"]) if (existsSync(from + end)) { mkdirSync(join(to, ".."), { recursive: true }); renameSync(from + end, to + end); }
  }
  private binned = (name: string) => join(this.dir, TRASH, name);
  /** Moves a paper's PDF to the trash: under its own name when another takes its place, or with the key the paper was deleted by. */
  drop(id: string, name = id) {
    // Not to be mixed with what was put in the trash before.
    if (this.at(id)) for (const end of [".pdf", ".json"]) rmSync(this.binned(name) + end, { force: true });
    this.move(join(this.dir, id), this.binned(name));
  }
  restore(id: string, name = id) { if (!this.at(id)) this.move(this.binned(name), join(this.dir, id)); }
  /** Finishes what was going on when Superbooks last stopped: the PDF of a paper that isn't here goes where its deletion looks for it. */
  recover(here: (id: string) => boolean, key: (id: string) => string | undefined) {
    for (const f of existsSync(this.dir) ? readdirSync(this.dir) : []) {
      const id = f.match(/^([a-z0-9-]+)\.(pdf|json)$/)?.[1], name = id && !here(id) && key(id);
      if (name && !existsSync(join(this.dir, TRASH, f.replace(id, name)))) try { this.move(join(this.dir, id), this.binned(name)); } catch (e) { console.error(`Papers: ${f}:`, e); }
    }
  }

  /** The paper in the shape of a book with a section for each page, which is what the search and the notes go by. */
  book(p: Paper): Book | null {
    let pages: Pages;
    try { pages = JSON.parse(readFileSync(this.text(p.id), "utf8")); } catch { return null; }
    return {
      id: `papers/${p.id}`, title: p.title, author: byline(p.authors), edition: "", pageOffset: 0, answers: {}, answersIntro: [], paper: true,
      chapters: [{ id: "p", label: "", title: p.title, part: null, epigraph: null, sections: pages.map((blocks, i) => ({
        id: `p.${i + 1}`, title: `Page ${i + 1}`, page: i + 1, blocks: blocks.map(([y, text]) => ({ t: "p" as const, id: `t${Math.round(y)}`, page: i + 1, r: [[text, ""] as [string, string]] })),
      })) }],
    };
  }
}
