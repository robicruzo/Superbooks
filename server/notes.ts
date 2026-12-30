/** The notes that belong to no book: Markdown files in folders, which any other editor can open too. */
import { existsSync, mkdirSync, readdirSync, readFileSync, renameSync, statSync, writeFileSync } from "node:fs";
import { basename, dirname, join } from "node:path";
import { address, fit, folderOf, goodName, nameOf } from "./address";
import type { Vault } from "./types";

const TRASH = ".trash", PINS = ".pins.json";
export const hash = (text: string) => Bun.hash(text).toString(36);

const goodPath = (p: unknown): p is string => typeof p === "string" && p.length < 2000 && p.split("/").every(goodName);
const LINK = /(\]\()#\/notes\/([^)\s]+)(\))/g;
const decode = (s: string) => { try { return decodeURIComponent(s).normalize("NFC"); } catch { return ""; } };
/** The notes a text links to. */
export const linksIn = (text: string) => [...text.matchAll(LINK)].map((m) => decode(m[2]!));
/** The text with its links following a note or folder that moved. */
export function relink(text: string, what: "note" | "folder", from: string, to: string): string {
  return text.replace(LINK, (all, open: string, at: string, close: string) => {
    const path = decode(at);
    // A note can have the same name as a folder beside it.
    return (what === "note" ? path === from : path.startsWith(`${from}/`)) ? open + address(to + path.slice(from.length)) + close : all;
  });
}

export class Notes {
  /** What was last written here, and by which window, to tell it from what another editor wrote. */
  private last = new Map<string, { hash: string; by: string }>();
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
    try { const text = readFileSync(this.file(path), "utf8"); return { text, at: hash(text) }; } catch { return null; }
  }
  /** Every note with its text, the latest first. */
  texts(): { path: string; body: string }[] {
    return this.all().notes.flatMap((path) => { try { return [{ path, at: statSync(this.file(path)).mtimeMs, body: readFileSync(this.file(path), "utf8") }]; } catch { return []; } }).sort((a, b) => b.at - a.at);
  }

  private put(path: string, text: string, by = "") {
    mkdirSync(dirname(this.file(path)), { recursive: true });
    const file = this.file(path), draft = join(dirname(file), `.${process.pid}.writing`);
    writeFileSync(draft, text);
    renameSync(draft, file);      // so that a note is never left half written
    this.last.set(path, { hash: hash(text), by });
  }
  /** Saves a note. "was" is the version it was written from. If the file has changed since, that text is kept beside it. */
  write(path: string, text: string, was: string, by: string): { at: string; kept?: string } | null {
    if (!goodPath(path)) return null;
    const now = this.read(path), last = this.last.get(path);
    let kept: string | undefined;
    if (now && now.text !== text && now.at !== was && !(last?.hash === now.at && last.by === by)) this.put(kept = this.free(path, " (other copy)"), now.text);
    this.put(path, text, by);
    return { at: hash(text), kept };
  }

  /** Keeps a text as a note of its own, named after where it came from. Returns its path. */
  keep(title: string, text: string): string {
    const name = title.replace(/\s*[/\\:\x00-\x1f]+\s*/g, " ").replace(/^[\s.]+/, "").trim() || "Notes", path = this.free(name, " (other copy)");
    this.put(path, text);
    return path;
  }

  private taken = (path: string) => existsSync(this.file(path)) || existsSync(this.folder(path));
  /** The path with this after it, and a number if that's taken. */
  private free(path: string, end = ""): string {
    const up = folderOf(path);
    for (let n = 1; ; n++) { const name = fit(nameOf(path), end + (n > 1 ? ` ${n}` : "")), at = up ? `${up}/${name}` : name; if (!this.taken(at)) return at; }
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
    this.last.clear();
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
