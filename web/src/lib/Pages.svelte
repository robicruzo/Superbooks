<script lang="ts">
  import { tick, type Snippet } from "svelte";
  import { tr } from "./lang";
  import { numbered } from "./sort";

  /** A list that goes on over pages, with their numbers above and below it. */
  let { pages, page, onturn, children }: { pages: number; page: number; onturn: (to: number) => void; children: Snippet } = $props();
  let numbers = $state<HTMLElement>();
  /** From the numbers below the list, the next page is read from its top. */
  async function turn(to: number, below: boolean) {
    onturn(to);
    if (!below) return;
    await tick();
    numbers?.scrollIntoView();
    numbers?.querySelector<HTMLElement>("[aria-current]")?.focus({ preventScroll: true });
  }
</script>

{#snippet buttons(below: boolean)}{#each numbered(page, pages) as n}{#if n}<button type="button" aria-label={tr`Page ${n}`} aria-current={page === n ? "page" : undefined} onclick={() => turn(n, below)}>{n}</button>{:else}<span aria-hidden="true">…</span>{/if}{/each}{/snippet}

{#if pages > 1}<nav class="pages" aria-label={tr`Pages`} bind:this={numbers}>{@render buttons(false)}</nav>{/if}
{@render children()}
{#if pages > 1}<nav class="pages below" aria-label={tr`Pages, below the list`}>{@render buttons(true)}</nav>{/if}
