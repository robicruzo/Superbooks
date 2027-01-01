import { Database } from "bun:sqlite";
import { expect, test } from "bun:test";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { OF_BOOK, Store } from "../server/store";

/** These have a "book" that isn't one. In paper_groups it's the paper, and the groups go and come back with that. */
const APART = ["paper_groups"];

test("every table about a book goes with it when it's deleted", () => {
  const home = mkdtempSync(join(tmpdir(), "superbooks-tables-"));
  new Store(home).close();
  const db = new Database(join(home, "superbooks.db"), { readonly: true });
  const about = (db.query("SELECT name FROM sqlite_master WHERE type = 'table'").all() as { name: string }[]).map((t) => t.name)
    .filter((t) => (db.query(`PRAGMA table_info("${t}")`).all() as { name: string }[]).some((c) => c.name === "book"));
  db.close();
  rmSync(home, { recursive: true });
  expect(about.sort()).toEqual([...OF_BOOK, ...APART].sort());
});
