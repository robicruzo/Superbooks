import { existsSync, readdirSync, statSync } from "node:fs";
import { homedir } from "node:os";
import { join, normalize } from "node:path";
import { mark, TAGS } from "./address";
import { Articles, fetchPage } from "./articles";
import { define } from "./dictionary";
import { lineText, validDraft } from "./draft";
import { bookMarkdown, exportMarkdown, paperMarkdown, fileName, hasNotes } from "./export";
import { Calibre } from "./calibre";
import { Coursebook } from "./due";
import { isbnIn, lookUpBook } from "./isbn";
import { sameBook } from "./same";
import { Epubs, KINDS as BLOCKS } from "./epubs";
import { Problem, problemOf } from "./python";
import { finds, places, Slides, validOrder, validPlace, type Moved } from "./slides";
import { equation } from "./math";
import { Notes, relink, settle, type Settled } from "./notes";
import { marked } from "./marks";
import { outline, type Outline } from "./outline";
import { left, nothing } from "./pace";
import { bibtex, blankPaper, doiIn, everyone, titled, FIELDS, keyFor, KINDS, lookUp, plainCite, type Found, type Pages, type Paper } from "./papers";
import { Pdfs, validPages } from "./pdfs";
import { noteAt } from "./routes";
import { Finder } from "./search";
import { librarySize } from "./size";
import { sameTag, Store } from "./store";
import { flat, hasAll, wordsOf } from "./texts";
import { Trash } from "./trash";
import { Dropped, Silent, validSaying, validVoice, Voice } from "./voice";
import { zip } from "./zip";
import type { ArticleSummary, Book, BookSummary, CalibreBook, Course, Graph, Highlight, Imported, InCourse, Reading, SlideCourse } from "./types";
import type { Word } from "./words";

export const defaultHome = () => process.env.SUPERBOOKS_HOME ?? join(homedir(), ".superbooks");
/** How many whole books stay in memory: the last ones opened. */
const OPEN = 6;
/** How much is read from books before the memory of the ones let go is cleared. Left to itself, that can take hundreds of megabytes. */
const CLEAR = 2 ** 24;
const DIST = join(import.meta.dir, "..", "dist");
const json = (data: unknown, status = 200) => Response.json(data, { status });
const isText = (v: unknown): v is string => typeof v === "string" && v.length < 1_000_000;

function validHighlight(h: any): h is Highlight {
  return h && isText(h.id) && isText(h.section) && isText(h.color) && isText(h.note) && Number.isFinite(h.created)
    && Array.isArray(h.spans) && h.spans.length > 0
    && h.spans.every((s: any) => isText(s?.b) && isText(s?.q) && Number.isInteger(s.s) && Number.isInteger(s.e) && s.s < s.e
      && (s.at === undefined || Number.isInteger(s.p) && Array.isArray(s.at) && s.at.length <= 2000 && s.at.every((r: any) => Array.isArray(r) && r.length === 4 && r.every(Number.isFinite))));
}

function validGraph(g: any): g is Graph {
  return g && isText(g.x) && isText(g.y) && Array.isArray(g.items) && g.items.length <= 60
    && g.items.every((i: any) => ["line", "curve", "point"].includes(i?.t) && isText(i.label) && isText(i.color)
      && Array.isArray(i.p) && i.p.length === { line: 2, curve: 3, point: 1 }[i.t as "line"]
      && i.p.every((q: any) => Array.isArray(q) && q.length === 2 && q.every((n: any) => Number.isFinite(n) && n >= 0 && n <= 100)));
}

function validWord(w: any): w is Word {
  return w && ["id", "word", "def", "pos", "say", "sentence", "form", "from", "at"].every((k) => isText(w[k])) && !!w.word.trim() && !!w.id
    && ["created", "step", "due", "began"].every((k) => Number.isInteger(w[k]) && w[k] >= 0) && typeof w.known === "boolean";
}

