/** How much room the library takes on this Mac. Superbooks itself and its voice aren't counted. */
import { lstat, readdir } from "node:fs/promises";
import { join } from "node:path";
import type { LibrarySize } from "./types";

/** The bytes in a file, or in all the files of a folder. What isn't there weighs nothing, and links aren't followed. */
export async function weigh(path: string): Promise<number> {
  const inside = await readdir(path, { withFileTypes: true }).catch(() => null);
  if (!inside) return lstat(path).then((s) => (s.isFile() ? s.size : 0), () => 0);
  let sum = 0;
  for (let i = 0; i < inside.length; i += 200) for (const n of await Promise.all(inside.slice(i, i + 200).map((f) =>
    f.isDirectory() ? weigh(join(path, f.name)) : f.isFile() ? lstat(join(path, f.name)).then((s) => s.size, () => 0) : 0))) sum += n;
  return sum;
}

export async function librarySize(home: string): Promise<LibrarySize> {
  const all = async (...names: string[]) => (await Promise.all(names.map((n) => weigh(join(home, n))))).reduce((a, b) => a + b, 0);
  const db = (name: string) => [name, `${name}-wal`, `${name}-shm`];
  const [books, papers, articles, notes, deleted, search, audio] = await Promise.all([
    // With what's waiting to be added, and what was fixed or translated on the way in.
    all("books", "imports", "corrections", "translations"), all("papers"), all("articles"), all("notes", ...db("superbooks.db")),
    all(".trash"), all(...db("search.db")), all("audio"),
  ]);
  return { books, papers, articles, notes, deleted, search, audio };
}
