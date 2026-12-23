<script lang="ts">
  import Inline from "./Inline.svelte";
  import { app } from "./state.svelte";

  let at = $state<{ slug: string; x: number; y: number } | null>(null);
  const entry = $derived(at ? app.book?.terms?.[at.slug] : undefined);

  function open(el: HTMLElement) {
    const rects = el.getClientRects(), r = rects[rects.length - 1]!;
    at = { slug: el.dataset.term!, x: Math.min(Math.max(r.left + r.width / 2, 170), innerWidth - 170) + scrollX, y: r.bottom + scrollY + 8 };
  }
  function click(e: MouseEvent) {
    const target = e.target as HTMLElement;
    if (target.closest(".term-pop")) return;
    const el = target.closest<HTMLElement>("[data-term]");
    // On highlighted words the highlight's own box opens, with the definition in it.
    if (el && !el.closest("[data-h]") && getSelection()?.isCollapsed) open(el); else at = null;
  }
  function keys(e: KeyboardEvent) {
    if (e.key === "Escape") at = null;
    const el = document.activeElement as HTMLElement | null;
    if ((e.key === "Enter" || e.key === " ") && el?.dataset.term) { e.preventDefault(); open(el); }
  }
  $effect(() => { void app.route; at = null; });
</script>

<svelte:window onclick={click} onkeydown={keys} />

{#if at && entry}
  <div class="pop term-pop" role="status" style:left="{at.x}px" style:top="{at.y}px"><b>{entry.term}</b> <Inline id="term" runs={entry.def} fixed /></div>
{/if}
