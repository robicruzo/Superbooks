import { Database } from "bun:sqlite";
import { mkdirSync } from "node:fs";
import { join } from "node:path";
import type { Graph, Highlight, Mark, Saved, Spent } from "./types";
import { nothing } from "./pace";
import type { Found, Paper } from "./papers";
import type { Word } from "./words";

type Row = Record<string, any>;
export const sameTag = (a: string, b: string) => a.normalize().toLowerCase() === b.normalize().toLowerCase();

/** Books have tags, and papers have groups, which work the same way. */
type Kind = "tags" | "paper_groups";

/** The tables with something about each book. They go when it's deleted, and come back with it. A test looks for any that are missing here. */
export const OF_BOOK = ["highlights", "notes", "answers", "marks", "graphs", "done", "last", "sittings", "bookmarks", "stars", "tags", "shelved"];
export interface Written { rows: Record<string, Row[]>; words: Record<string, string> }

const highlight = (r: Row): Highlight => ({ id: r.id, section: r.section, spans: JSON.parse(r.spans), color: r.color, note: r.note, created: r.created, ...(r.was === null ? {} : { was: r.was }) });

/** Everything the reader writes, in one SQLite file. */
export class Store {
  private db: Database;

  constructor(home: string) {
    mkdirSync(home, { recursive: true });
    this.db = new Database(join(home, "superbooks.db"), { create: true });
    this.db.exec(`
      PRAGMA journal_mode = DELETE; -- one file, so copying it is a complete backup
      CREATE TABLE IF NOT EXISTS highlights (
        book TEXT, id TEXT, section TEXT, spans TEXT, color TEXT, note TEXT, created INTEGER, was TEXT, PRIMARY KEY (book, id)); -- "was": where it stood, when a newer version of a deck doesn't have it
      CREATE TABLE IF NOT EXISTS notes (book TEXT, chapter TEXT, body TEXT, updated INTEGER, PRIMARY KEY (book, chapter));
      CREATE TABLE IF NOT EXISTS answers (book TEXT, item TEXT, body TEXT, updated INTEGER, PRIMARY KEY (book, item));
      CREATE TABLE IF NOT EXISTS marks (book TEXT, item TEXT, mark TEXT, at INTEGER, PRIMARY KEY (book, item));
      CREATE TABLE IF NOT EXISTS graphs (book TEXT, item TEXT, body TEXT, updated INTEGER, PRIMARY KEY (book, item));
      CREATE TABLE IF NOT EXISTS done (book TEXT, section TEXT, at INTEGER, PRIMARY KEY (book, section));
      CREATE TABLE IF NOT EXISTS last (book TEXT PRIMARY KEY, section TEXT);
      CREATE TABLE IF NOT EXISTS folders (path TEXT PRIMARY KEY);
      CREATE TABLE IF NOT EXISTS shelved (book TEXT PRIMARY KEY, folder TEXT); -- "" is the library itself
      CREATE TABLE IF NOT EXISTS stars (book TEXT PRIMARY KEY, at INTEGER);
      CREATE TABLE IF NOT EXISTS bookmarks (book TEXT, chapter TEXT, at INTEGER, PRIMARY KEY (book, chapter));
      CREATE TABLE IF NOT EXISTS tags (book TEXT, tag TEXT COLLATE NOCASE, PRIMARY KEY (book, tag));
      CREATE TABLE IF NOT EXISTS paper_groups (book TEXT, tag TEXT COLLATE NOCASE, PRIMARY KEY (book, tag)); -- "book" is the paper
      CREATE TABLE IF NOT EXISTS sittings ( -- time spent reading. "paced" is the seconds that "words" took
        book TEXT, id TEXT, day INTEGER, seconds REAL, words INTEGER, paced REAL, PRIMARY KEY (book, id));
      CREATE TABLE IF NOT EXISTS words (id TEXT PRIMARY KEY, body TEXT, created INTEGER);
      CREATE TABLE IF NOT EXISTS papers (id TEXT PRIMARY KEY, body TEXT, note TEXT, added INTEGER);
      CREATE TABLE IF NOT EXISTS retired (id TEXT PRIMARY KEY, body TEXT); -- papers that were deleted. Notes may still cite them
      CREATE TABLE IF NOT EXISTS dropped (key TEXT PRIMARY KEY, paper TEXT, body TEXT, at INTEGER); -- each time one was deleted, with everything written on it
      CREATE TABLE IF NOT EXISTS undoing (paper TEXT PRIMARY KEY, key TEXT); -- which of its deletions a paper is being brought back from
      CREATE TABLE IF NOT EXISTS coursework (kind TEXT, id TEXT, body TEXT, PRIMARY KEY (kind, id)); -- what's due, when classes meet, and which course a calendar means
    `);
    if (!(this.db.query("PRAGMA table_info(highlights)").all() as Row[]).some((c) => c.name === "was")) this.db.exec("ALTER TABLE highlights ADD COLUMN was TEXT");
    // Where in the section you were, and when. Before this was kept, the last thing written in a book tells when it was read.
    if (!(this.db.query("PRAGMA table_info(last)").all() as Row[]).some((c) => c.name === "at")) this.db.transaction(() => {
      this.db.exec(`
        ALTER TABLE last ADD COLUMN block TEXT;
        ALTER TABLE last ADD COLUMN at INTEGER;
        UPDATE last SET at = nullif(max(
          coalesce((SELECT max(at) FROM done WHERE book = last.book), 0),
          coalesce((SELECT max(created) FROM highlights WHERE book = last.book), 0),
          coalesce((SELECT max(updated) FROM notes WHERE book = last.book), 0),
          coalesce((SELECT max(updated) FROM answers WHERE book = last.book), 0)), 0);
      `);
    })();
  }

