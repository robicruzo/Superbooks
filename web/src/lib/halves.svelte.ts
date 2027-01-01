/** The window around two halves. It has the strip and the address, and the halves have everything else. */
import { tick } from "svelte";
import { half, other, shared, type Around, type Side } from "./half";
import { listener } from "./listen.svelte";
import { app, go, parse } from "./state.svelte";
import { tabOf, tabs } from "./tabs.svelte";

/** Narrower than this, a window shows one thing. */
export const WIDE = 900;

class Split implements Around {
  /** What each half shows. There's nothing in the right one while the window isn't split. */
  private at = $state<Record<Side, string>>({ left: location.hash || "#/", right: (!half && sessionStorage.getItem("beside")) || "" });
  /** The half you were in last. The tabs open there. */
  active = $state<Side>("left");
  on = $derived(!!this.at.right);
  tab(side: Side) { return this.at[side] && tabOf(parse(this.at[side])); }
  /** Where a half begins. */
  start = (side: Side) => `/?half=${side}${this.at[side]}`;
  private busy = false;

  beside(path: string, from: Side | "" = "") {
    if (innerWidth < WIDE) { if (this.on) this.show(this.active, path); else go(path); return; }
    if (this.on) this.show(from === "right" ? "left" : "right", path); else void this.open(path);
  }
  private async open(path: string) {
    if (this.busy) return;
    this.busy = true;
    try {
      const left = `#/${tabs.path()}`;
      if (!await app.settle()) return;
      this.hears = listener.now();
      listener.close();
      this.at = { left, right: `#/${path}` };
      this.active = "right";
      this.keep();
      await tick();      // with its page gone, nothing asks for the book again
      await app.leave();      // it's read afresh when the window is whole again
    } finally { this.busy = false; }
  }
  /** What was being read aloud, for the half it goes on in. */
  hears = "";

  /** Shows something in a half, and goes there. */
  show(side: Side, path: string) { this.activate(side); shared[side]?.go(path); this.focus(); }
  focus() { document.querySelector<HTMLIFrameElement>(`iframe.${this.active}`)?.contentWindow?.focus(); }
  pick(id: string) {
    const has = (s: Side) => this.tab(s) === id, tab = tabs.get(id);
    if (!has(this.active) && !has(other(this.active))) { if (tab) this.show(this.active, tab.path); return; }
    if (!has(this.active)) this.activate(other(this.active));
    this.focus();
  }
  moved(side: Side, hash: string) {
    this.at[side] = hash;
    this.keep();
    if (side === this.active) app.route = parse(hash);
  }
  activate(side: Side) {
    if (this.active === side) return;
    this.active = side;
    app.route = parse(this.at[side]);
  }
  /** The address is the left half's, and the right one's lasts as long as the window. */
  private keep() {
    if (this.at.left !== location.hash) history.replaceState(null, "", this.at.left);
    sessionStorage.setItem("beside", this.at.right);
  }

  /** Closes a half. The other gets the window. False if something in them couldn't be saved. */
  async close(gone: Side = "right"): Promise<boolean> {
    const stay = shared[other(gone)], from = shared[gone];
    if (this.busy) return false;
    this.busy = true;
    try {
      const saved = await Promise.all([stay?.settle(), from?.settle()]);
      if (saved.includes(false)) return false;
      const all = [stay?.heard(), from?.heard()].filter((h) => !!h), hears = all.find((h) => JSON.parse(h!).on) ?? all[0] ?? "";
      shared.voice?.hush();
      from?.leave(); stay?.leave();      // the last word is that of the one that stays
      const path = stay?.path() ?? this.at[other(gone)].slice(2);
      tabs.reread();
      history.replaceState(null, "", `#/${path}`);
      app.route = parse();
      tabs.resume(tabs.here);
      this.at = { left: `#/${path}`, right: "" };
      this.active = "left";
      sessionStorage.removeItem("beside");
      await tick();
      shared.left = shared.right = shared.clock = shared.voice = undefined;
      if (hears) void listener.take(hears);
      return true;
    } finally { this.busy = false; }
  }
  /** Closes a tab, and the half that shows it. */
  async drop(id: string) {
    const left = this.tab("left") === id, right = this.tab("right") === id;
    if ((left || right) && !await this.close(left && !right ? "left" : "right")) return;
    tabs.close(id);
  }
}

export const split = new Split();
if (!half) shared.split = split;
