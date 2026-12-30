<script lang="ts">
  import { tr } from "./lang";
  import { nest, readingLine, type Heading } from "./outline";

  /** The headings of a note, as ticks at the right that open into a list. "top" says how far down the window one is. */
  let { headings, top, go }: { headings: Heading[]; top: (from: number) => number; go: (from: number) => void } = $props();
  const all = $derived(nest(headings));
  let folded = $state.raw(new Set<string>()), open = $state(false), at = $state(0);
  let box = $state<HTMLElement>(), list = $state<HTMLElement>();
  const shown = $derived(all.filter((h) => !h.up.some((k) => folded.has(k))));
  /** Where you are, or what it's folded into. */
  const here = $derived.by(() => { const h = all[at]; return h && (h.up.find((k) => folded.has(k)) ?? h.key); });

  /** The one that was chosen stays marked until the page moves. "y" is where it was put. */
  let chosen: { from: number; y?: number } | null = null, waiting = 0;
  function look() {
    waiting = 0;
    if (chosen && (chosen.y === undefined || Math.abs(scrollY - chosen.y) < 3)) { at = Math.max(0, all.findIndex((h) => h.from === chosen!.from)); return; }
    chosen = null;
    // The space under a note doesn't count: writing on its last line leaves some of it out of sight.
    const line = readingLine(100, innerHeight, scrollY, document.documentElement.scrollHeight - innerHeight - 160);
    let now = 0;
    all.forEach((h, i) => { if (top(h.from) <= line) now = i; });
    at = now;
  }
  const soon = () => { waiting ||= requestAnimationFrame(look); };
  $effect(() => { void all; chosen = null; soon(); });
  $effect(() => () => cancelAnimationFrame(waiting));
  function choose(from: number) {
    const mine = (chosen = { from } as { from: number; y?: number });
    go(from);
    // The page is where it should be once the lines on the way have been measured.
    setTimeout(() => { mine.y = scrollY; }, 150);
    soon();
  }
  function fold(key: string) {
    const next = new Set(folded);
    if (!next.delete(key)) next.add(key);
    folded = next;
  }
  $effect(() => {
    const row = open && list?.querySelector<HTMLElement>("li:has([aria-current])");
    if (row) list!.scrollTop = row.offsetTop - list!.clientHeight / 2;
  });
</script>

<svelte:window onscroll={soon} onresize={soon} onpointerdown={(e) => { if (open && !box?.contains(e.target as Node)) open = false; }} />

{#if all.length > 1}
  <!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
  <nav class="outline" aria-label={tr`Outline`} bind:this={box}
    onpointerenter={(e) => { if (e.pointerType === "mouse") open = true; }} onpointerleave={(e) => { if (e.pointerType === "mouse") open = false; }}
    onfocusout={(e) => { if (e.relatedTarget && !box!.contains(e.relatedTarget as Node)) open = false; }}
    onkeydown={(e) => { if (e.key === "Escape" && open) { e.stopPropagation(); open = false; box!.querySelector<HTMLElement>(".ticks")!.focus(); } }}>
    {#if open}
      <ul bind:this={list}>
        {#each shown as h (h.key)}
          <li style:--in={h.up.length}>
            {#if h.has}<button class="unfold" aria-label={tr`Headings under “${h.name}”`} aria-expanded={!folded.has(h.key)} onclick={() => fold(h.key)}><svg viewBox="0 0 10 10" aria-hidden="true"><path d="M3.5 1.5 7 5 3.5 8.5" /></svg></button>{/if}
            <button class="to" title={h.name} aria-current={h.key === here ? "true" : undefined} onclick={() => choose(h.from)}>{h.name}</button>
          </li>
        {/each}
      </ul>
    {/if}
    <button class="ticks" aria-label={tr`Outline`} aria-expanded={open} onclick={(e) => { open = (e as unknown as PointerEvent).pointerType === "mouse" || !open; }}>
      {#each all as h, i (h.key)}<i class={{ on: i === at }} style:--in={Math.min(h.up.length, 3)}></i>{/each}
    </button>
  </nav>
{/if}
