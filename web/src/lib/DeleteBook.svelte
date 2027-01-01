<script lang="ts">
  import { tr } from "./lang";
  import { app } from "./state.svelte";
  import { tabs } from "./tabs.svelte";

  let asking = $state(false), busy = $state(false), problem = $state("");
  const written = $derived(!!app.saved.highlights.length || [...Object.values(app.saved.notes), ...Object.values(app.saved.answers)].some((t) => t.trim()));
  async function drop() {
    const { id } = app.book!;
    busy = true;
    problem = await app.dropBook(id);
    busy = false;
    if (!problem) tabs.close(id);
  }
  const focus = (el: HTMLElement) => el.focus();
</script>

<div class="dropbook">
  {#if asking}
    <p>{app.book!.slides ? (written ? tr`Delete this deck and what you’ve written in it?` : tr`Delete this deck?`) : written ? tr`Delete this book and what you’ve written in it?` : tr`Delete this book?`}</p>
    <button class="quiet" disabled={busy} onclick={drop}>{tr`Delete`}</button>
    <button class="quiet" disabled={busy} onclick={() => { asking = false; problem = ""; }} {@attach focus}>{tr`Keep`}</button>
    {#if problem}<p role="alert">{problem}</p>{/if}
  {:else}<button class="quiet rid" onclick={() => (asking = true)}>{app.book!.slides ? tr`Delete deck` : tr`Delete book`}</button>{/if}
</div>
