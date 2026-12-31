<script lang="ts">
  import { untrack } from "svelte";
  import { citedIn } from "../../../server/papers";
  import { folderOf, nameOf, address } from "../../../server/address";
  import { refresh } from "./cites";
  import { tr } from "./lang";
  import { mine } from "./mine.svelte";
  import Outline from "./Outline.svelte";
  import type { Heading } from "./outline";
  import References from "./References.svelte";
  import { app } from "./state.svelte";
  import { tabs } from "./tabs.svelte";

  /** With onchange it can be written in, and what it cites is listed under it. Without, it's only shown. With outline, its headings are listed at the right. "from" says which notes they are. */
  let { text, label, hint, from = "", outline = false, onchange }: { text: string; label: string; hint?: string; from?: string; outline?: boolean; onchange?: (text: string) => void } = $props();
  let keys = $state.raw(untrack(() => citedIn(text)));
  // A paper may have been added or corrected since the last note.
  if (untrack(() => keys.length)) void app.settle().then(refresh);
  const name = $derived(from.startsWith("notes/") ? from.split("/").at(-1)! : "references");
  function changed(now: string) {
    const all = citedIn(now);
    if (all.join() !== keys.join()) keys = all;
    onchange!(now);
    if (outline) list();
  }

  let found = $state.raw<Heading[]>([]), list = () => {};
  let top = $state.raw<(from: number) => number>(() => 0), go = $state.raw<(from: number) => void>(() => {});

  let problem = $state("");
  /** A new note goes beside this one, or among your own notes if this one is a book's or a paper's. */
  async function make(wanted: () => boolean) {
    problem = "";
    const now = await mine.tend({ do: "make", what: "note", path: from.startsWith("notes/") ? folderOf(from.slice(6)) : "", name: tr`Untitled` });
    if (typeof now === "string") { problem = now; return null; }
    // Undone, or its page left, while it was being made.
    if (!wanted()) { void mine.tend({ do: "delete", what: "note", path: now.path }); return null; }
    return { name: nameOf(now.path), to: address(now.path), open: () => { mine.fresh = now.path; location.hash = address(now.path); } };
  }

  // What goes wrong while the editor is loading is passed on to the guard around the page.
  let broken = $state.raw<{ e: unknown } | null>(null);
  $effect(() => { if (broken) throw broken.e; });

  function mount(el: HTMLElement) {
    let view: { destroy(): void } | undefined, gone = false, where: typeof tabs.where = null;
    untrack(() => import("./markdown").then(({ edit, goTo, headings, placeOf, returnTo, topOf }) => {
      if (gone) return;
      const v = (view = edit(el, text, label, hint, onchange && changed, from, make));
      if (!outline) return;
      top = (at) => topOf(v, at);
      go = (at) => goTo(v, at);
      // A long note may take more than one go to read.
      list = () => { const now = headings(v.state); if (now) found = now; else setTimeout(() => { if (!gone) list(); }, 200); };
      list();
      if (!from.startsWith("notes/")) return;
      // It's where you were writing, even once a click elsewhere has taken the cursor out.
      const place = tabs.place();
      let on = !!place?.on;
      where = tabs.where = (covered) => ({ ...placeOf(v, covered), on });
      v.dom.addEventListener("focusin", () => { on = true; });
      // The editor can lose the cursor while it redraws, and can't be measured until that's done.
      v.dom.addEventListener("focusout", () => queueMicrotask(() => { if (tabs.where === where) tabs.mark(); }));
      if (place) returnTo(v, place);
    }).catch((e) => { if (!gone) broken = { e }; }));
    return () => { gone = true; if (tabs.where === where) tabs.where = null; view?.destroy(); };
  }
</script>

<div class={["md", { write: onchange }]} {@attach mount}></div>
{#if outline}<Outline headings={found} {top} {go} />{/if}
{#if problem}<p class="told" role="alert">{problem}</p>{/if}
{#if onchange && keys.length}<References {keys} {name} />{/if}
