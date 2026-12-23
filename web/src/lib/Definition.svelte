<script lang="ts">
  import Inline from "./Inline.svelte";
  import { app } from "./state.svelte";

  let { slug }: { slug: string } = $props();
  const entry = $derived(app.book?.terms?.[slug]);
</script>

{#if entry}
  <b>{entry.term}</b> <Inline id="term" runs={entry.def} fixed />
  {#if entry.more}<span class="more"><Inline id="term" runs={entry.more} fixed /></span>{/if}
{/if}
