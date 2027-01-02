<script lang="ts">
  import { untrack } from "svelte";
  import Definition from "./Definition.svelte";
  import { listener } from "./listen.svelte";
  import { app } from "./state.svelte";

  let box = $state<HTMLElement>();
  const slugs = $derived(app.footnote?.slugs.filter((s) => app.book?.terms?.[s]) ?? []);

  /** In the three ways of reading by sentence, the voice waits while a note is open. */
  function open(els: HTMLElement[]) {
    app.openNotes(els);
    if (app.focusing && listener.playing && listener.at(app.route[1] ?? "")) listener.hold();
  }
  function close() {
    if (!app.footnote) return;
    app.footnote = null;
    listener.release();
  }
  function click(e: MouseEvent) {
    const target = e.target as HTMLElement;
    if (target.closest(".term-pop")) return;
    const el = target.closest<HTMLElement>("[data-term]");
    // On highlighted words the highlight's own box opens, with the definition in it.
    if (el && !el.closest("[data-h]") && getSelection()?.isCollapsed) open([el]); else close();
  }
  function keys(e: KeyboardEvent) {
    if (e.key === "Escape") close();
    const el = document.activeElement as HTMLElement | null;
    if ((e.key === "Enter" || e.key === " ") && el?.dataset.term) { e.preventDefault(); open([el]); }
  }
  /** A sentence or a slide at a time, the keys that move put an open note away first, and the next press moves. Otherwise Space would open it again. */
  function away(e: KeyboardEvent) {
    if (!slugs.length || !app.focusing || e.metaKey || e.ctrlKey || e.altKey || (e.target as HTMLElement).closest("textarea, input, select")) return;
    const taken = () => { e.preventDefault(); e.stopImmediatePropagation(); };
    // One that's too long for its window is read on with these.
    if (/^Arrow(Up|Down)$/.test(e.key) && box && box.scrollHeight > box.clientHeight + 2) { taken(); box.scrollBy({ top: (e.key === "ArrowDown" ? 1 : -1) * box.clientHeight * 0.6 }); return; }
    const moves = /^([ ;]|Escape|Arrow\w+)$/.test(e.key) || e.key === "l" && listener.held && listener.going;
    if (!moves && e.key.length > 1) return;
    if (e.repeat) { taken(); return; }
    close();
    (document.activeElement as HTMLElement | null)?.blur();
    if (moves) taken();
  }
  $effect(() => { void app.route; untrack(close); });

  /** Under the number, or over it where there's more room. */
  function place(el: HTMLElement) {
    const at = app.footnote;
    void [app.noteWindow, app.noteSize];
    if (!at) return;
    el.style.maxHeight = "";
    const half = el.offsetWidth / 2 + 10, under = innerHeight - (app.focusing ? 92 : 12) - (at.bottom - scrollY + 8), over = at.top - scrollY - 20, below = el.offsetHeight <= under || under >= over;
    el.style.maxHeight = `${Math.min(el.offsetHeight, Math.max(below ? under : over, 120))}px`;
    el.style.left = `${Math.min(Math.max(at.x - scrollX, half), innerWidth - half) + scrollX}px`;
    el.style.top = `${below ? at.bottom + 8 : at.top - 8 - el.offsetHeight}px`;
  }
</script>

<svelte:window onclick={click} onkeydowncapture={away} onkeydown={keys} />

{#if slugs.length}
  <div class="pop term-pop note-{app.noteWindow}" style:--note={app.noteSize} role="status" bind:this={box} {@attach place}>
    {#each slugs as slug (slug)}<div><Definition {slug} /></div>{/each}
  </div>
{/if}
