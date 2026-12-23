<script lang="ts">
  import type { Run } from "../../../server/types";
  import { app } from "./state.svelte";
  import { HEADING_REF, INDEX_REF, PAGE_REF, pieces, SECTION_REF } from "./text";

  let { id, runs, fixed = false, plain = false }: { id: string; runs: Run[]; fixed?: boolean; plain?: boolean } = $props();
  const links = $derived.by(() => {
    if (fixed || plain || id.startsWith("appendix-2") || id.startsWith("references.")) return null;
    if (app.book!.reference) return !id.startsWith("index-") ? HEADING_REF : id.split(".")[1] === "1" ? null : INDEX_REF;
    return app.book!.sectionRefs ? SECTION_REF : PAGE_REF;
  });
  const parts = $derived(pieces(id, runs, fixed ? [] : app.saved.highlights, links));

  /** Where a cross-reference leads, or null when the book has no such place. */
  function target(ref: string): string | null {
    const book = app.book!;
    const to = book.reference && !id.startsWith("index-") ? app.places.get(ref) : book.sectionRefs ? app.numbered(ref) : app.page(parseInt(ref));
    return to ? `#/${book.id}/${to}` : null;
  }

  /** A letter no font has, drawn at the size of the text: "pic:name:WxH", in printer's points for 10-point type. */
  function picture(mark: string) {
    const [, name, size] = mark.split(":");
    const [w, h] = size!.split("x").map(Number);
    return `background-image: url(/api/fig/${app.book!.id}/${name}.png); width: ${w! / 10}em; height: ${h! / 10}em`;
  }
</script>

{#snippet piece(p: (typeof parts)[number])}
  {#if p.marks.startsWith("pic:")}<span class="pic" role="img" aria-label="Ethiopic letter" style={picture(p.marks)}>{p.text}</span>
  {:else if p.ref && target(p.ref)}<a class="ref" href={target(p.ref)} draggable="false">{p.text}</a>
  {:else}{p.text}{/if}
{/snippet}

<!-- Text offsets are counted from this element, so it must hold the book's words and nothing else. -->
<span class="text" data-b={fixed ? undefined : id}>{#each parts as p}{#if p.h}<mark class={["hl", p.h.color, p.marks, { noted: p.tail && p.h.note, active: app.editing === p.h.id }]} data-h={p.h.id}>{@render piece(p)}</mark>{:else if p.marks || p.ref}<span class={p.marks.startsWith("pic:") ? "" : p.marks}>{@render piece(p)}</span>{:else}{p.text}{/if}{/each}</span>