  saved(book: string): Saved {
    const all = (sql: string) => this.db.query(sql).all(book) as Row[], marks = all("SELECT item, mark, at FROM marks WHERE book = ?");
    return {
      highlights: all("SELECT * FROM highlights WHERE book = ? ORDER BY created").map(highlight),
      notes: Object.fromEntries(all("SELECT chapter, body FROM notes WHERE book = ?").map((r) => [r.chapter, r.body])),
      answers: Object.fromEntries(all("SELECT item, body FROM answers WHERE book = ?").map((r) => [r.item, r.body])),
      marks: Object.fromEntries(marks.map((r) => [r.item, r.mark])),
      marked: Object.fromEntries(marks.map((r) => [r.item, r.at ?? 0])),
      graphs: Object.fromEntries(all("SELECT item, body FROM graphs WHERE book = ?").map((r) => [r.item, JSON.parse(r.body)])),
      done: all("SELECT section FROM done WHERE book = ?").map((r) => r.section),
      last: all("SELECT section FROM last WHERE book = ?")[0]?.section ?? null,
      at: all("SELECT block FROM last WHERE book = ?")[0]?.block || null,
      star: all("SELECT 1 FROM stars WHERE book = ?").length > 0,
      tags: this.tagged().get(book) ?? [],
      bookmarks: all("SELECT chapter FROM bookmarks WHERE book = ?").map((r) => r.chapter),
      time: this.spent().get(book) ?? nothing(),
      all: this.spentInAll(),
    };
  }

  /** Every book's finished sections, and where you were in it. It's for lists, and read at once. */
  progress(): { done: (book: string) => string[]; last: (book: string) => { section: string; block: string | null } | undefined } {
    const done = new Map<string, string[]>(), last = new Map((this.db.query("SELECT book, section, block FROM last").all() as Row[]).map((r) => [r.book as string, { section: r.section as string, block: (r.block || null) as string | null }]));
    for (const r of this.db.query("SELECT book, section FROM done").all() as Row[]) { const all = done.get(r.book); if (all) all.push(r.section); else done.set(r.book, [r.section]); }
    return { done: (book) => done.get(book) ?? [], last: (book) => last.get(book) };
  }

