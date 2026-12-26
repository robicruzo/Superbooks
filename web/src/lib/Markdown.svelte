<script lang="ts">
  import { untrack } from "svelte";

  /** With onchange it can be written in. Without, it's only shown. "from" says which notes they are. */
  let { text, label, hint, from, onchange }: { text: string; label: string; hint?: string; from?: string; onchange?: (text: string) => void } = $props();

  function mount(el: HTMLElement) {
    let view: { destroy(): void } | undefined, gone = false;
    untrack(() => import("./markdown").then(({ edit }) => { if (!gone) view = edit(el, text, label, hint, onchange, from); }));
    return () => { gone = true; view?.destroy(); };
  }
</script>

<div class={["md", { write: onchange }]} {@attach mount}></div>
