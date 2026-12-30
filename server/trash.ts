/** Books that were deleted, each with everything written in it, until they're brought back. */
import { existsSync, mkdirSync, readFileSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import type { Store, Written } from "./store";

const WRITTEN = "written.json";

export class Trash {
  private dir: string;
  constructor(home: string, private store: Store) { this.dir = join(home, ".trash"); }

  /** Moves a book here from the shelf. Its name is then free, and nothing of it is left for another book to take on. Returns what it's called here. */
  drop(shelf: string, id: string): string {
    const from = join(shelf, id);
    mkdirSync(this.dir, { recursive: true });
    let name = id;
    for (let n = 2; existsSync(join(this.dir, name)); n++) name = `${id}-${n}`;
    // What's written is safe on the disk before any of it goes.
    writeFileSync(join(from, WRITTEN), JSON.stringify({ id, ...this.store.written(id) }));
    renameSync(from, join(this.dir, name));
    try { this.store.forget(id); }
    catch (e) { renameSync(join(this.dir, name), from); rmSync(join(from, WRITTEN), { force: true }); throw e; }
    return name;
  }
  /** Puts it back as it was. Null if it isn't here, "taken" if another book has its place by now. */
  restore(shelf: string, name: unknown): { id: string } | "taken" | null {
    if (typeof name !== "string" || !/^[\w-]+$/.test(name) || !existsSync(join(this.dir, name, WRITTEN))) return null;
    const { id, ...written } = JSON.parse(readFileSync(join(this.dir, name, WRITTEN), "utf8")) as Written & { id: string }, to = join(shelf, id);
    if (existsSync(to)) return "taken";
    mkdirSync(shelf, { recursive: true });
    renameSync(join(this.dir, name), to);
    try { this.store.putBack(id, written); }
    catch (e) { renameSync(to, join(this.dir, name)); throw e; }
    rmSync(join(to, WRITTEN), { force: true });
    return { id };
  }
}
