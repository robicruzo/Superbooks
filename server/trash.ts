/** Books that were deleted, each with everything written in it, until they're brought back. */
import { existsSync, mkdirSync, readdirSync, readFileSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import type { Store, Written } from "./store";

/** Beside it, while the book is on its way here. */
const WRITTEN = "written.json", GOING = "going";

export class Trash {
  private dir: string;
  constructor(home: string, private store: Store) { this.dir = join(home, ".trash"); }

  /** Finishes what was going on when Superbooks last stopped. This has to come before anything is read or written. */
  recover(shelf: string) {
    const each = (dir: string, what: (name: string) => void) => {
      for (const name of existsSync(dir) ? readdirSync(dir) : []) try { what(name); } catch (e) { console.error(`Trash: ${name}:`, e); }
    };
    each(shelf, (id) => { if (!id.startsWith(".")) this.settle(join(shelf, id), id); });
    each(this.dir, (name) => {
      const dir = join(this.dir, name);
      if (!existsSync(join(dir, GOING))) return;
      this.store.forget((JSON.parse(readFileSync(join(dir, WRITTEN), "utf8")) as { id: string }).id);
      rmSync(join(dir, GOING));
    });
  }
  /** A book on the shelf that was on its way here is still whole. One on its way back may not have what was written in it yet. */
  private settle(dir: string, id: string) {
    if (!existsSync(join(dir, GOING)) && existsSync(join(dir, WRITTEN))) this.store.putBack(id, JSON.parse(readFileSync(join(dir, WRITTEN), "utf8")) as Written);
    rmSync(join(dir, WRITTEN), { force: true }); rmSync(join(dir, GOING), { force: true });
  }

  /** What the books here were called on the shelf. Another can't have such a name, or a tab that's still open would write in the wrong one. */
  names(): Set<string> {
    return new Set((existsSync(this.dir) ? readdirSync(this.dir) : []).flatMap((name) => {
      try { return [name, (JSON.parse(readFileSync(join(this.dir, name, WRITTEN), "utf8")) as { id: string }).id]; } catch { return [name]; }
    }));
  }

  /** Moves a book here from the shelf, and leaves nothing of it for another book to take on. Returns what it's called here. */
  drop(shelf: string, id: string): string {
    const from = join(shelf, id);
    this.settle(from, id);
    mkdirSync(this.dir, { recursive: true });
    let name = id;
    for (let n = 2; existsSync(join(this.dir, name)); n++) name = `${id}-${n}`;
    const to = join(this.dir, name), back = () => { rmSync(join(from, WRITTEN), { force: true }); rmSync(join(from, GOING), { force: true }); };
    // What's written is safe on the disk before any of it goes.
    try {
      writeFileSync(join(from, GOING), "");
      writeFileSync(join(from, WRITTEN), JSON.stringify({ id, ...this.store.written(id) }));
      renameSync(from, to);
    } catch (e) { back(); throw e; }
    try { this.store.forget(id); }
    catch (e) { renameSync(to, from); back(); throw e; }
    rmSync(join(to, GOING), { force: true });
    return name;
  }
  /** Puts it back as it was. Null if it isn't here, "taken" if another book has its place by now. */
  restore(shelf: string, name: unknown): { id: string } | "taken" | null {
    if (typeof name !== "string" || !/^[\w-]+$/.test(name) || !existsSync(join(this.dir, name, WRITTEN))) return null;
    const { id, ...written } = JSON.parse(readFileSync(join(this.dir, name, WRITTEN), "utf8")) as Written & { id: string }, to = join(shelf, id);
    if (existsSync(to)) return "taken";
    mkdirSync(shelf, { recursive: true });
    rmSync(join(this.dir, name, GOING), { force: true });
    renameSync(join(this.dir, name), to);
    try { this.store.putBack(id, written); }
    catch (e) { renameSync(to, join(this.dir, name)); throw e; }
    rmSync(join(to, WRITTEN), { force: true });
    return { id };
  }
}
