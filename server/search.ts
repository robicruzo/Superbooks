/** Looks through the text of every book. The index is only a copy, in search.db: delete it and it's made again. */
import { Database } from "bun:sqlite";
import { join } from "node:path";
import { address } from "./address";
import { uncoded } from "./code";
import { linksIn, type Notes } from "./notes";
import type { Outline } from "./outline";
import { byline, citedIn, everyone, inText, readCitation, type Paper } from "./papers";
import type { Store } from "./store";
import { cellsOf, isRules } from "./table";
import { alike, plain, texts } from "./texts";
import type { Backlink, Book, Chapter, Found, Passage, Run, Section, Target } from "./types";

const VERSION = 3;
/** So many passages are packed together: small enough to open for one, and a third of the room. */
const PACK = 64;
type Said = [section: string, block: string, where: string, text: string];
const ROOM = 2 ** 24;      // a passage's number is its book's number times this, plus its place in the book

/** The numbers of notes stand apart, so they aren't read as part of the word before them. */
const spaced = (runs: Run[]) => runs.map(([t, m]) => (m.split(" ").includes("sup") ? " ".repeat(t.length) : t)).join("");

/** Everything in a book that can be found, always in the same order. Its index would only repeat the rest. */
function* passages(book: Book, read = plain): Generator<{ c: Chapter; s: Section; block: string; text: string }> {
  for (const c of book.chapters) for (const s of c.sections) {
    if (s.extra) continue;
    if (book.paper) { for (const [block, text] of texts(s, read)) yield { c, s, block, text }; continue; }
    if (s === c.sections[0] && c.title !== s.title) yield { c, s, block: "", text: c.title };
    yield { c, s, block: "", text: s.title };
    for (const [block, text] of texts(s, read)) yield { c, s, block, text };
  }
}

/** Without capitals or accents, with one letter for each sound in Amharic, and as long as it was. */
const fold = (s: string) => alike(s).replace(/[^\x00-\x7f]/g, (c) => c.normalize("NFD")[0]!).toLowerCase();

export interface Query { all: string; phrase: string; words: RegExp; exact: RegExp; each: RegExp[] }
/** Every word has to be there, in any order. From four letters on, a word also finds longer ones that begin with it.
    In quotes, the words have to be there as they're written. */
export function parseQuery(query: string): Query | null {
  const parts = [...query.normalize("NFC").replace(/[“”]/g, '"').matchAll(/"([^"]*)"?|[^\s"]+/g)].map((m) => {
    const tokens = fold(m[1] ?? m[0]).match(/[\p{L}\p{N}]+/gu) ?? [];
    return { tokens, open: m[1] === undefined && (tokens.at(-1)?.length ?? 0) > 3 };
  }).filter((p) => p.tokens.length);
  const every = parts.flatMap((p) => p.tokens);
  if (!every.length || (every.length === 1 && /^[\x00-\x7f]$/.test(every[0]!))) return null;
  const fts = (tokens: string[], open: boolean) => `"${tokens.join(" ")}"${open ? " *" : ""}`;
  const re = (tokens: string[], open: boolean) => tokens.join("[^\\p{L}\\p{N}]+") + (open ? "\\p{L}*" : "");
  const whole = (inner: string) => new RegExp(`(?<![\\p{L}\\p{N}])(?:${inner})(?!\\p{L})`, "gu");
  const last = parts.at(-1)!.open;
  return {
    all: parts.map((p) => fts(p.tokens, p.open)).join(" AND "), phrase: fts(every, last),
    words: whole([re(every, last), ...parts.map((p) => re(p.tokens, p.open))].join("|")), exact: whole(re(every, last)),
    each: parts.map((p) => whole(re(p.tokens, p.open))),
  };
}