function validPaper(p: any): p is Found {
  return p && KINDS.includes(p.kind) && FIELDS.every((k) => isText(p[k])) && !!p.title.trim() && [undefined, true, false].includes(p.doc) && [p.calibre, p.isbn].every((x) => x === undefined || isText(x)) && (!p.url || /^https?:\/\//i.test(p.url))
    && Array.isArray(p.authors) && p.authors.length <= 500 && p.authors.every((a: any) => isText(a?.family) && isText(a.given));
}
/** Only what belongs in the catalogue. */
const paperOf = (p: Found): Found => ({ ...Object.fromEntries(FIELDS.map((k) => [k, p[k].trim()])) as Record<typeof FIELDS[number], string>, kind: p.kind, authors: p.authors.map(({ family, given }) => ({ family, given })), ...(p.doc ? { doc: true } : {}), ...(p.calibre ? { calibre: p.calibre } : {}), ...(isbnIn(p.isbn ?? "") ? { isbn: isbnIn(p.isbn!)! } : {}) });
/** Addresses of the page itself. */
const PLACES = ["add", "documents", "calibre", "export"];

export function serve(port: number, home = defaultHome()) {
  const store = new Store(home);
  const shelf = join(home, "books");
  const articles = new Articles(join(home, "articles"));
  const notes = new Notes(join(home, "notes"));
  const pdfs = new Pdfs(join(home, "papers"));
  { const all = new Set(store.papers().map((p) => p.id)); pdfs.recover((id) => all.has(id), (id) => store.deletionOf(id)); }
  const trash = new Trash(home, store);
  trash.recover(shelf);
  const epubs = new Epubs(home, () => trash.names()), calibre = new Calibre(home), voice = new Voice(home), slides = new Slides(home);
  const open = new Map<string, { at: number; book: Book }>(), outlines = new Map<string, { at: number; book: Promise<Outline | null> }>();
  const bookFile = (id: string) => (/^[\w-]+$/.test(id) ? Bun.file(id.startsWith("article-") ? articles.file(id) : id.startsWith("import-") ? epubs.file(id) : join(shelf, id, "book.json")) : null);

  /** What's written in a deck follows a newer version of it, before anyone can ask for it. */
  const moved: Moved = (b, topics) => { store.resettle(b.id, new Set(b.chapters.flatMap((c) => c.sections.map((s) => s.id))), places(b), finds(b), topics); open.delete(b.id); outlines.delete(b.id); };
  slides.recover(moved);

  let since = 0, later: Timer | undefined;
  /** Clears up after every few books read, and once more when no more are being read. */
  function tidy(bytes: number) {
    const clear = () => { since = 0; Bun.gc(true); };
    clearTimeout(later);
    if ((since += bytes) > CLEAR) clear(); else later = setTimeout(clear, 1000);
  }

  /** A whole book. Going through many of them, "keep" is false, so the ones being read stay open. */
  async function load(id: string, keep = true): Promise<Book | null> {
    if (id.startsWith("papers/")) { const p = store.papers().find((p) => `papers/${p.id}` === id); return p ? pdfs.book(p) : null; }
    const file = bookFile(id);
    if (!file || !(await file.exists())) return null;
    const at = file.lastModified, hit = open.get(id), book = hit?.at === at ? hit.book : (await file.json()) as Book;
    if (book !== hit?.book) { if (epubs.has(id)) book.id = id; tidy(file.size); }
    if (keep) {
      open.delete(id);      // so the last one opened is last in the map
      open.set(id, { at, book });
      if (open.size > OPEN) open.delete(open.keys().next().value!);
    }
    return book;
  }

  /** What there is to know of a book without its text. Asked for twice at once, the book is read once. */
  async function about(id: string): Promise<Outline | null> {
    const file = bookFile(id);
    if (file && !(await file.exists())) return null;
    const at = file?.lastModified ?? 0, hit = outlines.get(id);
    if (file && hit?.at === at) return hit.book;
    const book = load(id, false).then((b) => b && outline(b));
    if (!file) return book;
    const kept = { at, book }, drop = () => { if (outlines.get(id) === kept) outlines.delete(id); };
    outlines.set(id, kept);
    book.then((b) => { if (!b) drop(); }, drop);      // one that couldn't be read is tried again
    return book;
  }

  const finder = new Finder(home, store, notes, load, about, () => [
    ...(existsSync(shelf) ? readdirSync(shelf) : []).map((id) => [id, join(shelf, id, "book.json")] as [string, string]),
    ...articles.ids().map((id) => [id, articles.file(id)] as [string, string])],
    () => store.papers().filter((p) => existsSync(pdfs.text(p.id))).map((p) => [`papers/${p.id}`, pdfs.text(p.id)]));
  const warm = setTimeout(() => void finder.refresh().then(summaries).catch((e) => console.error("Search:", e)), 3000);

  const folderOf = (b: Book | Outline, moved = store.shelved()) => (moved.get(b.id) ?? b.folder) || undefined;

  /** Every folder, with the ones that hold it. */
  const allFolders = (books: BookSummary[]) => [...new Set([...store.folders(), ...books.map((b) => b.folder ?? "")].filter(Boolean)
    .flatMap((f) => f.split("/").map((_, i, parts) => parts.slice(0, i + 1).join("/"))))].sort();

  /** Makes, renames or deletes a folder, or moves books. Deleting one moves what it holds up a level. */
  async function arrange(body: any): Promise<Response> {
    const books = await summaries(), folders = allFolders(books);
    const same = (a: string, b: string) => a.toLowerCase() === b.toLowerCase();
    const named = (n: unknown): n is string => typeof n === "string" && n === n.trim() && n.length > 0 && n.length <= 80 && !n.includes("/");
    const at = body?.folder;
    const join = (up: string, name: string) => (up ? `${up}/${name}` : name);
    if (body?.do === "move") {
      const to = Object.entries(body.books ?? {}) as [string, string][];
      if (!to.every(([id, f]) => books.some((b) => b.id === id) && (f === "" || folders.includes(f)))) return json({ error: "Bad request" }, 400);
      store.arrange(to, folders);      // so a folder stays when its last book leaves
    } else if (body?.do === "make") {
      if (!named(body.name) || (at !== "" && !folders.includes(at))) return json({ error: "Bad request" }, 400);
      const path = join(at, body.name);
      if (folders.some((f) => same(f, path))) return json({ error: "Taken" }, 409);
      store.arrange([], [...folders, path]);
    } else if (body?.do === "rename" || body?.do === "delete") {
      if (!folders.includes(at) || (body.do === "rename" && !named(body.name))) return json({ error: "Bad request" }, 400);
      const up = at.split("/").slice(0, -1).join("/"), path = body.do === "rename" ? join(up, body.name) : up;
      if (body.do === "rename" && folders.some((f) => f !== at && same(f, path))) return json({ error: "Taken" }, 409);
      const within = (f = "") => f === at || f.startsWith(`${at}/`);
      const moved = (f: string) => (f === at ? path : join(path, f.slice(at.length + 1)));
      store.arrange(books.filter((b) => within(b.folder)).map((b) => [b.id, moved(b.folder!)]), folders.map((f) => (within(f) ? moved(f) : f)));
    } else return json({ error: "Bad request" }, 400);
    const now = await summaries();
    return json({ books: now, folders: allFolders(now) });
  }

  /** The versions a note may have been written from. A tab that's older than this server sends the text itself. */
  const versions = (was: unknown, own = false): string[] | undefined => (isText(was) ? [own ? was : mark(was)] : Array.isArray(was) && was.length < 1000 && was.every((m) => isText(m) && m.length < 40) ? was : undefined);
  /** Keeps the version that's there, when it's not one this was written from. */
  const guard = (title: string, now: string, body: any): Settled => { const was = versions(body.was); return was ? settle(now, body.body, was, body.recovered === true, (text) => notes.keep(title, text)) : {}; };

  const validTag = (t: unknown): t is string => typeof t === "string" && t === t.trim() && t.length > 0 && t.length <= 40 && !t.includes(",");
  const catalogue = (): Paper[] => { const groups = store.tagged("paper_groups"); return store.papers().map((p) => ({ ...p, pdf: pdfs.at(p.id), groups: groups.get(p.id) ?? [] })); };
  /** Puts a tag on several books, renames it or takes it away. The same for a group of papers. */
  async function retag(body: any, papers = false): Promise<Response> {
    const all = async () => (papers ? catalogue() : summaries()), of = papers ? "paper_groups" : "tags";
    const books = (await all()).map((b) => ({ id: b.id, tags: ("groups" in b ? b.groups : (b as BookSummary).tags) ?? [] })), has = (t: string) => books.filter((b) => b.tags.some((x) => sameTag(x, t))).map((b) => b.id);
    const tag = body?.tag;
    if (!validTag(tag)) return json({ error: "Bad request" }, 400);
    if (body.do === "set" && Array.isArray(body.books) && body.books.every((id: unknown) => books.some((b) => b.id === id))) {
      if (books.some((b) => body.books.includes(b.id) && b.tags.length >= TAGS && !b.tags.some((x) => sameTag(x, tag)))) return json({ error: "Too many" }, 422);
      store.setTagged(tag, body.books, of);
    }
    else if (body.do === "delete" && has(tag).length) store.setTagged(tag, [], of);
    else if (body.do === "rename" && validTag(body.name) && has(tag).length) {
      if (!sameTag(tag, body.name) && has(body.name).length) return json({ error: "Taken" }, 409);
      store.setTagged(tag, has(tag), of, body.name);
    } else return json({ error: "Bad request" }, 400);
    return json(await all());
  }

  /** The title of a section, or of the first one. A chapter's opening goes by the chapter's name. */
  const named = (b: Outline, section: string | null) => (b.chapters.flatMap((c) => c.sections).find((s) => s.id === section) ?? b.chapters[0]?.sections[0])?.title;

  async function summaries(): Promise<BookSummary[]> {
    const out: BookSummary[] = [], moved = store.shelved(), read = store.lastRead(), spent = store.spent(), stars = store.stars(), tagged = store.tagged(), been = store.progress();
    for (const id of existsSync(shelf) ? readdirSync(shelf).sort() : []) {
      const b = await about(id);
      if (!b) continue;
      const ids = new Set(b.chapters.flatMap((c) => c.sections.filter((s) => !s.extra).map((s) => s.id)));
      const done = been.done(id), at = been.last(id), last = at?.section ?? null;
      out.push({ id, title: b.title, author: b.author, edition: b.edition, sections: ids.size,
        done: done.filter((s) => ids.has(s)).length, last, reference: b.reference, folder: folderOf(b, moved), star: stars.has(id), tags: tagged.get(id) ?? [],
        course: b.course && { ...b.course, next: named(b, last) ?? "" }, slides: b.slides,
        programming: b.programming && { ...b.programming, next: named(b, last) ?? "" },
        added: statSync(join(shelf, id)).birthtimeMs, read: read.get(id) ?? null,
        words: b.size.words, left: left(b.size, new Set(done), last, at?.block ?? null), paragraph: b.size.paragraph, time: spent.get(id) ?? nothing() });
    }
    return out;
  }

  /** A book on the shelf that seems to be the one being imported. */
  async function twin(b: Book, sha: string): Promise<Imported["twin"]> {
    let near: Imported["twin"] = null;
    for (const id of existsSync(shelf) ? readdirSync(shelf) : []) {
      const o = await about(id);
      if (!o) continue;
      const is = { id, title: o.title, author: o.author, same: o.epub === sha };
      if (is.same) return is;
      if (sameBook(b, o)) near ??= is;
    }
    return near;
  }
  /** Calibre's catalogue, its covers, and a book of its on the way in: an EPUB to the shelf, a PDF to your documents. */
  async function fromCalibre(req: Request, id: string, item: string): Promise<Response> {
    try {
      if (!id && req.method === "GET") {
        const all = calibre.list();
        if (!all) return json({ problem: "none" });
        const shelved = (await Promise.all((existsSync(shelf) ? readdirSync(shelf) : []).map(about))).flatMap((o) => (o ? [{ id: o.id, calibre: o.calibre, title: o.title, author: o.author }] : []));
        const known = new Map(shelved.flatMap((o) => (o.calibre ? [[o.calibre, o.id] as const] : []))), others = shelved.filter((o) => !o.calibre);
        const papers = store.papers(), from = new Map(papers.flatMap((p) => (p.calibre ? [[p.calibre, p.id] as const] : []))), rest = papers.filter((p) => !p.calibre).map((p) => ({ id: p.id, title: p.title, author: everyone(p.authors) }));
        return json({ books: all.map(({ uuid, path: _, name: __, pdfName: ___, authors: ____, year: _____, isbn: ______, ...b }): CalibreBook => {
          const paper = b.pdf ? from.get(uuid) ?? rest.find((p) => sameBook(b, p))?.id : undefined;
          return { ...b, here: paper ? `papers/${paper}` : known.get(uuid) ?? others.find((o) => sameBook(b, o))?.id };
        }) });
      }
      const book = /^\d{1,15}$/.test(id) ? calibre.find(Number(id)) : undefined;
      if (book && item === "cover" && req.method === "GET") {
        const file = calibre.picture(book);
        if (file) return new Response(Bun.file(file), { headers: { "Content-Type": "image/jpeg", "X-Content-Type-Options": "nosniff", "Cache-Control": "max-age=86400" } });
      }
      if (book && item === "pdf") {
        const file = calibre.pdf(book);
        if (!file) return json({ problem: "gone" }, 404);
        // Which file it is, so that the text read from one isn't kept with another that took its place.
        const version = () => { try { const s = statSync(file); return `"${s.ino}-${s.size}-${s.mtimeMs}"`; } catch { return ""; } };
        if (req.method === "GET") return new Response(Bun.file(file), { headers: { "content-type": "application/pdf", "x-content-type-options": "nosniff", "cache-control": "no-store", etag: version() } });
        if (req.method === "PUT") {
          const read = req.headers.get("if-match"), same = () => !!read && version() === read;
          const pages = await req.json().catch(() => null);
          if (!validPages(pages)) return json({ error: "Bad request" }, 400);
          if (!Buffer.from(await Bun.file(file).slice(0, 1024).arrayBuffer()).includes("%PDF-")) return json({ problem: "kind" }, 422);
          if (!same()) return json({ problem: "changed" }, 409);
          const had = store.papers().find((p) => p.calibre === book.uuid);
          if (had) return json({ had: had.id });
          const paper = enter({ ...blankPaper(), kind: "other", title: book.title, authors: book.authors, year: book.year, doc: true, calibre: book.uuid, ...(book.isbn ? { isbn: book.isbn } : {}) });
          // It isn't kept without its PDF.
          let kept = false;
          try { kept = await pdfs.put(paper.id, Bun.file(file), pages, same); } finally { if (!kept) store.unlist(paper.id); }
          if (!kept) return json({ problem: "changed" }, 409);
          return json({ paper: { ...paper, pdf: pdfs.at(paper.id) } });
        }
      }
      if (book && !item && req.method === "PUT") {
        const file = calibre.epub(book);
        if (!file) return json({ problem: "gone" }, 404);
        return json({ id: await epubs.begin({ file, title: book.title, author: book.author, cover: calibre.picture(book), calibre: book.uuid }, book.title) });
      }
      return json({ error: "Not found" }, 404);
    } catch (e) {
      const problem = problemOf(e);
      if (problem === "broken") console.error("Calibre:", e);
      return req.method === "PUT" ? json({ problem }, 422) : json({ problem: "busy" });
    }
  }
  const inCourses = async () => (await Promise.all((existsSync(shelf) ? readdirSync(shelf).sort() : []).map(about))).filter((b) => !!b?.course) as Outline[];
  const coursebook = new Coursebook(home, store, inCourses);
  const inSame = (a: Course, b: Course) => a.term === b.term && a.code.toLowerCase() === b.code.toLowerCase();
  /** A course as it's written where there is something in it already. */
  const theirs = (all: Outline[], { code, term }: Course): Course => all.find((b) => inSame(b.course!, { code: code.trim(), term }))?.course ?? { code: code.trim(), term };
  /** Which version of a deck is in its course. */
  const version = (id: string) => { try { return String(statSync(join(shelf, id, "book.json")).mtimeMs); } catch { return ""; } };
  /** A book as it is now, and not as it was when it began to be read. */
  async function current(id: string): Promise<Book | null> {
    for (;;) { const b = await load(id); if (!b || open.get(id)?.at === bookFile(id)!.lastModified) return b; }
  }
  /** Decks of slides from when they're chosen until they're in a course. */
  async function decks(req: Request, id: string, item: string, name: string, params: URLSearchParams): Promise<Response> {
    const missing = () => json({ error: "Not found" }, 404), { method } = req;
    if (!id && method === "GET") {
      const all = new Map<string, SlideCourse>();
      for (const b of await inCourses()) {
        const { code, term } = b.course!, k = `${code} ${term}`.toLowerCase(), course = all.get(k) ?? { code, term, decks: [] };
        all.set(k, course);
        if (b.slides) course.decks.push({ id: b.id, rev: version(b.id), title: b.title, ...b.chapters[0]!.deck! });
      }
      return json({ decks: slides.list(), courses: [...all.values()] });
    }
    if (!id && method === "PUT") {
      try { return json({ deck: await slides.begin(req, (params.get("name") ?? "").slice(0, 300)) }); }
      catch (e) { const problem = problemOf(e); if (problem === "broken") console.error("Slides:", e); return json({ problem }, 422); }
    }
    if (id === "add" && method === "PUT") {
      const order = await req.json().catch(() => null);
      if (!validOrder(order)) return json({ error: "Bad request" }, 400);
      try {
        return json({ ids: await slides.add(order, async () => {
          const all = await inCourses(), course = theirs(all, order), taken = trash.names();
          if (order.decks.some((d) => d.replaces && !(version(d.replaces) === d.was && all.some((b) => b.slides && b.id === d.replaces && inSame(b.course!, course))))) throw new Problem("changed");
          return { ...course, to: order.decks.map((d) => {
            if (d.replaces) return d.replaces;
            const stem = `slides-${`${course.code} ${d.name}`.normalize("NFKD").toLowerCase().replace(/[^a-z0-9]+/g, "-").slice(0, 80).replace(/^-|-$/g, "")}`;
            let id = stem;
            for (let n = 2; taken.has(id) || existsSync(join(shelf, id)); n++) id = `${stem}-${n}`;
            taken.add(id);
            return id;
          }) };
        }, moved) });
      } catch (e) { const problem = problemOf(e); if (problem === "broken") console.error("Slides:", e); return json({ problem }, problem === "changed" ? 409 : 500); }
    }
    if (!slides.has(id)) return missing();
    if (method === "DELETE" && !item) { slides.drop(id); return json({ ok: true }); }
    if (method === "PUT" && item === "page" && /^[1-9]\d{0,3}$/.test(name)) return await slides.draw(id, name, req) ? json({ ok: true }) : json({ error: "Bad request" }, 400);
    if (method === "GET" && (item === "page" && /^\d{1,4}$/.test(name) || item === "fig" && /^\w+\.(png|gif|jpg)$/.test(name))) {
      const f = Bun.file(item === "page" ? slides.page(id, name) : slides.fig(id, name));
      if (await f.exists()) return new Response(f, { headers: { "x-content-type-options": "nosniff", "cache-control": "no-cache" } });
    }
    return missing();
  }
  /** An EPUB from when it's chosen until it's on the shelf. */
  async function importing(req: Request, id: string, item: string, block: string, params: URLSearchParams): Promise<Response> {
    const missing = () => json({ error: "Not found" }, 404), { method } = req;
    if (!id && method === "GET") return json(await Promise.all(epubs.list().map(async (i) => ({ ...i, title: i.state === "ready" ? (await about(i.id))?.title : undefined }))));
    if (!id && method === "PUT") {
      try { return json({ id: await epubs.begin(req, (params.get("name") ?? "").slice(0, 300)) }); }
      catch (e) { return json({ problem: problemOf(e) }, 422); }
    }
    if (method === "GET" && !item) { const now = await epubs.info(id, twin); return now ? json(now) : missing(); }
    if (method === "DELETE" && !item) { epubs.drop(id); open.delete(id); outlines.delete(id); return json({ ok: true }); }
    if (!epubs.has(id)) return missing();
    if (method === "GET" && item === "block") { const b = await epubs.block(id, block); return b ? json(b) : missing(); }
    if (method === "GET" && item === "cover") {
      const title = params.get("title") ?? "", author = params.get("author") ?? "";
      if (!Epubs.look(block) || title.length > 300 || author.length > 300) return json({ error: "Bad request" }, 400);
      return epubs.draw(block, title, author, 240).then((png) => new Response(png, { headers: { "Content-Type": "image/png", "Cache-Control": "no-cache" } }), (e) => { console.error("Import:", e); return json({ error: "Not drawn" }, 500); });
    }
    if (method !== "PUT") return missing();
    const body = await req.json().catch(() => null) as any;
    // The preview that was on the screen. Another tab may have changed it since.
    const seen = isText(body?.seen) ? body.seen : undefined, refused = (e: unknown) => { console.error("Import:", e); return null; };
    if ((item === "cut" || item === "join") && Array.isArray(body?.sections) && body.sections.every(isText)) {
      const done = await epubs.correct(id, { what: item, sections: body.sections }, seen).catch(refused);
      return done === "changed" ? json({ error: "Changed" }, 409) : done ? json({ ...done, now: await epubs.info(id, twin) }) : json({ error: "Not changed" }, 409);
    }
    if (item === "undo" || item === "fix" && isText(body?.block) && BLOCKS.includes(body.kind)) {
      const done = await epubs.correct(id, item === "undo" ? "undo" : { block: body.block, kind: body.kind, all: body.all === true }, seen).catch(refused);
      return done === "changed" ? json({ error: "Changed" }, 409) : done ? json({ ...done, now: await epubs.info(id, twin) }) : json({ error: "Not changed" }, 409);
    }
    if (item === "add" && ["title", "author", "folder"].every((k) => isText(body?.[k]) && body[k].length <= 300) && body.title.trim() && (body.cover === undefined || body.cover === "own" || Epubs.look(body.cover)) && (!body.folder || allFolders(await summaries()).includes(body.folder))) {
      let to: { id: string } | "changed" | null;
      try { to = await epubs.add(id, { title: body.title.trim(), author: body.author.trim(), folder: body.folder, cover: body.cover ?? "own" }, seen); }
      catch (e) { console.error("Import:", e); return json({ error: "Not saved" }, 500); }
      if (to === "changed") return json({ error: "Changed" }, 409);
      open.delete(id); outlines.delete(id);
      return to ? json({ id: to.id }) : missing();
    }
    return json({ error: "Bad request" }, 400);
  }

  /** Books with their names in a zip file, in the folders they're kept in. The whole library also has the articles. */
  async function* pack(what: string, folder: string, origin: string): AsyncGenerator<[string, string]> {
    const taken = new Set<string>();
    const name = (dir: string, title: string) => {
      const base = [...dir.split("/").filter(Boolean).map(fileName), fileName(title)].join("/");
      let path = `${base}.md`;
      for (let n = 2; taken.has(path.toLowerCase()); n++) path = `${base} (${n}).md`;
      taken.add(path.toLowerCase());
      return path;
    };
    const top = folder.split("/").at(-1)!, moved = store.shelved();
    for (const id of [...existsSync(shelf) ? readdirSync(shelf).sort() : [], ...folder ? [] : articles.ids()]) {
      const b = await load(id, false);
      if (!b) continue;
      const kept = b.article ? "Articles" : b.course ? `Courses/${b.course.term}${b.slides ? `/${b.course.code} slides` : ""}` : b.programming ? "Programming" : folderOf(b, moved) ?? "";
      if (folder && kept !== folder && !kept.startsWith(`${folder}/`)) continue;
      const saved = store.saved(id);
      if (what === "notes" && !hasNotes(saved)) continue;
      yield [name(folder ? top + kept.slice(folder.length) : kept, b.title), what === "notes" ? exportMarkdown(b, saved, "", origin) : bookMarkdown(b)];
    }
    if (what === "notes" && !folder) for (const p of store.papers()) {
      const { highlights } = store.saved(`papers/${p.id}`);
      if (p.note.trim() || highlights.length) yield [name(p.doc ? "Documents" : "Papers", p.title), paperMarkdown(p, highlights, origin)];
    }
  }

  /** What you're in the middle of, the latest first. */
  async function reading(most = 4): Promise<Reading[]> {
    const out: Reading[] = [], documents = new Set(store.papers().filter((p) => p.doc).map((p) => `papers/${p.id}`)), been = store.progress();
    for (const { book: id, section, block } of store.recent()) {
      const b = await about(id), c = b?.chapters.find((c) => c.sections.some((s) => s.id === section)), s = c?.sections.find((s) => s.id === section);
      if (!b || !c || !s) continue;
      const done = new Set(been.done(id));
      if (!b.reference && b.chapters.every((c) => c.sections.every((s) => s.extra || done.has(s.id)))) continue;
      const part = s.title === c.title ? "" : /^(\d+|[IVXLC]+)$/.test(s.title) ? `section ${s.title}` : s.title;
      out.push({ id, title: b.title, slides: b.slides, site: b.paper ? `${documents.has(id) ? "Document" : "Paper"}, ${s.title.toLowerCase()}` : b.article && (b.article.site || "Article"), course: b.course?.code ?? b.programming?.about, section, block: block ?? "", where: b.article ? "" : b.slides ? s.title : [c.label || c.title, part].filter(Boolean).join(", ") });
      if (out.length === most) break;
    }
    return out;
  }

  /** Newest first. A query looks through the whole text. */
  async function kept(query: string): Promise<ArticleSummary[]> {
    const words = wordsOf(query);
    const out: ArticleSummary[] = [], been = store.progress();
    for (const id of articles.ids()) {
      const b = await load(id, false);
      if (!b?.article) continue;
      const text = () => flat([b.title, b.author, b.article!.site, ...b.chapters[0]!.sections[0]!.blocks.map((x) => lineText(x as any))].join("\n"));
      if (words.length && !hasAll(text(), words)) continue;
      out.push({ id, title: b.title, author: b.author, ...b.article, done: been.done(id).length > 0 });
    }
    return out.sort((a, b) => b.added - a.added);
  }

  /** The notes outside the books, and the books that have notes of their own. */
  async function vault() {
    const books: { id: string; title: string }[] = [];
    for (const id of new Set(store.notes().map((n) => n.book))) { const b = await about(id); if (b) books.push({ id, title: b.article || b.slides ? b.title : b.title.split(":")[0]! }); }
    return { ...notes.all(), books: books.sort((a, b) => a.title.localeCompare(b.title)) };
  }
  /** Makes, moves, pins or deletes a note or folder. */
  async function tend(b: any): Promise<Response> {
    const bad = () => json({ error: "Bad request" }, 400), what = b?.what;
    if (what !== "note" && what !== "folder" || !isText(b.path)) return bad();
    let path = b.path as string, trash: string | null = null;
    if (b.do === "make") {
      const made = notes.make(what, path, b.name);
      if (made === null) return bad();
      path = made;
    } else if (b.do === "move") {
      const done = notes.move(what, path, b.to);
      if (done === "taken") return json({ error: "Taken" }, 409);
      if (!done) return bad();
      store.rewrite((text) => relink(text, what, path, b.to));
      path = b.to;
    } else if (b.do === "delete") {
      if (!(trash = notes.drop(what, path))) return bad();
    } else if (b.do === "restore") {
      const back = notes.restore(what, b.trash, path);
      if (!back) return bad();
      path = back;
    } else if (b.do === "pin" && typeof b.on === "boolean") notes.pin(what, path, b.on);
    else return bad();
    return json({ ...await vault(), path, trash });
  }

  /** Adds a paper by its DOI, or one filled in by hand. */
  async function addPaper(body: any): Promise<Response> {
    let found: Found;
    if (isText(body?.doi) && !body.title) {
      const doi = doiIn(body.doi), had = () => store.papers().find((p) => p.doi === doi);
      if (!doi) return json({ error: "No DOI" }, 400);
      if (had()) return json({ had: had()!.id });
      const now = await lookUp(doi);
      if (now === "unknown") return json({ error: "Unknown DOI" }, 404);
      if (now === "offline") return json({ error: "No answer" }, 502);
      if (had()) return json({ had: had()!.id });      // asked for twice
      found = now;
    } else if (Array.isArray(body?.dois) && body.dois.length <= 5 && body.dois.every(isText) && isText(body.page)) {
      // From a PDF: the first of its DOIs with a title that's on its first pages.
      let now: Found | undefined, down = false;
      for (const doi of body.dois.flatMap((d: string) => doiIn(d) ?? []) as string[]) {
        const had = store.papers().find((p) => p.doi === doi);
        if (had && titled(had.title, body.page)) return json({ had: had.id });
        const got = had ? "unknown" : await lookUp(doi);
        if (got === "offline") down = true;
        else if (got !== "unknown" && titled(got.title, body.page)) { now = got; break; }
      }
      if (!now) return json({ error: "Unknown" }, down ? 502 : 404);
      found = now;
    } else if (validPaper(body)) found = paperOf(body);
    else return json({ error: "Bad request" }, 400);
    const had = found.doi && store.papers().find((p) => p.doi === found.doi);
    return json(had ? { had: had.id } : { paper: enter(found) });
  }
  /** Puts it in the catalogue, at an address of its own. */
  function enter(found: Found): Paper {
    const all = store.papers(), paper = { ...found, id: store.oldKey(found) ?? keyFor(found, (id) => PLACES.includes(id) || all.some((p) => p.id === id) || store.retired(id)), added: Date.now(), note: "" };
    store.newPaper(paper);
    return paper;
  }

  /** Deletes a paper, and says how to ask for it back. */
  function dropPaper(id: string): Response {
    const trash = store.dropPaper(id);
    if (!trash) return json({ error: "Not found" }, 404);
    try { pdfs.drop(id, trash); } catch (e) { pdfs.restore(id, trash); store.undropPaper(trash); throw e; }
    return json({ trash });
  }
  function undropPaper(trash: unknown): Response {
    const id = typeof trash === "string" && store.dropped(trash);
    if (!id) return json({ error: "Not found" }, 404);
    if (store.papers().some((p) => p.id === id)) return json({ error: "Taken" }, 409);
    // Its PDF first. If this is cut off, it goes back to where it was at the next start.
    store.undoing(id, trash as string);
    try { pdfs.restore(id, trash as string); store.undropPaper(trash as string); } catch (e) { pdfs.unrestore(id, trash as string); throw e; }
    return json({ paper: catalogue().find((p) => p.id === id) });
  }

  /** Whether the paper at an address is the one that a page means. It may have been deleted and added again since, and then it isn't. */
  const meant = (req: Request, id: string) => { const p = store.papers().find((p) => p.id === id), of = req.headers.get("x-paper"); return !!p && (of === null || of === String(p.added)); };

  /** A paper's PDF, the text that was read from it, and what you marked in it. */
  async function paperPdf(req: Request, id: string, item: string, mark: string): Promise<Response> {
    const own = `papers/${id}`, put = req.method === "PUT";
    if (!meant(req, id)) return json({ error: "Not found" }, 404);
    if (item === "pdf" && req.method === "GET" && pdfs.at(id)) return new Response(Bun.file(pdfs.file(id)), { headers: { "content-type": "application/pdf", "x-content-type-options": "nosniff" } });
    if (item === "marks" && req.method === "GET") {
      const { highlights, last, at } = store.saved(own), text = pdfs.book(store.papers().find((p) => p.id === id)!);
      return json({ highlights, last, at, letters: text ? text.chapters[0]!.sections.reduce((n, s) => n + s.blocks.reduce((m, b) => m + (b.t === "p" ? b.r[0]![0].length : 0), 0), 0) : null });
    }
    if (item === "highlights" && req.method === "DELETE") { store.deleteHighlight(own, mark); return json({ ok: true }); }
    if (item === "pdf" && put) {
      // With its text, when they come together.
      const form = req.headers.get("content-type")?.startsWith("multipart/form-data") ? await req.formData().catch(() => null) : undefined, file = form?.get("pdf"), said = form?.get("text");
      if (form === null || form && !(file instanceof Blob && typeof said === "string")) return json({ error: "Bad request" }, 400);
      let pages: unknown;
      try { pages = form && JSON.parse(said as string); } catch { /* it isn't valid then */ }
      if (form && !validPages(pages)) return json({ error: "Bad request" }, 400);
      const bytes = new Uint8Array(await (form ? file as Blob : req).arrayBuffer());
      if (!Buffer.from(bytes.subarray(0, 1024)).includes("%PDF-")) return json({ error: "Not a PDF" }, 400);
      // The paper may have been deleted while this came in.
      if (!await pdfs.put(id, bytes, pages as Pages | undefined, () => meant(req, id))) return json({ error: "Not found" }, 404);
      return json({ pdf: pdfs.at(id) });
    }
    const body = put && await req.json().catch(() => null) as any;
    if (item === "highlights" && validHighlight(body) && body.id === mark && /^p\.\d+$/.test(body.section)) store.putHighlight(own, body);
    else if (item === "last" && /^p\.\d+$/.test(body?.section) && /^y-?\d+$/.test(body.block)) store.setLast(own, body.section, body.block);
    else return json({ error: put ? "Bad request" : "Not found" }, put ? 400 : 404);
    return json({ ok: true });
  }

  async function api(req: Request, path: string[], { searchParams: params, origin }: URL): Promise<Response> {
    const [kind, id = "", item = ""] = path;
    if (kind === "ping") return json({ app: "superbooks" });
    if (kind === "books" && !id && req.method === "GET") return json(await summaries());
    if (kind === "books" && !id && req.method === "PUT") {
      const back = trash.restore(shelf, (await req.json().catch(() => null) as any)?.restore);
      return back === "taken" ? json({ error: "Taken" }, 409) : back ? json(back) : json({ error: "Not found" }, 404);
    }
    if (kind === "books" && !item && req.method === "PUT") {      // only a deck can be renamed, or moved to another course
      const to = await req.json().catch(() => null), b = /^[\w-]+$/.test(id) ? await about(id) : null;
      if (!b?.slides) return json({ error: "No such deck" }, 404);
      if (!validPlace(to)) return json({ error: "Bad request" }, 400);
      try { await slides.place(join(shelf, id), { title: to.title.trim(), ...theirs((await inCourses()).filter((o) => o.id !== id), to) }); }
      catch (e) { if (problemOf(e) === "gone") return json({ error: "No such deck" }, 404); throw e; }
      open.delete(id); outlines.delete(id);
      return json({ ok: true });
    }
    if (kind === "course" && id && req.method === "GET") {
      const b = /^[\w-]+$/.test(id) ? await about(id) : null;
      return json(b?.course ? (await inCourses()).filter((o) => inSame(o.course!, b.course!)).map(({ id, title, slides }): InCourse => ({ id, title, slides })) : []);
    }
    if (kind === "books" && !item && req.method === "DELETE") {
      const folders = allFolders(await summaries());
      if (!/^[\w-]+$/.test(id) || !existsSync(join(shelf, id, "book.json"))) return json({ error: "No such book" }, 404);
      const name = id.startsWith("slides-") ? await slides.alone(() => existsSync(join(shelf, id, "book.json")) && trash.drop(shelf, id)) : trash.drop(shelf, id);
      if (!name) return json({ error: "No such book" }, 404);
      voice.clear(id);
      store.arrange([], folders);      // so a folder stays when its last book leaves
      open.delete(id); outlines.delete(id);
      return json({ trash: name });
    }
    if (kind === "folders" && !id) {
      if (req.method === "GET") return json(allFolders(await summaries()));
      if (req.method === "PUT") return arrange(await req.json().catch(() => null));
    }
    if (kind === "tags" && !id) {
      if (req.method === "GET") return json(store.tags());
      if (req.method === "PUT") return retag(await req.json().catch(() => null));
    }
    if (kind === "groups" && !id && req.method === "PUT") return retag(await req.json().catch(() => null), true);
    if (kind === "time" && !id && req.method === "GET") return json(store.spentInAll());
    if (kind === "size" && !id && req.method === "GET") return json(await librarySize(home));
    if (kind === "export" && !id && req.method === "GET") {
      const what = params.get("what") ?? "", folder = params.get("folder") ?? "";
      if (!["notes", "text"].includes(what) || folder && !allFolders(await summaries()).includes(folder)) return json({ error: "Bad request" }, 400);
      const files = pack(what, folder, origin), first = await files.next();
      if (first.done) return json({ error: "Nothing to export" }, 404);
      if (params.has("check")) return json({ ok: true });
      const all = (async function* () { yield first.value; yield* files; })();
      const file = `${fileName(folder.split("/").at(-1) || "Library")} - ${what === "notes" ? "notes" : "full text"}.zip`;
      return new Response(zip(all), { headers: { "content-type": "application/zip", "content-disposition": `attachment; filename="export.zip"; filename*=UTF-8''${encodeURIComponent(file)}` } });
    }
    if (kind === "reading" && !id && req.method === "GET") return json(await reading());
    if (kind === "find" && !id && req.method === "GET") {
      const most = Number(params.get("most")) || 12;
      return json(await finder.find((params.get("q") ?? "").slice(0, 200), Math.min(most, 1000), params.get("in") ?? ""));
    }
    if (kind === "targets" && !id && req.method === "GET") return json(await finder.targets((params.get("q") ?? "").slice(0, 200), params.get("from") ?? ""));
    if (kind === "mention" && (!item || id === "papers") && req.method === "GET") {
      const q = (params.get("q") ?? "").slice(0, 200);
      return json(await (id ? finder.within(item ? `${id}/${item}` : id, q) : finder.books(q, params.get("from") ?? "")));
    }
    if (kind === "define" && req.method === "GET") return json(isText(id) && id.length < 100 ? define(id) : null);
    if (kind === "words") {
      if (req.method === "GET") return json(store.words());
      if (req.method === "DELETE" && id) { store.deleteWord(id); return json({ ok: true }); }
      if (req.method !== "PUT") return json({ error: "Not found" }, 404);
      const body = await req.json().catch(() => null) as any;
      if (id) {
        if (!validWord(body) || body.id !== id) return json({ error: "Bad request" }, 400);
        store.putWords([body]);
        return json({ ok: true });
      }
      // Several at once, from an import. Missing meanings are looked up.
      if (!Array.isArray(body) || body.length > 200 || !body.every(validWord)) return json({ error: "Bad request" }, 400);
      for (const w of body) {
        if (w.def.trim() && w.say) continue;
        const found = w.word.length < 60 ? define(w.word) : null;
        if (!found) continue;
        w.say ||= found.say;
        if (!w.def.trim()) { w.def = found.senses[0]!.def; w.pos = found.senses[0]!.pos; }
      }
      store.putWords(body);
      return json(body);
    }
    if (kind === "math" && !id && req.method === "PUT") {
      const body = await req.json().catch(() => null) as any;
      if (!Array.isArray(body) || body.length > 100 || !body.every((e) => Array.isArray(e) && isText(e[0]) && e[0].length <= 10_000 && typeof e[1] === "boolean")) return json({ error: "Bad request" }, 400);
      return json(await Promise.all(body.map(equation)));
    }
    if (kind === "vault") {
      if (req.method === "GET" && id) { const n = notes.read(id); return n ? json(n) : json({ error: "Not found" }, 404); }
      if (req.method === "GET") return json(params.has("q") ? await finder.mine((params.get("q") ?? "").slice(0, 200)) : await vault());
      if (req.method !== "PUT") return json({ error: "Not found" }, 404);
      const body = await req.json().catch(() => null) as any;
      if (!id) return tend(body);
      const was = versions(body?.was, true), saved = isText(body?.text) && was ? notes.write(id, body.text, was, body.recovered === true) : null;
      return saved ? json(saved) : json({ error: "Bad request" }, 400);
    }
    if (kind === "doi" && req.method === "GET") {
      const doi = doiIn(params.get("q") ?? ""), found = doi && await lookUp(doi);
      return typeof found === "string" || !found ? json({ error: "Nothing found" }, !found ? 400 : found === "unknown" ? 404 : 502) : json(found);
    }
    if (kind === "isbn" && req.method === "GET") {
      const isbn = isbnIn(params.get("q") ?? ""), found = isbn && await lookUpBook(isbn);
      return typeof found === "string" || !found ? json({ error: "Nothing found" }, !found ? 400 : found === "unknown" ? 404 : 502) : json(found);
    }
    if (kind === "papers") {
      if (req.method === "GET" && id === "export") {
        // All of them, the ones that are in these groups, or the ones a note cites.
        const groups = params.getAll("group"), keys = params.getAll("key"), name = (params.get("name") || groups.join(" ")).toLowerCase().replace(/[^\p{L}\p{M}\p{N}]+/gu, "-").replace(/^-|-$/g, "").slice(0, 80) || "papers";
        const all = catalogue().filter((p) => groups.every((g) => p.groups!.some((x) => sameTag(x, g))) && (keys.length ? keys.includes(p.id) : !p.doc)).sort((a, b) => a.id.localeCompare(b.id));
        return new Response(all.map(bibtex).join("\n"), { headers: { "content-type": "application/x-bibtex; charset=utf-8", "content-disposition": `attachment; filename*=UTF-8''${encodeURIComponent(name)}.bib` } });
      }
      if (req.method === "GET" && !id) return json(catalogue());
      if (item && item !== "note" && item !== "groups") return paperPdf(req, id, item, path[3] ?? "");
      if (req.method === "DELETE" && /^[a-z0-9-]{1,200}$/.test(id) && !item) return meant(req, id) ? dropPaper(id) : json({ error: "Not found" }, 404);
      if (req.method !== "PUT") return json({ error: "Not found" }, 404);
      const body = await req.json().catch(() => null) as any;
      if (!id) return body?.restore !== undefined ? undropPaper(body.restore) : addPaper(body);
      if (item === "note" && isText(body?.body)) {
        const p = store.papers().find((p) => p.id === id);
        if (!p) return json({ error: "Not found" }, 404);
        // It was written on one that was here before, which isn't this one.
        if (!meant(req, id)) return json({ ok: true, left: true, kept: body.body.trim() ? notes.keep(p.title, body.body) : undefined });
        const said = guard(p.title, p.note, body);
        if (!said.left) store.notePaper(id, body.body);
        return json({ ok: true, ...said });
      }
      if (item === "groups" && Array.isArray(body?.groups) && body.groups.length <= TAGS && body.groups.every(validTag) && meant(req, id)) { store.setTags(id, body.groups, "paper_groups"); return json({ ok: true }); }
      if (item || !/^[a-z0-9-]{1,200}$/.test(id) || !validPaper(body) || !isText((body as Paper).note) || !Number.isInteger((body as Paper).added)) return json({ error: "Bad request" }, 400);
      // One that was deleted comes back whole or not at all, and not from a tab that still has it.
      if (!meant(req, id) || store.papers().find((p) => p.id === id)!.added !== (body as Paper).added) return json({ error: "Not found" }, 404);
      store.putPaper({ ...paperOf(body), id, note: (body as Paper).note, added: (body as Paper).added });
      return json({ ok: true });
    }
    if (kind === "linked" && id === "papers" && req.method === "GET") return json(await finder.linkedPaper(item));
    if (kind === "linked" && id === "notes" && req.method === "GET") return json(await finder.linkedNote(item));
    if (kind === "highlights" && !id && req.method === "GET") return json(await marked(store, about));
    if (kind === "calibre") return fromCalibre(req, id, item);
    if (kind === "due" && !id && req.method === "GET") return json(await coursebook.list());
    if (["due", "meetings", "calendar"].includes(kind!) && id && !item && req.method !== "GET") {
      const now = await coursebook.change(req.method, kind!, id, req);
      return now ? json(now, "problem" in now ? 422 : 200) : json({ error: "Bad request" }, 400);
    }
    if (kind === "slides") return decks(req, id, item, path[3] ?? "", params);
    if (kind === "imports") return importing(req, id, item, path[3] ?? "", params);
    if (kind === "voice" || kind === "listen") return aloud(req, kind, id, item, path[3] ?? "");
    if (kind === "page" && req.method === "PUT") {
      const body = await req.json().catch(() => null) as any;
      return isText(body?.url) ? json(await fetchPage(body.url)) : json({ error: "Bad request" }, 400);
    }
    if (kind === "articles") {
      if (req.method === "GET" && !id) return json(await kept(params.get("q") ?? ""));
      if (req.method === "DELETE" && articles.ids().includes(id)) { articles.remove(id); voice.clear(id); open.delete(id); outlines.delete(id); store.forget(id); return json({ ok: true }); }
      if (req.method !== "PUT" || id) return json({ error: "Not found" }, 404);
      const body = await req.json().catch(() => null) as any;
      return validDraft(body) ? json({ id: await articles.add(body) }) : json({ error: "Bad request" }, 400);
    }
    const book = await about(id);
    if (!book) return json({ error: "No such book" }, 404);
    // Nothing is kept about a book that isn't on the shelf.
    if (epubs.has(id) && req.method !== "GET") return json({ ok: true });

    if (req.method === "GET") {
      if (kind === "books") return json({ ...await load(id), folder: folderOf(book) });
      if (kind === "linked") return json(await finder.linked(id, item));
      if (kind === "saved") return json(store.saved(id));
      if (kind === "fig" && /^[\w-]+(\.[\w-]+)*\.(png|gif|jpg|svg)$/.test(item)) {
        const f = Bun.file(epubs.has(id) ? epubs.fig(id, item) : join(shelf, id, "fig", item));
        // A drawing is a page of its own when it's opened by itself, so it may do nothing there.
        if (await f.exists()) return new Response(f, { headers: item.endsWith(".svg") ? { "content-security-policy": "default-src 'none'; style-src 'unsafe-inline'; img-src data:; sandbox", "x-content-type-options": "nosniff" } : { "x-content-type-options": "nosniff" } });
      }
      if (kind === "file" && /^[\w-]+\.csv$/.test(item)) {
        const f = Bun.file(join(shelf, id, "files", item));
        if (await f.exists()) return new Response(f, { headers: { "content-disposition": `attachment; filename="${item}"` } });
      }
      if (kind === "export" && (!item || book.chapters.some((c) => c.id === item))) {
        return new Response(exportMarkdown((await load(id))!, store.saved(id), item, origin), { headers: {
          "content-type": "text/markdown; charset=utf-8", "content-disposition": `attachment; filename="${id}${item && `-${item}`}-notes.md"` } });
      }
      return json({ error: "Not found" }, 404);
    }

    if (req.method === "DELETE" && kind === "highlights") { store.deleteHighlight(id, item); return json({ ok: true }); }
    if (req.method === "PUT" && !item && (kind === "star" || kind === "tags")) {
      const body = await req.json().catch(() => null) as any;
      if (kind === "star" && typeof body?.on === "boolean") store.setStar(id, body.on);
      else if (kind === "tags" && Array.isArray(body?.tags) && body.tags.length <= TAGS && body.tags.every(validTag)) store.setTags(id, body.tags);
      else return json({ error: "Bad request" }, 400);
      return json({ ok: true });
    }
    if (req.method !== "PUT" || !item) return json({ error: "Not found" }, 404);
    const body = await req.json().catch(() => null) as any;
    if (kind === "highlights" && validHighlight(body) && body.id === item) {
      // A tab that still shows an older version of a deck doesn't know which section it's in by now.
      const deck = book.slides && await current(id), to = deck && finds(deck)(body.spans);
      store.putHighlight(id, to ? { ...body, section: to } : body, !!deck && !to);
    }
    else if (kind === "notes" && isText(body?.body)) {
      const said = guard(book.chapters.find((c) => c.id === item)?.title ?? book.title, store.saved(id).notes[item] ?? "", body);
      if (!said.left) store.putNote(id, item, body.body);
      return json({ ok: true, ...said });
    }
    else if (kind === "answers" && isText(body?.body)) store.putAnswer(id, item, body.body);
    else if (kind === "graphs" && (body?.graph === null || validGraph(body?.graph))) store.setGraph(id, item, body.graph);
    else if (kind === "marks" && ["right", "missed", null].includes(body?.mark)) store.setMark(id, item, body.mark);
    else if (kind === "done" && typeof body?.done === "boolean") store.setDone(id, item, body.done);
    else if (kind === "bookmarks" && typeof body?.on === "boolean" && book.chapters.some((c) => c.id === item)) store.setBookmark(id, item, body.on);
    else if (kind === "time" && item.length < 60 && Number.isInteger(body?.day) && ["seconds", "words", "paced"].every((k) => Number.isFinite(body[k]) && body[k] >= 0 && body[k] < 1e7)) store.putSitting(id, item, body);
    else if (kind === "last" && (body?.block === undefined || (isText(body.block) && body.block.length < 200))) {
      const deck = book.slides && await current(id), to = deck && body?.block && places(deck).get(body.block) || item;
      if (!deck || deck.chapters.some((c) => c.sections.some((s) => s.id === to))) store.setLast(id, to, body?.block);
    }
    else return json({ error: "Bad request" }, 400);
    return json({ ok: true });
  }

  /** The voice and its settings, and a sentence of a section. */
  async function aloud(req: Request, kind: string, id: string, item: string, n: string): Promise<Response> {
    const sound = (what: Bun.BodyInit, more = {}) => new Response(what, { headers: { ...more, "content-type": "audio/mpeg", "x-content-type-options": "nosniff", "cache-control": "no-store" } });
    if (kind === "voice" && !id) {
      if (req.method === "GET") return json(voice.state());
      if (req.method !== "PUT") return json({ error: "Not found" }, 404);
      const b = await req.json().catch(() => null) as any;
      if (!b || b.voice === undefined && b.say === undefined || b.voice !== undefined && !validVoice(b.voice) || b.say !== undefined && !validSaying(b.say)) return json({ error: "Bad request" }, 400);
      return voice.choose(b.voice, b.say) ? json(voice.state()) : json({ error: "Too many" }, 400);
    }
    if (kind === "voice" && id === "kept") {
      if (req.method === "DELETE") voice.clear();
      return req.method === "GET" || req.method === "DELETE" ? json({ bytes: await voice.size() }) : json({ error: "Not found" }, 404);
    }
    if (kind === "listen" && !id && req.method === "DELETE") { voice.rest(); return json({ ok: true }); }
    if (!voice.on) return json({ error: "The voice isn’t set up" }, 404);
    if (kind === "voice" && id === "sample" && req.method === "GET") {
      const f = Bun.file(voice.sample(item));
      return voice.sample(item) && await f.exists() ? sound(f) : json({ error: "Not found" }, 404);
    }
    try {
      if (kind === "voice" && id === "try" && req.method === "PUT") {
        const b = await req.json().catch(() => null) as any;
        return typeof b?.text === "string" && b.text.length <= 300 ? sound(await voice.try(b.text)) : json({ error: "Bad request" }, 400);
      }
      if (kind === "listen" && req.method === "GET" && /^[\w-]+$/.test(id) && !epubs.has(id) && /^\d{1,6}$/.test(n)) {
        const book = await load(id), read = book && await voice.read(book, item, Number(n), req.signal);
        if (read) return sound(read.sound, { "x-words": encodeURIComponent(JSON.stringify(read.words)) });
      }
    } catch (e) {
      if (e instanceof Silent) return json({ problem: "silent" }, 422);
      if (e instanceof Dropped) return json({ problem: "dropped" }, 409);
      console.error("Voice:", e);
      return json({ problem: "stopped" }, 503);
    }
    return json({ error: "Not found" }, 404);
  }

  const turns = new Map<string, { turn: number; said: string }>(), lines = new Map<string, Promise<Response>>();
  /** What a tab saves is numbered. One at a time per address, and one that comes after a newer one is let go. One that comes twice gets the same answer. */
  async function inTurn(req: Request, path: string[], url: URL): Promise<Response> {
    const tab = req.headers.get("x-tab"), turn = Number(req.headers.get("x-turn")), at = url.pathname;
    const numbered = tab && turn > 0, note = req.method === "PUT" && noteAt(path);
    if (req.method === "GET" || !numbered && !note) return api(req, path, url);
    const body = req.method === "PUT" ? await req.arrayBuffer() : undefined, before = lines.get(at), key = `${tab} ${at}`;
    let said: any = null;
    if (note) try { said = JSON.parse(new TextDecoder().decode(body)); } catch { /* it's refused below */ }
    const now = (async () => {
      await before?.catch(() => { /* that one has its own answer */ });
      const last = numbered ? turns.get(key) : undefined;
      if (last && last.turn >= turn) return last.turn > turn ? json({ ok: true, late: true }) : json(JSON.parse(last.said));
      // Its tab had saved it after all, before it was closed.
      if (said?.recovered === true && (turns.get(`${said.by} ${at}`)?.turn ?? 0) >= said.n) return json({ ok: true, left: true });
      const r = await api(new Request(req.url, { method: req.method, headers: req.headers, body }), path, url);
      if (r.ok && numbered) { turns.delete(key); turns.set(key, { turn, said: await r.clone().text() }); if (turns.size > 5000) turns.delete(turns.keys().next().value!); }
      return r;
    })();
    lines.set(at, now);
    try { return await now; } finally { if (lines.get(at) === now) lines.delete(at); }
  }

  const server = Bun.serve({
    port,
    hostname: "127.0.0.1",
    maxRequestBodySize: 520 * 2 ** 20,      // for an EPUB full of pictures
    idleTimeout: 60,
    async fetch(req) {
      const url = new URL(req.url);
      // Other websites open in the same browser must not reach these notes.
      if (!["localhost", "127.0.0.1"].includes(url.hostname)) return new Response("Forbidden", { status: 403 });
      const origin = req.headers.get("origin");
      if (req.method !== "GET" && origin && !["localhost", "127.0.0.1"].includes(URL.parse(origin)?.hostname ?? "")) {
        return new Response("Forbidden", { status: 403 });
      }
      let parts: string[];
      try { parts = url.pathname.split("/").filter(Boolean).map(decodeURIComponent); }
      catch { return new Response("Bad request", { status: 400 }); }
      if (parts[0] === "api") return inTurn(req, parts.slice(1), url);

      const wanted = normalize(join(DIST, ...parts));
      const file = Bun.file(wanted.startsWith(DIST + "/") ? wanted : join(DIST, "index.html"));
      // Another website can't show this inside itself. The two halves of a window are from here.
      return new Response((await file.exists()) ? file : Bun.file(join(DIST, "index.html")), { headers: { "content-security-policy": "frame-ancestors 'self'", "x-frame-options": "SAMEORIGIN" } });
    },
  });
  return { server, stop: async () => { clearTimeout(warm); clearTimeout(later); epubs.stop(); slides.stop(); voice.stop(); await server.stop(true); await finder.close(); store.close(); } };
}
