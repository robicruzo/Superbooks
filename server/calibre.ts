/** The catalogue of Calibre, if it's on this computer. It's only ever read: from metadata.db and the folder of files beside it, whether Calibre is open or not. */
import { Database } from "bun:sqlite";
import { existsSync, readFileSync, realpathSync, statSync } from "node:fs";
import { homedir } from "node:os";
import { join, sep } from "node:path";
import type { Author } from "./papers";
import type { CalibreBook } from "./types";

interface Row { id: number; uuid: string | null; title: string; path: string; cover: number; added: string; changed: string; at: number; authors: string | null; series: string | null; tags: string | null; formats: string | null; name: string | null; pdfName: string | null; published: string | null }
type Kept = Omit<CalibreBook, "here"> & { uuid: string; path: string; name: string | null; pdfName: string | null; authors: Author[]; year: string };

/** Calibre keeps a comma in a name as "|". "Abebe| Semahagn" is "Semahagn Abebe". */
const person = (s: string) => { const n = s.replaceAll("|", ",").replace(/[;,\s]+$/, ""), m = n.match(/^([^,]+), ([^,]+)$/); return m && !/^(Jr|Sr|I{1,3}|IV|M\.?D|Ph\.?D)\b/i.test(m[2]!) ? `${m[2]} ${m[1]}` : n; };
const people = (s: string | null) => { const all = (s ?? "").split("\n").filter((n) => n && n !== "Unknown").map(person); return all.length > 1 ? `${all.slice(0, -1).join(", ")} and ${all.at(-1)}` : all[0] ?? ""; };
/** The same names in two parts, for a document's details. An institution's stays whole. */
const parts = (s: string | null): Author[] => (s ?? "").split("\n").filter((n) => n && n !== "Unknown").map((raw) => {
  const n = person(raw), m = /,|\b(University|Institute|Bank|Press|Association|Committee|Commission|Department|Ministry|Office|Organi[sz]ation|Foundation|Cent(er|re)|Council|Society|Group|Inc)\b/i.test(n) ? null
    : n.match(/^(.+?) ((?:(?:de|del|van|von|der|den|la|le|du|da|di|al|el|ibn|bin) )*\S+(?: (?:Jr|Sr|II|III|IV)\.?)?)$/);
  return m ? { family: m[2]!, given: m[1]! } : { family: n, given: "" };
});

export class Calibre {
  private hit?: { key: string; books: Kept[] };
  constructor(private home: string) {}

  /** The library that's open in Calibre, or the one named in import.json. */
  library(): string | null {
    const read = (file: string, key: string): unknown => { try { return JSON.parse(readFileSync(file, "utf8"))[key]; } catch { return undefined; } };
    const said = read(join(this.home, "import.json"), "calibre");
    const settings = [join(homedir(), "Library/Preferences/calibre"), join(process.env.XDG_CONFIG_HOME ?? join(homedir(), ".config"), "calibre")].map((d) => read(join(d, "global.py.json"), "library_path"));
    const all = said !== undefined ? [said] : [...settings, join(homedir(), "Calibre Library")];
    return all.find((d): d is string => typeof d === "string" && !!d && existsSync(join(d, "metadata.db"))) ?? null;
  }

  /** Every book in it. Null without a library. Throws while Calibre is writing. */
  books(): Kept[] | null {
    const dir = this.library();
    if (!dir) return null;
    // A database can keep its latest changes in a file beside it.
    const file = join(dir, "metadata.db"), key = [file, `${file}-wal`].map((f) => { const s = statSync(f, { throwIfNoEntry: false }); return `${f} ${s?.mtimeMs} ${s?.size}`; }).join(" ");
    if (this.hit?.key === key) return this.hit.books;
    const db = new Database(file, { readonly: true });
    try {
      db.run("PRAGMA busy_timeout = 2000");
      const rows = db.query(`SELECT b.id, b.uuid, b.title, b.path, b.has_cover AS cover, b.timestamp AS added, b.last_modified AS changed, b.series_index AS at,
        (SELECT group_concat(name, char(10)) FROM (SELECT a.name FROM books_authors_link l JOIN authors a ON a.id = l.author WHERE l.book = b.id ORDER BY l.id)) AS authors,
        (SELECT s.name FROM books_series_link l JOIN series s ON s.id = l.series WHERE l.book = b.id) AS series,
        (SELECT group_concat(name, char(10)) FROM (SELECT t.name FROM books_tags_link l JOIN tags t ON t.id = l.tag WHERE l.book = b.id ORDER BY t.name)) AS tags,
        (SELECT group_concat(format, char(10)) FROM (SELECT upper(format) AS format FROM data WHERE book = b.id ORDER BY 1)) AS formats,
        (SELECT name FROM data WHERE book = b.id AND upper(format) = 'EPUB') AS name,
        (SELECT name FROM data WHERE book = b.id AND upper(format) = 'PDF') AS pdfName, b.pubdate AS published
        FROM books b`).all() as Row[];
      const when = (s: string) => Date.parse(`${s.slice(0, 19).replace(" ", "T")}Z`) || 0;
      const books = rows.map((r): Kept => ({
        id: r.id, uuid: r.uuid || `${r.id}`, title: r.title, author: people(r.authors), series: r.series ? `${r.series} ${r.at}` : "", tags: r.tags?.split("\n") ?? [], formats: r.formats?.split("\n") ?? [],
        added: when(r.added), cover: r.cover ? when(r.changed) : null, path: r.path, name: r.name, pdfName: r.pdfName, epub: false, pdf: false,
        // Without a date Calibre has the year 101. The rest are midnights here, wherever that is in UTC.
        authors: parts(r.authors), year: r.published && when(r.published) > Date.UTC(1000, 0) ? `${new Date(when(r.published)).getFullYear()}` : "",
      }));
      this.hit = { key, books };
      return books;
    } finally { db.close(); }
  }

  /** What there is to show. The database may name a file that has gone, so each is looked for. */
  list = () => this.books()?.map((b) => ({ ...b, epub: !!this.epub(b), pdf: !!this.pdf(b) })) ?? null;
  find = (id: number) => this.books()?.find((b) => b.id === id);
  epub = (b: Kept) => (b.name === null ? null : this.file(b, `${b.name}.epub`));
  /** Its PDF, if there's no EPUB, which is the better one to read. */
  pdf = (b: Kept) => (b.pdfName === null || this.epub(b) ? null : this.file(b, `${b.pdfName}.pdf`));
  picture = (b: Kept) => (b.cover === null ? null : this.file(b, "cover.jpg"));

  /** A file of this book, unless it isn't there or leads out of the library. */
  private file(b: Kept, name: string): string | null {
    const dir = this.library();
    if (!dir) return null;
    try { const at = realpathSync(join(dir, b.path, name)); return at.startsWith(realpathSync(dir) + sep) && statSync(at).isFile() ? at : null; }
    catch { return null; }
  }
}
