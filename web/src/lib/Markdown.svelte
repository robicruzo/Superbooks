<script lang="ts">
  import { untrack } from "svelte";
  import { citedIn } from "../../../server/papers";
  import { refresh } from "./cites";
  import References from "./References.svelte";
  import { app } from "./state.svelte";

  /** With onchange it can be written in, and what it cites is listed under it. Without, it's only shown. "from" says which notes they are. */
  let { text, label, hint, from = "", onchange }: { text: string; label: string; hint?: string; from?: string; onchange?: (text: string) => void } = $props();
  let keys = $state.raw(untrack(() => citedIn(text)));
  // A paper may have been added or corrected since the last note.
  if (untrack(() => keys.length)) void app.settle().then(refresh);
  const name = $derived(from.startsWith("notes/") ? from.split("/").at(-1)! : "references");
  function changed(now: string) {
    const all = citedIn(now);
    if (all.join() !== keys.join()) keys = all;
    onchange!(now);
  }

  function mount(el: HTMLElement) {
    let view: { destroy(): void } | undefined, gone = false;
    untrack(() => import("./markdown").then(({ edit }) => { if (!gone) view = edit(el, text, label, hint, onchange && changed, from); }));
    return () => { gone = true; view?.destroy(); };
  }
</script>

<div class={["md", { write: onchange }]} {@attach mount}></div>
{#if onchange && keys.length}<References {keys} {name} />{/if}
