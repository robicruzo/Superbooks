/** The PDFs of papers, each with the text that was read from it: papers/schotter-2014.pdf and .json. */
import { existsSync, mkdirSync, readFileSync, renameSync, rmSync, statSync } from "node:fs";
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

  /** One that was already there goes to the trash, once this one is on the disk. */
  async put(id: string, bytes: Uint8Array, pages?: Pages) {
    mkdirSync(this.dir, { recursive: true });
    const pdf = this.file(id), text = this.text(id);
    try {
      await Bun.write(`${pdf}.part`, bytes);
      if (pages) await Bun.write(`${text}.part`, JSON.stringify(pages));
    } catch (e) { for (const f of [pdf, text]) rmSync(`${f}.part`, { force: true }); throw e; }
    this.drop(id);
    if (pages) renameSync(`${text}.part`, text);
    renameSync(`${pdf}.part`, pdf);
  }
  async putText(id: string, pages: Pages) { await Bun.write(this.text(id), JSON.stringify(pages)); }

  private move(id: string, from: string, to: string) {
    for (const end of [".pdf", ".json"]) if (existsSync(join(from, id + end))) { mkdirSync(to, { recursive: true }); renameSync(join(from, id + end), join(to, id + end)); }
  }
  drop(id: string) { this.move(id, this.dir, join(this.dir, TRASH)); }
  restore(id: string) { if (!this.at(id)) this.move(id, join(this.dir, TRASH), this.dir); }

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
