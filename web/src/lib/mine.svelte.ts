/** The notes outside the books: what there is, and the one that's open. */
import { address, folderOf, nameOf } from "../../../server/address";
import type { Vault } from "../../../server/types";
import { tr } from "./lang";
import { app, save, waiting } from "./state.svelte";
import { tabs } from "./tabs.svelte";

export type What = "note" | "folder";
const BY = crypto.randomUUID();      // this window, so its own saves aren't taken for another editor's
export const at = (path: string) => `/api/vault/${encodeURIComponent(path)}`;
const within = (path: string, folder: string) => path.startsWith(`${folder}/`);

class Mine {
  all = $state.raw<Vault | null>(null);
  note = $state.raw<{ path: string } | null>(null);
  /** Counts up when the text on the screen has to be replaced. */
  turn = $state(0);
  missing = $state(false);
  /** Where another editor's version went, when both had changed. */
  kept = $state("");
  private was = "";
  /** The note as it is now, with what's been typed. An editor always starts from this, never from what was first read. */
  text = "";
  /** While something moves, what's typed waits, so that it isn't saved under the old name. */
  private busy = false;
  private late = false;

  async load() {
    const r = await fetch("/api/vault");
    if (!r.ok) throw new Error(tr`Superbooks couldn’t load this page.`);
    this.all = await r.json();
  }
  async open(path: string) {
    if (this.note?.path === path) return;
    await app.settle();
    const r = await fetch(at(path));
    if (app.route.slice(1).join("/") !== path) return;      // it took a while, and another was opened meanwhile
    this.kept = "";
    this.missing = !r.ok;
    if (!r.ok) { this.note = null; return; }
    // What couldn't be saved yet is newer than what's on the disk.
    const now = await r.json(), mine = waiting(at(path));
    this.show(path, mine ? { text: mine.text, at: mine.was } : now);
  }
  private show(path: string, now: { text: string; at: string }) {
    this.was = now.at; this.text = now.text;
    this.note = { path };
    this.turn++;
  }
  /** The page is left, so the note is read afresh next time. */
  leave() { this.note = null; }
  /** Takes in what another editor has changed. */
  async look() {
    await this.load().catch(() => { /* the next visit will tell */ });
    const { note, text } = this;
    if (!note || app.saving) return;
    const r = await fetch(at(note.path)).catch(() => null), now = r?.ok ? await r.json() : null;
    if (!now || this.note?.path !== note.path || this.text !== text || app.saving) return;
    if (now.text !== text) this.show(note.path, now); else this.was = now.at;
  }
  write(text: string) {
    const { path } = this.note!;
    this.text = text;
    if (this.busy) { this.late = true; return; }
    save(at(path), { text, was: this.was, by: BY }, 500, (now: { at: string; kept?: string }) => {
      if (this.note?.path === path) { this.was = now.at; if (now.kept) this.kept = now.kept; }
      if (now.kept || !this.all?.notes.includes(path)) void this.load().catch(() => { /* saved all the same */ });
    });
  }

  /** Makes, moves, pins or deletes. Returns the path and its name in the trash, or what went wrong. */
  async tend(change: { do: "make" | "move" | "delete" | "restore" | "pin"; what: What; path: string; name?: string; to?: string; trash?: string; on?: boolean }): Promise<{ path: string; trash: string } | string> {
    const failed = tr`This couldn’t be saved. Check that Superbooks is running, then try again.`;
    this.busy = true;
    try {
      if (!await app.settle()) return failed;
      const r = await fetch("/api/vault", { method: "PUT", body: JSON.stringify(change) });
      if (r.status === 409) return tr`There’s already something with this name here.`;
      if (!r.ok) throw new Error();
      const now = await r.json();
      this.all = now;
      const { what, path } = change, hit = (p: string) => p === path && what === "note" || what === "folder" && within(p, path);
      if (change.do === "move") {
        const moved = (p: string) => (hit(p) ? now.path + p.slice(path.length) : p), open = this.note?.path;
        tabs.moved((id) => (id.startsWith("notes/") ? `notes/${moved(id.slice(6))}` : id));
        // The address changes in the same step as the note, so the editor stays, with the cursor in it.
        if (open && hit(open)) {
          this.note = { path: moved(open) };
          if (app.route.join("/") === `notes/${open}`) { app.route = ["notes", ...moved(open).split("/")]; location.replace(address(moved(open))); }
        }
      } else if (change.do === "delete") {
        if (this.note && hit(this.note.path)) this.note = null;
        tabs.moved((id) => (id.startsWith("notes/") && hit(id.slice(6)) ? null : id));
      }
      return now;
    } catch { return failed; }
    finally {
      this.busy = false;
      if (this.late && this.note) this.write(this.text);
      this.late = false;
      if (change.do === "move") await this.look();      // links in the note that's open may have followed
    }
  }
}
export const mine = new Mine();
export { folderOf, nameOf };
