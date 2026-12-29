<script lang="ts">
  import type { Chapter } from "../../../server/types";
  import { tr } from "./lang";
  import { app } from "./state.svelte";
  let { c, open }: { c: Chapter; open: boolean } = $props();
  const on = $derived(app.saved.bookmarks.includes(c.id));
</script>

<button class={["bookmark", { open }]} aria-pressed={on} aria-label={tr`Bookmark: ${c.title}`} title={on ? tr`Remove bookmark` : tr`Bookmark this chapter`} onclick={() => app.setBookmark(c.id, !on)}>
  <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path d="M4 2.5h8v11L8 10.4l-4 3.1z" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round" /></svg>
</button>
