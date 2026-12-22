<script lang="ts">
  import type { Run } from "../../../server/types";
  import { app, go } from "./state.svelte";
  import { pieces } from "./text";

  let { id, runs, fixed = false }: { id: string; runs: Run[]; fixed?: boolean } = $props();
  const parts = $derived(pieces(id, runs, fixed ? [] : app.saved.highlights, !fixed && !id.startsWith("appendix-2")));

  function jump(e: Event, page: number) {
    e.stopPropagation();
    const to = app.page(page);
    if (to) go(`${app.book!.id}/${to}`);
  }
</script>

{#snippet piece(p: (typeof parts)[number])}{#if p.page}<button class="ref" onclick={(e) => jump(e, p.page!)}>{p.text}</button>{:else}{p.text}{/if}{/snippet}

<!-- Text offsets are counted from this element, so it must hold the book's words and nothing else. -->
<span class="text" data-b={fixed ? undefined : id}>{#each parts as p}{#if p.h}<mark class={["hl", p.h.color, p.marks, { noted: p.tail && p.h.note, active: app.editing === p.h.id }]} data-h={p.h.id}>{@render piece(p)}</mark>{:else if p.marks || p.page}<span class={p.marks}>{@render piece(p)}</span>{:else}{p.text}{/if}{/each}</span>
