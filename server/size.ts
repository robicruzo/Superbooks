/** How much room the library takes on this Mac. Superbooks itself and its voice aren't counted. */
import { lstat, readdir } from "node:fs/promises";
import { join } from "node:path";
import type { LibrarySize } from "./types";

/** The bytes in a file, or in all the files of a folder. What isn't there weighs nothing, links aren't followed, and a file that's in two places counts once. */
export async function weigh(path: string, seen = new Set<string>()): Promise<number> {
  const at = await lstat(path, { bigint: true }).catch(() => null);
  if (at?.isFile()) {
    if (at.nlink > 1n) { const id = `${at.dev}:${at.ino}`; if (seen.has(id)) return 0; seen.add(id); }
    return Number(at.size);
  }
  const inside = at?.isDirectory() ? await readdir(path, { withFileTypes: true }).catch(() => []) : [];
  let sum = 0;
  for (let i = 0; i < inside.length; i += 200) for (const n of await Promise.all(inside.slice(i, i + 200).map((f) => (f.isDirectory() || f.isFile() ? weigh(join(path, f.name), seen) : 0)))) sum += n;
  return sum;
}

export async function librarySize(home: string): Promise<LibrarySize> {
  const seen = new Set<string>(), db = (name: string) => [name, `${name}-wal`, `${name}-shm`];
  // One after the other, so that what's in two of them always counts for the first.
  const all = async (...names: string[]) => { let sum = 0; for (const n of names) sum += await weigh(join(home, n), seen); return sum; };
  return {
    // With what's waiting to be added, and what was fixed or translated on the way in.
    books: await all("books", "imports", "corrections", "translations"), papers: await all("papers"), articles: await all("articles"), notes: await all("notes", ...db("superbooks.db")),
    deleted: await all(".trash"), search: await all(...db("search.db")), audio: await all("audio"),
  };
}