  /** "gone": its words aren't in the book anymore, so it keeps what's known of where they were. */
  putHighlight(book: string, h: Highlight, gone = false) {
    const had = gone ? this.db.query("SELECT section, was FROM highlights WHERE book = ? AND id = ?").get(book, h.id) as Row | null : null;
    this.db.query("INSERT OR REPLACE INTO highlights (book, id, section, spans, color, note, created, was) VALUES (?, ?, ?, ?, ?, ?, ?, ?)")
      .run(book, h.id, had?.section ?? h.section, JSON.stringify(h.spans), h.color, h.note, h.created, gone ? had?.was ?? "" : null);
  }
  /** After paragraphs came to stand in other sections, what was marked there and where you were follow them. What's gone keeps the name of the section it was in, out of "topics". */
  resettle(book: string, sections: Set<string>, at: Map<string, string>, find: (spans: Highlight["spans"]) => string | null, topics: Record<string, string>) {
    const now = (block: string) => { for (let b = block; b; b = b.slice(0, Math.max(0, b.lastIndexOf(".")))) if (at.has(b)) return at.get(b)!; };
    this.db.transaction(() => {
      for (const { id, section, spans, was } of this.saved(book).highlights) {
        const to = find(spans);
        if (to) this.db.query("UPDATE highlights SET section = ?, was = NULL WHERE book = ? AND id = ?").run(to, book, id);
        else if (was === undefined) this.db.query("UPDATE highlights SET was = ? WHERE book = ? AND id = ?").run(topics[section] ?? "", book, id);
      }
      const { last, at: block } = this.saved(book), to = block && now(block);
      if (last && to && to !== last) this.db.query("UPDATE last SET section = ? WHERE book = ?").run(to, book);
      else if (last && !sections.has(last)) this.db.query("DELETE FROM last WHERE book = ?").run(book);
    })();
  }
  deleteHighlight(book: string, id: string) {
    this.db.query("DELETE FROM highlights WHERE book = ? AND id = ?").run(book, id);
  }
  putNote(book: string, chapter: string, body: string) {
    this.db.query("INSERT OR REPLACE INTO notes VALUES (?, ?, ?, ?)").run(book, chapter, body, Date.now());
  }
  /** Every chapter's notes, the latest first. */
  notes(): { book: string; chapter: string; body: string }[] {
    return this.db.query("SELECT book, chapter, body FROM notes WHERE trim(body) <> '' ORDER BY updated DESC").all() as any;
  }
  /** Links in the notes follow what moved, which isn't a change of yours. */
  rewrite(change: (body: string) => string) {
    for (const n of this.notes()) { const body = change(n.body); if (body !== n.body) this.db.query("UPDATE notes SET body = ? WHERE book = ? AND chapter = ?").run(body, n.book, n.chapter); }
    for (const p of this.papers()) { const note = change(p.note); if (note !== p.note) this.notePaper(p.id, note); }
  }
  /** Every highlight there is. */
  highlights(): (Highlight & { book: string })[] {
    return (this.db.query("SELECT * FROM highlights ORDER BY created").all() as Row[])
      .map((r) => ({ book: r.book, ...highlight(r) }));
  }
  /** Every note written on a highlight, the latest first. */
  remarks(): { book: string; section: string; block: string; note: string; gone: boolean }[] {
    return (this.db.query("SELECT book, section, spans, note, was FROM highlights WHERE trim(note) <> '' ORDER BY created DESC").all() as Row[])
      .map((r) => ({ book: r.book, section: r.section, block: JSON.parse(r.spans)[0].b, note: r.note, gone: r.was !== null }));
  }
  putAnswer(book: string, item: string, body: string) {
    this.db.query("INSERT OR REPLACE INTO answers VALUES (?, ?, ?, ?)").run(book, item, body, Date.now());
  }
  setGraph(book: string, item: string, graph: Graph | null) {
    if (graph) this.db.query("INSERT OR REPLACE INTO graphs VALUES (?, ?, ?, ?)").run(book, item, JSON.stringify(graph), Date.now());
    else this.db.query("DELETE FROM graphs WHERE book = ? AND item = ?").run(book, item);
  }
  setMark(book: string, item: string, mark: Mark | null) {
    if (mark) this.db.query("INSERT OR REPLACE INTO marks VALUES (?, ?, ?, ?)").run(book, item, mark, Date.now());
    else this.db.query("DELETE FROM marks WHERE book = ? AND item = ?").run(book, item);
  }
  setDone(book: string, section: string, done: boolean) {
    if (done) this.db.query("INSERT OR REPLACE INTO done VALUES (?, ?, ?)").run(book, section, Date.now());
    else this.db.query("DELETE FROM done WHERE book = ? AND section = ?").run(book, section);
  }
  /** Opening a section keeps only which one it is. Reading in it also keeps the paragraph, or "" for the top, and the time. */
  setLast(book: string, section: string, block?: string) {
    if (block === undefined) this.db.query(`INSERT INTO last (book, section) VALUES (?1, ?2)
      ON CONFLICT (book) DO UPDATE SET block = CASE WHEN section = ?2 THEN block END, section = ?2`).run(book, section);
    else this.db.query("INSERT OR REPLACE INTO last (book, section, block, at) VALUES (?, ?, ?, ?)").run(book, section, block, Date.now());
  }
  /** A sitting is saved again as it goes on, with its totals so far. */
  putSitting(book: string, id: string, s: { day: number; seconds: number; words: number; paced: number }) {
    this.db.query("INSERT OR REPLACE INTO sittings VALUES (?, ?, ?, ?, ?, ?)").run(book, id, s.day, s.seconds, s.words, s.paced);
  }
  /** The time spent on each book or article. */
  spent(): Map<string, Spent> {
    return new Map((this.db.query("SELECT book, sum(seconds) seconds, count(DISTINCT day) days, sum(words) words, sum(paced) paced FROM sittings GROUP BY book").all() as Row[])
      .map(({ book, ...s }) => [book, s as Spent]));
  }
  spentInAll(): Spent {
    return this.db.query("SELECT coalesce(sum(seconds), 0) seconds, count(DISTINCT day) days, coalesce(sum(words), 0) words, coalesce(sum(paced), 0) paced FROM sittings").get() as Spent;
  }
  /** When each book was last read. */
  lastRead(): Map<string, number> { return new Map((this.db.query("SELECT book, at FROM last WHERE at IS NOT NULL").all() as Row[]).map((r) => [r.book, r.at])); }
  /** Every book that has been read in, the latest first. */
  recent(): { book: string; section: string; block: string | null }[] {
    return this.db.query("SELECT book, section, block FROM last WHERE at IS NOT NULL ORDER BY at DESC").all() as any;
  }
  /** Folders made or changed by hand, and the books moved by hand. The rest are where their import put them. */
  folders(): string[] { return (this.db.query("SELECT path FROM folders").all() as Row[]).map((r) => r.path); }
  shelved(): Map<string, string> { return new Map((this.db.query("SELECT book, folder FROM shelved").all() as Row[]).map((r) => [r.book, r.folder])); }
  /** Moves books, and replaces the list of folders. */
  arrange(moves: [book: string, folder: string][], folders: string[]) {
    this.db.transaction(() => {
      for (const [book, folder] of moves) this.db.query("INSERT OR REPLACE INTO shelved VALUES (?, ?)").run(book, folder);
      this.db.query("DELETE FROM folders").run();
      for (const f of new Set(folders)) if (f) this.db.query("INSERT INTO folders VALUES (?)").run(f);
    })();
  }
  stars(): Set<string> { return new Set((this.db.query("SELECT book FROM stars").all() as Row[]).map((r) => r.book)); }
  setStar(book: string, on: boolean) {
    if (on) this.db.query("INSERT OR IGNORE INTO stars VALUES (?, ?)").run(book, Date.now());
    else this.db.query("DELETE FROM stars WHERE book = ?").run(book);
  }
  setBookmark(book: string, chapter: string, on: boolean) {
    if (on) this.db.query("INSERT OR IGNORE INTO bookmarks VALUES (?, ?, ?)").run(book, chapter, Date.now());
    else this.db.query("DELETE FROM bookmarks WHERE book = ? AND chapter = ?").run(book, chapter);
  }
  /** Each book's tags, or each paper's groups, in alphabetical order. */
  tagged(of: Kind = "tags"): Map<string, string[]> {
    const out = new Map<string, string[]>();
    for (const r of this.db.query(`SELECT book, tag FROM ${of}`).all() as Row[]) out.set(r.book, [...out.get(r.book) ?? [], r.tag]);
    for (const t of out.values()) t.sort((a, b) => a.localeCompare(b));
    return out;
  }
  tags(of: Kind = "tags"): string[] { return [...new Set([...this.tagged(of).values()].flat())].sort((a, b) => a.localeCompare(b)); }
  /** A tag that's in use keeps its spelling, so "philosophy" joins "Philosophy". */
  private spelled(tag: string, of: Kind): string { return this.tags(of).find((t) => sameTag(t, tag)) ?? tag; }
  /** Replaces a book's tags. */
  setTags(book: string, tags: string[], of: Kind = "tags") {
    this.db.transaction(() => {
      const put = tags.map((t) => this.spelled(t, of));
      this.db.query(`DELETE FROM ${of} WHERE book = ?`).run(book);
      for (const t of put) this.db.query(`INSERT OR IGNORE INTO ${of} VALUES (?, ?)`).run(book, t);
    })();
  }
  /** Gives a tag to these books and no others. With none, the tag is gone. */
  setTagged(tag: string, books: string[], of: Kind = "tags", name = this.spelled(tag, of)) {
    this.db.transaction(() => {
      for (const t of this.tags(of)) if (sameTag(t, tag)) this.db.query(`DELETE FROM ${of} WHERE tag = ?`).run(t);
      for (const b of books) this.db.query(`INSERT OR IGNORE INTO ${of} VALUES (?, ?)`).run(b, name);
    })();
  }
  words(): Word[] {
    return (this.db.query("SELECT body FROM words ORDER BY created DESC").all() as Row[]).map((r) => JSON.parse(r.body));
  }
  putWords(words: Word[]) {
    const put = this.db.query("INSERT OR REPLACE INTO words VALUES (?, ?, ?)");
    this.db.transaction(() => { for (const w of words) put.run(w.id, JSON.stringify(w), w.created); })();
  }
  deleteWord(id: string) { this.db.query("DELETE FROM words WHERE id = ?").run(id); }
  coursework<T = any>(kind: "due" | "meeting" | "match"): T[] { return (this.db.query("SELECT body FROM coursework WHERE kind = ? ORDER BY rowid").all(kind) as Row[]).map((r) => JSON.parse(r.body)); }
  putCoursework<T extends { id: string }>(kind: "due" | "meeting" | "match", put: T[], drop: string[] = []) {
    const keep = this.db.query("INSERT INTO coursework VALUES (?, ?, ?) ON CONFLICT DO UPDATE SET body = excluded.body"), lose = this.db.query("DELETE FROM coursework WHERE kind = ? AND id = ?");
    this.db.transaction(() => { for (const x of put) keep.run(kind, x.id, JSON.stringify(x)); for (const id of drop) lose.run(kind, id); })();
  }
  /** The catalogue, the latest first. */
  papers(): Paper[] {
    return (this.db.query("SELECT id, body, note, added FROM papers ORDER BY added DESC, rowid DESC").all() as Row[]).map((r) => ({ ...JSON.parse(r.body), id: r.id, note: r.note, added: r.added }));
  }
  /** Saves what's known about a paper. Its note is kept apart, so that neither undoes the other. */
  putPaper({ id, note, added, pdf, groups, ...body }: Paper) {
    this.db.query("INSERT INTO papers VALUES (?1, ?2, ?3, ?4) ON CONFLICT (id) DO UPDATE SET body = ?2").run(id, JSON.stringify(body), note, added);
    this.db.query("DELETE FROM retired WHERE id = ?").run(id);
  }
  notePaper(id: string, note: string) { this.db.query("UPDATE papers SET note = ? WHERE id = ?").run(note, id); }
  /** A paper that's added again gets its old address, but not what was written on it before, or its groups. */
  newPaper(p: Paper) { this.forget(`papers/${p.id}`); this.setTags(p.id, [], "paper_groups"); this.putPaper(p); }
  /** Deletes a paper, and keeps it whole under a key of its own. Returns the key, or null if it isn't here. */
  dropPaper(id: string): string | null {
    const paper = this.db.query("SELECT * FROM papers WHERE id = ?").get(id) as Row | null, own = `papers/${id}`, key = `${id}~${crypto.randomUUID()}`;
    if (!paper) return null;
    this.db.transaction(() => {
      this.db.query("INSERT INTO dropped VALUES (?, ?, ?, ?)").run(key, id, JSON.stringify({ paper, groups: this.tagged("paper_groups").get(id) ?? [], ...this.written(own) }), Date.now());
      this.unlist(id); this.forget(own); this.setTags(id, [], "paper_groups");
      this.db.query("DELETE FROM undoing WHERE paper = ?").run(id);
    })();
    return key;
  }
  /** The address of a paper that was deleted, by its key. */
  dropped(key: string): string | undefined { return (this.db.query("SELECT paper FROM dropped WHERE key = ?").get(key) as Row | null)?.paper; }
  /** Notes which deletion is about to be undone, before its PDF is moved. */
  undoing(id: string, key: string) { this.db.query("INSERT OR REPLACE INTO undoing VALUES (?, ?)").run(id, key); }
  /** The deletion that a PDF without its paper belongs to: the one that was being undone, or else the last. */
  deletionOf(id: string): string | undefined {
    return ((this.db.query("SELECT key FROM undoing WHERE paper = ?").get(id) ?? this.db.query("SELECT key FROM dropped WHERE paper = ? ORDER BY at DESC, rowid DESC").get(id)) as Row | null)?.key;
  }
  /** Puts it back as it was. Its address has to be free. */
  undropPaper(key: string) {
    const { paper, groups, ...written } = JSON.parse((this.db.query("SELECT body FROM dropped WHERE key = ?").get(key) as Row).body) as Written & { paper: Row; groups: string[] };
    this.db.transaction(() => {
      this.db.query("INSERT INTO papers (id, body, note, added) VALUES (?, ?, ?, ?)").run(paper.id, paper.body, paper.note, paper.added);
      this.db.query("DELETE FROM retired WHERE id = ?").run(paper.id);
      this.putBack(`papers/${paper.id}`, written); this.setTags(paper.id, groups, "paper_groups");
      this.db.query("DELETE FROM dropped WHERE key = ?").run(key);
      this.db.query("DELETE FROM undoing WHERE paper = ?").run(paper.id);
    })();
  }
  /** Takes a paper out of the catalogue. Its address stays its own. */
  unlist(id: string) {
    this.db.transaction(() => {
      this.db.query("INSERT OR REPLACE INTO retired SELECT id, body FROM papers WHERE id = ?").run(id);
      this.db.query("DELETE FROM papers WHERE id = ?").run(id);
    })();
  }
  /** Whether a deleted paper had this address. Another can't have it, or notes that cite the first would mean the second. */
  retired(id: string): boolean { return !!this.db.query("SELECT 1 FROM retired WHERE id = ?").get(id); }
  /** The address this same paper had before it was deleted. */
  oldKey(p: Found): string | undefined {
    const say = (s = "") => s.normalize().toLowerCase().replace(/[\s.]+/g, " ").trim(), who = (x: Found) => say(x.authors[0]?.family || x.authors[0]?.given);
    // "J." may be John, but Ann isn't Anna. In doubt it's another paper, since a citation that leads nowhere is better than one that leads to the wrong one.
    const near = (a: string, b: string) => { const x = a.split(/[\s-]+/), y = b.split(/[\s-]+/); return a === b || !!a && !!b && x.every((s, i) => !y[i] || s === y[i] || (s.length === 1 || y[i].length === 1) && s[0] === y[i][0]); };
    const given = (x: Found) => say(x.authors[0]?.given), within = (x: Found) => say(x.within);
    return (this.db.query("SELECT id, body FROM retired").all() as Row[]).find((r) => {
      const old = JSON.parse(r.body) as Found;
      if (p.doi && old.doi) return p.doi === old.doi;
      if (p.isbn && old.isbn && p.isbn !== old.isbn) return false;
      return say(old.title) === say(p.title) && old.year === p.year && who(old) === who(p) && near(given(old), given(p)) && (!within(old) || !within(p) || within(old) === within(p));
    })?.id;
  }
  /** Everything there is about a book, and which words were saved from it. */
  written(book: string): Written {
    return { rows: Object.fromEntries(OF_BOOK.map((t) => [t, this.db.query(`SELECT * FROM ${t} WHERE book = ?`).all(book) as Row[]])),
      words: Object.fromEntries(this.words().filter((w) => w.at.startsWith(`${book}/`)).map((w) => [w.id, w.at])) };
  }
  /** Forgets all of it. Words saved from the book stay, without the way back. */
  forget(book: string) {
    this.db.transaction(() => {
      for (const t of OF_BOOK) this.db.query(`DELETE FROM ${t} WHERE book = ?`).run(book);
      this.putWords(this.words().filter((w) => w.at.startsWith(`${book}/`)).map((w) => ({ ...w, at: "" })));
    })();
  }
  /** Brings it back, in place of what may have been written under the same name since. */
  putBack(book: string, { rows, words }: Written) {
    this.db.transaction(() => {
      for (const t of OF_BOOK) {
        this.db.query(`DELETE FROM ${t} WHERE book = ?`).run(book);
        for (const r of rows[t] ?? []) {
          const names = Object.keys(r);
          this.db.query(`INSERT INTO ${t} (${names.map((n) => `"${n}"`).join(", ")}) VALUES (${names.map(() => "?").join(", ")})`).run(...names.map((n) => r[n]));
        }
      }
      this.putWords(this.words().filter((w) => words[w.id] && !w.at).map((w) => ({ ...w, at: words[w.id]! })));
    })();
  }
  close() { this.db.close(); }
}