/** The part of a text with the most of the words close together, with each of them marked. */
export function excerpt(text: string, q: Query, before = 80, after = 170): [string, boolean][] {
  const low = fold(text), spots = q.each.map((w) => [...low.matchAll(w)].map((m) => m.index));
  const near = (i: number) => spots.filter((s) => s.some((x) => x >= i && x < i + after)).length;
  const first = [...low.matchAll(q.exact)][0] ?? [...low.matchAll(q.words)].map((m) => ({ m, near: near(m.index) })).reduce<{ m: RegExpExecArray; near: number } | null>((best, x) => (best && best.near >= x.near ? best : x), null)?.m;
  const at = first?.index ?? 0;
  let from = Math.max(0, at - before), to = Math.min(text.length, at + (first?.[0].length ?? 0) + after);
  if (from) from = Math.min(at, from + (text.slice(from, at).search(/\s/) + 1));
  if (to < text.length) to = Math.max(at + (first?.[0].length ?? 0), text.lastIndexOf(" ", to));
  const out: [string, boolean][] = [];
  let pos = from;
  for (const m of low.matchAll(q.words)) {
    if (m.index < from || m.index + m[0].length > to) continue;
    if (m.index > pos) out.push([text.slice(pos, m.index), false]);
    out.push([text.slice(m.index, (pos = m.index + m[0].length)), true]);
  }
  if (pos < to) out.push([text.slice(pos, to), false]);
  if (from) out.unshift(["…", false]);
  if (to < text.length) out.push(["…", false]);
  return out;
}

