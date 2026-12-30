<script lang="ts">
  import { untrack, type Snippet } from "svelte";
  import { tr } from "./lang";
  import { app } from "./state.svelte";

  /** Keeps a crash while drawing what's inside to itself. Going to another page tries again by itself. With bar, it's the one over a book being imported, and says how tall it is. */
  let { children, onfail, bar = false, height = $bindable() }: { children: Snippet; onfail?: () => void; bar?: boolean; height?: number } = $props();
  let crash: { at: unknown; again: () => void } | null = null;
  function caught(e: unknown, again: () => void) {
    console.error(e);
    crash = { at: untrack(() => app.route), again };
    onfail?.();
  }
  $effect(() => { const now = app.route; if (crash && now !== crash.at) untrack(again); });
  function again() { const c = crash; crash = null; c?.again(); }
</script>

<svelte:boundary onerror={caught}>
  {@render children()}
  {#snippet failed()}
    {#if bar}
      <section class="adding" bind:offsetHeight={height}>{@render said(tr`The options for adding this book couldn’t be shown. It isn’t in your library yet.`)}</section>
    {:else}
      <div class="message">{@render said(tr`Something here couldn’t be shown. The rest of Superbooks still works.`)}</div>
    {/if}
  {/snippet}
</svelte:boundary>

{#snippet said(text: string)}
  <p role="alert">{text}</p>
  <p><button class="button" onclick={again}>{tr`Try again`}</button> <a class="quiet" href="#/">{tr`Go to your library`}</a></p>
{/snippet}
