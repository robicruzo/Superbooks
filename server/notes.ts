/** The notes that belong to no book: Markdown files in folders, which any other editor can open too. */
import { existsSync, mkdirSync, readdirSync, readFileSync, renameSync, statSync, writeFileSync } from "node:fs";
import { basename, dirname, join } from "node:path";
import { address, fit, folderOf, goodName, mark, nameOf } from "./address";
import { outsideCode } from "./code";
import type { Vault } from "./types";

const TRASH = ".trash", PINS = ".pins.json";

const goodPath = (p: unknown): p is string => typeof p === "string" && p.length < 2000 && p.split("/").every(goodName);
const LINK = /(\]\()#\/notes\/([^)\s]+)(\))/g;
const decode = (s: string) => { try { return decodeURIComponent(s).normalize("NFC"); } catch { return ""; } };
/** The notes a text links to. */
export const linksIn = (text: string) => [...text.matchAll(LINK)].map((m) => decode(m[2]!));
/** A link with its words, or only its end if there's more than plain words in them. */
const NAMED = /(?:\[((?:\\.|[^[\]\\\n])*))?\]\(#\/notes\/([^)\s]+)\)/g;
/** The text with its links following a note or folder that moved. A link that has a note's name for its words gets the new name too. Code stays as it's written. */
export const relink = (text: string, what: "note" | "folder", from: string, to: string): string => !text.includes("](#/notes/") ? text : outsideCode(text, (part) => part.replace(NAMED, (all, words: string | undefined, at: string) => {
  const path = decode(at);
  // A note can have the same name as a folder beside it.
  if (what === "note" ? path !== from : !path.startsWith(`${from}/`)) return all;
  if (what === "note" && words?.replace(/\\([[\]\\])/g, "$1").normalize("NFC") === nameOf(from)) words = nameOf(to).replace(/[[\]\\]/g, "\\$&");
  return `${words === undefined ? "" : `[${words}`}](${address(to + path.slice(from.length))})`;
}));

export interface Settled { kept?: string; left?: boolean }
/**
 * What to do with the version that's there when another is saved. "keep" keeps one of them elsewhere, and returns where.
 * A recovered one never takes the place of what it wasn't written from, even if that's empty now or gone (null).
 */
export function settle(now: string | null, text: string, was: string[], recovered: boolean, keep: (text: string) => string): Settled {
  if (now === text || now !== null && was.includes(mark(now)) || !now?.trim() && (!recovered || !was.length)) return {};
  return recovered ? { left: true, kept: text.trim() ? keep(text) : undefined } : { kept: keep(now!) };
}

export class Notes {
  constructor(private dir: string) {}

  private file = (path: string) => join(this.dir, ...path.split("/")) + ".md";
  private folder = (path: string) => join(this.dir, ...path.split("/").filter(Boolean));

  private pins(): string[] {
    try { const p = JSON.parse(readFileSync(join(this.dir, PINS), "utf8")); return Array.isArray(p) ? p.filter((x) => typeof x === "string") : []; } catch { return []; }
  }
  private setPins(pins: string[]) { mkdirSync(this.dir, { recursive: true }); writeFileSync(join(this.dir, PINS), JSON.stringify(pins)); }

  /** Every note and folder. Hidden files, and links to elsewhere on the disk, are left alone. */
  all(): Vault {
    const notes: string[] = [], folders: string[] = [];
    const look = (at: string) => {
      let inside;
      try { inside = readdirSync(this.folder(at), { withFileTypes: true }); } catch { return; }
      for (const f of inside) {
        const name = f.name.normalize("NFC"), path = (n: string) => (at ? `${at}/${n}` : n);
        if (f.isDirectory() && goodName(name)) { folders.push(path(name)); look(path(name)); }
        else if (f.isFile() && name.endsWith(".md") && goodName(name.slice(0, -3))) notes.push(path(name.slice(0, -3)));
      }
    };
    look("");
    const there = new Set([...notes, ...folders.map((f) => `${f}/`)]);
    return { notes, folders, pins: this.pins().filter((p) => there.has(p)) };
  }

  read(path: string): { text: string; at: string } | null {
    if (!goodPath(path)) return null;
    try { const text = readFileSync(this.file(path), "utf8"); return { text, at: mark(text) }; } catch { return null; }
  }
  /** Every note with its text, the latest first. */
  texts(): { path: string; body: string }[] {
    return this.all().notes.flatMap((path) => { try { return [{ path, at: statSync(this.file(path)).mtimeMs, body: readFileSync(this.file(path), "utf8") }]; } catch { return []; } }).sort((a, b) => b.at - a.at);
  }

  private put(path: string, text: string) {
    mkdirSync(dirname(this.file(path)), { recursive: true });
    const file = this.file(path), draft = join(dirname(file), `.${process.pid}.writing`);
    writeFileSync(draft, text);
    renameSync(draft, file);      // so that a note is never left half written
  }
  /**
   * Saves a note. "was" has the versions it may have been written from. If the file is none of them, someone else changed it, and that text is kept beside it.
   * A draft that comes back after its tab was closed doesn't take the place of such a text: it's kept beside it instead, and "left" says so.
   */
  write(path: string, text: string, was: string[], recovered = false): Settled & { at: string } | null {
    if (!goodPath(path)) return null;
    const now = this.read(path), said = settle(now?.text ?? null, text, was, recovered, (other) => this.aside(path, other));
    if (!said.left) this.put(path, text);
    return { at: said.left ? now?.at ?? "" : mark(text), ...said };
  }

  /** Keeps a text as a note of its own, named after where it came from. Returns its path. */
  keep(title: string, text: string): string {
    return this.aside(title.replace(/\s*[/\\:\x00-\x1f]+\s*/g, " ").replace(/^[\s.]+/, "").trim() || "Notes", text);
  }
  /** The same text isn't kept twice, when it's sent again. */
  private aside(path: string, text: string): string {
    if (!existsSync(dirname(this.file(path)))) path = nameOf(path);      // its folder is gone
    const at = this.free(path, " (other copy)", text);
    if (!this.taken(at)) this.put(at, text);
    return at;
  }

  private taken = (path: string) => existsSync(this.file(path)) || existsSync(this.folder(path));
  /** The path with this after it, and a number if that's taken by anything but this text. */
  private free(path: string, end = "", text?: string): string {
    const up = folderOf(path);
    for (let n = 1; ; n++) { const name = fit(nameOf(path), end + (n > 1 ? ` ${n}` : "")), at = up ? `${up}/${name}` : name; if (!this.taken(at) || text !== undefined && this.read(at)?.text === text) return at; }
  }

  /** Makes a note or folder. If the name is taken, it gets a number. */
  make(what: "note" | "folder", folder: string, name: string): string | null {
    if (folder && !(goodPath(folder) && existsSync(this.folder(folder))) || !goodName(name)) return null;
    const path = this.free(folder ? `${folder}/${name}` : name);
    if (what === "note") this.put(path, ""); else mkdirSync(this.folder(path), { recursive: true });
    return path;
  }

  /** Renames or moves a note or folder, with its pins and the links to it. */
  move(what: "note" | "folder", from: string, to: string): "ok" | "taken" | null {
    const at = what === "note" ? this.file : this.folder;
    if (!goodPath(from) || !goodPath(to) || !existsSync(at(from)) || what === "folder" && to.startsWith(`${from}/`)) return null;
    if (from === to) return "ok";
    // The same name in other capitals is the same file.
    if (existsSync(at(to)) && from.toLowerCase() !== to.toLowerCase()) return "taken";
    if (!existsSync(dirname(at(to)))) return null;
    renameSync(at(from), at(to));
    const moved = (p: string) => (what === "note" ? (p === from ? to : p) : p.startsWith(`${from}/`) ? to + p.slice(from.length) : p);
    this.setPins(this.pins().map(moved));
    for (const n of this.texts()) {
      if (relink(n.body, what, from, to) === n.body) continue;
      const now = this.read(n.path);      // read again, in case another editor has just saved it
      if (now) this.put(n.path, relink(now.text, what, from, to));
    }
    return "ok";
  }

  /** Puts a note or folder in the trash. Returns its name there, to bring it back with. */
  drop(what: "note" | "folder", path: string): string | null {
    const from = what === "note" ? this.file(path) : this.folder(path);
    if (!goodPath(path) || !existsSync(from)) return null;
    mkdirSync(join(this.dir, TRASH), { recursive: true });
    const end = what === "note" ? ".md" : "", base = basename(path);
    let name = base + end;
    for (let n = 2; existsSync(join(this.dir, TRASH, name)); n++) name = `${base} ${n}${end}`;
    renameSync(from, join(this.dir, TRASH, name));
    return name;
  }
  /** Brings it back where it was, or beside what has taken its place. Returns its path. */
  restore(what: "note" | "folder", name: string, path: string): string | null {
    if (typeof name !== "string" || !/^[^./\\][^/\\]*$/.test(name) || !goodPath(path)) return null;
    const from = join(this.dir, TRASH, name), at = what === "note" ? this.file : this.folder;
    if (!existsSync(from)) return null;
    if (existsSync(at(path))) path = this.free(path);
    const to = at(path);
    mkdirSync(dirname(to), { recursive: true });
    renameSync(from, to);
    return path;
  }

  /** A pinned folder ends in a slash, since a note can have the same name. */
  pin(what: "note" | "folder", path: string, on: boolean) {
    const key = what === "note" ? path : `${path}/`, rest = this.pins().filter((p) => p !== key);
    this.setPins(on ? [...rest, key] : rest);
  }
}
