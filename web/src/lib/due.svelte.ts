import type { Coursework, Due, Meeting, Problem } from "../../../server/types";
import { tr } from "./lang";

const FAILED = () => tr`This couldn’t be saved. Check that Superbooks is running, then try again.`;
const TROUBLE: Record<Problem, () => string> = {
  address: () => tr`That isn’t a link to a calendar. It should start with https:// or webcal://.`,
  refused: () => tr`The link was turned down. It may have been replaced, so copy it again from Brightspace.`,
  unreachable: () => tr`Brightspace couldn’t be reached. Check your connection, then try again.`,
  kind: () => tr`What came back isn’t a calendar.`,
};
export const trouble = (p: Problem) => TROUBLE[p]();

/** What's due and when classes meet, for the Courses page and the library. */
class Agenda {
  all = $state.raw<Coursework | null>(null);
  problem = $state("");
  busy = $state(false);      // a calendar is being fetched or read
  gone = $state.raw<Due | null>(null);      // what was just deleted
  now = $state(Date.now());
  private sent = 0;
  private line: Promise<unknown> = Promise.resolve();

  async load() {
    const { sent } = this;
    try {
      const r = await fetch("/api/due");
      // Something changed here meanwhile, and its own answer is newer.
      if (r.ok && sent === this.sent) this.all = await r.json();
    } catch { /* the page says so itself when Superbooks isn't running */ }
    this.now = Date.now();
  }
  /** One change after another. Only the last answer is shown, so that quick ticks don't flicker. */
  private send(method: string, path: string, body?: string): Promise<string> {
    const turn = ++this.sent;
    const said = this.line.then(async () => {
      try {
        const r = await fetch(`/api/${path}`, { method, body });
        if (r.status === 422) return trouble((await r.json()).problem);
        if (!r.ok) throw new Error();
        const all = await r.json();
        if (turn === this.sent) this.all = all;
        return "";
      } catch { return FAILED(); }
    });
    this.line = said;
    return said;
  }
  private async change(method: string, path: string, body?: unknown) {
    this.problem = "";
    const problem = await this.send(method, path, body === undefined ? undefined : JSON.stringify(body));
    if (problem) { this.problem = problem; await this.load(); }
    return !problem;
  }
  /** Saves what was typed, and says what went wrong, if anything did. It's listed only once it's kept, so the form can stay until then. */
  save(d: Due) { this.problem = ""; return this.send("PUT", `due/${d.id}`, JSON.stringify(d)); }
  put(d: Due) {
    const { items } = this.all!, at = items.findIndex((x) => x.id === d.id);
    this.all = { ...this.all!, items: at < 0 ? [...items, d] : items.with(at, d) };
    return this.change("PUT", `due/${d.id}`, d);
  }
  drop(d: Due) {
    this.gone = d;
    if (d.feed) return this.put({ ...d, hidden: true });
    this.all = { ...this.all!, items: this.all!.items.filter((x) => x.id !== d.id) };
    return this.change("DELETE", `due/${d.id}`);
  }
  async undo() { const d = this.gone!; this.gone = null; if (!await this.put(d)) this.gone ??= d; }
  putMeeting(m: Meeting) { return this.change("PUT", `meetings/${m.id}`, m); }
  dropMeeting(id: string) { return this.change("DELETE", `meetings/${id}`); }
  match(id: string, course: { code: string; term: string } | null) { return this.change("PUT", "calendar/match", { id, course }); }

  private async wait(work: () => Promise<string>): Promise<string> {
    if (this.busy) return "";
    this.busy = true;
    try { return await work(); } finally { this.busy = false; this.now = Date.now(); }
  }
  /** These return what went wrong, if anything did. */
  connect(link: string) { return this.wait(() => this.send("PUT", "calendar/link", JSON.stringify({ link }))); }
  file(f: File) { return this.wait(async () => this.send("PUT", "calendar/file", await f.text())); }
  /** Brightspace can be slow, so nothing you save waits for this. */
  refresh() {
    return this.wait(async () => {
      try { if (!(await fetch("/api/calendar/refresh", { method: "PUT" })).ok) throw new Error(); } catch { return FAILED(); }
      await this.load();
      return "";
    });
  }
  disconnect() { return this.change("DELETE", "calendar/link"); }
  /** When Courses is opened: what there is, then what's new, if it has been half an hour. */
  async visit() {
    await this.load();
    if (this.all?.link && Date.now() - this.all.link.tried > 18e5) await this.refresh();
  }
}
export const agenda = new Agenda();