const short = (b: Book | Outline) => (b.article || b.paper || b.slides ? b.title : b.title.split(":")[0]!);
const named = (c: Pick<Chapter, "label" | "title">) => (c.label ? `${c.label}: ${c.title}` : c.title);
const within = (c: Chapter, s: Section) => (c.id === "p" || c.deck ? s.title : `${c.label || c.title}${s.title !== c.title ? `, ${s.title}` : ""}`);
const credit = (p: Paper) => [byline(p.authors), p.year].filter(Boolean).join(", ");
const about = (p: Paper) => `${p.title} ${everyone(p.authors)} ${p.year}`;
/** Links into the library, as they're written in a note: book, section or notes page, and block. */
const LINK = /\]\(#\/([\w-]+)(?:\/([^)/\s]+))?(?:\/[^)\s]*)?\)/g;

export class Finder {
  private db: Database;
  private busy: Promise<void> | null = null;
  private closed = false;

  constructor(home: string, private store: Store, private own: Notes, private load: (id: string, keep?: boolean) => Promise<Book | null>,
    /** A book without its text, which is always at hand. */
    private about: (id: string) => Promise<Outline | null>, private files: () => [id: string, file: string][],
    /** The papers with text, by addresses like "papers/schotter-2014". */
    private sheets: () => [id: string, file: string][] = () => []) {
    this.db = new Database(join(home, "search.db"), { create: true });
    const { user_version } = this.db.query("PRAGMA user_version").get() as { user_version: number };
    if (user_version !== VERSION) this.db.exec("DROP TABLE IF EXISTS passages; DROP TABLE IF EXISTS said; DROP TABLE IF EXISTS books;");
    this.db.exec(`
      CREATE TABLE IF NOT EXISTS books (n INTEGER PRIMARY KEY, id TEXT UNIQUE, at INTEGER);
      CREATE VIRTUAL TABLE IF NOT EXISTS passages USING fts5(text, content='', contentless_delete=1, tokenize='unicode61 remove_diacritics 2');
      -- The passages as they read, so that a few can be shown without opening their books.
      CREATE TABLE IF NOT EXISTS said (r INTEGER PRIMARY KEY, pack BLOB);
      PRAGMA user_version = ${VERSION};
    `);
  }

  /** Reads the books that are new or have changed, one at a time so that pages still load meanwhile. */
  refresh(): Promise<void> { return (this.busy ??= this.read().finally(() => { this.busy = null; })); }
  private async read() {
    const known = new Map((this.db.query("SELECT id, n, at FROM books").all() as { id: string; n: number; at: number }[]).map((b) => [b.id, b]));
    const drop = (n: number) => {
      this.db.query("DELETE FROM passages WHERE rowid >= ? AND rowid < ?").run(n * ROOM, (n + 1) * ROOM);
      this.db.query("DELETE FROM said WHERE r >= ? AND r < ?").run(n * ROOM, (n + 1) * ROOM);
      this.db.query("DELETE FROM books WHERE n = ?").run(n);
    };
    for (const [id, file] of [...this.files(), ...this.sheets()]) {
      const was = known.get(id), at = Math.floor(Bun.file(file).lastModified);
      known.delete(id);
      if (was?.at === at) continue;
      const book = await this.load(id, false);
      if (this.closed) return;
      if (!book) { if (was) drop(was.n); continue; }
      this.db.transaction(() => {
        if (was) drop(was.n);
        const n = Number(this.db.query("INSERT INTO books (id, at) VALUES (?, ?)").run(id, at).lastInsertRowid);
        const add = this.db.query("INSERT INTO passages (rowid, text) VALUES (?, ?)");
        const keep = this.db.query("INSERT INTO said VALUES (?, ?)"), all: Said[] = [];
        let i = 0;
        for (const p of passages(book, spaced)) add.run(n * ROOM + i++, alike(p.text));
        for (const { c, s, block, text } of passages(book)) all.push([s.id, block ?? "", within(c, s), text]);
        for (let k = 0; k * PACK < all.length; k++) keep.run(n * ROOM + k, Bun.zstdCompressSync(JSON.stringify(all.slice(k * PACK, (k + 1) * PACK))));
      })();
      await Bun.sleep(1);
      if (this.closed) return;
    }
    for (const { n } of known.values()) this.db.transaction(() => drop(n))();
  }

  /** The passages with these numbers, in the order they're given. */
  private pick(id: string, n: number, places: number[], q: Query): (Passage & { whole: string })[] {
    const get = this.db.query("SELECT pack FROM said WHERE r = ?"), open = new Map<number, Said[]>();
    return places.flatMap((p) => {
      const k = Math.floor(p / PACK);
      if (!open.has(k)) { const x = get.get(n * ROOM + k) as { pack: Uint8Array } | null; open.set(k, x ? JSON.parse(Bun.zstdDecompressSync(x.pack as Uint8Array<ArrayBuffer>).toString()) : []); }
      const x = open.get(k)![p % PACK];
      if (!x) return [];
      const [section, block, where, text] = x;
      return [{ to: `#/${id}/${section}${block && `/${block}`}`, where, text: excerpt(text, q), whole: text }];
    });
  }

  /** Where the words are in one book: first where they stand together, then in the book's order. */
  private places(n: number, q: Query, most: number): number[] {
    const get = (match: string) => (this.db.query("SELECT rowid AS r FROM passages WHERE passages MATCH ? AND rowid >= ? AND rowid < ? ORDER BY rowid LIMIT ?")
      .all(match, n * ROOM, (n + 1) * ROOM, most) as { r: number }[]).map(({ r }) => r - n * ROOM);
    const together = get(q.phrase);
    return together.length < most ? [...new Set([...together, ...get(q.all)])].slice(0, most) : together;
  }

  /** The books read last. Papers are listed on their own. */
  private lately() { return this.store.recent().map((r) => r.book).filter((id) => !id.startsWith("papers/")); }

  private counts(q: Query) {
    const count = (match: string) => new Map((this.db.query(`SELECT rowid / ${ROOM} AS n, count(*) AS c FROM passages WHERE passages MATCH ? GROUP BY 1`).all(match) as { n: number; c: number }[]).map((r) => [r.n, r.c]));
    const all = count(q.all), together = q.all === q.phrase ? all : count(q.phrase);
    const ids = new Map((this.db.query("SELECT n, id FROM books").all() as { n: number; id: string }[]).map((b) => [b.n, b.id]));
    return [...all].map(([n, c]) => ({ n, id: ids.get(n)!, count: c, together: together.get(n) ?? 0 })).sort((a, b) => b.together - a.together || b.count - a.count);
  }

  /** The books with the most of it first, and three passages from each. With "only", every passage in that book. */
  async find(query: string, most: number, only = ""): Promise<Found> {
    const q = parseQuery(query);
    if (!q) return { names: [], notes: [], books: [], all: 0, total: 0 };
    await this.refresh();
    const counts = this.counts(q), out: Found = { names: [], notes: [], books: [], all: counts.length, total: counts.reduce((sum, b) => sum + b.count, 0) };
    for (const b of only ? counts.filter((b) => b.id === only) : counts.slice(0, most)) {
      const book = await this.about(b.id);
      if (!book) continue;
      out.books.push({ id: b.id, title: short(book), author: book.author, article: book.article && true, count: b.count,
        passages: this.pick(b.id, b.n, this.places(b.n, q, only ? 500 : 3), q).map(({ whole, ...p }) => p) });
    }
    if (only) return out;

    const add = async (id: string, section: string, text: string, to: string, what: string) => {
      const low = fold(text);
      if (!q.each.every((w) => low.search(w) >= 0)) return;
      const book = await this.about(id), c = book?.chapters.find((c) => section === c.id || section.startsWith(`${c.id}.`));
      if (book && c) out.notes.push({ to, where: `${what} on ${book.paper ? "" : book.slides ? `${book.author}, ` : `${c.label || c.title}, `}${short(book)}`, text: excerpt(text, q) });
    };
    out.names = this.called(query);
    out.notes.push(...this.ownWith(q));
    for (const n of this.store.notes()) await add(n.book, n.chapter, bare(n.body), `#/${n.book}/${n.chapter}.notes`, "Notes");
    for (const p of this.store.papers()) {
      const note = bare(p.note), text = [note, p.title, everyone(p.authors), p.within, p.abstract].filter(Boolean).join("\n"), low = fold(text);
      if (q.each.every((w) => low.search(w) >= 0)) out.notes.push({ to: `#/papers/${p.id}`, where: [p.doc ? "Document" : "Paper", credit(p)].filter(Boolean).join(": "), text: excerpt(text, q) });
    }
    for (const r of this.store.remarks()) await add(r.book, r.section, r.note, r.gone ? `#/${r.book}` : `#/${r.book}/${r.section}/${r.block}`, "Note");
    // What's found by its name is said once.
    out.notes = out.notes.filter((n) => !out.names.some((x) => x.to === n.to));
    return out;
  }

  /** The papers, documents and notes with these words in their names, or their authors'. The one called just that is first, then those that begin with it. */
  private called(query: string): Target[] {
    const flat = (s: string) => fold(s.normalize("NFC")).match(/[\p{L}\p{N}]+/gu) ?? [], words = flat(query), all = words.join(" ");
    const rank = (name: string) => { const n = flat(name).join(" "); return n === all ? 0 : n.replace(/^(the|a|an) /, "").startsWith(all) || n.startsWith(all) ? 1 : words.every((w) => n.includes(w)) ? 2 : 3; };
    const here: Target[] = this.own.texts().map(({ path }) => ({ kind: "note", to: address(path), label: path.split("/").at(-1)!, where: path.split("/").slice(0, -1).join(", ") }));
    const named = here.map((t) => ({ t, rank: rank(t.label) })).filter((x) => x.rank < 3);
    for (const p of this.store.papers()) {
      const text = fold(about(p));
      if (words.every((w) => text.includes(w))) named.push({ t: { kind: p.doc ? "document" : "paper", to: `#/papers/${p.id}`, label: p.title, where: credit(p) }, rank: rank(p.title) });
    }
    return named.sort((x, y) => x.rank - y.rank).slice(0, 8).map(({ t }) => t);
  }

  /** The notes outside the books with all the words, in their names or their text. */
  private ownWith(q: Query): Passage[] {
    return this.own.texts().flatMap(({ path, body }) => {
      const name = path.split("/").at(-1)!, text = bare(body), low = fold(`${name}\n${text}`);
      return q.each.every((w) => low.search(w) >= 0) ? [{ to: address(path), where: path.replaceAll("/", ", "), text: excerpt(text, q) }] : [];
    });
  }
  mine(query: string): Passage[] { const q = parseQuery(query); return q ? this.ownWith(q) : []; }

  /** What a link in a note can lead to: your notes, books, chapters, and passages with these words. */
  async targets(query: string, from: string): Promise<Target[]> {
    const words = fold(query.normalize("NFC")).match(/[\p{L}\p{N}]+/gu) ?? [];
    const has = (text: string) => { const t = fold(text); return words.every((w) => t.includes(w)); };
    const out: Target[] = [];
    const kind = (k: Target["kind"], most: number) => { const max = out.length + most; return (t: Omit<Target, "kind">) => { if (out.length < max) out.push({ kind: k, ...t }); return out.length < max; }; };

    let add = kind("note", words.length ? 5 : 8);
    for (const { path } of this.own.texts()) {
      if (`notes/${path}` !== from && has(path) && !add({ to: address(path), label: path.split("/").at(-1)!, where: path.split("/").slice(0, -1).join(", ") || "Notes" })) break;
    }
    add = kind("note", 5);
    for (const n of this.store.notes()) {
      if (`${n.book}/${n.chapter}` === from) continue;
      const book = await this.about(n.book), c = book?.chapters.find((c) => c.id === n.chapter);
      if (book && c && has(`${named(c)} ${book.title} ${book.author}`) && !add({ to: `#/${n.book}/${n.chapter}.notes`, label: book.article || book.slides ? `Notes on ${book.title}` : `Notes on ${c.title}, ${short(book)}`, where: book.article ? "Article" : book.slides ? book.author : named(c) })) break;
    }
    const books = (await Promise.all((words.length ? this.files().map(([id]) => id) : this.lately()).map((id) => this.about(id)))).filter((b) => !!b);
    const ahead = (b: Outline) => (words.length && fold(b.title).replace(/^(the|a|an) /, "").startsWith(words[0]!) ? 0 : 1);
    add = kind("book", 5);
    for (const b of books.filter((b) => has(`${b.title} ${b.author}`)).sort((x, y) => ahead(x) - ahead(y))) if (!add({ to: `#/${b.id}`, label: short(b), where: b.article?.site || b.author })) break;
    for (const doc of [false, true]) {
      add = kind(doc ? "document" : "paper", 5);
      for (const p of this.store.papers()) if (!!p.doc === doc && `papers/${p.id}` !== from && has(about(p)) && !add({ to: `#/papers/${p.id}`, label: p.title, where: credit(p) })) break;
    }
    if (!words.length) return out;

    // The book the note is about comes first.
    add = kind("chapter", 5);
    const own = from.split("/")[0], chapters = books.filter((b) => !b.article && !b.slides).sort((x, y) => Number(y.id === own) - Number(x.id === own));
    look: for (const b of chapters) for (const c of b.chapters) {
      if (has(`${c.label} ${c.title}`) && !add({ to: `#/${b.id}/${c.sections[0]!.id}`, label: `${c.title}, ${short(b)}`, where: c.label || b.author })) break look;
    }
    const q = query.trim().length > 2 ? parseQuery(query) : null;
    if (!q) return out;
    await this.refresh();
    add = kind("passage", 6);
    for (const { n, id } of this.counts(q).slice(0, 6)) {
      const book = await this.about(id);
      for (const p of book ? this.pick(id, n, this.places(n, q, 2), q) : []) {
        if (!add({ to: p.to, label: `“${opening(p.whole, q)}”, ${short(book!)}`, where: p.where })) return out;
      }
    }
    return out;
  }

  /** The books and papers an "@" can mean, by title or author. Without words, the ones read or added last. A note on a book has that book first. */
  async books(query: string, from: string): Promise<Target[]> {
    const words = fold(query.normalize("NFC")).match(/[\p{L}\p{N}]+/gu) ?? [], own = from.split("/")[0]!;
    const ids = words.length ? this.files().map(([id]) => id) : [...new Set([own, ...this.lately()])];
    const all = (await Promise.all(ids.map((id) => this.about(id)))).filter((b) => !!b);
    // Titles that begin with the words, then titles and authors with words that do. Only without any of those, words that have them inside.
    const rank = (b: Outline) => {
      if (!words.length) return 0;
      const title = fold(b.title).replace(/^(the|a|an) /, "");
      return title.startsWith(words.join(" ")) ? 0 : words.every((w) => (fold(`${b.title} ${b.author}`).match(/[\p{L}\p{N}]+/gu) ?? []).some((t) => t.startsWith(w))) ? 1 : 2;
    };
    const found = all.filter((b) => { const t = fold(`${b.title} ${b.author}`); return words.every((w) => t.includes(w)); })
      .map((b) => ({ b, rank: rank(b) })).sort((x, y) => x.rank - y.rank);
    const inside = new Set(this.sheets().map(([id]) => id));
    const papers = this.store.papers().filter((p) => `papers/${p.id}` !== from && words.every((w) => fold(about(p)).includes(w)));
    return [...found.filter((f) => f.rank < 2 || found[0]!.rank === 2).slice(0, 8)
      .map(({ b }): Target => ({ kind: "book", to: `#/${b.id}`, label: short(b), where: b.article?.site || b.author, book: b.id })),
      ...papers.slice(0, words.length ? 6 : 3).map((p): Target => ({ kind: p.doc ? "document" : "paper", to: `#/papers/${p.id}`, label: p.title, where: credit(p), book: inside.has(`papers/${p.id}`) ? `papers/${p.id}` : undefined }))];
  }

  /** What's in a book to refer to: your highlights, its chapters, and passages with these words. */
  async within(id: string, query: string): Promise<Target[]> {
    const book = await this.load(id);
    if (!book) return [];
    const words = fold(query.normalize("NFC")).match(/[\p{L}\p{N}]+/gu) ?? [], out: Target[] = [];
    const has = (text: string) => { const t = fold(text); return words.every((w) => t.includes(w)); };
    const some = (text: string) => { const w = text.split(/\s+/); return w.length > 16 ? `${w.slice(0, 16).join(" ")}…` : text; };
    const kept = this.store.saved(id).highlights.reverse().flatMap((h) => {
      if (h.was !== undefined) return [];
      const c = book.chapters.find((c) => h.section.startsWith(`${c.id}.`)), s = c?.sections.find((s) => s.id === h.section);
      const quote = h.spans.map((s) => s.q.replace(/\s+/g, " ").trim()).filter(Boolean);
      return c && s && quote.length && has(`${quote.join(" ")} ${h.note}`) ? [{ kind: "highlight" as const, to: `#/${id}/${s.id}/${h.spans[0]!.b}`, label: some(quote.join(" ")), where: within(c, s), quote }] : [];
    });
    out.push(...kept.slice(0, words.length ? 12 : 6));
    if (!book.article && !book.paper && !book.slides) out.push(...book.chapters.filter((c) => has(`${c.label} ${c.title}`)).slice(0, words.length ? 6 : 200)
      .map((c) => ({ kind: "chapter" as const, to: `#/${id}/${c.sections[0]!.id}`, label: `${c.title}, ${short(book)}`, where: c.label })));
    const q = query.trim().length > 2 ? parseQuery(query) : null;
    if (!q) return out;
    await this.refresh();
    const n = (this.db.query("SELECT n FROM books WHERE id = ?").get(id) as { n: number } | null)?.n;
    if (n !== undefined) out.push(...this.pick(id, n, this.places(n, q, 12), q).map((p) => ({ kind: "passage" as const, to: p.to, label: `“${opening(p.whole, q)}”, ${short(book)}`, where: p.where })));
    return out;
  }

  /** The notes that link to a chapter, its notes or a passage in it. Without a chapter, the ones elsewhere that link to anything in the book. */
  async linked(id: string, chapter: string): Promise<Backlink[]> {
    return this.linking((l) => [...l.matchAll(LINK)].some(([, b, at = ""]) => b === id && (!chapter || at.startsWith(`${chapter}.`))), `${id}/${chapter}`);
  }
  linkedPaper(id: string): Promise<Backlink[]> { return this.linking((l) => citedIn(l).includes(id) || [...l.matchAll(LINK)].some(([, b, at]) => b === "papers" && at === id), `papers/${id}`); }
  /** The notes that link to one outside the books. */
  linkedNote(path: string): Promise<Backlink[]> { return this.linking((l) => linksIn(l).includes(path), `notes/${path}`); }

  private async linking(here: (line: string) => boolean, but: string): Promise<Backlink[]> {
    const out: Backlink[] = [], papers = new Map(this.store.papers().map((p) => [p.id, p]));
    /** Citations as they read. */
    const spelt = (line: string) => line.replace(/\[[^[\]\n]*@[^[\]\n]*\](?![([])/g, (all) => { const c = readCitation(all); return c?.every((x) => papers.has(x.key)) ? `(${c.map((x) => `${x.before && `${x.before} `}${inText(papers.get(x.key)!, x)}${x.after}`).join("; ")})` : all; });
    const clean = (line: string) => bare(spelt(line).replace(/^[\s>#*+-]*(\d+\. )?(\[[ xX]\] )?/, "")).slice(0, 300);
    /** The line with the link. Under a quote, where the link is only its source, the quote. */
    const first = (body: string) => {
      const lines = body.split("\n"), i = uncoded(body).split("\n").findIndex(here);
      if (i < 0) return undefined;
      const quote = /^>\s*\[(?:\\.|[^\]\\])*\]\([^)\s]*\)\s*$/.test(lines[i]!) && lines.slice(Math.max(0, i - 2), i).findLast((l) => /^>\s*\S/.test(l));
      return clean(quote || lines[i]!);
    };
    for (const n of this.own.texts()) {
      const line = `notes/${n.path}` === but ? undefined : first(n.body);
      if (line !== undefined) out.push({ to: address(n.path), name: n.path.split("/").at(-1)!, book: n.path.split("/").slice(0, -1).join(", "), line });
    }
    for (const n of this.store.notes()) {
      if (`${n.book}/${n.chapter}` === but || but === `${n.book}/`) continue;
      const line = first(n.body);
      const book = line !== undefined && await this.about(n.book), c = book && book.chapters.find((c) => c.id === n.chapter);
      if (book && c) out.push({ to: `#/${n.book}/${n.chapter}.notes`, name: book.article ? book.title : named(c), book: book.article ? book.article.site || "Article" : book.slides ? book.author : short(book), line: line! });
    }
    for (const p of this.store.papers()) {
      const line = `papers/${p.id}` === but ? undefined : first(p.note);
      if (line !== undefined) out.push({ to: `#/papers/${p.id}`, name: p.title, book: credit(p), line });
    }
    return out;
  }

  async close() { this.closed = true; await this.busy?.catch(() => {}); this.db.close(); }
}

/** A note as it reads, with each link's words in place of the link. */
const unlinked = (body: string) => body.replace(/\[((?:\\.|[^\]\\])*)\]\([^)\s]*\)/g, (_, label: string) => label.replace(/\\([[\]\\])/g, "$1"));

/** A note with the cells of each row of a table set apart by commas. */
const untabled = (body: string) => body.replace(/^ {0,3}\|.*$/gm, (line) => (isRules(line) ? "" : cellsOf(line).filter(Boolean).join(", ").replace(/\n/g, " ")));

/** A note without its Markdown. */
const bare = (body: string) => unlinked(untabled(body.replace(/^ *(`{3,}|~{3,}|\$\$ *$).*$/gm, ""))).replace(/^#+ /gm, "").replace(/\\([^\w\s])|\*\*|__|`/g, (_, kept: string = "") => kept);

/** A few words of a passage, from the ones looked for. */
function opening(text: string, q: Query): string {
  const low = fold(text), at = low.search(new RegExp(q.exact.source, "u")), from = Math.max(0, at < 0 ? low.search(new RegExp(q.words.source, "u")) : at);
  const words = text.slice(from).replace(/[“”[\]]/g, "").split(/\s+/), some = words.slice(0, 9).join(" ");
  return words.length > 9 ? `${some.replace(/[,;:.]$/, "")}…` : some;
}
